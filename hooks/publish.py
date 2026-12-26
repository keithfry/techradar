"""Publish hook: regenerate this repo's AI/Robotics index.html files,
git pull/add/commit/push to GitHub (history), then run deploy_techradar.sh to
rsync techradar/ to https://keithfry.net/techradar/ (the live site).
"""

from __future__ import annotations

import re
import subprocess
import time
from datetime import datetime
from pathlib import Path

from newsradar.config import Config

GIT_USER_NAME = "Keith Fry"
GIT_USER_EMAIL = "keithfry@gmail.com"

# Seconds to wait before each retry of the push and the site upload. Both have
# failed on dropped connections that were gone minutes later.
RETRY_WAITS = (15, 60, 180)


def with_retries(step, name: str, log=print) -> None:
    """Run step(), retrying after each wait in RETRY_WAITS. The last failure raises."""
    for attempt, wait in enumerate(RETRY_WAITS, 1):
        try:
            step()
            return
        except RuntimeError:
            log(f"  {name} failed (attempt {attempt} of {len(RETRY_WAITS) + 1}), retrying in {wait}s")
            time.sleep(wait)
    step()


def run_git(repo_root: Path, args: list[str], check: bool = True, log=print) -> subprocess.CompletedProcess:
    result = subprocess.run(args, capture_output=True, text=True, cwd=repo_root)
    if result.stdout.strip():
        log(f"  [git] {result.stdout.strip()}")
    if result.stderr.strip():
        log(f"  [git] {result.stderr.strip()}")
    if check and result.returncode != 0:
        raise RuntimeError(f"git command failed: {' '.join(args)}\n{result.stderr}")
    return result


_DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")


def _commit_message(paths: list[Path]) -> str:
    date_str = datetime.now().strftime("%Y-%m-%d")
    topic_dirs: list[str] = []
    for p in paths:
        m = _DATE_RE.search(p.stem)
        if m:
            date_str = m.group(1)
        parts = p.parts
        if len(parts) >= 3:
            topic_dir = parts[-3]
            if topic_dir not in topic_dirs:
                topic_dirs.append(topic_dir)
    if topic_dirs:
        label = " + ".join(t.capitalize() for t in topic_dirs)
        return f"Add {label} radar for {date_str}"
    return f"Add radar update {date_str}"


def deploy_site(repo_root: Path, log=print) -> None:
    """Mirror techradar/ to keithfry.net via deploy_techradar.sh (rsync over ssh)."""
    log("  Deploying to keithfry.net...")
    result = subprocess.run(
        ["bash", str(repo_root / "deploy_techradar.sh")], capture_output=True, text=True, cwd=repo_root
    )
    if result.stdout.strip():
        log(f"  [deploy] {result.stdout.strip()}")
    if result.stderr.strip():
        log(f"  [deploy] {result.stderr.strip()}")
    if result.returncode != 0:
        raise RuntimeError(f"deploy_techradar.sh failed (exit {result.returncode}):\n{result.stderr}")
    log("  deployed")


def publish_hook(paths: list[Path], config: Config, log=print) -> None:
    if not paths:
        log("  no paths to publish, skipping")
        return

    repo_root = config.repo_root.parent  # config/ -> repo root (output_root's parent)

    log("  Regenerating techradar index...")
    index_script = repo_root / ".github" / "scripts" / "generate-index.sh"
    result = subprocess.run(
        ["bash", str(index_script), "techradar"], capture_output=True, text=True, cwd=repo_root
    )
    if result.stdout.strip():
        log(f"  {result.stdout.strip()}")
    if result.returncode != 0:
        log(f"  WARNING: generate-index.sh failed: {result.stderr.strip()}")
    else:
        for idx_path in (repo_root / "techradar").rglob("index.html"):
            paths.append(idx_path)
        log("  index regenerated")

    commit_msg = _commit_message(paths)

    lock = repo_root / ".git" / "index.lock"
    if lock.exists():
        lock.unlink()
        log("  removed stale .git/index.lock")

    run_git(repo_root, ["git", "-C", str(repo_root), "pull", "--rebase", "--autostash"], log=log)

    for path in paths:
        rel = path.relative_to(repo_root)
        run_git(repo_root, ["git", "-C", str(repo_root), "add", str(rel)], log=log)

    result = run_git(
        repo_root,
        [
            "git", "-C", str(repo_root),
            "-c", f"user.name={GIT_USER_NAME}",
            "-c", f"user.email={GIT_USER_EMAIL}",
            "commit", "-m", commit_msg,
        ],
        check=False,
        log=log,
    )
    if result.returncode != 0:
        if "nothing to commit" in result.stdout + result.stderr:
            log("  nothing to commit, skipping push")
            return
        raise RuntimeError(f"git commit failed:\n{result.stderr}")

    with_retries(lambda: run_git(repo_root, ["git", "-C", str(repo_root), "push"], log=log), "push", log=log)
    log(f"  pushed: {commit_msg}")

    with_retries(lambda: deploy_site(repo_root, log=log), "site upload", log=log)
