"""A Short's designed thumbnail: 1080 x 1920, not a frame of the video, in the layout of jobwatch's Shorts. The logo
and name small at the top left, a two-line left-aligned title under it (the first line white, the second in the
accent gradient), a big browser window across the width (the three dots and the page's local address on top) holding
a crop of THE page the Short is about (a capture of the real page on the made-up household, short_capture.py) at its
real size, so the text reads, and Tuck at the bottom left in a pose that fits, with a green check pill and an accent
pill beside him, on taxtrace's teal and indigo. The bottom fifth stays empty: the Shorts player draws over it.

    scripts/videos/make-short thumbnail NAME     # captures the page, then draws shorts/NAME.toml's thumbnail
"""

from __future__ import annotations

import base64
import html
from pathlib import Path

import cards
import short_art as art
import short_capture
import short_layout as layout

LINE_WIDTH = 1000  # the widest a title line may be
BIGGEST = 96
WINDOW_X, WINDOW_W = 36, 1008  # the browser window: as wide as the page capture, so the page is shown 1:1
WINDOW_TOP = 396
BAR_H = 64
FREE_FROM = 1536  # the bottom fifth: nothing that matters below this
MASCOT_W = 230
PILL_WIDTH = 560  # the widest the green pill's words may be
PILLS = ("Free and open source",)  # the accent pill, after the green one made of the spec's `under` words

CSS = """
.thumb .who { position: absolute; left: 40px; top: 96px; display: flex; align-items: center; gap: 18px;
              font-size: 62px; font-weight: 800; letter-spacing: -.03em; }
.thumb .who img { width: 70px; height: 70px; border-radius: 18px; box-shadow: 0 0 50px rgb(45 212 191 / .6); }
.thumb .who b, .thumb h1 b { background: var(--s-grad); -webkit-background-clip: text; color: transparent; }
.thumb h1 { position: absolute; left: 40px; top: 184px; width: auto; margin: 0; line-height: 1; letter-spacing: -.045em;
            text-align: left; filter: drop-shadow(0 10px 30px rgb(3 20 30 / .7)); }
.thumb h1 > span { display: block; white-space: nowrap; font-weight: 900; }
.thumb h1 b { display: inline-block; padding: 0 .06em .12em; margin-bottom: -.1em; }
.thumb .window { position: absolute; overflow: hidden; border-radius: 30px; background: #fff;
                 box-shadow: 0 40px 100px rgb(3 20 30 / .6), 0 0 0 3px rgb(94 234 212 / .55),
                             0 0 90px rgb(45 212 191 / .35); }
.thumb .window .top { height: 64px; background: #eef4f3; border-bottom: 1px solid #d6e4e1; display: flex;
                      align-items: center; gap: 12px; padding: 0 22px; box-sizing: border-box; }
.thumb .window .url { flex: 1; margin-left: 14px; background: #fff; border-radius: 20px; height: 42px;
                      line-height: 42px; padding: 0 18px; white-space: nowrap; color: #3d5560; font-size: 26px;
                      font-weight: 600;
                      box-shadow: inset 0 0 0 1px #cfe0dc; }
.thumb .window .url i { font-style: normal; color: #0f9f8a; margin-right: 8px; }
.thumb .window .page { overflow: hidden; }
.thumb .window .page img { display: block; width: 100%; }
.thumb .mascotbox { position: absolute; left: 36px; z-index: 3; }
.thumb .mascotbox .tk { display: block; filter: drop-shadow(0 24px 36px rgb(0 0 0 / .5)); }
.thumb .pills { position: absolute; left: 310px; right: 30px; display: flex; flex-direction: column; gap: 18px;
                align-items: flex-start; z-index: 3; }
.thumb .pill { display: inline-block; border-radius: 999px; padding: 12px 34px; font-size: 52px; font-weight: 800;
               white-space: nowrap; color: #fff;
               box-shadow: 0 14px 34px rgb(3 20 30 / .45), inset 0 2px 0 rgb(255 255 255 / .35); }
.thumb .pill.green { background: linear-gradient(180deg, #34d27b, #15803d); }
.thumb .pill.teal { background: linear-gradient(180deg, #2dd4bf, #0f8a7a); font-size: 40px; padding: 10px 28px; }
"""


