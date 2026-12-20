"""Designed thumbnails for the videos (site/taxtrace-demo.jpg, site/tutorials/taxtrace-NN-*.jpg) and the link
preview site/og.jpg. Nothing reads ~/TaxData or calls a model; every name and figure is made up (Initech, Globex,
Umbrella; Boulder, CO).

    python scripts/videos/posters.py [--site DIR] [--shots DIR] [--no-og]
    python scripts/videos/posters.py --youtube scripts/videos/out/youtube   # no play button or length

A video's poster is 1280x720, drawn by thumbs.py, with the length read from the mp4 beside it. og.jpg is 1200x630:
a title and a play button on the left, and on the right the whole Entry sheet screen of the real `taxtrace ui` on the
made-up household (never a cropped frame), in a browser window scaled to fit. `--shots DIR` also keeps the plain
screenshot; `--no-og` leaves og.jpg alone, so no demo server is started. publish.py calls `write_all` after it
copies the videos.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import thumbs  # noqa: E402

ROOT = HERE.parent.parent
SHOT_WIDTH = 1900  # the page (in its Full width setting) is laid out this wide, then the whole of it is scaled to fit
OG_SIZE = (1200, 630)

# the file stems under site/ (tutorials live in tutorials/)
POSTERS = [
    "taxtrace-demo",
    "tutorials/taxtrace-01-import",
    "tutorials/taxtrace-02-entry-sheet",
    "tutorials/taxtrace-03-todo-and-moves",
    "tutorials/taxtrace-04-ask-the-chat",
]

CSS = """
* { box-sizing: border-box; }
body { margin: 0; width: 1200px; height: 630px; overflow: hidden; display: flex; align-items: center; gap: 40px;
  padding: 44px; color: #e6f4ef; font: 16px/1.3 -apple-system, "SF Pro Display", "Segoe UI", sans-serif;
  background: radial-gradient(720px 440px at 2% -8%, rgba(20,184,166,.40), transparent 62%),
    radial-gradient(620px 420px at 104% 104%, rgba(245,158,11,.26), transparent 60%), #07110e; }
.l { flex: 0 0 330px; display: flex; flex-direction: column; align-items: flex-start; }
.chip { padding: 6px 16px; border-radius: 999px; font-size: 15px; font-weight: 750; color: #fff;
  background: linear-gradient(135deg, #0f766e, #15803d); margin-bottom: 14px; }
h1 { margin: 0; font-size: 42px; line-height: 1.04; letter-spacing: -.035em; font-weight: 850; text-wrap: balance; }
h1 .g { background: linear-gradient(90deg, #5eead4, #93c5fd); -webkit-background-clip: text; color: transparent; }
.tag { margin: 14px 0 40px; font-size: 17px; color: #8fb0a6; }
.play { display: flex; align-items: center; gap: 16px; font-size: 17px; font-weight: 700; color: #ccfbf1; }
.play i { width: 60px; height: 60px; border-radius: 50%; display: grid; place-items: center;
  background: linear-gradient(135deg, #2dd4bf, #16a34a); box-shadow: 0 0 0 8px rgba(45,212,191,.16),
  0 14px 40px rgba(45,212,191,.5); }
.play i::after { content: ""; margin-left: 7%; border-style: solid; border-width: 11px 0 11px 18px;
  border-color: transparent transparent transparent #052e2a; }
.win { flex: 1; height: 100%; display: flex; align-items: center; justify-content: center; min-width: 0; }
.frame { border-radius: 14px; overflow: hidden; background: #eef5f3; border: 1px solid #2a4a42;
  box-shadow: 0 30px 70px -20px rgba(45,212,191,.5), 0 0 0 6px rgba(45,212,191,.08); display: flex;
  flex-direction: column; max-width: 100%; max-height: 100%; }
.bar { height: 26px; flex: none; background: #14231f; display: flex; align-items: center; gap: 7px;
  padding: 0 14px; } .bar b { width: 10px; height: 10px; border-radius: 50%; background: #3b5a52; }
.bar b:nth-child(1) { background: #fb7185; } .bar b:nth-child(2) { background: #fbbf24; }
.bar b:nth-child(3) { background: #4ade80; }
.frame img { display: block; width: 100%; height: auto; min-height: 0; object-fit: contain; }
"""


def og_page(shot: Path) -> str:
    """The link preview as one page: the screenshot is embedded as a file URL and sized to fit the window area."""
    area_w, area_h = 1200 - 2 * 44 - 330 - 40, 630 - 2 * 44 - 26
    img_w, img_h = image_size(shot)
    scale = min(area_w / img_w, area_h / img_h)
    return (f'<!doctype html><meta charset="utf-8"><style>{CSS}</style>'
            f'<div class="l"><span class="chip">Demo</span><h1>See tax<span class="g">trace</span> work</h1>'
            f'<div class="tag">Every number, traced to its page.</div>'
            f'<div class="play"><i></i><span>Watch, 3 min</span></div></div>'
            f'<div class="win"><div class="frame"><div class="bar"><b></b><b></b><b></b></div>'
            f'<img src="{shot.as_uri()}" style="width:{img_w * scale:.0f}px;height:{img_h * scale:.0f}px"></div></div>')


def image_size(path: Path) -> tuple[int, int]:
    """Width and height of a PNG, from its header."""
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", path
    return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")


def shoot_entry(d, dest: Path) -> Path:
    """The whole Entry sheet of the served demo as a PNG, laid out SHOT_WIDTH wide (device scale 2 for sharpness)."""
    page = d.browser.new_page(viewport={"width": SHOT_WIDTH, "height": 800}, device_scale_factor=2,
                              color_scheme="light")
    try:
        page.goto(d.url)
        page.wait_for_selector("#tab-entry")
        page.evaluate("document.documentElement.dataset.width = 'full'")
        page.evaluate("document.querySelector('.cd-fab').style.visibility = 'hidden'")
        page.click("#tab-entry")
        page.wait_for_selector("#entry-sections .sec")
        page.wait_for_timeout(700)
        dest.parent.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(dest), full_page=True)
    finally:
        page.close()
    return dest


def _jpeg(browser, html: str, work: Path, path: Path, size: tuple[int, int], scale: float = 1) -> Path:
    """`html` laid out at `size`, saved as a JPEG `scale` times that."""
    page = browser.new_page(viewport={"width": size[0], "height": size[1]}, device_scale_factor=scale)
    try:
        source = work / "poster.html"
        source.write_text(html, encoding="utf-8")
        page.goto(source.as_uri())
        page.wait_for_timeout(200)
        path.parent.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(path), type="jpeg", quality=90)
    finally:
        page.close()
    return path


def write_youtube(dest: Path) -> list[Path]:
    """Every video's thumbnail for YouTube (1280x720, no play button or length: it draws its own) into `dest`."""
    import tempfile

    from playwright.sync_api import sync_playwright

    with tempfile.TemporaryDirectory(prefix="taxtrace-poster-") as tmp, sync_playwright() as p:
        browser = p.chromium.launch()
        written = [_jpeg(browser, thumbs.card(Path(stem).name, None), Path(tmp), dest / f"{Path(stem).name}.jpg",
                         thumbs.SIZE, 2 / 3) for stem in POSTERS]
        browser.close()
    return written


def write_all(site: Path = ROOT / "site", shots: Path | None = None, og: bool = True) -> list[Path]:
    """Draw every video's poster into `site` (and, with `og`, the link preview)."""
    import tempfile

    from playwright.sync_api import sync_playwright

    written = []
    with tempfile.TemporaryDirectory(prefix="taxtrace-poster-") as tmp:
        work = Path(tmp)
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for stem in POSTERS:
                html = thumbs.card(Path(stem).name, thumbs.video_length(site / f"{stem}.mp4"))
                written.append(_jpeg(browser, html, work, site / f"{stem}.jpg", thumbs.SIZE, 2 / 3))
            browser.close()
        if og:
            from common import demo_running

            with demo_running() as d:
                shot = shoot_entry(d, (shots or work) / "entry.png")
                written.append(_jpeg(d.browser, og_page(shot), work, site / "og.jpg", OG_SIZE))
    return written


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--site", type=Path, default=ROOT / "site")
    ap.add_argument("--shots", type=Path, help="also keep the plain screenshot here")
    ap.add_argument("--no-og", action="store_true", help="leave the link preview og.jpg alone")
    ap.add_argument("--youtube", type=Path, metavar="DIR",
                    help="only write the YouTube thumbnails (no play button or length) there")
    args = ap.parse_args(argv)
    for path in write_youtube(args.youtube) if args.youtube else write_all(args.site, args.shots, not args.no_og):
        print(path)


if __name__ == "__main__":
    main()
