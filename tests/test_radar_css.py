"""Checks on techradar/radar.css: WCAG AA contrast and coverage of generator classes."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from newsradar.html_generator import _CSS

CSS_PATH = Path(__file__).resolve().parents[1] / "techradar" / "radar.css"

TAGS = ("policy", "model", "agents", "safety", "robotics", "voice", "health", "research", "ethics")
PAIRS = [
    ("--kf-text", "--kf-bg"), ("--kf-text", "--kf-surface"), ("--kf-muted", "--kf-bg"),
    ("--kf-muted", "--kf-surface"), ("--kf-muted", "--kf-surface-2"), ("--kf-muted", "--kf-footer"),
    ("--kf-heading", "--kf-surface"), ("--kf-link", "--kf-bg"), ("--kf-link", "--kf-surface"),
    ("--kf-link", "--kf-surface-2"), ("--kf-visited", "--kf-bg"), ("--kf-visited", "--kf-surface"),
    ("--kf-link-hover", "--kf-surface"), ("--kf-on-accent", "--kf-accent"),
    ("--kf-heading", "--kf-highlight"), ("--kf-text", "--kf-surface-2"),
    ("--kf-danger", "--kf-surface"), ("--kf-arxiv", "--kf-surface"), ("--kf-robotics", "--kf-surface"),
] + [(f"--tag-{k}-fg", f"--tag-{k}-bg") for k in TAGS]


def _css() -> str:
    return CSS_PATH.read_text(encoding="utf-8")


def _tokens() -> dict[str, str]:
    return dict(re.findall(r"(--[\w-]+)\s*:\s*(#[0-9a-fA-F]{6})\s*;", _css()))


def _luminance(hex_color: str) -> float:
    channels = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _contrast(a: str, b: str) -> float:
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


@pytest.mark.parametrize("fg,bg", PAIRS)
def test_pair_meets_wcag_aa(fg, bg):
    tokens = _tokens()
    ratio = _contrast(tokens[fg], tokens[bg])
    assert ratio >= 4.5, f"{fg} on {bg} is {ratio:.2f}:1"


def test_site_colors_match_keithfry_net():
    tokens = _tokens()
    assert tokens["--kf-bg"] == "#0f172a"
    assert tokens["--kf-text"] == "#cbd5e1"
    assert tokens["--kf-heading"] == "#f1f5f9"
    assert tokens["--kf-link"] == "#748ffc"
    assert tokens["--kf-accent"] == "#4361ee"


def test_no_root_relative_or_wordpress_urls():
    css = _css()
    assert "url(/" not in css
    assert "astra/assets" not in css
    assert "elementor" not in css


def test_styles_every_generator_class():
    generator_classes = set(re.findall(r"\.([a-zA-Z][\w-]*)", _CSS))
    css = _css()
    missing = sorted(c for c in generator_classes if not re.search(rf"\.{re.escape(c)}\b", css))
    assert missing == []


def test_styles_site_bar_and_index_classes():
    css = _css()
    for cls in ("site-bar", "site-bar-home", "site-bar-crumbs", "index-title",
                "digest-list", "topic-list", "podcast-bar", "copy-btn"):
        assert f".{cls}" in css, cls


def _rule(selector: str) -> str:
    match = re.search(rf"(?m)^{re.escape(selector)}\s*\{{(.*?)\}}", _css(), re.DOTALL)
    assert match, selector
    return match.group(1)


def test_root_uses_dark_color_scheme():
    assert re.search(r"color-scheme:\s*dark", _rule(":root"))


def test_body_matches_site_size_and_spacing():
    body = _rule("body")
    assert re.search(r"font-size:\s*17px", body)
    assert re.search(r"line-height:\s*1\.7", body)


def test_fonts_load_without_blocking_render():
    css = _css()
    assert "@import" not in css
    face = re.search(r"@font-face\s*\{(.*?)\}", css, re.DOTALL).group(1)
    assert "font-family: 'Inter'" in face
    assert "font-display: swap" in face
    assert "src: url(https://keithfry.net/wp-content/astra-local-fonts/inter/" in face
    assert re.search(r"font-weight:\s*100 900", face)


def test_htaccess_makes_browsers_revalidate_radar_css():
    htaccess = (CSS_PATH.parent / ".htaccess").read_text(encoding="utf-8")
    assert "<IfModule mod_headers.c>" in htaccess
    assert '<Files "radar.css">' in htaccess
    assert 'Header set Cache-Control "no-cache"' in htaccess


def test_htaccess_lets_www_pages_fetch_read_along_files():
    htaccess = (CSS_PATH.parent / ".htaccess").read_text(encoding="utf-8")
    assert r'<FilesMatch "\.(transcript|chapters)\.json$">' in htaccess
    assert 'Header set Access-Control-Allow-Origin "*"' in htaccess


def test_visited_links_change_color():
    css = _css()
    for selector in (".digest-list a:visited", ".card h3 a:visited"):
        assert re.search(rf"(?m)^{re.escape(selector)}\b[^{{]*\{{[^}}]*color:\s*var\(--kf-visited\)", css), selector
    assert _tokens()["--kf-visited"] != _tokens()["--kf-link"]
    # Navigation links (site bar, topic tiles, pills) are visited on every
    # visit, so a global rule would recolor them for no reason.
    assert not re.search(r"(?m)^a:visited", css)


def test_keyboard_selection_looks_like_hover():
    assert "border-color: var(--kf-accent)" in _rule(".card.kb-selected")
    assert "color: var(--kf-link-hover)" in _rule(".card.kb-selected h3 a")


def test_keyboard_help_hidden_on_touch_screens():
    assert re.search(r"@media \(hover: none\)\s*\{\s*\.kb-help\s*\{\s*display:\s*none;", _css())


def test_touch_buttons_hidden_unless_no_hover():
    css = _css()
    assert re.search(r"(?m)^\.nav-buttons\s*\{\s*display:\s*none;", css)
    assert re.search(r"@media \(hover: none\)\s*\{\s*\.nav-buttons\s*\{\s*display:\s*block;", css)
    assert "right: 16px" in _rule(".nav-next")
    assert "left: 16px" in _rule(".nav-prev")
