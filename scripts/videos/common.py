"""What every video's scenes share: the made-up household served by `taxtrace ui`, a scene (what is said, and what the
mouse does while it is said), and the timing that keeps a clip as long as its narration.

Everything is made up (Initech, Globex, Umbrella, Boulder, CO): the workspace is built in a temporary folder
(demo.py), TAXTRACE_HOME points at it while the videos are made, and nothing reads ~/TaxData or calls a model.
"""

from __future__ import annotations

import sys
import tempfile
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))  # demo.py, cards.py

import demo  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

WORDS_PER_SECOND = 2.55  # Kokoro's af_heart, a little slower than it speaks, so a clip never ends before its line
LEAD = 0.6  # a beat before the voice has anything to look at
SPEECH_WPS = 3.0  # what af_heart really does: for a card that must not linger
SHOWN_HOME = "~/TaxData"  # what the page says the workspace is called (the real one is a temporary folder)


def seconds_to_say(text: str) -> float:
    """How long a narration takes, about: the clip is held at least this long."""
    return len(text.split()) / WORDS_PER_SECOND + LEAD


def problem_seconds(say: str, minimum: float = 7.0) -> float:
    """How long the problem card runs: about its narration at the voice's real pace. It is a floor, not a cap: if the
    voice runs longer, the card's last frame holds until it is done."""
    return max(minimum, len(say.split()) / SPEECH_WPS)


def cue_times(say: str, cues: tuple[str, ...] | list[str], lead: float = 0.3) -> list[float]:
    """When each cue phrase of a narration is spoken, about: seconds from its start, `lead` early so a card that
    takes a moment to land is in place as the words are said."""
    return [max(0.0, len(say[:say.index(cue)].split()) / SPEECH_WPS - lead) for cue in cues]


@dataclass
class Demo:
    """A served demo: the page's address, the household it shows, and the browser to record it in."""

    url: str
    home: Path
    run: demo.Run
    browser: object


@dataclass
class Scene:
    """One narrated clip: open the page, say `say`, and do `run(rec, demo)` meanwhile. A scene may set the page up
    first with plain page calls and then `rec.begin()`: the clip starts there, so it opens on the state it needs."""

    say: str
    run: Callable | None = None
    min_seconds: float = 0.0
    name: str = ""


@dataclass
class Video:
    """A video: its title card, the warm opening, the turn to taxtrace, the walkthrough and the closing card.

    name: the file stem (`taxtrace-demo`, `taxtrace-01-import`). subtitle: under the title card's name.
    problem_art: the opening's drawn pictures (a name in pictures.PICTURES, a label of at most two words), and
    `problem_say` its narration: the context first, warmly, then the problem in one matter-of-fact beat, never a
    question; `problem_cues` are the phrases of it where each picture drops in. The story never goes back to the
    problem after the turn. turn_say: what the voice says over the turn card (default "Meet taxtrace." and the
    tagline). closing: the closing card's (what to do now, the next video's name), and for the tour the two ways to
    install (cards.WAYS) as a third item; closing_say what the voice says over it. max_seconds: the length this video
    must stay under.
    """

    name: str
    subtitle: str
    problem_art: list[tuple[str, str]]
    problem_say: str
    scenes: list[Scene]
    problem_cues: tuple[str, ...] = ()
    max_seconds: float = 130.0
    tagline: str = "Every number, traced to its page."
    turn_say: str = ""
    closing: tuple = ("", "")
    closing_say: str = ""

    @property
    def turn(self) -> str:
        return self.turn_say or f"Meet taxtrace. {self.tagline}"


# A 1280 x 720 page scaled to the 1080p frame: the page's text comes out 1.5 times its size (at 1.25 it was too small
# to read once the recording sits in its browser window), and the page still lays out as the desktop one.
VIEW = {"viewport": {"width": 1280, "height": 720}, "device_scale_factor": 1.5, "color_scheme": "light"}
VIDEO_SIZE = {"width": 1920, "height": 1080}  # the reel's frame; the capture is scaled up to it on saving
assert VIEW["viewport"]["width"] * VIDEO_SIZE["height"] == VIEW["viewport"]["height"] * VIDEO_SIZE["width"]

