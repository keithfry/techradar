"""The publish hook retries the two network steps and still fails loudly."""

import subprocess
from types import SimpleNamespace

import pytest

from hooks import publish


@pytest.fixture
def commands(monkeypatch):
    """Fake subprocess.run. fail[name] is how many times that step fails."""
    state = SimpleNamespace(calls=[], waits=[], fail={})

    def run(args, **kwargs):
        name = next((n for n in ("push", "pull", "commit", "deploy_techradar.sh") if any(str(a).endswith(n) for a in args)), "other")
        state.calls.append(name)
        failing = state.fail.get(name, 0) > 0
        if failing:
            state.fail[name] -= 1
        return subprocess.CompletedProcess(args, 1 if failing else 0, "", "HTTP 408" if failing else "")

    monkeypatch.setattr(publish.subprocess, "run", run)
    monkeypatch.setattr(publish.time, "sleep", state.waits.append)
    return state


def run_hook(tmp_path):
    page = tmp_path / "techradar" / "AI" / "2026-12" / "ai-radar-2026-12-26.html"
    config = SimpleNamespace(repo_root=tmp_path / "config")
    publish.publish_hook([page], config, log=lambda *_: None)


def test_no_retry_when_everything_works(commands, tmp_path):
    run_hook(tmp_path)
    assert commands.calls.count("push") == commands.calls.count("deploy_techradar.sh") == 1
    assert commands.waits == []


@pytest.mark.parametrize("step", ["push", "deploy_techradar.sh"])
def test_a_dropped_connection_is_retried(commands, tmp_path, step):
    commands.fail[step] = 1
    run_hook(tmp_path)
    assert commands.calls.count(step) == 2
    assert commands.calls[-1] == "deploy_techradar.sh"
    assert commands.waits == [publish.RETRY_WAITS[0]]


@pytest.mark.parametrize("step", ["push", "deploy_techradar.sh"])
def test_a_lasting_failure_raises(commands, tmp_path, step):
    commands.fail[step] = 99
    with pytest.raises(RuntimeError, match="HTTP 408"):
        run_hook(tmp_path)
    assert commands.calls.count(step) == len(publish.RETRY_WAITS) + 1
    assert commands.waits == list(publish.RETRY_WAITS)


def test_other_git_failures_are_not_retried(commands, tmp_path):
    commands.fail["pull"] = 1
    with pytest.raises(RuntimeError):
        run_hook(tmp_path)
    assert commands.calls.count("pull") == 1 and commands.waits == []
