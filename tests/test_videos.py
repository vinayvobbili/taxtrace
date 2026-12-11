"""The videos' stories (scripts/videos): every video fits its length, is filmed in the page and never in a terminal,
opens on its problem once, turns to taxtrace, ends on a next step, and keeps to invented figures. Nothing here opens a
browser or renders a video."""

import importlib.util
import re
import sys
from pathlib import Path

import pytest

pytest.importorskip("playwright")
pytest.importorskip("slidecast")

VIDEOS = Path(__file__).resolve().parents[1] / "scripts" / "videos"
MODULES = ("demo", "common", "pictures", "backdrops", "cards", "captions", "stories", "tutorials", "posters", "publish",
           "music", "narration_check", "review_before")


@pytest.fixture(scope="module")
def stories():
    sys.path.insert(0, str(VIDEOS))
    try:
        loaded = {}
        for name in MODULES:
            spec = importlib.util.spec_from_file_location(name, VIDEOS / f"{name}.py")
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            spec.loader.exec_module(module)
            loaded[name] = module
        yield loaded
    finally:
        sys.path.remove(str(VIDEOS))
        for name in MODULES:
            sys.modules.pop(name, None)


def all_videos(stories):
    return {**stories["stories"].TOUR, **stories["tutorials"].TUTORIALS}


def estimated_length(stories, video) -> float:
    """Title card, the opening, the turn, each scene held for its voice, and the closing card."""
    say = stories["common"].seconds_to_say
    scenes = sum(max(s.min_seconds, say(s.say)) + 0.3 for s in video.scenes)
    return (3.0 + stories["common"].problem_seconds(video.problem_say) + max(3.5, say(video.turn)) + scenes
            + max(6.0, say(video.closing_say)) + 1.0)


def test_the_capture_has_the_frames_aspect_ratio(stories):
    """Playwright never scales a recording up, so the page is recorded at its own size and scaled on saving."""
    common = stories["common"]
    view, frame = common.VIEW["viewport"], common.VIDEO_SIZE
    assert view["width"] * frame["height"] == view["height"] * frame["width"]


def test_the_tour_and_the_four_tutorials_are_the_ones_the_page_wires(stories):
    page = (VIDEOS.parents[1] / "site" / "index.html").read_text(encoding="utf-8")
    wired = [Path(src).stem for src in re.findall(r' src="([^"]+\.mp4)"', page)]
    assert list(all_videos(stories)) == wired == [
        "taxtrace-demo", "taxtrace-01-import", "taxtrace-02-entry-sheet", "taxtrace-03-todo-and-moves",
        "taxtrace-04-ask-the-chat"]


def test_the_tour_is_about_two_minutes_and_a_tutorial_about_one(stories):
    for name, video in all_videos(stories).items():
        low, high = (100, 140) if name == "taxtrace-demo" else (45, 100)
        assert low <= estimated_length(stories, video) <= min(high, video.max_seconds), name


def test_every_scene_is_filmed_in_the_page_and_never_in_a_terminal(stories):
    """The videos show the UI, not the CLI: a scene is the page and what the mouse does on it, and no narration or
    code in the story files speaks of a terminal, a command line or a terminal-style card."""
    assert "card" not in stories["common"].Scene.__dataclass_fields__
    for name, video in all_videos(stories).items():
        assert len(video.scenes) >= 3 and all(s.run for s in video.scenes), name
        said = " ".join(stories["captions"].narrations(video))
        assert not re.search(r"\b(terminal|command line|command|type taxtrace|run taxtrace)\b", said, re.I), name
    for module in ("stories", "tutorials", "build"):
        source = (VIDEOS / f"{module}.py").read_text(encoding="utf-8")
        assert not re.search(r"cards\.tint|\"cmd\"|terminal window", source), module


