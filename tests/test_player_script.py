"""Tests for techradar/player.js and scripts/add_player_script.py."""

from __future__ import annotations

import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

import pytest

from newsradar.html_generator import generate_html
from scripts.add_player_script import ALREADY_UPDATED, NO_PLAYER, add_player_script

SITE = Path(__file__).resolve().parents[1] / "techradar"
HREF = "../../player.js"
_MP3 = "https://example.com/techradar/AI/2026-12/ai-radar-2026-12-10.mp3"


def _page(**kwargs) -> str:
    return generate_html(newsletters=[], articles=[], papers=[], errors=[],
                         date=datetime(2026, 12, 10, 8, 0), **kwargs)


def test_updated_page_matches_generator_output():
    assert add_player_script(_page(mp3_url=_MP3), HREF) == _page(mp3_url=_MP3, player_script_href=HREF)


def test_second_run_reports_already_updated():
    with pytest.raises(ValueError, match=ALREADY_UPDATED):
        add_player_script(_page(mp3_url=_MP3, player_script_href=HREF), HREF)


def test_leaves_pages_without_a_player():
    with pytest.raises(ValueError, match=NO_PLAYER):
        add_player_script(_page(), HREF)


def test_htaccess_makes_browsers_revalidate_player_js():
    htaccess = (SITE / ".htaccess").read_text(encoding="utf-8")
    block = htaccess.split('<Files "player.js">')[1].split("</Files>")[0]
    assert 'Header set Cache-Control "no-cache"' in block


# Runs player.js against a stand-in page, then picks `choose` in the speed menu.
_RUN_JS = """
const [file, host, cookie, choose] = JSON.parse(process.argv[1]);
const on = {}, written = [];
const audio = { defaultPlaybackRate: 1, playbackRate: 1, addEventListener: (t, f) => { on[t] = f; } };
const document = {
  querySelector: () => audio,
  currentScript: { src: `https://${host}/techradar/player.js` },
  get cookie() { return cookie; }, set cookie(v) { written.push(v); },
};
new Function('document', 'location', 'window', require('fs').readFileSync(file, 'utf8'))(
  document, { hostname: host, protocol: 'https:' }, { addEventListener() {} });
const start = audio.playbackRate, startDefault = audio.defaultPlaybackRate;
if (choose) { audio.playbackRate = choose; on.ratechange(); }
console.log(JSON.stringify({ start, startDefault, written }));
"""


def _run(host: str = "keithfry.net", cookie: str = "", choose: float | None = None) -> dict:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    args = json.dumps([str(SITE / "player.js"), host, cookie, choose])
    out = subprocess.run([node, "-e", _RUN_JS, args], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def test_saved_speed_is_applied():
    result = _run(cookie="other=9; radar_speed=1.5")
    assert (result["start"], result["startDefault"]) == (1.5, 1.5)


@pytest.mark.parametrize("cookie", ["", "radar_speed=", "radar_speed=fast", "radar_speed=99", "xradar_speed=2"])
def test_missing_or_bad_cookie_keeps_normal_speed(cookie):
    assert _run(cookie=cookie) == {"start": 1, "startDefault": 1, "written": []}


@pytest.mark.parametrize("host", ["keithfry.net", "www.keithfry.net"])
def test_chosen_speed_is_saved_for_both_addresses_and_every_topic(host):
    [cookie] = _run(host=host, choose=1.75)["written"]
    assert cookie.startswith("radar_speed=1.75; path=/techradar/; ")
    assert "domain=keithfry.net" in cookie


def test_other_hosts_get_no_domain():
    [cookie] = _run(host="notkeithfry.net", choose=2)["written"]
    assert "domain" not in cookie
