"""Tuck, the page's mascot: an original squirrel drawn inline, in a few moods, who can be hidden and never prints."""

import itertools
import json
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET

import pytest

from taxtrace import web

MOODS = ["hello", "reading", "cheer", "rest", "oops", "head"]
DRAWING = ("// -- Tuck's drawing", "// -- end of Tuck's drawing")
LINES = ("// -- Tuck's lines", "// -- end of Tuck's lines")
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node isn't installed")


def _page() -> str:
    return web.page("t0ken").decode()


def _block(markers: tuple[str, str]) -> str:
    return _page().split(markers[0])[1].split("\n", 1)[1].split(markers[1])[0]


def _node(code: str, probe: str):
    run = subprocess.run(["node", "-e", code + f"console.log(JSON.stringify({probe}));"],
                         capture_output=True, text=True, check=True)
    return json.loads(run.stdout)


@needs_node
def test_every_mood_is_a_whole_svg_of_its_own():
    drawn = _node(_block(DRAWING), f"{json.dumps(MOODS)}.map(m => tuckSvg(m))")
    by = dict(zip(MOODS, drawn, strict=True))
    for mood, svg in by.items():
        root = ET.fromstring(svg)  # well formed, or this raises
        assert root.tag == "svg" and root.get("aria-hidden") == "true", mood
    assert len(set(drawn)) == len(MOODS)
    assert 'viewBox="0 0 120 120"' in by["hello"] and 'viewBox="0 0 120 120"' not in by["head"]
    assert "tk-tail" not in by["head"] and "tk-visor" in by["head"]  # the face alone, eyeshade and all
    assert "tk-wave" in by["hello"] and "tk-paper" in by["reading"] and "tk-conf" in by["cheer"]
    assert "tk-z" in by["rest"] and "tk-drop" in by["oops"]


@needs_node
def test_the_lines_are_short_each_with_one_key_phrase_and_never_the_same_twice_running():
    probe = "[TUCK_LINES, TUCK_DONE, Array.from({ length: 300 }, () => nextLine()[2])]"
    lines, done, picks = _node(_block(LINES), probe)
    assert len(lines) >= 10 and len(done) >= 4
    for _icon, color, text in lines:
        assert text.count("**") == 2 and len(text.replace("**", "")) <= 100, text
        assert color.startswith("var(--")
    assert all(a != b for a, b in itertools.pairwise(picks))
    assert len(set(picks)) == len(lines)


def test_the_lines_carry_no_amounts_or_names():
    texts = re.findall(r'"([^"]*\*\*[^"]*)"', _block(LINES))
    assert texts
    for text in texts:
        assert "$" not in text and not re.search(r"\d{3,}", text.replace("1099", "").replace("1098", "")), text


def test_the_switch_hides_him_and_is_remembered():
    page = _page()
    assert 'id="mascot"' in page and 'aria-pressed="true"' in page
    assert 'localStorage.getItem("taxtrace-mascot")' in page and 'localStorage.setItem("taxtrace-mascot"' in page
    assert ':root[data-mascot="off"] :is(.tk, .tk-only) { display: none !important; }' in page
    assert ':root:not([data-mascot="off"]) .tk-off { display: none !important; }' in page
    # the chat button keeps a plain label without him
    assert '<span class="tk-off">Ask taxtrace</span><span class="tk-only">Ask Tuck</span>' in page


def test_he_stays_off_the_printout_and_still_with_reduced_motion():
    page = _page()
    printed = page.split("@media print {")[1].split("\n}\n")[0]
    assert ".tk," in printed and ".wait" in printed and ".fab" in printed and "display: none !important" in printed
    assert "@media (prefers-reduced-motion: reduce) { *, *::before, *::after { animation: none !important;" in page


def test_each_theme_gives_him_his_colours():
    page = _page()
    assert page.count("--tk-fur:") == 3  # light, dark by the system, dark by choice


def test_the_loading_panel_only_fills_an_empty_spot_and_remembers_how_long_it_took():
    page = _page()
    body = page.split("function waiting(")[1].split("\n}\n")[0]
    assert "if (spot.childElementCount) return () => {};" in body
    assert "taxtrace-wait-" in body and "10000" in body and "Still working" in body
    for spot in ('waiting($("folders")', 'waiting($("entry-sections")', 'waiting($("budget-body")'):
        assert spot in page