def test_the_opening_draws_the_problem_once_and_each_picture_drops_in_as_it_is_said(stories):
    common, cards, pictures = stories["common"], stories["cards"], stories["pictures"]
    for name, video in all_videos(stories).items():
        assert 2 <= len(video.problem_art) <= 3 and len(video.problem_cues) == len(video.problem_art), name
        for key, label in video.problem_art:
            assert key in pictures.PICTURES and len(label.split()) <= 2, (name, key, label)
        assert "?" not in video.problem_say, name  # told as a matter of fact, never a question
        assert not re.search(r"\b(must|never|always|fail|danger|risk)\b", video.problem_say, re.I), name
        times = common.cue_times(video.problem_say, video.problem_cues)
        assert times == sorted(times) and len(set(times)) == len(times), name
        opener = cards.opener_scene(video.problem_art, times)
        delays = [float(d) for d in re.findall(r'class="pic" style="animation-delay:([\d.]+)s', opener)]
        assert delays == [0.3, *(round(t, 2) for t in times[1:])], name
        said_after = " ".join(s.say for s in video.scenes).lower()
        assert "chatbot" not in said_after and "hunt" not in said_after, name  # the story never goes back to it


def test_narration_is_plain_sentences_a_newcomer_follows(stories):
    for name, video in all_videos(stories).items():
        for scene in video.scenes:
            assert scene.say.endswith("."), (name, scene.say)
            assert 15 <= len(scene.say.split()) <= 60, (name, scene.say)
            assert not re.search(r"\btaxtrace (ui|import|w2|entry|outline|redact)\b|`|prior-returns|\bAPI\b",
                                 scene.say), scene.say


def test_the_tour_shows_what_the_screens_hold_and_explains_the_chat(stories):
    said = " ".join(s.say for s in stories["stories"].DEMO.scenes).lower()
    for word in ("to-do list", "tax-saving moves", "import tab", "passport", "tagged with the form", "entry sheet",
                 "document and page", "online model like claude", "become stars", "stays on your computer",
                 "budget tab", "made-up household"):
        assert word in said, word


def test_each_video_turns_to_taxtrace_and_ends_on_a_next_step(stories):
    cards = stories["cards"]
    for name, video in all_videos(stories).items():
        assert video.turn == "Meet taxtrace. Every number, traced to its page.", name
        now, upnext, *_ = video.closing
        assert now and upnext and video.closing_say.strip(), name
        assert "qr" not in cards.closing_card(*video.closing).lower(), name
    tour = stories["stories"].DEMO
    assert tour.closing[2] == cards.WAYS and "Claude" in tour.closing_say and "install guide" in tour.closing_say
    title = cards.title_card("Step 1: import your documents")
    assert "Step 1: import your documents" in title and 'data-tuck="hello"' in title


def test_every_backdrop_sets_the_colours_the_cards_read_and_one_is_chosen_by_name(stories, monkeypatch):
    backdrops, cards = stories["backdrops"], stories["cards"]
    for name, backdrop in backdrops.BACKDROPS.items():
        for var in ("--v-ink", "--v-muted", "--v-acc", "--v-pill", "--v-pill-ink", "--v-em"):
            assert f"{var}:" in backdrop.vars, (name, var)
        monkeypatch.setenv(backdrops.ENV, name)
        page = cards.title_card("Step 1")
        assert backdrop.background in page and f'data-theme="{"dark" if backdrop.dark else "light"}"' in page
    monkeypatch.setenv(backdrops.ENV, "nope")
    with pytest.raises(SystemExit):
        backdrops.current()


def test_tuck_on_the_cards_is_drawn_by_the_pages_own_code(stories):
    css, script = stories["cards"].tuck_drawing()
    assert "--tk-fur" in css and ".tk-fur" in css and "function tuckSvg" in script and "end of Tuck" not in script


def test_a_missing_music_set_is_composed_into_the_cache_and_an_explicit_one_must_be_complete(stories, tmp_path):
    music = stories["music"]
    made = []

    def make(folder):
        made.append(folder)
        folder.mkdir(parents=True, exist_ok=True)
        for name in music.FILES:
            (folder / name).write_bytes(b"")

    assert music.music_dir(make=make, candidates=(tmp_path / "repo", tmp_path / "cache")) == tmp_path / "cache"
    assert made == [tmp_path / "cache"]
    with pytest.raises(SystemExit):
        music.music_dir(tmp_path / "empty", make=make)


