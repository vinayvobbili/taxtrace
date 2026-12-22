"""A Short's designed thumbnail: 1080 x 1920, not a frame of the video, in the layout of jobwatch's Shorts. The taxtrace
name, a short topic title in the biggest letters (the last line in the accent gradient), a crop of THE page the Short
is about (a capture of the real page on the made-up household, short_capture.py) in a slightly tilted card, Tuck in a
pose that fits it standing at the card's corner and a few words beside him, on the Shorts' teal and indigo. Readable
at phone-grid size: everything that must be seen sits in the middle 4:5 of the frame (y 285 to 1635), which is what a
grid crop keeps.

    python scripts/videos/short_build.py thumbnail NAME     # captures the page, then draws shorts/NAME.toml's thumbnail
"""

from __future__ import annotations

import base64
import html
from pathlib import Path

import cards
import short_art as art
import short_capture
import short_layout as layout

CARD_W = 940  # the card's width in the frame; the capture (PAGE_PX[0] wide) is scaled to it
LINE_WIDTH = 940  # the widest a title line may be
BIGGEST = 190

CSS = """
.thumb { position: absolute; left: 0; right: 0; top: 300px; height: 1320px; text-align: center; }
.thumb .who { display: flex; align-items: center; justify-content: center; gap: 20px; font-size: 64px; font-weight: 800;
              letter-spacing: -.03em; height: 90px; }
.thumb .who img { width: 84px; height: 84px; border-radius: 22px; box-shadow: 0 0 60px rgb(45 212 191 / .6); }
.thumb .who b, .thumb h1 b { background: var(--s-grad); -webkit-background-clip: text; color: transparent; }
.thumb h1 { position: static; width: auto; margin: 24px 0 0; line-height: .98; letter-spacing: -.05em;
            filter: drop-shadow(0 12px 34px rgb(3 20 30 / .7)); }
.thumb h1 > span { display: block; white-space: nowrap; font-weight: 900; }
.thumb h1 b { display: inline-block; padding: 0 .06em .12em; margin-bottom: -.1em; }
.thumb .shot { position: absolute; left: 70px; width: 940px; overflow: hidden; border-radius: 36px; background: #fff;
               border: 6px solid rgb(153 246 228 / .85); transform: rotate(-1.2deg);
               box-shadow: 0 40px 80px rgb(0 0 0 / .45), 0 0 90px rgb(45 212 191 / .35); }
.thumb .shot img { display: block; width: 100%; }
.thumb .mascotbox { position: absolute; left: 30px; width: 300px; z-index: 3; }
.thumb .mascotbox .tk { display: block; filter: drop-shadow(0 30px 50px rgb(0 0 0 / .5)); }
.thumb .under { position: absolute; left: 400px; right: 30px; margin: 0; font-size: 72px; line-height: 1.1;
                font-weight: 800; letter-spacing: -.03em; text-align: left; z-index: 3;
                filter: drop-shadow(0 8px 22px rgb(3 20 30 / .7)); }
.thumb .under span { display: block; }
.thumb .under span:last-child { color: #5eead4; }
"""


def line_size(text: str) -> int:
    """A title line's font size: the biggest that keeps the line inside the frame."""
    return min(BIGGEST, int(LINE_WIDTH / (0.53 * len(text))))


def card(lines: tuple[str, str], under: tuple[str, ...], still: Path, crop: tuple[int, int], pose: str) -> str:
    """The thumbnail as one page: `still` (the capture of the feature's page) cropped to `crop` (top, height)."""
    top, height = crop
    scale = (CARD_W - 12) / layout.PAGE_PX[0]
    shown = round(height * scale)
    title_bottom = 100 + 24 + 2 * 190  # the brand row and two title lines at most
    card_top = max(title_bottom - 40, 540)
    mascot_top = card_top + shown - 70  # Tuck stands just under the card, over its lower edge, to its left
    spans = "".join(f'<span style="font-size:{line_size(t)}px">{"<b>" if i else ""}{html.escape(t)}'
                    f'{"</b>" if i else ""}</span>' for i, t in enumerate(lines))
    words = "".join(f"<span>{html.escape(x)}</span>" for x in under)
    image = "data:image/png;base64," + base64.b64encode(still.read_bytes()).decode()
    body = (f'<div class="thumb"><div class="who"><img src="{art.ICON}" alt="">{art.WORDMARK}</div><h1>{spans}</h1>'
            f'<div class="shot" style="top:{card_top}px;height:{shown}px"><img src="{image}" alt="" '
            f'style="margin-top:-{round(top * scale)}px"></div>'
            f'<div class="mascotbox" style="top:{mascot_top}px">{cards.tuck(pose, 300)}</div>'
            f'<p class="under" style="top:{mascot_top + 100}px">{words}</p></div>')
    return art.page(f"<style>{CSS}</style>{art.blobs()}{body}", "bg")


def render(spec, out: Path) -> Path:
    """The thumbnail of `spec` as a PNG at `out`; its capture of the page is kept beside it, as `-page.png`."""
    from playwright.sync_api import sync_playwright

    out.parent.mkdir(parents=True, exist_ok=True)
    still = short_capture.capture(spec, out.with_name(f"{spec.slug}_thumbnail_page.png"))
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
