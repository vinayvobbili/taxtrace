"""Screenshots of every screen of the page on the made-up household: light and dark, at each width setting and narrow.

    python scripts/videos/page_shots.py OUT_DIR [--views home,import,entry,budget,insights] [--themes light,dark]
                                                [--sizes standard,wide,full,narrow] [--whole] [--click SELECTOR]

Builds the demo workspace (demo.py) in a temporary folder, serves `taxtrace ui` on a free port, and writes
VIEW-THEME-SIZE.png for each screen: the Import screen with the household's files chosen, the Budget on its demo data.
Sizes: standard (1440 wide, the Standard setting), wide (1920, Wide), full (2560, Full), narrow (760, Standard).
--whole takes the whole page, not just the window. The scrollbars are drawn, as a person sees them. Nothing reads
~/TaxData or calls a model (common.demo_running).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

SIZES = {"standard": (1440, 900, ""), "wide": (1920, 1080, "wide"), "full": (2560, 1300, "full"),
         "narrow": (760, 1000, "")}
VIEWS = ("home", "import", "entry", "budget", "insights", "settings")
THEMES = ("light", "dark")


def plan(views, themes, sizes) -> list[tuple[str, str, str]]:
    """(view, theme, size) for every picture to take, checked against the known names."""
    for given, known in ((views, VIEWS), (themes, THEMES), (sizes, SIZES)):
        if unknown := [n for n in given if n not in known]:
            raise SystemExit(f"unknown: {', '.join(unknown)} (known: {', '.join(known)})")
    return [(v, t, s) for t in themes for s in sizes for v in views]


def settings_script(theme: str, width_setting: str) -> str:
    """What the page reads from this browser before it starts: the theme, the width, and the Budget's demo data."""
    sets = {"taxtrace-theme": theme, "taxtrace-width": width_setting, "taxtrace-budget-demo": "1"}
    each = " ".join(f"localStorage.setItem({json.dumps(k)}, {json.dumps(v)});" for k, v in sets.items())
    return f"try {{ {each} }} catch {{}}"


def shoot(out: Path, views=VIEWS, themes=THEMES, sizes=tuple(SIZES), whole: bool = False,
          click: str = "") -> list[Path]:
    import common
    import stories

    out.mkdir(parents=True, exist_ok=True)
    wrote: list[Path] = []
    with common.demo_running(scrollbars=True) as run:
        for view, theme, size in plan(views, themes, sizes):
            width, height, setting = SIZES[size]
            context = run.browser.new_context(viewport={"width": width, "height": height}, color_scheme=theme)
            context.add_init_script(settings_script(theme, setting))
            page = context.new_page()
            page.goto(run.url + ("" if view == "home" else f"#{view}"))
            page.wait_for_selector(f"#view-{view} .pagehead", state="visible")
            if view == "import":
                page.set_input_files("#pick-files", [str(p) for p in run.run.incoming])
                page.wait_for_function(f"document.querySelectorAll('#import-results .res').length >= {stories.PICKED}"
                                       " && !document.querySelector('#import-results .spin')", timeout=20_000)
            page.wait_for_selector(".wait", state="detached", timeout=30_000)
            page.wait_for_timeout(900)  # the rise-ins have played
            if click:
                page.locator(click).first.click()
                page.wait_for_timeout(700)
            path = out / f"{view}-{theme}-{size}{'-clicked' if click else ''}.png"
            page.screenshot(path=str(path), full_page=whole)
            wrote.append(path)
            context.close()
    return wrote


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--views", default=",".join(VIEWS))
    ap.add_argument("--themes", default=",".join(THEMES))
    ap.add_argument("--sizes", default=",".join(SIZES))
    ap.add_argument("--whole", action="store_true", help="the whole page, not just the window")
    ap.add_argument("--click", default="", metavar="SELECTOR",
                    help="click the first match first (a dialog, the chat): '.ibtn', '.cd-fab'; names end -clicked")
    args = ap.parse_args(argv)
    split = lambda s: [x for x in s.split(",") if x]  # noqa: E731
    for path in shoot(args.out, split(args.views), split(args.themes), split(args.sizes), args.whole, args.click):
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
