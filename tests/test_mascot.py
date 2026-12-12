"""Tuck, the page's mascot: an original squirrel drawn inline, in a few moods, who can be hidden and never prints."""

import itertools
import json
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET

import pytest

from taxtrace import web

MOODS = ["hello", "reading", "cheer", "rest", "oops", "folder", "coin", "clipboard", "chart", "head"]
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
    assert "tk-folder" in by["folder"] and "tk-coin" in by["coin"] and "tk-board" in by["clipboard"]
    assert "tk-bar" in by["chart"] and "tk-trend" in by["chart"]
    # the chat's faces: the head alone, in the mood's look
    faces = _node(_block(DRAWING), '["hello", "reading", "cheer"].map(m => tuckSvg(m, true))')
    assert all("tk-tail" not in f and 'viewBox="27 12 66 62"' in f for f in faces) and len(set(faces)) == 3


@needs_node
def test_the_lines_are_short_each_with_one_key_phrase_and_never_the_same_twice_running():
    probe = "[TUCK_LINES, TUCK_DONE, TUCK_KINDS, Object.keys(ICONS), Array.from({ length: 400 }, () => nextLine()[3])]"
    lines, done, kinds, icons, picks = _node(_block(LINES), probe)
    assert len(lines) >= 16 and len(done) >= 4
    for kind, ico, color, text in lines:
        assert kind in kinds and ico in icons, text
        assert text.count("**") == 2 and len(text.replace("**", "")) <= 100, text
        assert color.startswith("var(--") and "--warn" not in color, text  # clean accents, never the muddy amber
    assert {kind for kind, *_ in lines} == set(kinds)  # tax tips, money tips and jokes all turn up
    assert sum(kind == "joke" for kind, *_ in lines) < len(lines) / 3  # mostly tips, a joke now and then
    assert all(a != b for a, b in itertools.pairwise(picks))
    assert len(set(picks)) == len(lines)


@needs_node
def test_the_counter_reads_seconds_of_the_last_run_then_still_working():
    probe = ("[waitCount(6.4, 18), waitCount(18, 18), waitCount(19.2, 18), waitExpected('17.6', 4),"
             " waitExpected(null, 4), waitExpected('0.3', 4), waitExpected('5000', 4), waitExpected('junk', 4)]")
    assert _node(_block(LINES), probe) == ["6 / 18 seconds", "18 / 18 seconds", "Still working, 19 s", 18, 4, 4, 4, 4]


# Form and account names that are digits, not amounts
NAMES = ("1099", "1098", "401(k)")


def test_the_lines_carry_no_amounts_names_or_years():
    texts = re.findall(r'"([^"]*\*\*[^"]*)"', _block(LINES))
    assert len(texts) >= 16
    for text in texts:
        bare = text
        for name in NAMES:
            bare = bare.replace(name, "")
        assert "$" not in text and "%" not in text and not re.search(r"\d{3,}", bare), text


def test_the_switch_hides_him_and_is_remembered():
    page = _page()
    assert 'id="mascot"' in page and 'aria-pressed="true"' in page
    assert 'localStorage.getItem("taxtrace-mascot")' in page and 'localStorage.setItem("taxtrace-mascot"' in page
    assert ':root[data-mascot="off"] :is(.tk, .tk-only) { display: none !important; }' in page
    assert ':root:not([data-mascot="off"]) .tk-off { display: none !important; }' in page
    # the chat (chatdock's window) is Ask Tuck, with his face, and keeps a plain label without him: chatdock hides its
    # mascot parts by the same data-mascot="off"
    assert 'names: { mascot: "Tuck", plain: "taxtrace" }' in page
    assert "tuckSvg(CHAT_MOODS[mood] || \"hello\", true)" in page and 'greetArt: () => tuck("hello"' in page


def test_he_stays_off_the_printout_and_still_with_reduced_motion():
    page = _page()
    printed = page.split("@media print {")[1].split("\n}\n")[0]
    assert ".tk," in printed and ".wait" in printed and ".cd-fab, .cd-pop" in printed
    assert "display: none !important" in printed
    assert ".wait-wrap" in printed and ".skel-card" in printed and ".pagehead.tk-head { padding-right: 0" in printed
    assert "@media (prefers-reduced-motion: reduce) { *, *::before, *::after { animation: none !important;" in page


def test_each_theme_gives_him_his_colours():
    page = _page()
    assert page.count("--tk-fur:") == 3  # light, dark by the system, dark by choice


def test_the_loading_panel_only_fills_an_empty_spot_and_remembers_how_long_it_took():
    page = _page()
    body = page.split("function waiting(")[1].split("\n}\n")[0]
    assert "if (spot.childElementCount) return () => {};" in body
    assert "taxtrace-wait-" in body and "waitExpected(" in body and "waitCount(" in body
    assert "WAIT_SHOW_MS = 1000, WAIT_ROTATE_MS = 10000" in page
    # skeletons at once, the panel over them, and both gone when the load ends
    assert "spot.replaceChildren(wrap, ...placeholders)" in body and 'tuck("reading"' in body
    assert "wrap.remove();" in body and "for (const p of placeholders) p.remove();" in body
    for spot in ('waiting($("hero")', 'waiting($("entry-sections")', 'waiting($("budget-body")'):
        assert spot in page


def test_the_panel_floats_over_the_skeletons_with_tuck_perched_on_its_top_edge():
    page = _page()
    assert ".wait-wrap { grid-column: 1 / -1; position: sticky;" in page and "height: 0;" in page
    assert ".wait > .tk { position: absolute; right: 34px; bottom: calc(100% - 9px);" in page
    assert ".wait-wrap.up ~ .skel-card" in page  # the skeletons dim under it
    assert "var(--grad) border-box" in page.split(".wait {")[1].split("}")[0]  # an accent border all round


def test_each_screen_headline_has_its_own_tuck_beside_it():
    page = _page()
    poses = re.search(r"const HEAD_POSES = (\{[^}]*\});", page).group(1)
    assert json.loads(re.sub(r"(\w+):", r'"\1":', poses)) == {
        "home": "reading", "import": "folder", "entry": "clipboard", "budget": "coin", "insights": "chart"}
    assert page.count('<div class="pagehead tk-head">') == 5
    # his own room at the right, so he never covers the headline, the figures or a table
    assert ':root:not([data-mascot="off"]) .pagehead.tk-head { padding-right: 104px;' in page
    assert ".tk-head > .tk { position: absolute; right: 4px;" in page
    # one Tuck to watch at a time: the headline's fades and holds still while the panel's is up
    assert ".view:has(.wait) .tk-head > .tk { opacity: .35; }" in page
