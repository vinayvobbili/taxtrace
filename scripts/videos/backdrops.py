# ruff: noqa: E501
"""The backdrop behind every card and around the browser window: its colours, its drawn shapes and their slow motion.

Each backdrop sets the text colours that read on it (CSS custom properties the cards use, --v-* so they never meet
the page's own tokens that draw Tuck) and draws a layer behind the content: soft shapes or a small scene
that drift while the card is on screen (CSS animation; slidecast steps it frame by frame). One backdrop is used for
the whole video: title, opening, turn, the window around the walkthrough and the closing card.

    current()           # the one in use: TAXTRACE_VIDEO_BACKDROP, else DEFAULT
    css(), layer()      # its styles and its drawn layer, for a card's page
"""

from __future__ import annotations

import os
from dataclasses import dataclass

ENV = "TAXTRACE_VIDEO_BACKDROP"


@dataclass(frozen=True)
class Backdrop:
    name: str
    label: str  # what the comparison sheet calls it
    dark: bool  # draws Tuck in the page's dark-theme colours
    vars: str  # --v-ink, --v-muted, --v-acc (accent text), --v-pill and --v-pill-ink (labels), --v-em
    background: str
    layer: str = ""  # drawn shapes behind the content
    layer_css: str = ""


def _blob(x: int, y: int, size: int, colour: str, delay: float, drift: str = "a") -> str:
    return (f'<i class="blob drift-{drift}" style="left:{x}px;top:{y}px;width:{size}px;height:{size}px;'
            f'background:{colour};animation-delay:-{delay}s"></i>')


NIGHT = Backdrop(
    "night", "Now: night", True,
    "--v-ink:#e6f4ef; --v-muted:#a9c9be; --v-acc:linear-gradient(90deg,#5eead4,#93c5fd); --v-pill:linear-gradient(135deg,#14b8a6,#6366f1); --v-pill-ink:#fff; --v-em:#5eead4;",
    "radial-gradient(1500px 900px at 88% -10%, rgba(20,184,166,.38) 0%, transparent 60%), radial-gradient(1200px 800px at -10% 110%, rgba(99,102,241,.3) 0%, transparent 55%), #07110e")

SUNRISE = Backdrop(
    "sunrise", "Sunrise: light, soft colour blobs", False,
    "--v-ink:#10302a; --v-muted:#41665c; --v-acc:linear-gradient(90deg,#0d9488,#6366f1); --v-pill:linear-gradient(135deg,#0d9488,#6366f1); --v-pill-ink:#fff; --v-em:#0f766e;",
    "linear-gradient(135deg, #fff4dc 0%, #e3fbf4 45%, #e9ecff 100%)",
    "".join((_blob(-160, -200, 760, "#fdba74", 0), _blob(1260, -260, 820, "#5eead4", 3, "b"),
             _blob(1380, 640, 700, "#a5b4fc", 6), _blob(-120, 700, 640, "#f9a8d4", 9, "b"),
             _blob(760, 820, 420, "#fde68a", 2))),
    ".blob { position: absolute; border-radius: 50%; filter: blur(70px); opacity: .55; }")

