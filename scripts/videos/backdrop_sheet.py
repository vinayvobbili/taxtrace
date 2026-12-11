"""One picture comparing the videos' backdrops on the same card, labelled A, B, C (and the one in use now), to choose.

    python scripts/videos/backdrop_sheet.py OUT.png [--video taxtrace-01-import] [--cards opener]
                                            [--options sunrise,lagoon,study] [--no-now]

Each card is drawn on each backdrop (backdrops.py) once its animations are done. One card: a 2-column grid of large
frames. Several (--cards title,opener,walkthrough,closing): a row per backdrop, a column per card, to see one backdrop
carry the whole video. "walkthrough" is the browser window with the video's first dry-run screenshot in it (run
`build.py --dry NAME` first; without one the window is empty). Pick one, then set backdrops.DEFAULT to it.
"""

from __future__ import annotations

import argparse
import base64
import html
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
CARDS = ("title", "opener", "turn", "walkthrough", "closing")


def walkthrough_html(video_name: str) -> str:
    """The browser window with the video's first dry-run screenshot laid into it, as the render does with a clip."""
    import frame

    shots = sorted((HERE / "out" / "dry" / video_name).glob("*/01.png"))
    x, y, w, h = frame.BOX
    shot = ""
    if shots:
        data = base64.b64encode(shots[0].read_bytes()).decode()
        shot = (f'<img src="data:image/png;base64,{data}" style="position:absolute;left:{x}px;top:{y}px;'
                f'width:{w}px;height:{h}px">')
    return frame.window_html() + shot


def pictures_of(video_name: str, cards: list[str], options: list[str], out: Path) -> dict[str, dict[str, Path]]:
    """{backdrop: {card: png}}: each card drawn on each backdrop, after its animations."""
    import backdrops
    import cards as card_pages
    from playwright.sync_api import sync_playwright
    from stories import TOUR
    from tutorials import TUTORIALS

    video = {**TOUR, **TUTORIALS}[video_name]
    made: dict[str, dict[str, Path]] = {}
    saved = os.environ.get(backdrops.ENV)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            for option in options:
                os.environ[backdrops.ENV] = option
                pages = {**card_pages.pages_for(video), "walkthrough": walkthrough_html(video_name)}
                for card in cards:
                    page = browser.new_page(viewport={"width": 1920, "height": 1080})
                    page.set_content(pages[card])
                    page.wait_for_timeout(9000 if card == "opener" else 2500)
                    path = out / f"{option}-{card}.png"
                    page.screenshot(path=str(path))
                    page.close()
                    made.setdefault(option, {})[card] = path
        finally:
            browser.close()
            if saved is None:
                os.environ.pop(backdrops.ENV, None)
            else:
                os.environ[backdrops.ENV] = saved
    return made


def data_uri(png: Path) -> str:
    """A picture inside the page itself: a page set from a string may not load files."""
    return "data:image/png;base64," + base64.b64encode(png.read_bytes()).decode()


def sheet_html(made: dict[str, dict[str, Path]], cards: list[str], title: str) -> tuple[str, int]:
    """The comparison page and its width: letters A, B, C... for the options, "Now" for the one in use."""
    import backdrops

    one = len(cards) == 1
    cell = 1240 if one else 760
    columns = 2 if one else len(cards)
    letters = iter("ABCDEFG")
    blocks = []
    for option, by_card in made.items():
        tag = "Now" if option == backdrops.DEFAULT else next(letters)
        label = f"<h2><b>{tag}</b> {html.escape(backdrops.BACKDROPS[option].label)}</h2>"
        imgs = "".join(f'<figure><img src="{data_uri(p)}">{"" if one else f"<figcaption>{c}</figcaption>"}</figure>'
                       for c, p in by_card.items())
        blocks.append(f'<section class="{"one" if one else "row"}">{label}<div>{imgs}</div></section>')
    # a section is its pictures (16 px apart) and 18 px of padding a side; sections and the page edge 30 px apart
    section = cell + 36 if one else columns * cell + (columns - 1) * 16 + 36
    width = (2 * section + 90) if one else section + 60
    css = (f"body{{margin:0;padding:30px;width:{width}px;box-sizing:border-box;background:#f4f6f8;"
           "font:24px -apple-system,sans-serif;color:#10302a}"
           f"main{{display:grid;grid-template-columns:repeat({2 if one else 1},1fr);gap:30px}}"
           "section{background:#fff;border-radius:18px;padding:18px;box-shadow:0 6px 20px #0002}"
           "h1{margin:0 0 24px;font-size:40px}h2{margin:0 0 14px;font-size:34px}"
           "h2 b{display:inline-block;min-width:56px;text-align:center;background:#10302a;color:#fff;"
           "border-radius:12px;padding:2px 14px;margin-right:12px}"
           "section div{display:flex;gap:16px}figure{margin:0}"
           f"img{{width:{cell}px;display:block;border-radius:10px}}"
           "figcaption{font-size:22px;margin-top:6px;color:#41665c}")
    return (f'<!doctype html><meta charset="utf-8"><style>{css}</style><h1>{html.escape(title)}</h1>'
            f"<main>{''.join(blocks)}</main>"), width


def main(argv: list[str] | None = None) -> None:
    import backdrops
    from playwright.sync_api import sync_playwright

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", type=Path, help="the comparison picture to write (.png)")
    ap.add_argument("--video", default="taxtrace-01-import")
    ap.add_argument("--cards", default="opener", help=f"comma-separated, from {', '.join(CARDS)}")
    ap.add_argument("--options", default=",".join(n for n in backdrops.BACKDROPS if n != backdrops.DEFAULT))
    ap.add_argument("--no-now", action="store_true", help="leave out the backdrop in use now")
    args = ap.parse_args(argv)
    cards = args.cards.split(",")
    options = args.options.split(",") + ([] if args.no_now else [backdrops.DEFAULT])
    for given, known in ((cards, CARDS), (options, backdrops.BACKDROPS)):
        if unknown := [n for n in given if n not in known]:
            sys.exit(f"unknown: {', '.join(unknown)} (known: {', '.join(known)})")
    with tempfile.TemporaryDirectory(prefix="backdrops-") as tmp:
        made = pictures_of(args.video, cards, list(dict.fromkeys(options)), Path(tmp))
        page_html, width = sheet_html(made, cards, f"{args.video}: {', '.join(cards)} on each backdrop")
        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                page = browser.new_page(viewport={"width": width, "height": 800})
                page.set_content(page_html)
                page.wait_for_load_state("load")
                args.out.parent.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=str(args.out), full_page=True)
            finally:
                browser.close()
    print(args.out)


if __name__ == "__main__":
    main()
