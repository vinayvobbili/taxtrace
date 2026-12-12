"""Tuck, the page's mascot: an original squirrel drawn inline, in a few moods, who can be hidden and never prints."""

import itertools
import json
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET

import pytest

from taxtrace import web

MOODS = ["hello", "reading", "cheer", "rest", "oops", "folder", "coin", "clipboard", "chart", "magnifier", "calculator",
         "receipts", "writing", "thinking", "head"]
LOOKS = ["happy", "down", "joy", "giggle", "sleepy", "worried", "think", "dizzy", "grumpy", "surprised"]
DRAWING = ("// -- Tuck's drawing", "// -- end of Tuck's drawing")
LINES = ("// -- Tuck's lines", "// -- end of Tuck's lines")
TRICKS = ("// -- Tuck's tricks", "// -- end of Tuck's tricks")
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
    assert "tk-calc" in by["calculator"] and "tk-lens" in by["magnifier"] and "tk-unroll" in by["receipts"]
    assert "tk-write" in by["writing"] and "tk-dots" in by["thinking"]


@needs_node
def test_each_look_gives_the_same_pose_its_own_face_and_a_party_hat_goes_on_top():
    faces = _node(_block(DRAWING), f"{json.dumps(LOOKS)}.map(l => tuckSvg('coin', false, l))")
    assert len(set(faces)) == len(LOOKS)
    for face in faces:
        ET.fromstring(face)
        assert "tk-coin" in face  # the prop stays in his paws whatever his face
    hat = _node(_block(DRAWING), "tuckSvg('hello', false, 'joy', true)")
    assert "tk-hat" in hat and "tk-hat" not in faces[0]


@needs_node
def test_quick_clicks_climb_from_a_giggle_to_grumpy_and_a_prop_is_played_with_first():
    probe = ("[[1,2,3,4,5,6,7,9].map(s => tuckPick(s, 'hello', 'hop', .5)),"
             " tuckPick(1, 'calculator', 'hop', .5), tuckPick(1, 'calculator', 'play', .5),"
             " tuckPick(1, 'hello', 'hop', .01), tuckPick(1, 'hello', 'party', .01),"
             " Array.from({ length: 40 }, (_, i) => tuckPick(1, 'hello', 'spin', i / 40 + .03))]")
    ladder, prop, after_play, party, no_party_twice, spread = _node(_block(TRICKS), probe)
    assert ladder[2:] == ["giggle", "giggle", "dizzy", "dizzy", "grumpy", "grumpy"]
    assert ladder[0] in _node(_block(TRICKS), "TUCK_TRICKS")  # hello holds no prop: a trick
    assert prop == "play" and after_play != "play" and party == "party" and no_party_twice != "party"
    assert "spin" not in spread  # never the trick just played


@needs_node
def test_the_idle_cycle_takes_up_props_in_turn_and_naps_after_a_quiet_spell():
    probe = ("[[0,1,2,3].map(s => tuckIdleNext('reading', 'reading', s, 0)), tuckIdleNext('reading', 'receipts', 3, 0),"
             " tuckIdleNext('reading', 'magnifier', 0, TUCK_NAP_MS), tuckIdleNext('reading', 'rest', 1, 0),"
             " tuckIdleNext('oops', 'oops', 0, 0)]")
    cycle, wrap, nap, woke, alone = _node(_block(TRICKS), probe)
    assert [c["act"] for c in cycle] == ["swap", "glance", "tail", "swap"] and cycle[0]["pose"] == "magnifier"
    assert wrap == {"pose": "reading", "act": "swap"}  # back round to his own pose
    assert nap == {"pose": "rest", "act": "nap"} and woke["pose"] == "reading"
    assert alone["act"] != "swap"  # a pose with no stand-ins keeps it


def test_his_lines_and_reactions_carry_no_amounts():
    texts = re.findall(r'"([A-Z][^"]{10,}[.!])"', _block(TRICKS))
    assert len(texts) >= 30
    for text in texts:
        assert "$" not in text and "%" not in text and not re.search(r"\d", text), text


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