LAGOON = Backdrop(
    "lagoon", "Lagoon: rich teal to violet, rings and confetti", True,
    "--v-ink:#ffffff; --v-muted:#d8f3ee; --v-acc:linear-gradient(90deg,#fde68a,#fbcfe8); --v-pill:#ffffff; --v-pill-ink:#0f766e; --v-em:#fde68a;",
    "linear-gradient(135deg, #0f766e 0%, #0e7490 32%, #4338ca 72%, #7e22ce 100%)",
    "".join((_blob(-200, -240, 760, "#2dd4bf", 0), _blob(1300, 600, 820, "#c026d3", 4, "b"),
             '<i class="ring" style="left:1380px;top:-180px;width:640px;height:640px"></i>',
             '<i class="ring" style="left:-220px;top:640px;width:560px;height:560px;animation-delay:-6s"></i>',
             '<i class="ring thin" style="left:1500px;top:-60px;width:400px;height:400px;animation-delay:-3s"></i>',
             "".join(f'<b class="dot" style="left:{x}px;top:{y}px;background:{c};animation-delay:-{d}s"></b>'
                     for x, y, c, d in ((300, 90, "#fde68a", 0), (1620, 470, "#fbcfe8", 1), (860, 1010, "#a7f3d0", 2),
                                        (120, 520, "#bae6fd", 3), (1780, 960, "#fde68a", 4), (1100, 60, "#a7f3d0", 5))),
             '<svg class="wave" viewBox="0 0 1920 220" preserveAspectRatio="none"><path d="M0 120 C320 40 640 200 960 120 '
             'S1600 40 1920 120 V220 H0 Z" fill="rgba(255,255,255,.08)"/><path d="M0 160 C360 90 700 230 1060 150 S1660 '
             '100 1920 170 V220 H0 Z" fill="rgba(255,255,255,.07)"/></svg>')),
    """.blob { position: absolute; border-radius: 50%; filter: blur(80px); opacity: .5; }
.ring { position: absolute; border-radius: 50%; border: 34px solid rgba(255,255,255,.1); animation: spin 40s linear infinite; }
.ring.thin { border-width: 10px; border-style: dashed; }
.dot { position: absolute; width: 22px; height: 22px; border-radius: 6px; opacity: .85; animation: bob 5s ease-in-out infinite; }
.wave { position: absolute; left: 0; bottom: 0; width: 1920px; height: 220px; }
@keyframes spin { to { transform: rotate(360deg); } }
@keyframes bob { 50% { transform: translateY(-26px) rotate(45deg); } }""")


def _study() -> str:
    """Tuck's study, drawn around the edges so the middle stays clear: a window with a drifting cloud at the top right,
    a shelf of folders and acorns at the top left, a floor with a rug, and a plant."""
    spines = "".join(f'<rect x="{60 + i * 46}" y="{118 - h}" width="38" height="{h}" rx="6" fill="{c}"/>'
                     for i, (h, c) in enumerate(((92, "#14b8a6"), (110, "#6366f1"), (84, "#f59e0b"), (100, "#ec4899"),
                                                 (90, "#0ea5e9"))))
    acorns = "".join(f'<g transform="translate({x} 92)"><ellipse cx="0" cy="12" rx="15" ry="17" fill="#b7793f"/>'
                     f'<path d="M-17 4 Q0 -16 17 4 Z" fill="#7a4a22"/></g>' for x in (330, 370))
    shelf = (f'<svg class="shelf" viewBox="0 0 460 150"><rect x="30" y="118" width="400" height="18" rx="6" fill="#c08a52"/>'
             f'{spines}{acorns}</svg>')
    window = ('<svg class="window" viewBox="0 0 420 330"><rect x="0" y="0" width="420" height="330" rx="26" fill="#f8fafc"/>'
              '<rect x="18" y="18" width="384" height="294" rx="16" fill="#bae6fd"/><circle cx="320" cy="90" r="42" fill="#fde68a"/>'
              '<g class="cloud"><ellipse cx="120" cy="120" rx="70" ry="30" fill="#fff"/><ellipse cx="160" cy="100" rx="46" ry="34" fill="#fff"/></g>'
              '<path d="M18 250 Q120 200 220 240 T402 230 V312 H18 Z" fill="#86efac"/>'
              '<rect x="204" y="18" width="12" height="294" fill="#f8fafc"/><rect x="18" y="160" width="384" height="12" fill="#f8fafc"/></svg>')
    plant = ('<svg class="plant" viewBox="0 0 200 300"><path d="M100 200 C60 140 40 90 60 40 C90 90 100 140 100 200 Z" fill="#34d399"/>'
             '<path d="M100 200 C140 130 170 100 160 50 C120 100 104 150 100 200 Z" fill="#10b981"/>'
             '<path d="M100 200 C80 160 30 150 10 120 C60 120 90 160 100 200 Z" fill="#6ee7b7"/>'
             '<path d="M50 200 H150 L136 290 H64 Z" fill="#f97316"/></svg>')
    return (f'<div class="floor"></div><div class="rug"></div>{shelf}{window}{plant}'
            '<i class="spark" style="left:640px;top:80px"></i><i class="spark" style="left:1180px;top:40px;animation-delay:-1.4s"></i>')


