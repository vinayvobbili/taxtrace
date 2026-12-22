# ruff: noqa: E501
"""A Short's designed thumbnail: 1080 x 1920, not a frame of the video. The taxtrace name, two short lines in the
biggest letters (the second in the accent gradient), a drawing of the feature and Tuck in a pose that fits it, on
the Shorts' teal and indigo, readable at phone-grid size. Everything that must be seen sits in the middle 4:5 of the
frame (y 285 to 1635), which is what a grid crop keeps.

    python scripts/videos/short_build.py thumbnail NAME     # only the thumbnail of shorts/NAME.toml
"""

from __future__ import annotations

import html
from pathlib import Path

import cards
import pictures
import short_art as art
import thumbs

ART = {  # the drawings a spec's [thumbnail] art may name: thumbs.py's and pictures.py's, on made-up data
    "import": thumbs.importing,
    "entry": thumbs.entry_sheet,
    "moves": thumbs.due_and_moves,
    "chat": thumbs.chat,
    "folder": pictures.pdf_folder,
}

CSS = """
.thumb { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center;
  text-align: center; }
.thumb .chips { margin-top: 40px; display: flex; gap: 18px; }
.thumb .chips span { border: 3px solid rgb(94 234 212 / .6); background: rgb(20 184 166 / .25); border-radius: 999px;
  padding: 14px 34px; font-size: 46px; font-weight: 800; }
.thumb .name { display: flex; align-items: center; gap: 22px; font-size: 92px; font-weight: 800;
  letter-spacing: -.03em; }
.thumb .name img { width: 104px; height: 104px; border-radius: 26px; box-shadow: 0 0 60px rgb(45 212 191 / .6); }
.thumb .name b, .thumb p b { background: var(--s-grad); -webkit-background-clip: text; color: transparent; }
.thumb p { margin: 40px 0 0; font-size: 150px; line-height: 1.0; font-weight: 900; letter-spacing: -.04em;
  filter: drop-shadow(0 10px 30px rgb(3 20 30 / .55)); }
.thumb p span { display: block; white-space: nowrap; }
.thumb .pic { position: relative; margin-top: 50px; width: 1000px; height: 520px; }
.thumb .pic .art { position: absolute; left: 20px; top: 20px; width: 600px; filter: drop-shadow(0 30px 50px rgb(0 0 0 / .4)); }
.thumb .pic .art svg { display: block; width: 600px; height: auto; }
.thumb .pic .tk { position: absolute; right: 10px; top: 0; width: 380px; filter: drop-shadow(0 24px 40px rgb(0 0 0 / .45)); }
"""


def card(lines: tuple[str, str], picture: str, pose: str) -> str:
    """The thumbnail as one page."""
    if picture not in ART:
        raise ValueError(f"no thumbnail art {picture!r}; there are {', '.join(ART)}")
    words = (f"<span>{html.escape(lines[0])}</span><span><b>{html.escape(lines[1])}</b></span>")
    body = (f'<div class="thumb"><div class="name"><img src="{art.ICON}" alt="">{art.WORDMARK}</div><p>{words}</p>'
            f'<div class="pic"><div class="art">{ART[picture]()}</div>{cards.tuck(pose, 380)}</div>'
            f'<div class="chips"><span>Free</span><span>Private</span><span>On your computer</span></div></div>')
    return art.page(f"<style>{CSS}</style>{art.blobs()}{body}", "bg")


def render(lines: tuple[str, str], picture: str, pose: str, out: Path) -> Path:
    """The thumbnail as a PNG at `out`."""
    from playwright.sync_api import sync_playwright

    out.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            shot = browser.new_page(viewport={"width": 1080, "height": 1920})
            shot.set_content(card(lines, picture, pose), wait_until="load")
            shot.evaluate("() => document.fonts.ready")
            shot.wait_for_timeout(1500)  # every pop-in animation done
            shot.screenshot(path=str(out))
        finally:
            browser.close()
    return out
