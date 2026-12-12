"""Screenshots of Tuck's tricks on the made-up household: every pose and prop, every look, his click reactions and his
reactions to the page's events, in light and dark.

    python scripts/videos/tuck_shots.py OUT_DIR

Builds the demo workspace (demo.py) in a temporary folder, serves `taxtrace ui` on a free port and writes, for each of
light and dark:

  poses-THEME.png       every pose (his props: magnifier, calculator, receipts, writing, thinking...) drawn by the page
  looks-THEME.png       every look (happy, joy, giggle, sleepy, worried, think, dizzy, grumpy, surprised...)
  click-N-ACT-THEME.png the Overview's headline Tuck after clicks: his prop first, a trick, then quick clicks (giggle,
                        dizzy, grumpy), with the bubble beside him
  event-refund-THEME.png  Insights on a year with a refund: he hops with coins and says so
  event-imported-THEME.png, event-error-THEME.png   the import and error reactions
  nap-THEME.png         dozing after a quiet spell, and wake-THEME.png as the mouse moves

Nothing reads ~/TaxData or calls a model (see common.demo_running). Needs playwright and its Chromium.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import common  # noqa: E402

POSES = ["hello", "reading", "cheer", "rest", "oops", "folder", "coin", "clipboard", "chart", "magnifier", "calculator",
         "receipts", "writing", "thinking"]
LOOKS = ["happy", "down", "joy", "giggle", "sleepy", "worried", "think", "dizzy", "grumpy", "surprised"]
HEAD_CLIP = {"x": 640, "y": 60, "width": 800, "height": 340}  # the headline's Tuck at the right, room for his bubble
# a sheet of Tucks drawn by the page's own tuckSvg, over everything, with each one's name under it
GALLERY = """([names, look]) => {
  const sheet = document.createElement('div');
  sheet.id = 'tk-gallery';
  sheet.style.cssText = 'position:fixed;inset:0;z-index:99;display:grid;grid-template-columns:repeat(7,1fr);gap:10px;'
    + 'padding:28px;background:var(--bg);align-content:start;font:600 13px system-ui;color:var(--text)';
  for (const n of names) {
    const cell = document.createElement('div');
    cell.style.cssText = 'display:grid;justify-items:center;gap:4px;padding:10px;border:1px solid var(--line);'
      + 'border-radius:14px;background:var(--panel-solid)';
    const art = document.createElement('span');
    art.className = 'tk'; art.style.width = '120px';
    art.innerHTML = look ? tuckSvg(look === 'pose' ? n : 'coin', false, look === 'pose' ? '' : n) : '';
    cell.append(art, n);
    sheet.append(cell);
  }
  document.body.append(sheet);
}"""


def shoot(out: Path) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    wrote: list[Path] = []

    def save(page, name: str, clip: dict | None = None) -> None:
        path = out / name
        page.screenshot(path=str(path), clip=clip)
        wrote.append(path)

    with common.demo_running() as run:
        for scheme in ("light", "dark"):
            context = run.browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2,
                                              color_scheme=scheme)
            page = context.new_page()
            page.goto(run.url)
            page.wait_for_selector("#view-home .tk-head > .tk", state="visible")
            page.wait_for_selector(".wait", state="detached")
            page.wait_for_timeout(800)
            # every pose and every look, drawn by the page
            for kind, names in (("poses", POSES), ("looks", LOOKS)):
                page.evaluate(GALLERY, [names, "pose" if kind == "poses" else "look"])
                page.wait_for_timeout(900)
                save(page, f"{kind}-{scheme}.png", {"x": 0, "y": 0, "width": 1440, "height": 520})
                page.evaluate("document.getElementById('tk-gallery').remove()")
            # clicks: his prop first, then a trick; then quick clicks climb to a giggle, dizzy and grumpy
            head = page.locator("#view-home .tk-head > .tk")
            for i, (clicks, gap) in enumerate(((1, 0), (1, 0), (3, 120), (2, 120), (2, 120))):
                for _ in range(clicks):
                    head.click()
                    page.wait_for_timeout(gap)
                page.wait_for_timeout(500)
                act = head.get_attribute("data-trick") or "none"
                save(page, f"click-{i + 1}-{act}-{scheme}.png", HEAD_CLIP)
                if i < 1:
                    page.wait_for_timeout(1000)  # past the quick-click window
            page.keyboard.press("Escape")
            # the page's events: a refund on Insights (the household's own), then an import and an error
            page.goto(run.url + "#insights")
            page.wait_for_selector("#insights-tiles .stat", state="visible")
            page.wait_for_selector(".tk-say", state="visible", timeout=10_000)
            page.wait_for_timeout(500)
            save(page, f"event-insights-{scheme}.png", HEAD_CLIP)  # the newest year: a refund or a bill
            page.keyboard.press("Escape")
            ins = page.locator("#view-insights .tk-head > .tk")
            for year in page.locator("#insights-year option").evaluate_all("os => os.map(o => o.value)"):
                page.select_option("#insights-year", year)
                page.wait_for_timeout(500)
                if ins.get_attribute("data-shown") == "coin" and page.locator(".tk-say").count():
                    save(page, f"event-refund-{scheme}.png", HEAD_CLIP)
                    page.keyboard.press("Escape")
                    break
            page.goto(run.url + "#import")
            page.wait_for_selector("#view-import .tk-head > .tk", state="visible")
            page.wait_for_timeout(600)
            page.evaluate("tuckReact('imported', document.getElementById('import-cheer'))")
            page.wait_for_timeout(500)
            save(page, f"event-imported-{scheme}.png", HEAD_CLIP)
            page.keyboard.press("Escape")
            page.wait_for_timeout(6200)  # past the reaction's once-a-few-seconds
            page.evaluate("document.getElementById('import-cheer')"
                          ".replaceChildren(oops('A made-up failure, for the picture'))")
            page.wait_for_timeout(700)
            save(page, f"event-error-{scheme}.png", {"x": 0, "y": 160, "width": 1440, "height": 500})
            page.evaluate("document.getElementById('import-cheer').replaceChildren()")
            # a quiet spell: he dozes; the mouse moving wakes him
            page.goto(run.url)
            page.wait_for_selector(".wait", state="detached")
            page.wait_for_timeout(600)
            page.evaluate("tuckState.input = Date.now() - TUCK_NAP_MS - 1000; tuckIdle()")
            page.wait_for_timeout(1200)
            save(page, f"nap-{scheme}.png", HEAD_CLIP)
            page.mouse.move(400, 400)
            page.wait_for_timeout(250)
            save(page, f"wake-{scheme}.png", HEAD_CLIP)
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
