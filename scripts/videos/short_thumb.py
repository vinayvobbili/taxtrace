"""A Short's designed thumbnail: 1080 x 1920, not a frame of the video, in the layout of jobwatch's Shorts. The logo
and name small and centred near the top, a huge two-line headline across the width (the topic as a hook: the first
line white, the second in the accent gradient), under it one tilted, zoomed card of the ONE key piece of the feature's
page (short_thumb_heroes.py: a few big figures and one row, never the whole window), and Tuck at the bottom left in a
pose that fits, a two-line tagline beside him, on taxtrace's teal and indigo. Everything that must be seen sits in
the middle 4:5 of the frame (y 285 to 1635), which is what a grid crop keeps; below it stays free.

    scripts/videos/make-short thumbnail NAME     # draws shorts/NAME.toml's thumbnail
"""

from __future__ import annotations

import html
from pathlib import Path

import cards
import short_art as art
import short_layout as layout
import short_thumb_heroes as heroes

HERE = Path(__file__).resolve().parent
CSS = ((HERE / "short_thumb.css").read_text(encoding="utf-8")
       + (HERE / "short_thumb_heroes.css").read_text(encoding="utf-8"))
SAFE_BOTTOM = 1635  # the bottom of the middle 4:5: nothing that matters below this
LINE_WIDTH = 940  # the widest a headline line may be, in pixels
BIGGEST = 215
UNDER_WIDTH = 620  # the widest a tagline line beside Tuck may be
UNDER_BIGGEST = 70
MASCOT_W = 320
MASCOT_TOP = 300 + 990  # .thumb's top plus .mascotbox's top (short_thumb.css)


def ems(text: str) -> float:
    """About how wide `text` is in the heavy headline face, in ems: digits and capitals run wider than lower case."""
    return sum(0.62 if c.isdigit() or c.isupper() else 0.5 for c in text)


def line_size(text: str) -> int:
    """A headline line's font size: the biggest that keeps the line inside the frame."""
    return min(BIGGEST, int(LINE_WIDTH / ems(text)))


def under_size(lines: tuple[str, str]) -> int:
    """The tagline's font size: the biggest, up to UNDER_BIGGEST, that keeps its longer line beside Tuck."""
    return min(UNDER_BIGGEST, int(UNDER_WIDTH / (0.5 * max(len(t) for t in lines))))


def mascot_bottom() -> int:
    return MASCOT_TOP + round(MASCOT_W * 1.05)


def card(lines: tuple[str, str], under: tuple[str, str], hero: str, pose: str) -> str:
    """The thumbnail as one page."""
    spans = "".join(f'<span style="font-size:{line_size(t)}px">{"<b>" if i else ""}{html.escape(t)}'
                    f'{"</b>" if i else ""}</span>' for i, t in enumerate(lines))
    tagline = "".join(f"<span>{html.escape(t)}</span>" for t in under)
    body = (f'<div class="thumb"><div class="who"><img src="{art.ICON}" alt="">{art.WORDMARK}</div><h1>{spans}</h1>'
            f'{heroes.hero(hero)}'
            f'<div class="mascotbox">{cards.tuck(pose, MASCOT_W)}</div>'
            f'<p class="under" style="font-size:{under_size(under)}px">{tagline}</p></div>')
    return art.page(f"<style>{CSS}</style>{art.blobs()}{body}", "bg")


def render(spec, out: Path) -> Path:
    """The thumbnail of `spec` as a PNG at `out`."""
    from playwright.sync_api import sync_playwright

    out.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            shot = browser.new_page(viewport={"width": layout.W, "height": layout.H})
            shot.set_content(card(spec.thumb_lines, spec.thumb_under, spec.thumb_hero, spec.thumb_pose),
                             wait_until="load")
            shot.evaluate("() => document.fonts.ready")
            shot.screenshot(path=str(out), animations="disabled")
        finally:
            browser.close()
    return out
