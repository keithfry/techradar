#!/usr/bin/env python3
"""Link techradar/player.js from digest pages generated before news-radar did.

Each page with a podcast player gets the script tag news-radar's generator
writes today, directly before </body>. Pages without a player are left alone.
Pages that already have the tag are reported as already updated, so running
it again changes nothing.

    uv run scripts/add_player_script.py --config config/config.toml --since 2026-12-20 [--topic AI] [--dry-run]
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from newsradar.config import Config, load_config
from newsradar.html_generator import player_script_href

_MONTH_DIR_RE = re.compile(r"^\d{4}-\d{2}$")
ALREADY_UPDATED = "already updated"
NO_PLAYER = "no podcast player"


def add_player_script(html: str, href: str) -> str:
    """Add the script tag before </body>. Raises ValueError if the page can't take it."""
    tag = f'<script src="{href}"></script>\n'
    if tag in html:
        raise ValueError(ALREADY_UPDATED)
    if '<div class="podcast-player"' not in html:
        raise ValueError(NO_PLAYER)
    if html.count("</body>") != 1:
        raise ValueError("expected one </body>")
    return html.replace("</body>", f"{tag}</body>")


def update_tree(
    config: Config, since: str, topic_dir_name: str | None = None, dry_run: bool = False
) -> tuple[list[Path], list[tuple[Path, str]]]:
    """Update every <file_prefix>-YYYY-MM-DD.html dated on or after `since`.

    Returns (changed, skipped); skipped holds (path, reason) pairs.
    """
    changed: list[Path] = []
    skipped: list[tuple[Path, str]] = []
    for topic in config.topics.values():
        topic_dir = config.output_root / topic.output_dir
        if topic_dir_name not in (None, topic.output_dir) or not topic_dir.is_dir():
            continue
        href = player_script_href(config.site, topic.output_dir)
        if href is None:
            raise ValueError("[site] player_script is not set")
        page_re = re.compile(rf"^{re.escape(topic.file_prefix)}-(\d{{4}}-\d{{2}}-\d{{2}})\.html$")
        for month_dir in sorted(p for p in topic_dir.iterdir() if p.is_dir() and _MONTH_DIR_RE.match(p.name)):
            for page in sorted(month_dir.iterdir()):
                match = page_re.match(page.name)
                if not match or match.group(1) < since:
                    continue
                try:
                    new_html = add_player_script(page.read_text(encoding="utf-8"), href)
                except ValueError as e:
                    skipped.append((page, str(e)))
                    continue
                if not dry_run:
                    page.write_text(new_html, encoding="utf-8")
                changed.append(page)
    return changed, skipped


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", required=True, help="Path to config/config.toml")
    parser.add_argument("--since", required=True, help="Oldest page date to update, YYYY-MM-DD")
    parser.add_argument("--topic", help="Only this topic's output folder, such as AI")
    parser.add_argument("--dry-run", action="store_true", help="Report what would change, write nothing")
    args = parser.parse_args(argv)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args.since):
        parser.error("--since must be YYYY-MM-DD")
    config = load_config(args.config)
    if args.topic and args.topic not in {t.output_dir for t in config.topics.values()}:
        parser.error(f"no topic has the output folder {args.topic}")

    changed, skipped = update_tree(config, args.since, args.topic, args.dry_run)
    quiet = (ALREADY_UPDATED, NO_PLAYER)
    counts = {reason: sum(1 for _, r in skipped if r == reason) for reason in quiet}
    failed = [(p, reason) for p, reason in skipped if reason not in quiet]
    print(f"{'would change' if args.dry_run else 'changed'}: {len(changed)}, "
          f"already updated: {counts[ALREADY_UPDATED]}, no player: {counts[NO_PLAYER]}, skipped: {len(failed)}")
    for path in changed:
        print(f"  {path}")
    for path, reason in failed:
        print(f"  skipped {path}: {reason}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
