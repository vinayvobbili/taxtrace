"""The YouTube Shorts' specs and checks (scripts/videos/short_spec.py, short_checks.py): every spec under
scripts/videos/shorts/ loads, a spec that breaks a rule is refused with its field named, and the rules a rendered
Short is held to (its length, captions inside the safe area, its sound levels) say what is wrong. Nothing here opens a
browser or renders a video."""

import importlib.util
import sys
import tomllib
from pathlib import Path

import pytest

VIDEOS = Path(__file__).resolve().parents[1] / "scripts" / "videos"


def _load(name: str):
    sys.path.insert(0, str(VIDEOS))
    try:
        spec = importlib.util.spec_from_file_location(name, VIDEOS / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(VIDEOS))


short_spec = _load("short_spec")
checks = _load("short_checks")
layout = _load("short_layout")
short_sound = sys.modules["short_sound"]


def raw(name: str = "import") -> dict:
    return tomllib.loads(short_spec.path_of(name).read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", short_spec.names())
def test_every_spec_loads_with_three_beats_and_the_full_name(name):
    spec = short_spec.load(name)
    assert len(spec.beats) == 3
    assert spec.tagline.endswith("with taxtrace!")
    assert spec.narration["end"].endswith(spec.tagline)


def test_a_spec_that_asks_the_chat_keeps_the_chat_button():
    assert short_spec.load("chat").uses_chat
    assert not short_spec.load("import").uses_chat


@pytest.mark.parametrize("change, field", [
    (lambda d: d["beats"].pop(), "3 beats"),
    (lambda d: d["ending"].update(tagline="Sorted at last!"), "with taxtrace!"),
    (lambda d: d["beats"][0].update(actions=[{"drag": "#x"}]), "no action `drag`"),
    (lambda d: d["beats"][0].update(actions=[{"hold": "long"}]), "takes a number"),
    (lambda d: d["beats"][0].update(actions=[{"fill": "#days"}]), "SELECTOR << value"),
    (lambda d: d["beats"][1].update(say="tt reads it"), "never \"tt\""),
    (lambda d: d["beats"][2].pop("headline"), "`headline` is missing"),
    (lambda d: d.update(workspace="mine"), "no workspace"),
])
def test_a_spec_that_breaks_a_rule_is_refused_by_name(change, field):
    data = raw()
    change(data)
    with pytest.raises(short_spec.SpecError, match=field.replace("(", r"\(")):
        short_spec.parse(data, "import.toml")


def test_short_words_finds_a_name_whatever_its_case():
    import short_words

    assert short_words.found("to take into SPRINTAX, GLACIER or a campus site", ["Sprintax", "TaxAct"]) == ["Sprintax"]


def test_open_and_jump_actions_take_a_selector():
    data = raw()
    data["beats"][0]["actions"] = [{"open": "#handoff-toggle"}, {"jump": "#handoff-body"}]
    assert short_spec.parse(data, "import.toml").beats[0].actions == [("open", "#handoff-toggle"),
                                                                       ("jump", "#handoff-body")]


def test_a_quickfill_action_names_its_field_and_its_text():
    data = raw()
    data["beats"][0]["actions"] = [{"quickfill": "#first_name << Lucas"}]
    assert short_spec.parse(data, "import.toml").beats[0].actions == [("quickfill", "#first_name << Lucas")]
    data["beats"][0]["actions"] = [{"quickfill": "#first_name"}]
    with pytest.raises(short_spec.SpecError, match="SELECTOR << value"):
        short_spec.parse(data, "import.toml")


def test_length_must_be_thirty_to_forty_seconds():
    assert checks.length_fault(35.0) == ""
    assert "29.0 s" in checks.length_fault(29.0)
    assert "41.2 s" in checks.length_fault(41.2)


def test_cues_fit_two_lines_and_share_the_spoken_time():
    line = ("It reads every file right on your computer, and says what each one is: the form, the year, and "
            "what it skips.")
    cues = checks.cues(line, 6.0, lead=1.75)
    assert cues[0][0] == 1.75 and cues[-1][1] == pytest.approx(7.75, abs=0.01)
    assert all(len(t.split("\n")) <= checks.VTT_LINES and all(len(x) <= checks.VTT_CHARS for x in t.split("\n"))
               for _, _, t in cues)
    assert " ".join(t.replace("\n", " ") for _, _, t in cues) == line
    assert checks.vtt_faults(cues, [(1.75, 7.75)]) == []


def test_a_vtt_with_long_overlapping_or_missing_cues_is_a_fault():
    long = "word " * 40
    assert any("lines of" in w for w in checks.vtt_faults([(0.0, 2.0, long.strip())], []))
    assert any("still up" in w for w in checks.vtt_faults([(0.0, 2.0, "One."), (1.5, 3.0, "Two.")], []))
    assert any("no caption" in w for w in checks.vtt_faults([(0.0, 2.0, "One.")], [(0.0, 5.0)]))


def test_no_two_specs_share_a_music_bed():
    beds = [short_spec.load(n).music for n in short_spec.names()]
    assert len(set(beds)) == len(beds)
    assert len(short_sound.BEDS) >= 4 and all(118 <= short_sound.BPM[b] <= 132 for b in short_sound.BEDS)


def test_every_pair_of_beds_differs_in_several_ways_and_no_two_share_a_seed():
    beds = sys.modules["beds"]
    traits = list(beds.TRAITS.values())
    assert set(beds.TRAITS) == set(short_sound.BEDS)
    assert len({t.seed for t in traits}) == len(traits)
    def kit(t):
        return (t.kick_hz, t.kick_decay, t.kick_len, t.clap_len, t.shaker)

    for i, a in enumerate(traits):
        for b in traits[i + 1:]:
            ways = [a.key != b.key, a.chords != b.chords, a.bpm != b.bpm, a.pattern != b.pattern,
                    a.lead_voice != b.lead_voice]
            assert sum(ways) >= 2, f"{a.name} and {b.name} are too alike"
            assert kit(a) != kit(b) or a.name == "upbeat" or b.name == "upbeat"
    # every chord is on the white keys, so the chimes (C) fit as a scale note
    assert all(n % 12 in {0, 2, 4, 5, 7, 9, 11} for t in traits for c in t.chords for n in c)


def test_bed_compare_calls_the_same_bed_identical_and_a_different_note_apart(tmp_path):
    import wave

    np = pytest.importorskip("numpy")  # the video tools' own dependency, not the package's
    compare = _load("bed_compare")

    def wav(name, hz, hits):
        t = np.arange(44100 * 6) / 44100
        x = np.sin(2 * np.pi * hz * t) * (1 + hits * np.sin(2 * np.pi * 2 * t) ** 8)
        path = tmp_path / name
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(44100)
            w.writeframes((x * 8000).astype("<i2").tobytes())
        return path

    a, same, other = (compare.profile(wav(n, hz, h), bpm=120.0) for n, hz, h in
                      (("a.wav", 440, 1), ("b.wav", 440, 1), ("c.wav", 587, 0)))
    assert compare.near_identical(compare.similarity(a, same), 0.98)
    assert not compare.near_identical(compare.similarity(a, other), 0.98)


def test_a_spec_names_the_page_its_thumbnail_is_of_and_a_known_bed():
    for field in ("page", "hero"):
        data = raw()
        data["thumbnail"].pop(field)
        with pytest.raises(short_spec.SpecError, match=f"`{field}` is missing"):
            short_spec.parse(data, "import.toml")
    data = raw()
    data["thumbnail"]["hero"] = "overview"
    with pytest.raises(short_spec.SpecError, match="no hero"):
        short_spec.parse(data, "import.toml")
    data = raw()
    data["music"] = "polka"
    with pytest.raises(short_spec.SpecError, match="no music"):
        short_spec.parse(data, "import.toml")


def test_a_first_frame_that_is_not_the_thumbnail_or_a_missing_cover_is_a_fault():
    assert checks.first_frame_fault(2.5) == ""
    assert "not the thumbnail" in checks.first_frame_fault(48.0)
    assert checks.cover_fault(1) == ""
    assert "needs exactly one" in checks.cover_fault(0)


def test_the_thumbnail_keeps_tuck_inside_the_grid_crop_and_its_words_inside_the_frame():
    pytest.importorskip("slidecast")  # the video tools' own dependency, not the package's
    thumb = _load("short_thumb")
    assert thumb.mascot_bottom() <= thumb.SAFE_BOTTOM
    for name in short_spec.names():
        spec = short_spec.load(name)
        for line in spec.thumb_lines:
            assert thumb.ems(line) * thumb.line_size(line) <= thumb.LINE_WIDTH + 1
        size = thumb.under_size(spec.thumb_under)
        assert all(len(line) * 0.5 * size <= thumb.UNDER_WIDTH + 1 for line in spec.thumb_under)


def test_levels_fault_clipping_loud_chimes_an_abrupt_end_and_drift():
    good = checks.Levels(peak=-1.2, opening=-20.0, closing=-22.0, voice=-17.0, ending=-60.0, apart=0.02)
    assert checks.level_faults(good) == []
    bad = checks.Levels(peak=0.0, opening=-12.0, closing=-22.0, voice=-17.0, ending=-30.0, apart=0.3)
    wrong = " ".join(checks.level_faults(bad))
    for said in ("clipping", "opening chime", "abruptly", "apart"):
        assert said in wrong


def test_the_page_is_held_still_for_the_opening_chime_before_the_first_action():
    pytest.importorskip("slidecast")  # the video tools' own dependency, not the package's
    short_page = _load("short_page")
    chimes = sys.modules["chimes"]

    class Clock:
        elapsed = 0.0

        def hold(self, seconds):
            self.elapsed += max(seconds, 0.0)

    rec = Clock()
    short_page.open_still(rec)
    assert rec.elapsed == chimes.INTRO_SECONDS  # the voice starts here, so the first action does
