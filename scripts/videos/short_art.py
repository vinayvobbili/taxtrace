"""A Short's pages: the background, the overlay and the end card, as HTML on the Short's clock.

Each page is 1080 x 1920 and every moving part carries when it appears and when it goes (`--t`, `--e`, seconds on the
Short's own clock), so short_layers.py can step the whole thing frame by frame. The look is taxtrace's teal and
indigo; Tuck is drawn by the page's own code (cards.tuck_drawing), in the top right corner, outside the filmed window,
so he never looks like part of the page.
"""

from __future__ import annotations

import base64
import html
from dataclasses import dataclass, field
from pathlib import Path

import cards
import short_layout as layout

HERE = Path(__file__).resolve().parent
CSS = (HERE / "short_art.css").read_text(encoding="utf-8")
ICON = "data:image/png;base64," + base64.b64encode(
    (HERE.parents[1] / "taxtrace" / "static" / "icon-192.png").read_bytes()).decode()
WORDMARK = "<span>tax<b>trace</b></span>"  # one flex item: a gap never splits the name
ADDRESS = "taxtrace.localhost:8766"  # the page's own address, as every taxtrace video shows it
TAGLINE_CHARS = 24  # letters a line of the end card's tagline holds; a longer one breaks after its comma


@dataclass
class Beat:
    """A beat placed on the Short's clock: its spec beat's words, when it starts and how long it lasts."""

    key: str
    start: float
    seconds: float
    headline: str
    pose: str
    cues: list = field(default_factory=list)  # (start, end, text), seconds into the beat
    stickers: list = field(default_factory=list)  # short_spec.Sticker

    @property
    def end(self) -> float:
        return self.start + self.seconds


def page(rest: str, body_class: str) -> str:
    """A page with Tuck's drawing and the Short's styles, and its body."""
    tuck_css, tuck_script = cards.tuck_drawing()
    x, y, w = layout.TUCK
    style = (f"--row:{layout.ROW_Y}px;--cap:{layout.CAPTION_Y}px;--capx:{layout.CAPTION_X}px;"
             f"--capw:{layout.CAPTION_W}px;--capsize:{layout.CAPTION_PX}px;--cx:{layout.CARD_X}px;"
             f"--cy:{layout.CARD_Y}px;--cw:{layout.CARD[0]}px;--ch:{layout.CARD[1]}px;--tx:{x}px;--ty:{y}px;--tw:{w}px")
    return (f'<!doctype html><html data-theme="dark"><head><meta charset="utf-8"><style>{tuck_css}{CSS}</style></head>'
            f'<body class="{body_class}" style="{style}">{rest}<script>{tuck_script}</script></body></html>')


def when(start: float, end: float) -> str:
    """The style attribute that puts an element on the clock: in at `start`, gone (after a fade) by `end`."""
    return f'style="--t:{start:.3f}s;--e:{max(start, end - .25):.3f}s"'


def blobs() -> str:
    return '<i class="blob a"></i><i class="blob b"></i><i class="blob c"></i>'


def background() -> str:
    """The backdrop under the recording: the glow, drifting, sparks, and the card's white backing with its bar."""
    sparks = "".join(f'<i class="spark" style="left:{x}px;top:{y}px;animation-delay:-{d}s"></i>'
                     for x, y, d in ((60, 640, .4), (1000, 520, 1.6), (50, 1010, 2.2), (1012, 1180, .9),
                                     (560, 120, 1.2), (150, 1500, 1.9), (930, 1560, 2.6)))
    card = (f'<div class="card" style="left:{layout.CARD_X}px;top:{layout.CARD_Y}px;width:{layout.CARD[0]}px;'
            f'height:{layout.CARD[1]}px"><div class="bar"></div></div>')
    return page(f"{blobs()}{sparks}{card}", "bg")


def bar(beat: Beat) -> str:
    """The card's bar: the browser's three dots and the page's local address."""
    dots = '<i class="dot"></i><i class="dot y"></i><i class="dot g"></i>'
    return (f'<div class="at bar-fg" {when(beat.start, beat.end)}>{dots}<div class="url"><i>&#9679;</i>{ADDRESS}'
            f'</div></div>')


def sticker_row(beat: Beat) -> str:
    items = "".join(f'<div class="at pop" style="--t:{beat.start + s.at:.3f}s;--e:{beat.end - .25:.3f}s;'
                    f'position:static"><span class="sticker {s.colour}">{html.escape(s.text)}</span></div>'
                    for s in beat.stickers)
    return f'<div class="slot" style="position:absolute"><div class="stickers">{items}</div></div>'


def captions(cues: list, offset: float) -> str:
    return "".join(f'<div class="at cap" style="--t:{offset + a:.3f}s;--e:{offset + b:.3f}s"><span>'
                   f'{html.escape(text)}</span></div>' for a, b, text in cues)


def overlay(beats: list[Beat], total: float) -> str:
    """Everything above the recording, for the whole Short: the wordmark, headlines, the card's bar, Tuck in his
    corner, the pills, the sweep between beats and the captions."""
    parts = [f'<div class="at brand" style="--t:0s;--e:{total + 5:.2f}s"><img src="{ICON}" alt="">{WORDMARK}</div>']
    for i, beat in enumerate(beats):
        parts.append(f'<h1 class="at" {when(beat.start + .05, beat.end)}>{beat.headline}</h1>')
        parts.append(bar(beat))
        parts.append(f'<div class="at tuck" {when(beat.start + .1, beat.end)}>{cards.tuck(beat.pose, layout.TUCK[2])}'
                     f'</div>')
        parts.append(sticker_row(beat))
        if i:
            parts.append(f'<div class="wipe" style="--t:{beat.start - .05:.3f}s"></div>')
        parts.append(captions(beat.cues, beat.start))
    return page("".join(parts), "fg")


def end_card(headline: str, chips: tuple, cues: list, link: str, tagline: str) -> str:
    """The closing card: Tuck cheering, the name, the `tagline` big as the voice says it, what it is, what it costs
    and where to get it, with the captions."""
    body = (f'<div class="end"><div class="tuckbig">{cards.tuck("cheer", 470)}</div>'
            f'<div class="name"><img src="{ICON}" alt="">{WORDMARK}</div>'
            f'<div class="tagline">{"<br>".join(html.escape(x) for x in cards.fit_lines(tagline, TAGLINE_CHARS))}'
            f'</div><h2>{headline}</h2>'
            f'<div class="chips">{"".join(f"<span>{html.escape(c)}</span>" for c in chips)}</div>'
            f'<div class="link">{html.escape(link)}</div></div>{captions(cues, 0)}')
    return page(f"{blobs()}{body}", "bg")
