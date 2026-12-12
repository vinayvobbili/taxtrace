"""Screenshots of the page part-way through a few steps (clicks, typing, keys) on the made-up household, to look at
a dialog, a toast or a search the plain screen shots (page_shots.py) can't reach.

    python scripts/videos/flow_shots.py OUT_DIR --view home --step 'click:.pagehead .ibtn.info' --step shot:info
        [--themes light,dark] [--sizes standard,wide,full,narrow] [--extra]

Steps run in order: click:SELECTOR (its first match), hover:SELECTOR, fill:SELECTOR=TEXT, press:KEY (a key on the
page, such as ArrowRight or /), scroll:SELECTOR (into view), scrollby:PX (the page, down), wait:MS, and shot:NAME,
which writes NAME-THEME-SIZE.png. --extra adds a long made-up to-do with notes and sub-tasks and a folder of 11
documents to the household first, so the reading window has something to open. --held holds the screen's load so the
steps catch its loading panel; --empty serves an empty workspace instead, for the empty states. A request off this
computer or a script error is printed and the command exits 1. Nothing reads ~/TaxData or calls a model
(common.demo_running).
"""

from __future__ import annotations

import argparse
import contextlib
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from page_shots import SIZES, THEMES, VIEWS, settings_script  # noqa: E402

KINDS = ("click", "hover", "fill", "press", "scroll", "scrollby", "wait", "shot")
EXTRA_TODO = """\
- [ ] **{day}** Ask the Globex Partners office whether the K-1 is late this year. Last year's came in March and the \
estimate on the sheet used last year's figures. 12/1 Wrote to the partnership's investor desk; they said the draft is \
due mid-February. Next: once it lands, run the K-1 reader and compare the passive loss with last year's carryover.
  - the investor desk's address is on last year's cover letter
  - the estimate is in the entry sheet's Partnership section
  - [ ] save the draft to the 2026 folder
  - [x] find last year's K-1
"""


def parse_step(text: str) -> tuple[str, str]:
    """`kind:argument` as (kind, argument), checked against the known kinds."""
    kind, sep, arg = text.partition(":")
    if not sep or kind not in KINDS or not arg:
        raise SystemExit(f"a step is KIND:ARGUMENT, KIND one of {', '.join(KINDS)} (got {text!r})")
    if kind == "fill" and "=" not in arg:
        raise SystemExit(f"fill wants SELECTOR=TEXT (got {text!r})")
    if kind in ("wait", "scrollby") and not arg.isdigit():
        raise SystemExit(f"{kind} wants a whole number (got {text!r})")
    return kind, arg


def add_extra(home: Path) -> None:
    """A long to-do with notes and sub-tasks, and a folder of 11 made-up documents (copies of one of the household's).
    """
    from datetime import date, timedelta

    day = date.today() + timedelta(days=9)
    with open(home / "todo.md", "a", encoding="utf-8") as f:
        f.write(EXTRA_TODO.format(day=f"{day:%a} {day.month}/{day.day}"))
    source = next(p for p in sorted(home.rglob("*.pdf")) if "prior-returns" not in p.parts)
    folder = home / "2025"
    folder.mkdir(exist_ok=True)
    names = ["W-2 Initech", "1099-INT Umbrella Bank", "1099-DIV Umbrella Brokerage", "1098 Hooli Mortgage",
             "K-1 Globex Partners", "1099-B Umbrella Brokerage", "1098-T Boulder College", "Organizer",
             "W-2 Initech corrected", "1099-INT Initech Credit Union", "Charity receipts"]
    for i, name in enumerate(names):
        shutil.copyfile(source, folder / f"2025 {name} {i + 1}.pdf")