STUDY = Backdrop(
    "study", "Tuck's study: a drawn room around the edges", False,
    "--v-ink:#10302a; --v-muted:#41665c; --v-acc:linear-gradient(90deg,#0d9488,#6366f1); --v-pill:linear-gradient(135deg,#0d9488,#6366f1); --v-pill-ink:#fff; --v-em:#0f766e;",
    "linear-gradient(180deg, #e8faf4 0%, #f3f7ff 70%)",
    _study(),
    """.floor { position: absolute; left: 0; right: 0; bottom: 0; height: 150px; background: linear-gradient(#f1d9b5, #e7c79c); }
.rug { position: absolute; left: 560px; width: 800px; bottom: 30px; height: 70px; border-radius: 50%; background: repeating-linear-gradient(90deg, #99f6e4 0 40px, #c7d2fe 40px 80px); opacity: .8; }
.shelf { position: absolute; left: 20px; top: 0; width: 340px; }
.window { position: absolute; right: 36px; top: 40px; width: 250px; filter: drop-shadow(0 16px 30px rgba(16,48,42,.15)); }
.window .cloud { animation: drift 9s ease-in-out infinite alternate; }
.plant { position: absolute; right: 6px; bottom: 20px; width: 120px; transform-origin: 50% 100%; animation: sway 4s ease-in-out infinite; }
.spark { position: absolute; width: 18px; height: 18px; background: #fbbf24; clip-path: polygon(50% 0,62% 38%,100% 50%,62% 62%,50% 100%,38% 62%,0 50%,38% 38%); animation: twinkle 2.8s ease-in-out infinite; }
@keyframes drift { to { transform: translateX(120px); } }
@keyframes sway { 50% { transform: rotate(4deg); } }
@keyframes twinkle { 50% { transform: scale(1.6); opacity: .4; } }""")

BACKDROPS = {b.name: b for b in (NIGHT, SUNRISE, LAGOON, STUDY)}
DEFAULT = "lagoon"  # the user's pick (12/11), over the old near-black "night"

MOTION = """
.bd { position: absolute; inset: 0; overflow: hidden; z-index: -1; pointer-events: none; }  /* above the body's
  background (it paints the canvas), under everything else */
.drift-a { animation: drift-a 14s ease-in-out infinite alternate; }
.drift-b { animation: drift-b 17s ease-in-out infinite alternate; }
@keyframes drift-a { to { transform: translate(90px, 60px) scale(1.12); } }
@keyframes drift-b { to { transform: translate(-80px, 70px) scale(.92); } }
.acc { background: var(--v-acc); -webkit-background-clip: text; background-clip: text; color: transparent; }
"""


def current() -> Backdrop:
    """The backdrop in use: the environment's TAXTRACE_VIDEO_BACKDROP, else DEFAULT."""
    name = os.environ.get(ENV, DEFAULT)
    if name not in BACKDROPS:
        raise SystemExit(f"no such backdrop: {name} (known: {', '.join(BACKDROPS)})")
    return BACKDROPS[name]


def css(backdrop: Backdrop | None = None) -> str:
    b = backdrop or current()
    return f":root {{ {b.vars} }}\nbody {{ background: {b.background}; color: var(--v-ink); }}\n{MOTION}{b.layer_css}"


def layer(backdrop: Backdrop | None = None) -> str:
    b = backdrop or current()
    return f'<div class="bd" aria-hidden="true">{b.layer}</div>' if b.layer else ""
