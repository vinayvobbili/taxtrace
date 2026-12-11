# ruff: noqa: E501
"""The cards around the screen recordings: the title card, the warm opening with its drawn pictures, the turn to
taxtrace, and the closing card with the next step. 1920 x 1080, taxtrace's teal look; accent text takes the brand
gradient. Tuck, the page's own mascot, is drawn by the page's own code (static/page/tuck.js and tuck.css, in the dark
theme's colours), so he looks the same here as in the app. Every picture is original and drawn on made-up data.

    python scripts/videos/cards.py OUT_DIR [NAME]   # each card of NAME (default the tour) as a picture, to check by eye
"""

from __future__ import annotations

import html
import re
import sys
from pathlib import Path

from slidecast import Theme

THEME = Theme(accent_gradient="linear-gradient(90deg, #5eead4, #93c5fd)", background="#07110e", body_color="#e6f4ef")
PAGE_PARTS = Path(__file__).resolve().parents[2] / "taxtrace" / "static" / "page"
GRAD = "linear-gradient(135deg, #14b8a6, #6366f1)"

# The two ways to install, as the videos word them: no command on screen; the install guide has those.
WAYS = (("With Claude", "ask Claude Code to “install taxtrace and open it”."),
        ("Without Claude", "follow the install guide on its GitHub page."))

BASE = """
* { box-sizing: border-box; margin: 0; padding: 0; }
body { width: 1920px; height: 1080px; overflow: hidden; color: #e6f4ef; position: relative;
  font-family: -apple-system, "SF Pro Display", "Helvetica Neue", Arial, sans-serif;
  background: radial-gradient(1500px 900px at 88% -10%, rgba(20,184,166,.38) 0%, transparent 60%),
              radial-gradient(1200px 800px at -10% 110%, rgba(99,102,241,.3) 0%, transparent 55%), #07110e; }
.tk { filter: drop-shadow(0 24px 40px rgb(0 0 0 / .45)); }
@keyframes rise { from { opacity: 0; transform: translateY(40px); } to { opacity: 1; transform: none; } }
@keyframes pop { from { opacity: 0; transform: scale(.6) rotate(-6deg); } to { opacity: 1; transform: none; } }
.ln { display: block; white-space: nowrap; }
"""


def tuck_drawing() -> tuple[str, str]:
    """(CSS, script) that draw Tuck in every `[data-tuck]` element: the page's colour tokens (its dark theme), its Tuck
    rules and its tuckSvg function, read from the page's own parts."""
    base = (PAGE_PARTS / "base.css").read_text(encoding="utf-8")
    roots = re.findall(r'^:root(?:\[data-theme="dark"\])? \{.*?^\}', base, re.S | re.M)
    js = (PAGE_PARTS / "tuck.js").read_text(encoding="utf-8")
    drawing = js[js.index("// -- Tuck's drawing"):js.index("// -- end of Tuck's drawing")]
    css = "\n".join(roots) + (PAGE_PARTS / "tuck.css").read_text(encoding="utf-8")
    script = (f"{drawing}\ndocument.querySelectorAll('[data-tuck]')"
              ".forEach(el => { el.innerHTML = tuckSvg(el.dataset.tuck); });")
    return css, script


def tuck(mood: str, size: int) -> str:
    """A place for Tuck in `mood` (hello, cheer, folder, oops, reading...), `size` pixels wide."""
    return f'<span class="tk tk-{mood}" style="width:{size}px" data-tuck="{mood}"></span>'


def _page(css: str, body: str) -> str:
    tuck_css, tuck_script = tuck_drawing()
    head = f'<!doctype html><html data-theme="dark"><head><meta charset="utf-8"><style>{tuck_css}{BASE}{css}</style></head>'
    return f"{head}<body>{body}<script>{tuck_script}</script></body></html>"


def _balanced(left_right: list[tuple[str, str]]) -> tuple[str, str]:
    return min(left_right, key=lambda pair: max(len(pair[0]), len(pair[1])))