ASKED = {  # what the pretend models answer: the chat's routing, masking and "what was sent" panel are the real ones
    "carry": ("Several things carry forward from a filed return:\n\n- **Capital losses** past the $3,000 yearly limit "
              "(Schedule D, the capital loss carryover worksheet)\n- **Passive losses** a rental or partnership "
              "couldn't use (Form 8582)\n- **Foreign tax credit** you couldn't use (Form 1116)\n- **Depreciation** "
              "on a rental, which carries on each year (Form 4562)\n\nCheck last year's return for each."),
    # a where-question: the chat's real resolver (taxtrace/cite.py) traces it, and the reply cites what it traced
    "interest income": ("Your interest income is box 1 of the **Form 1099-INT** in 2026 Umbrella Brokerage "
                        "1099.pdf, on **page 3**, in your 2026 folder.\n\nThe button below opens that page, and the "
                        "Entry sheet has the figure."),
    "mortgage interest": ("Your mortgage interest is box 1 of the **Form 1098** in 2026 1098 Globex Bank.pdf, on "
                          "**page 1**, in your 2026 folder.\n\nIt goes on **Schedule A** if you itemize."),
    "where does it go": ("Taxable interest goes on **Form 1040, line 2b**. If your taxable interest or your ordinary "
                         "dividends come to more than $1,500 for the year, **Schedule B** lists each payer too.\n\n"
                         "The Entry sheet shows the figure with its document and page, ready to type in."),
    "which form": ("Your wages are in **box 1** of your Form W-2. Box 1 is your taxable pay: it leaves out pre-tax "
                   "401(k) deferrals, so it can be lower than the box 3 and box 5 figures.\n\nIt goes on **Form "
                   "1040, line 1a**."),
    "dollars": ("Box 1 is your taxable wages after pre-tax deductions such as 401(k) deferrals. If your last pay "
               "stub's year-to-date taxable wages match it, the two agree.\n\nCheck it against the stub before you "
               "enter it."),
}


def canned_reply(question: str) -> str:
    q = question.lower()
    return next((text for key, text in ASKED.items() if key in q), ASKED["carry"])


@contextmanager
def pretend_models() -> Iterator[None]:
    """The chat answers with a canned reply, streamed a word at a time as a model would, so nothing reaches a model.
    Everything around it is the real chat: what is masked, what was sent, which model is asked."""
    from taxtrace import chat

    def reply(system, messages, settings):
        for word in canned_reply(messages[-1]["content"]).split(" "):
            time.sleep(0.04)  # a model writes as it goes
            yield word + " "

    ready = [{"backend": b, "label": chat.LABELS[b], "model": m, "cloud": b in chat.CLOUD, "ready": ok, "why": why,
              "sees": "masked" if b in chat.CLOUD else "unmasked"}  # as the real status says it, by default
             for b, m, ok, why in (("claude", "claude-sonnet-5-5", True, ""),
                                   ("agy", "claude-sonnet-5-5-medium", False,
                                    "the Antigravity CLI (agy) isn't installed"),
                                   ("local", "the local model server", True, ""))]
    saved = dict(chat.RUNNERS), chat.status
    chat.RUNNERS.update(claude=reply, local=reply)
    models = {m["backend"]: m for m in ready}  # only the models in the order the Settings tab holds, as the real one
    chat.status = lambda settings=None: [models[b] for b in (settings or chat.Settings()).order if b in models]
    try:
        yield
    finally:
        chat.RUNNERS.clear()
        chat.RUNNERS.update(saved[0])
        chat.status = saved[1]


@contextmanager
def demo_running(scrollbars: bool = False) -> Iterator[Demo]:
    """The household built in a fresh folder, `taxtrace ui` serving it on a free port, and Chromium ready.

    TAXTRACE_HOME is the temporary folder for the whole block, so nothing can read a real workspace. The page shows
    the workspace as ~/TaxData. The chat answers with canned replies (see pretend_models). scrollbars: Chromium draws
    the page's scrollbars (headless hides them by default), to look at them in a screenshot."""
    from taxtrace import ui_settings, web

    with tempfile.TemporaryDirectory(prefix="taxtrace-video-") as tmp:
        root = Path(tmp)
        home = (root / "TaxData").resolve()
        with demo.workspace_at(home), pretend_models():
            run = demo.build(home, root / "export")
            shown, sheet = web.overview, web.entry_screen

            def overview() -> dict:
                return {**shown(), "path": SHOWN_HOME}

            def entry_screen(year: int | None = None) -> dict:  # the sheet's file path, as the person's own folder
                data = sheet(year)
                return {**data, "file": data["file"] and data["file"].replace(str(home), SHOWN_HOME)}

            settings_view = ui_settings.view

            def settings_screen(settings) -> dict:  # the Settings tab's folders, as the person's own
                return {k: v.replace(str(home), SHOWN_HOME) if isinstance(v, str) else v
                        for k, v in settings_view(settings).items()}

            web.overview, web.entry_screen, ui_settings.view = overview, entry_screen, settings_screen
            server = web.serve(port=0, open_browser=False)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                with sync_playwright() as p:
                    browser = p.chromium.launch(ignore_default_args=["--hide-scrollbars"] if scrollbars else None)
                    try:
                        yield Demo(url=server.url, home=home, run=run, browser=browser)
                    finally:
                        browser.close()
            finally:
                web.overview, web.entry_screen, ui_settings.view = shown, sheet, settings_view
                server.shutdown()
                server.server_close()
