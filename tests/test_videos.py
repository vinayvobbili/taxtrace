"""The videos' stories (scripts/videos): the page wires the ones that exist, publishing puts each file where the page
reads it, and the story files keep to invented figures. Nothing here opens a browser or renders a video."""

import importlib.util
import re
import sys
from pathlib import Path

import pytest

pytest.importorskip("playwright")
pytest.importorskip("slidecast")

VIDEOS = Path(__file__).resolve().parents[1] / "scripts" / "videos"
MODULES = ("demo", "common", "pictures", "backdrops", "cards", "captions", "stories", "tutorials", "thumbs", "posters",
           "publish","music", "narration_check", "review_before")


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


def test_every_video_has_a_poster(stories):
    posters = stories["posters"]
    names = {Path(stem).name for stem in posters.POSTERS}
    assert names == {stories["stories"].DEMO.name, *stories["tutorials"].TUTORIALS}
    thumbs = stories["thumbs"]
    assert names == set(thumbs.LINES) == set(thumbs.ART)
    assert thumbs.clock(110.7) == "1:50" and thumbs.clock(48) == "0:48"