def line_size(text: str) -> int:
    """A title line's font size: the biggest that keeps the line inside the frame."""
    return min(BIGGEST, int(LINE_WIDTH / (0.53 * len(text))))


def pill_size(text: str) -> int:
    """The green pill's font size: the biggest, up to 52, that keeps its words inside the frame."""
    return min(52, int(PILL_WIDTH / (0.5 * len(text))))


def positions(page_h: int = layout.THUMB_PAGE_MAX_H) -> dict[str, int]:
    """Where the parts sit, top edges in frame pixels: the window (its page `page_h` tall), Tuck under it and the
    pills beside him."""
    window_bottom = WINDOW_TOP + BAR_H + page_h
    mascot_top = window_bottom + 16
    return {"window_top": WINDOW_TOP, "window_bottom": window_bottom, "mascot_top": mascot_top,
            "mascot_bottom": mascot_top + round(MASCOT_W * 1.05), "pills_top": mascot_top + 30}


def pill_text(under: tuple[str, ...]) -> str:
    """The green pill's promise: the spec's `under` words, on one line."""
    return " ".join(under) if under else "Made for you"


def card(lines: tuple[str, str], under: tuple[str, ...], still: Path, crop: tuple[int, int], pose: str) -> str:
    """The thumbnail as one page: `still` (the capture of the feature's page) cropped to `crop` (top, height)."""
    top, page_h = crop
    at = positions(page_h)
    spans = "".join(f'<span style="font-size:{line_size(t)}px">{"<b>" if i else ""}{html.escape(t)}'
                    f'{"</b>" if i else ""}</span>' for i, t in enumerate(lines))
    image = "data:image/png;base64," + base64.b64encode(still.read_bytes()).decode()
    dots = '<i class="dot"></i><i class="dot y"></i><i class="dot g"></i>'
    promise = pill_text(under)
    pills = (f'<span class="pill green" style="font-size:{pill_size(promise)}px">&#10003; {html.escape(promise)}</span>'
             + "".join(f'<span class="pill teal">{html.escape(p)}</span>' for p in PILLS))
    body = (f'<div class="thumb"><div class="who"><img src="{art.ICON}" alt="">{art.WORDMARK}</div><h1>{spans}</h1>'
            f'<div class="window" style="left:{WINDOW_X}px;top:{at["window_top"]}px;width:{WINDOW_W}px">'
            f'<div class="top">{dots}<div class="url"><i>&#9679;</i>{art.ADDRESS}</div></div>'
            f'<div class="page" style="height:{page_h}px"><img src="{image}" alt="" style="margin-top:-{top}px"></div>'
            f'</div>'
            f'<div class="mascotbox" style="top:{at["mascot_top"]}px">{cards.tuck(pose, MASCOT_W)}</div>'
            f'<div class="pills" style="top:{at["pills_top"]}px">{pills}</div></div>')
    return art.page(f"<style>{CSS}</style>{art.blobs()}{body}", "bg")


def render(spec, out: Path) -> Path:
    """The thumbnail of `spec` as a PNG at `out`; its capture of the page is kept beside it, as `-page.png`."""
    from playwright.sync_api import sync_playwright

    out.parent.mkdir(parents=True, exist_ok=True)
    still = short_capture.capture(spec, out.with_name(f"{spec.slug}_thumbnail_page.png"),
                                  height=sum(spec.thumb_crop))
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            shot = browser.new_page(viewport={"width": layout.W, "height": layout.H})
            shot.set_content(card(spec.thumb_lines, spec.thumb_under, still, spec.thumb_crop, spec.thumb_pose),
                             wait_until="load")
            shot.evaluate("() => document.fonts.ready")
            shot.wait_for_timeout(1500)  # every pop-in animation done
            shot.screenshot(path=str(out))
        finally:
            browser.close()
    return out
