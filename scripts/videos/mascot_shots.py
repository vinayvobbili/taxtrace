"""Screenshots of Tuck on the made-up household: the loading panel caught mid-load, and each screen's headline.

    python scripts/videos/mascot_shots.py OUT_DIR

Builds the demo workspace (demo.py) in a temporary folder, serves `taxtrace ui` on a free port, holds the Overview's
load (demo.held) so the loading panel stays up, and writes:

  loading-light.png, loading-dark.png   the panel over the skeletons, light and dark, at 1440 wide
  loading-narrow.png                    the same at 900 wide
  head-home.png, head-import.png, head-entry.png, head-budget.png    each screen's headline with its Tuck
  head-home-dark.png                    the Overview's headline, dark

Nothing reads ~/TaxData or calls a model (see common.demo_running). Needs playwright and its Chromium.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import common  # noqa: E402
import demo  # noqa: E402

EXPECTED_S = 18  # what the panel says the last load took, so the bar shows part of the way ("6 / 18 seconds")
SHOWN_AT_S = 6  # the panel is caught this many seconds into the held load
HEAD_CLIP = {"x": 0, "y": 0, "width": 1440, "height": 250}  # the header bar and the headline under it


def _page(browser, scheme: str, width: int = 1440):
    context = browser.new_context(viewport={"width": width, "height": 900}, device_scale_factor=2, color_scheme=scheme)
    context.add_init_script(f"try {{ localStorage.setItem('taxtrace-wait-status', '{EXPECTED_S}'); }} catch {{}}")
    return context, context.new_page()


def shoot(out: Path) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    wrote: list[Path] = []

    def save(page, name: str, clip: dict | None = None) -> None:
        path = out / name
        page.screenshot(path=str(path), clip=clip)
        wrote.append(path)

    with common.demo_running() as run:
        for scheme, width, name in (("light", 1440, "loading-light.png"), ("dark", 1440, "loading-dark.png"),
                                    ("light", 900, "loading-narrow.png")):
            with demo.held("overview"):
                context, page = _page(run.browser, scheme, width)
                page.goto(run.url)
                shown = f"document.querySelector('.wait .secs')?.textContent.startsWith('{SHOWN_AT_S} /')"
                page.wait_for_function(shown, timeout=30_000)
                page.wait_for_timeout(600)  # the tip's change-in has played
                save(page, name)
                context.close()
        for scheme in ("light", "dark"):
            context, page = _page(run.browser, scheme)
            views = ("home", "import", "entry", "budget") if scheme == "light" else ("home",)
            for view in views:
                page.goto(run.url + ("" if view == "home" else f"#{view}"))
                page.wait_for_selector(f"#view-{view} .pagehead .tk", state="visible")
                page.wait_for_selector(".wait", state="detached")
                page.wait_for_timeout(700)  # the headline's rise-in has played
                save(page, f"head-{view}{'-dark' if scheme == 'dark' else ''}.png", HEAD_CLIP)
            context.close()
    return wrote


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0] in ("-h", "--help"):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    for path in shoot(Path(argv[0])):
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
