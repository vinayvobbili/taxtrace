"""A Short's pictures: the real `taxtrace ui` on a made-up workspace, served on a free port of its own, recorded in
headless Chromium at the size the Short's card shows (short_layout), the page zoomed so its text is drawn at the size
it ends in. The spec's actions drive the page, beat by beat.

The workspace is made up and built in a temporary folder that TAXTRACE_HOME points at while the Short is recorded:
"household" is demo.py's (an invented Initech employee in Boulder, CO, with a batch of incoming documents for the
Import screen), "student" is scripts/make-student-demo's (a student at Initech University). Nothing reads ~/TaxData,
reaches the internet or calls a model, and the server is this process's own thread, gone when the recording ends.

The video is WORK/page.mp4 and the beats' marks are WORK/marks.json ({"beats": [{key, start, end}]}).
"""

from __future__ import annotations

import contextlib
import importlib.machinery
import importlib.util
import json
import shutil
import subprocess
import tempfile
import threading
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import chimes
import short_layout as layout
import short_pdf
import stories
from common import SHOWN_HOME, demo_running

HERE = Path(__file__).resolve().parent
ZOOM_SCRIPT = ("document.addEventListener('DOMContentLoaded', () => "
               f"{{ document.documentElement.style.zoom = {layout.ZOOM}; }});")
SETTLE = 1.2
LEAD_IN = chimes.INTRO_SECONDS  # the page's own still opening, before the first beat's first action


@dataclass
class Served:
    """A served made-up workspace: the page's address, the browser, and the documents the Import picker is given."""

    url: str
    browser: object
    incoming: list[Path]


@contextlib.contextmanager
def _student() -> Iterator[Served]:
    """scripts/make-student-demo's workspace in a fresh folder, served on a free port, and Chromium ready."""
    import demo
    from playwright.sync_api import sync_playwright

    from taxtrace import web

    loader = importlib.machinery.SourceFileLoader("make_student_demo", str(HERE.parents[0] / "make-student-demo"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    maker = importlib.util.module_from_spec(spec)
    loader.exec_module(maker)
    with tempfile.TemporaryDirectory(prefix="taxtrace-short-") as tmp:
        home = (Path(tmp) / "TaxData").resolve()
        with demo.workspace_at(home):
            if maker.main(["--year", str(demo.YEAR)]) != 0:
                raise RuntimeError("scripts/make-student-demo failed")
            shown = web.overview
            web.overview = lambda: {**shown(), "path": SHOWN_HOME}
            server = web.serve(port=0, open_browser=False)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                with sync_playwright() as p:
                    browser = p.chromium.launch()
                    try:
                        yield Served(server.url, browser, [])
                    finally:
                        browser.close()
            finally:
                web.overview = shown
                server.shutdown()
                server.server_close()


@contextlib.contextmanager
def serving(workspace: str) -> Iterator[Served]:
    """The made-up `workspace` ("household" or "student") served by `taxtrace ui` on a free port."""
    if workspace == "student":
        with _student() as served:
            yield served
        return
    with demo_running() as d:
        yield Served(d.url, d.browser, list(d.run.incoming))


def choose(rec, served: Served, what: str) -> None:
    """The Import screen's picker ("folder" or "files"), given the demo's incoming documents (the dialog itself is the
    browser's; its answer is set here), then wait until the page has said what it makes of each."""
    if not served.incoming:
        raise RuntimeError("this workspace has no incoming documents for the Import picker: use the household")
    button, files = ("#choose-folder", [str(served.incoming[0].parent)]) if what == "folder" else \
        ("#choose-files", [str(p) for p in served.incoming])
    with rec.page.expect_file_chooser() as chooser:
        stories.press(rec, button, after=0.3, hold=0.6)
    chooser.value.set_files(files)
    rec.page.wait_for_function(
        f"document.querySelectorAll('#import-results .res').length >= {len(served.incoming)}"
        " && !document.querySelector('#import-results .spin')", timeout=30000)
    rec.hold(0.4)


def quick_fill(rec, selector: str, text: str) -> None:
    """Like `fill`, but quick, with no cursor glide, so a form of a dozen fields fits a few seconds: the field is
    scrolled to, typed into, and a drop-down is given the option and a date input its value (typing a date key by key
    depends on the browser's locale)."""
    field = rec.page.locator(selector).first
    kind = field.evaluate("el => el.tagName === 'SELECT' ? 'select' : el.type")
    field.evaluate("el => el.scrollIntoView({ block: 'center', behavior: 'instant' })")
    if kind == "select":
        field.select_option(text)
    elif kind == "date":
        field.fill(text)
    else:
        field.click()
        rec.page.keyboard.type(text, delay=6)
    rec.hold(0.15)


def act(rec, served: Served, name: str, value, ringed: list) -> None:
    """One spec action on the page (short_spec.ACTIONS says what each one is)."""
    if name == "go":
        stories.go(rec, value)
        rec.page.wait_for_load_state("networkidle")
    elif name == "press":
        stories.press(rec, value)
    elif name == "open":
        rec.page.locator(value).first.evaluate("el => el.click()")
    elif name == "jump":
        from slidecast.recorder import SCROLL_TARGET_JS

        loc = rec.page.locator(value).first
        loc.wait_for(state="attached", timeout=8000)
        rec.page.evaluate("(y) => window.scrollTo(0, y)", loc.evaluate(SCROLL_TARGET_JS, 16)["y"])
    elif name == "point":
        rec.point_at(value)
    elif name == "fill":  # "SELECTOR << text": click the box, type the text as a person would
        selector, text = value.split(" << ", 1)
        rec.click(selector, after=0.1)
        rec.type(selector, text, delay=0.03, after=0.05)
        rec.page.keyboard.press("Tab")  # leaving the box is when a page that redraws on `change` does it
        rec.hold(0.2)
    elif name == "pick":  # "SELECTOR << option": a drop-down, the cursor on it, then the option chosen
        selector, option = value.split(" << ", 1)
        rec.point_at(selector)
        rec.hold(0.2)
        rec.page.select_option(selector, option)
        rec.hold(0.2)
    elif name == "scroll":
        rec.scroll_to(value, margin=16)
    elif name == "ring":
        target = rec.page.locator(value).first
        target.evaluate(stories.RING)
        ringed.append(target)
    elif name == "hold":
        rec.hold(float(value))
    elif name == "wait":
        rec.page.wait_for_function(value, timeout=30000)
    elif name == "choose":
        choose(rec, served, value)
    elif name == "pdf":
        short_pdf.open_download(rec, value)
    elif name == "quickfill":
        quick_fill(rec, *value.split(" << ", 1))
    elif name == "ask":
        if not rec.page.locator(".cd-pop").first.is_visible():
            stories.open_chat(rec)
        stories.ask(rec, value)
    else:
        raise ValueError(f"no action {name!r}")


def crop(src: Path, out: Path, start: float) -> None:
    """A Playwright recording as an MP4 from `start`, cut to the page."""
    w, h = layout.PAGE_PX
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{start:.3f}", "-i", str(src), "-vf",
                    f"fps={layout.FPS},crop={w}:{h}:0:0,format=yuv420p", "-an", "-c:v", "libx264", "-crf", "14",
                    "-movflags", "+faststart", str(out)], check=True, timeout=600)


