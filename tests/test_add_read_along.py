"""Tests for scripts/add_read_along.py, the read-along backfill."""

from __future__ import annotations

import re
from datetime import datetime

import pytest

from newsradar.html_generator import _READ_ALONG_JS, generate_html
from scripts.add_read_along import AlreadyUpdated, add_read_along

_MP3 = "https://example.com/techradar/AI/2026-12/ai-radar-2026-12-10.mp3"
_RSS = "https://example.com/techradar/AI/podcast.rss"


def _current_page(**kwargs) -> str:
    return generate_html(
        newsletters=[],
        articles=[{"title": "New model", "link": "https://example.com/a", "source": "Blog",
                   "summary": "Out now.", "tags": ["model"]}],
        papers=[],
        errors=[],
        date=datetime(2026, 12, 10, 8, 0),
        **kwargs,
    )


def strip_read_along(html: str) -> str:
    """Turn a page from today's generator into one written before read-along."""
    html = re.sub(r'<div class="podcast-player"[^>]*>', '<div class="podcast-player">', html)
    html = re.sub(r'\n  <details class="read-along".*?</details>', "", html)
    assert html.count(_READ_ALONG_JS) == 1
    return html.replace(_READ_ALONG_JS, "")


def _old_page(**kwargs) -> str:
    return strip_read_along(_current_page(**kwargs))


def test_page_with_an_older_script_gets_todays():
    page = _current_page(mp3_url=_MP3, podcast_rss_url=_RSS, player_script_href="../../player.js")
    older = page.replace(_READ_ALONG_JS, _READ_ALONG_JS.replace("RESTART_AFTER = 3", "RESTART_AFTER = 9"))
    assert older != page
    assert add_read_along(older) == page


@pytest.mark.parametrize("kwargs", [
    {"mp3_url": _MP3, "podcast_rss_url": _RSS},
    {"mp3_url": _MP3},
])
def test_updated_page_matches_generator_output(kwargs):
    assert add_read_along(_old_page(**kwargs)) == _current_page(**kwargs)


def test_second_run_reports_already_updated():
    with pytest.raises(AlreadyUpdated):
        add_read_along(_current_page(mp3_url=_MP3))


def test_rejects_page_without_podcast_player():
    with pytest.raises(ValueError, match="one podcast player"):
        add_read_along(_current_page())