def test_the_narration_check_flags_a_line_cut_off_or_far_too_short(stories):
    check = stories["narration_check"]
    lines = ["", "one two three four five six seven eight nine ten", "a b c d e f g h i j"]
    assert check.length_problems(lines, [0, 3.6, 0.5], [3, 4.0, 4.0]) == [
        "segment 3: 10 words in 0.5 s of audio: 'a b c d e f g h i j'"]
    assert check.length_problems(lines[:2], [0, 4.0], [3, 3.0])[0].startswith("segment 2: lasts 3.0 s")
    assert check.heard_share("taxtrace reads W-2s", "tax trace reads W2s") == 1.0


def test_the_review_before_rendering_lists_every_segment_in_order(stories, tmp_path):
    video = stories["stories"].DEMO
    rows = stories["review_before"].segments(video, tmp_path / "cards", tmp_path / "dry")
    assert [r[0] for r in rows][:3] == ["title", "opening", "turn"] and rows[-1][0] == "closing"
    assert len(rows) == len(video.scenes) + 4 and rows[1][1] == video.problem_say


def test_no_real_name_or_figure_is_written_in_the_story_files(stories):
    forbidden = re.compile(r"\b\d{3}-\d{2}-\d{4}\b|/Users/")
    for name in ("demo", "common", "cards", "pictures", "stories", "tutorials", "build", "publish"):
        text = (VIDEOS / f"{name}.py").read_text(encoding="utf-8")
        assert not forbidden.search(text), name
    houses = (VIDEOS / "demo.py").read_text(encoding="utf-8")
    for invented in ("Initech", "Globex", "Umbrella", "Boulder"):
        assert invented in houses


def test_the_demo_runs_only_against_its_own_temporary_workspace():
    text = (VIDEOS / "common.py").read_text(encoding="utf-8")
    assert "TemporaryDirectory" in text and "workspace_at(home)" in text
    assert "Path.home()" not in text and "expanduser" not in text


def test_publish_puts_each_video_where_the_page_reads_it(stories, tmp_path):
    publish = stories["publish"]
    def placed(name):
        return {k: p.relative_to(tmp_path).as_posix() for k, p in publish.site_files(name, tmp_path).items()}

    assert placed("taxtrace-demo") == {
        "mp4": "site/taxtrace-demo.mp4", "vtt": "site/taxtrace-demo.vtt", "txt": "site/taxtrace-demo.txt",
        "jpg": "site/taxtrace-demo.jpg"}
    assert placed("taxtrace-04-x") == {
        "mp4": "site/tutorials/taxtrace-04-x.mp4", "vtt": "site/tutorials/taxtrace-04-x.vtt",
        "txt": "site/tutorials/taxtrace-04-x.txt", "jpg": "site/tutorials/taxtrace-04-x.jpg"}
    for name in ("taxtrace-02-x", "taxtrace-01-x", "taxtrace-demo", "other"):
        (tmp_path / name).mkdir()
        (tmp_path / name / f"{name}.mp4").write_bytes(b"")
    assert publish.names(tmp_path) == ["taxtrace-demo", "taxtrace-01-x", "taxtrace-02-x"]


def test_every_video_has_a_designed_poster_that_fits_its_screenshot_inside_the_frame(stories, tmp_path):
    posters = stories["posters"]
    names = {p.name.removeprefix("tutorials/") for p in posters.POSTERS}
    assert names == {stories["stories"].DEMO.name, *stories["tutorials"].TUTORIALS}
    # a very tall page (2560x5000) must still be scaled to fit the window area, never cropped or overflowing
    shot = tmp_path / "tall.png"
    shot.write_bytes(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR" + (2560).to_bytes(4, "big") + (5000).to_bytes(4, "big"))
    for w, h in ((1280, 720), (1200, 630)):
        page = posters.poster_page(posters.POSTERS[0], shot, w, h)
        width, height = map(int, re.search(r'style="width:(\d+)px;height:(\d+)px"', page).groups())
        assert width <= w and height <= h - 2 * 40 - 26
        assert 'See tax<span class="g">trace</span> work' in page and 'class="play"' in page
        assert "<h1>Import your documents</h1>" in posters.poster_page(posters.POSTERS[1], shot, w, h)