def open_still(rec) -> None:
    """The page held still while the thumbnail fades out and the opening chime sounds, so the first action lands as the
    voice starts (the first beat's `seconds` floor already counts this time)."""
    rec.hold(LEAD_IN)


def record(spec, work: Path, seconds: dict, dry: bool = False) -> dict:
    """Record the spec's beats on its workspace: each beat's actions, then a rest until it has lasted `seconds[key]`.
    Returns what marks.json holds; dry: a still after each beat in WORK/stills, no video."""
    from slidecast.recorder import Recorder

    work.mkdir(parents=True, exist_ok=True)
    raw = work / "raw"
    shutil.rmtree(raw, ignore_errors=True)
    raw.mkdir()
    size = {"width": layout.PAGE_PX[0], "height": layout.PAGE_PX[1]}
    marks = []
    with serving(spec.workspace) as served:
        options = {"viewport": size, "color_scheme": "light"}
        if not dry:
            options.update(record_video_dir=str(raw), record_video_size=size)
        context = served.browser.new_context(**options)
        page = context.new_page()
        page.add_init_script(ZOOM_SCRIPT)
        rec = Recorder(page, check=False, shots=work / "stills" if dry else None)
        page.goto(served.url + ("" if spec.start == "home" else f"#{spec.start}"))
        page.wait_for_load_state("networkidle")
        if not spec.uses_chat:
            stories.hide_fab(rec)
        page.wait_for_timeout(int(SETTLE * 1000))
        if spec.thumb_page != spec.start:  # open on the page the Short is about, not the Overview
            stories.go(rec, spec.thumb_page, quietly=True)
        rec.begin()
        try:
            for i, beat in enumerate(spec.beats, 1):
                start, ringed = rec.elapsed, []
                if i == 1:  # inside the first beat: its clip starts at the video's first frame
                    open_still(rec)
                for name, value in beat.actions:
                    act(rec, served, name, value, ringed)
                rec.hold(start + seconds[beat.key] - rec.elapsed)
                marks.append({"key": beat.key, "start": round(start, 3), "end": round(rec.elapsed, 3)})
                if dry:
                    rec.shot(f"{i:02d}-{beat.key}")
                for target in ringed:
                    target.evaluate(stories.UNRING)
        except Exception:
            if dry:
                rec.shot("failed")
            raise
        video, offset = page.video, rec.started
        context.close()
        if not dry:
            crop(Path(video.path()), work / "page.mp4", offset)
    out = {"beats": marks}
    (work / "marks.json").write_text(json.dumps(out, indent=1))
    shutil.rmtree(raw, ignore_errors=True)
    return out
