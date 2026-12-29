#!/usr/bin/env python3
"""Add the read-along transcript to digest pages generated before news-radar had it.

Each page with a podcast player gets the player and read-along panel that
news-radar's generator writes today, and the read-along script before
</body>. Pages without a .transcript.json next to them are skipped, since
retention deletes the audio files after 90 days. Pages that already have the
panel get today's script if theirs is older, and are otherwise reported as
already updated, so running it again changes nothing.

    uv run scripts/add_read_along.py --config config/config.toml --since 2026-12-01 [--dry-run]
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from newsradar.config import Config, load_config
from newsradar.html_generator import _READ_ALONG_JS, _podcast_player_html

_MONTH_DIR_RE = re.compile(r"^\d{4}-\d{2}$")
# The player block as the generator wrote it before read-along.
_OLD_PLAYER_RE = re.compile(
    r'\n  <div class="podcast-player">\n'
    r'    <audio controls preload="none" src="(?P<mp3>[^"]+)">'
    r'Your browser does not support audio\.</audio>'
    r'(?:\n  <a class="podcast-subscribe" href="(?P<rss>[^"]+)">🎙 Subscribe</a>)?'
    r'\n  </div>'
)
# The read-along script, whichever version the page was written with.
_SCRIPT_RE = re.compile(
    r"<script>\n\(function\(\)\{\n  const player = document\.querySelector\('\.podcast-player\[data-transcript\]'\);\n"
    r".*?</script>\n",
    re.DOTALL,
)
_BODY_END = "</script>\n</body>"
ALREADY_UPDATED = "already updated"
NO_TRANSCRIPT = "no transcript file"


class AlreadyUpdated(ValueError):
    """The page already has the read-along panel and today's script."""


def add_read_along(html: str) -> str:
    """Give the page today's player, panel and script.

    A page that already has the panel only gets its script replaced.
    """
    if "data-transcript=" in html:
        scripts = _SCRIPT_RE.findall(html)
        if len(scripts) != 1:
            raise ValueError("expected one read-along script")
        if scripts[0] == _READ_ALONG_JS:
            raise AlreadyUpdated(ALREADY_UPDATED)
        return html.replace(scripts[0], _READ_ALONG_JS)
    players = list(_OLD_PLAYER_RE.finditer(html))
    if len(players) != 1:
        raise ValueError("expected one podcast player")
    if html.count(_BODY_END) != 1:
        raise ValueError("expected one </script> directly before </body>")
    match = players[0]
    new_player = _podcast_player_html(match.group("mp3"), match.group("rss"))
    html = html[:match.start()] + new_player + html[match.end():]
    return html.replace(_BODY_END, f"</script>\n{_READ_ALONG_JS}</body>", 1)


def update_tree(
    config: Config, since: str, dry_run: bool = False, log=print
) -> tuple[list[Path], list[tuple[Path, str]]]:
    """Update every <file_prefix>-YYYY-MM-DD.html dated on or after `since`.

    Returns (changed, skipped); skipped holds (path, reason) pairs.
    """
    changed: list[Path] = []
    skipped: list[tuple[Path, str]] = []
    for topic in config.topics.values():
        topic_dir = config.output_root / topic.output_dir
        if not topic_dir.is_dir():
            continue
        page_re = re.compile(rf"^{re.escape(topic.file_prefix)}-(\d{{4}}-\d{{2}}-\d{{2}})\.html$")
        for month_dir in sorted(p for p in topic_dir.iterdir() if p.is_dir() and _MONTH_DIR_RE.match(p.name)):
            for page in sorted(month_dir.iterdir()):
                match = page_re.match(page.name)
                if not match or match.group(1) < since:
                    continue
                if not page.with_name(f"{page.stem}.transcript.json").is_file():
                    skipped.append((page, NO_TRANSCRIPT))
                    continue
                try:
                    new_html = add_read_along(page.read_text(encoding="utf-8"))
                except ValueError as e:
                    skipped.append((page, str(e)))
                    continue
                if not dry_run:
                    page.write_text(new_html, encoding="utf-8")
                changed.append(page)
                log(f"  {'would update' if dry_run else 'updated'}: {page}")
    return changed, skipped


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", required=True, help="Path to config/config.toml")
    parser.add_argument("--since", required=True, help="Oldest page date to update, YYYY-MM-DD")
    parser.add_argument("--dry-run", action="store_true", help="Report what would change, write nothing")
    args = parser.parse_args(argv)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args.since):
        parser.error("--since must be YYYY-MM-DD")

    changed, skipped = update_tree(load_config(args.config), args.since, dry_run=args.dry_run, log=lambda *a: None)
    quiet = (ALREADY_UPDATED, NO_TRANSCRIPT)
    counts = {reason: sum(1 for _, r in skipped if r == reason) for reason in quiet}
    failed = [(p, reason) for p, reason in skipped if reason not in quiet]
    print(f"changed: {len(changed)}, already updated: {counts[ALREADY_UPDATED]}, "
          f"no transcript: {counts[NO_TRANSCRIPT]}, skipped: {len(failed)}")
    for path, reason in failed:
        print(f"  skipped {path}: {reason}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