def run_steps(page, steps, out: Path, theme: str, size: str) -> list[Path]:
    wrote = []
    for kind, arg in steps:
        if kind == "click":
            page.locator(arg).first.click(force=True)  # force: a floating bubble is never "stable"
            page.wait_for_timeout(500)
        elif kind == "hover":
            page.locator(arg).first.hover(force=True)  # a floating bubble is never "stable"
            page.wait_for_timeout(400)
        elif kind == "fill":
            sel, _, text = arg.partition("=")
            page.locator(sel).first.fill(text)
            page.wait_for_timeout(300)
        elif kind == "press":
            page.keyboard.press(arg)
            page.wait_for_timeout(400)
        elif kind == "scroll":
            page.locator(arg).first.scroll_into_view_if_needed()
            page.wait_for_timeout(300)
        elif kind == "scrollby":
            page.mouse.wheel(0, int(arg))
            page.wait_for_timeout(500)
        elif kind == "wait":
            page.wait_for_timeout(int(arg))
        else:
            path = out / f"{arg}-{theme}-{size}.png"
            page.screenshot(path=str(path))
            wrote.append(path)
    return wrote


def off_site(url: str, home: str) -> bool:
    """A request the page should never make: anything but its own server and inline data."""
    return not url.startswith((home, "data:", "blob:", "about:"))


def shoot(out: Path, view: str, steps, themes=THEMES, sizes=tuple(SIZES), extra: bool = False,
          held: bool = False, empty: bool = False) -> tuple[list[Path], list[str]]:
    """The shots written, and what went wrong on the way: a request off this computer, or a script error."""
    import common
    import demo

    out.mkdir(parents=True, exist_ok=True)
    wrote: list[Path] = []
    problems: list[str] = []
    with common.demo_running(scrollbars=True) as run, tempfile.TemporaryDirectory(prefix="taxtrace-empty-") as bare, \
            contextlib.ExitStack() as stack:
        if extra:
            add_extra(run.home)
        if empty:  # the server reads TAXTRACE_HOME on each load: an empty workspace from here on
            stack.enter_context(demo.workspace_at(Path(bare) / "TaxData"))
        for theme in themes:
            for size in sizes:
                width, height, setting = SIZES[size]
                context = run.browser.new_context(viewport={"width": width, "height": height}, color_scheme=theme)
                context.add_init_script(settings_script(theme, setting))
                page = context.new_page()
                page.on("request", lambda r: off_site(r.url, run.url) and problems.append(f"off-site request: {r.url}"))
                page.on("pageerror", lambda e: problems.append(f"script error: {e}"))
                with demo.held() if held else contextlib.nullcontext() as gate:
                    page.goto(run.url + ("" if view == "home" else f"#{view}"))
                    page.wait_for_selector(f"#view-{view} .pagehead", state="visible")
                    if held:  # the loading panel is up: the steps catch it
                        page.wait_for_selector(f"#view-{view} .wait", state="visible", timeout=10_000)
                    else:
                        page.wait_for_selector(".wait", state="detached", timeout=30_000)
                        page.wait_for_timeout(900)  # the rise-ins have played
                    wrote += run_steps(page, steps, out, theme, size)
                    if gate:
                        gate.set()
                context.close()
    return wrote, problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--view", default="home", choices=VIEWS)
    ap.add_argument("--step", action="append", default=[], type=parse_step, metavar="KIND:ARGUMENT")
    ap.add_argument("--themes", default=",".join(THEMES))
    ap.add_argument("--sizes", default=",".join(SIZES))
    ap.add_argument("--extra", action="store_true", help="add a long to-do and a folder of 11 documents first")
    ap.add_argument("--held", action="store_true", help="hold the screen's load, so the steps catch its loading panel")
    ap.add_argument("--empty", action="store_true", help="serve an empty workspace, for the screens' empty states")
    args = ap.parse_args(argv)
    split = lambda s: [x for x in s.split(",") if x]  # noqa: E731
    if unknown := [n for n in split(args.themes) if n not in THEMES] + [n for n in split(args.sizes) if n not in SIZES]:
        raise SystemExit(f"unknown: {', '.join(unknown)}")
    wrote, problems = shoot(args.out, args.view, args.step, split(args.themes), split(args.sizes), args.extra,
                            args.held, args.empty)
    for path in wrote:
        print(path)
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