def fit_lines(text: str, most: int) -> list[str]:
    """Where a title, subtitle or line breaks: nowhere if it fits in `most` letters; else each sentence gets its own
    line, and a sentence too long for one breaks after a comma or colon, or, with neither, between two words leaving
    at least three on each side. Never inside a word."""
    text = text.strip()
    if len(text) <= most:
        return [text]
    sentences = re.split(r"(?<=[.!?])\s+", text)
    if len(sentences) > 1:
        return [line for sentence in sentences for line in fit_lines(sentence, most)]
    cuts = [(text[:m.start()], text[m.end():]) for m in re.finditer(r"(?<=[,:;])\s+", text)]
    if not cuts:
        words = text.split()
        edge = 3 if len(words) >= 6 else 1
        cuts = [(" ".join(words[:i]), " ".join(words[i:])) for i in range(edge, len(words) - edge + 1)]
    if not cuts:
        return [text]
    return [line for part in _balanced(cuts) for line in fit_lines(part, most)]


def lines(text: str, most: int, accent: bool = False) -> str:
    """`text` as unbreakable lines (fit_lines), so the browser never picks a break of its own."""
    shown = [html.escape(line) for line in fit_lines(text, most)]
    return "".join(f'<span class="ln">{THEME.accent(line) if accent else line}</span>' for line in shown)


# how many letters a line holds on each card, for its type size and width
SUBTITLE_MOST, TAGLINE_MOST, CLOSING_MOST, HOW_MOST = 62, 40, 36, 52
NAME = f'tax{THEME.accent("trace")}'


def title_card(subtitle: str) -> str:
    """The opening card, about 3 s under the opening chime: Tuck waving, the name and what this video is."""
    css = """
    .card { position: absolute; inset: 0 0 90px; display: flex; flex-direction: column; align-items: center;
      justify-content: center; text-align: center; }
    h1 { font-size: 128px; letter-spacing: -.03em; margin-top: 18px; line-height: 1; }
    p { font-size: 46px; margin-top: 30px; color: #a9c9be; line-height: 1.35; }
    .tk { animation: pop .7s cubic-bezier(.2,1.4,.4,1) both; }
    """
    body = f'<div class="card">{tuck("hello", 330)}<h1>{NAME}</h1><p>{lines(subtitle, SUBTITLE_MOST)}</p></div>'
    return _page(css, body)


def opener_scene(pictures: list[tuple[str, str]], delays: list[float]) -> str:
    """The warm opening: the problem drawn in the middle as the voice says it, and a small, worried Tuck in a corner.

    `pictures` are (name in pictures.PICTURES, label); `delays` are when each drops in (seconds, in step with the
    narration; the first is there at once). Animated with CSS only (slidecast steps the animations frame by frame);
    the last frame holds for as long as the narration runs."""
    import pictures as art

    delays = [0.3, *delays[1:]]
    cells = "".join(
        f'<figure class="pic" style="animation-delay:{delays[i]:.2f}s">{art.art(key)}'
        f'<figcaption>{html.escape(label)}</figcaption></figure>' for i, (key, label) in enumerate(pictures))
    width = {1: 820, 2: 700, 3: 560}[len(pictures)]
    css = f"""
    .corner {{ position: absolute; left: 50px; top: 40px; animation: pop .7s .2s cubic-bezier(.2,1.4,.4,1) both; }}
    .row {{ position: absolute; left: 60px; right: 60px; top: 200px; bottom: 40px; display: flex;
      justify-content: center; align-items: center; gap: 40px; }}
    .pic {{ width: {width}px; opacity: 0; text-align: center; animation: rise .8s cubic-bezier(.2,.9,.3,1.1) forwards; }}
    .pic svg {{ width: 100%; height: auto; display: block; filter: drop-shadow(0 20px 36px rgba(0,0,0,.4)); }}
    figcaption {{ display: inline-block; margin-top: 6px; font-size: 56px; font-weight: 750; padding: 8px 40px;
      border-radius: 40px; background: {GRAD}; white-space: nowrap; color: #fff; }}
    """
    return _page(css, f'<div class="corner">{tuck("oops", 170)}</div><div class="row">{cells}</div>')


