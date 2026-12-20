# ruff: noqa: E501
"""A player's picture, one per video: Tuck and the wordmark centred on top, two short lines on the left, a drawing of
the topic on the right, a play button in the very middle and the video's length in the corner. Nothing that matters
sits in the bottom band, which the browser's own video controls dim. The same layout as jobwatch's thumbnails, in
taxtrace's greens. Drawn at 1920 x 1080 on made-up data.

`LINES` and `ART` say what each video wears; a new video must be added to both (tests check it).
"""

from __future__ import annotations

import html
import subprocess
from pathlib import Path

import cards
import pictures
from pictures import AMBER, GREEN, INK, MIST, PINK, SKY, TEAL, bar, paper, svg, text

SIZE = (1920, 1080)

CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
body { width: 1920px; height: 1080px; overflow: hidden; position: relative; color: #f2fffb;
  font-family: -apple-system, "SF Pro Display", "Helvetica Neue", Arial, sans-serif;
  background: radial-gradient(1500px 900px at 85% -10%, #0f8a6d 0%, transparent 60%),
              radial-gradient(1200px 800px at -10% 110%, #15803d 0%, transparent 55%), #08211b; }
.brand { display: flex; align-items: center; justify-content: center; gap: 30px; height: 250px; }
h1 { font-size: 140px; letter-spacing: -.03em; line-height: 1; }
h1 span { background: linear-gradient(90deg, #5eead4, #86efac); -webkit-background-clip: text; color: transparent; }
.tk { display: inline-block; filter: drop-shadow(0 16px 26px rgb(0 0 0 / .45)); }
.band { display: flex; align-items: center; justify-content: space-between; height: 494px; padding: 0 70px 0 50px; }
p { font-size: 108px; font-weight: 800; line-height: 1.1; letter-spacing: -.02em; }
p b { display: block; white-space: nowrap; font-weight: inherit; }
.art { flex: 0 0 640px; filter: drop-shadow(0 30px 50px rgb(0 0 0 / .4)); }
.art svg { display: block; width: 640px; height: auto; }
.play { position: absolute; left: 855px; top: 435px; width: 210px; height: 210px;
  filter: drop-shadow(0 14px 26px rgb(0 0 0 / .55)); }
.length { position: absolute; right: 36px; bottom: 36px; padding: 10px 24px; border-radius: 16px;
  background: rgb(0 0 0 / .82); color: #fff; font-size: 62px; font-weight: 700; line-height: 1.2; }
"""

PLAY_BUTTON = """<svg class="play" viewBox="0 0 200 200"><defs><linearGradient id="gloss" x1="0" y1="0" x2="0" y2="1">
<stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#ccf3e4"/></linearGradient></defs>
<circle cx="100" cy="100" r="94" fill="url(#gloss)" stroke="#14b8a6" stroke-width="8"/>
<path d="M78 56 L150 100 L78 144 Z" fill="#0f766e" stroke="#0f766e" stroke-width="10" stroke-linejoin="round"/></svg>"""


def _check(cx: float, cy: float, r: float) -> str:
    return (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{GREEN}" stroke="#fff" stroke-width="5"/>'
            f'<path d="M{cx - r * .45} {cy} L{cx - r * .1} {cy + r * .36} L{cx + r * .5} {cy - r * .36}" fill="none" '
            f'stroke="#fff" stroke-width="{r * .24}" stroke-linecap="round" stroke-linejoin="round"/>')


def importing() -> str:
    """Documents dropping into a tray."""
    body = [pictures.sheet(70, 30, "W-2", -10, 170, 220), pictures.sheet(355, 40, "1098", 10, 170, 220, tag_color=SKY),
            pictures.sheet(192, 10, "1099-INT", 0, 170, 240, tag_color=TEAL),
            f'<path d="M50 230 H160 L190 280 H370 L400 230 H510 V350 Q510 376 484 376 H76 Q50 376 50 350 Z" fill="{AMBER}" '
            f'stroke="#fff" stroke-width="7" stroke-linejoin="round"/>',
            '<path d="M280 296 V350 M254 326 L280 352 L306 326" fill="none" stroke="#fff" stroke-width="16" '
            'stroke-linecap="round" stroke-linejoin="round"/>']
    return svg("".join(body))


def entry_sheet() -> str:
    """Rows of values, each with the page it came from and a check."""
    body = [paper(20, 20, 520, 356, stroke=TEAL), bar(52, 52, 190, INK, 18)]
    for i, (figure, page) in enumerate((("52,000", "p. 1"), ("8,400", "p. 2"), ("1,250", "p. 4"))):
        y = 106 + i * 86
        body += [bar(52, y + 24, 108 - i * 14, MIST, 18), text(318, y + 46, figure, 44, INK, 800, "end"),
                 f'<rect x="340" y="{y + 8}" width="92" height="52" rx="14" fill="{TEAL}"/>',
                 text(386, y + 45, page, 30, "#fff", 800, "middle"), _check(482, y + 34, 28)]
    return svg("".join(body))


def due_and_moves() -> str:
    """A calendar with a date ringed, and coins saved."""
    body = [paper(30, 40, 350, 320, stroke="#fff"),
            f'<path d="M30 70 Q30 40 60 40 H350 Q380 40 380 70 V126 H30 Z" fill="{PINK}"/>',
            text(205, 102, "APRIL", 46, "#fff", 800, "middle")]
    for row in range(3):
        for col in range(4):
            body.append(f'<rect x="{62 + col * 76}" y="{156 + row * 62}" width="54" height="42" rx="10" fill="{MIST}"/>')
    body.append(f'<circle cx="241" cy="239" r="48" fill="none" stroke="{AMBER}" stroke-width="12"/>')
    for i in range(4):
        body.append(f'<ellipse cx="444" cy="{350 - i * 38}" rx="80" ry="26" fill="{AMBER}" stroke="#fff" stroke-width="6"/>')
    body.append(text(444, 251, "$", 34, "#fff", 800, "middle") + _check(476, 130, 48))
    return svg("".join(body))


def chat() -> str:
    """A question, and the masked text that was sent for it."""
    return svg(f'<path d="M62 30 H360Q392 30 392 62 V150 Q392 182 360 182 H130 L62 232 V182 Q30 182 30 150 V62 Q30 30 62 30 Z" '
               f'fill="#fff" stroke="{TEAL}" stroke-width="6" stroke-linejoin="round"/>' + text(211, 144, "?", 116, TEAL, 800, "middle")
               + f'<path d="M180 210 H506 Q538 210 538 242 V330 Q538 362 506 362 H500 V400 L440 362 H180 Q148 362 148 330 V242 Q148 210 180 210 Z" '
               f'fill="{AMBER}" stroke="#fff" stroke-width="7" stroke-linejoin="round"/>'
               + text(343, 278, "**** *****", 44, INK, 800, "middle") + text(343, 338, "$##,###", 48, INK, 800, "middle"))


LINES = {
    "taxtrace-demo": ("Folder to", "entry sheet."),
    "taxtrace-01-import": ("Bring in your", "documents."),
    "taxtrace-02-entry-sheet": ("Every number,", "with its page."),
    "taxtrace-03-todo-and-moves": ("What's due,", "what saves."),
    "taxtrace-04-ask-the-chat": ("Ask. Private", "by default."),
}
ART = {
    "taxtrace-demo": pictures.pdf_folder,
    "taxtrace-01-import": importing,
    "taxtrace-02-entry-sheet": entry_sheet,
    "taxtrace-03-todo-and-moves": due_and_moves,
    "taxtrace-04-ask-the-chat": chat,
}


def clock(seconds: float) -> str:
    """A length as a player shows it: 1:50."""
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


def video_length(video: Path) -> str:
    probe = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)]
    return clock(float(subprocess.run(probe, check=True, capture_output=True, text=True).stdout))


def card(name: str, length: str | None) -> str:
    """`name`'s thumbnail as one page. With no length it has neither the play button nor the length: YouTube draws
    its own."""
    tuck_css, tuck_script = cards.tuck_drawing()
    player = f'{PLAY_BUTTON}<span class="length">{length}</span>' if length else ""
    words = "".join(f"<b>{html.escape(line)}</b>" for line in LINES[name])
    return (f'<!doctype html><html data-theme="dark"><head><meta charset="utf-8"><style>{tuck_css}{CSS}</style></head><body>'
            f'<div class="brand">{cards.tuck("hello", 220)}<h1>tax<span>trace</span></h1></div>'
            f'<div class="band"><p>{words}</p><div class="art">{ART[name]()}</div></div>'
            f'{player}<script>{tuck_script}</script></body></html>')