def turn_card(tagline: str) -> str:
    """The turn from the opening to the product: Tuck with a folder, "Meet taxtrace", then its tagline."""
    css = """
    body { display: flex; align-items: center; justify-content: center; gap: 70px; }
    h1 { font-size: 124px; letter-spacing: -.03em; line-height: 1.05; animation: rise .7s .1s both; }
    p { font-size: 56px; margin-top: 30px; color: #cdebe2; line-height: 1.3; animation: rise .7s .9s both; }
    .meet { font-weight: 300; color: #8fb8ab; margin-right: .06em; }
    .tk { animation: pop .7s cubic-bezier(.2,1.4,.4,1) both; }
    """
    name = f'<span class="meet">Meet</span> {NAME}'  # muted, so the name reads as one word
    return _page(css, f'{tuck("folder", 440)}<div><h1>{name}</h1><p>{lines(tagline, TAGLINE_MOST)}</p></div>')


def closing_card(now: str, upnext: str, ways: tuple[tuple[str, str], ...] = ()) -> str:
    """The closing card: what to do now and which video comes next, Tuck cheering. `ways` are the ways to install
    (name, what to do), lettered A and B under the headline."""
    css = f"""
    body {{ display: flex; align-items: center; justify-content: center; gap: 60px; }}
    h1 {{ font-size: 72px; line-height: 1.16; letter-spacing: -.02em; animation: rise .7s .3s both; }}
    .how {{ margin-top: 34px; font-size: 40px; line-height: 1.4; color: #a9c9be; animation: rise .7s 1s both; }}
    .how b {{ display: block; color: #e6f4ef; }}
    .how p {{ display: flex; gap: 22px; margin-top: 18px; }}
    .how i {{ font-style: normal; font-weight: 800; display: grid; place-items: center; flex: none; width: 60px;
      height: 60px; border-radius: 50%; background: {GRAD}; color: #fff; }}
    .how em {{ font-style: normal; display: block; font-weight: 750; color: #5eead4; }}
    .next {{ display: inline-block; margin-top: 44px; font-size: 52px; font-weight: 750; padding: 16px 44px;
      white-space: nowrap; border-radius: 50px; background: {GRAD}; color: #fff; animation: rise .7s 1.5s both; }}
    .tk {{ animation: pop .7s cubic-bezier(.2,1.4,.4,1) both; }}
    """
    items = "".join(f"<p><i>{letter}</i><span><em>{html.escape(name)}</em>{lines(do, HOW_MOST)}</span></p>"
                    for letter, (name, do) in zip("AB", ways, strict=False))
    more = f'<div class="how"><b>Two ways to install</b>{items}</div>' if ways else ""
    body = (f'{tuck("cheer", 360)}<div class="words"><h1>{lines(now, CLOSING_MOST, accent=True)}</h1>{more}'
            f'<span class="next">{html.escape(upnext)}</span></div>')
    return _page(css, body)


def pages_for(video) -> dict[str, str]:
    """A video's cards by name: the title, the opening, the turn and the closing card."""
    from common import cue_times

    return {"title": title_card(video.subtitle),
            "opener": opener_scene(video.problem_art, cue_times(video.problem_say, video.problem_cues)),
            "turn": turn_card(video.tagline), "closing": closing_card(*video.closing)}


def preview(out: Path, name: str = "taxtrace-demo") -> list[Path]:
    """`name`'s cards as pictures, each once its animation is done, to check them by eye without rendering."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from playwright.sync_api import sync_playwright
    from stories import TOUR
    from tutorials import TUTORIALS

    video = {**TOUR, **TUTORIALS}[name]
    out.mkdir(parents=True, exist_ok=True)
    done = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            for key, content in pages_for(video).items():
                page = browser.new_page(viewport={"width": 1920, "height": 1080})
                page.set_content(content)
                page.wait_for_timeout(9000 if key == "opener" else 2500)
                done.append(out / f"{name}-{key}.png")
                page.screenshot(path=str(done[-1]))
                page.close()
        finally:
            browser.close()
    return done


if __name__ == "__main__":
    for path in preview(Path(sys.argv[1] if len(sys.argv) > 1 else "cards"), *sys.argv[2:3]):
        print(path)
