"""Drive the Insights tab's mock (mocks/insights/index.html) in headless Chromium and screenshot what it shows.

    python scripts/insights_mock_shots.py [OUT_DIR]      (default: /tmp/insights-mock-shots)

Opens the mock as a file, the way it's meant to be opened, and checks it does what the mock promises: every chart
draws, light and dark, at Standard, Wide and a narrow window; the race plays, moves and finishes with a climber named;
hovering the Sankey shows an amount and share; the what-if switch turns the refund into a bill; a ticked move lowers
the total; a card opens large, the arrows step between charts and Esc closes it. Fails (exit 1) on any page error, any
request off this computer, or a check that doesn't hold, and prints each result. Needs playwright
(`uv run --no-project --with playwright python scripts/insights_mock_shots.py`).
"""

import sys
from pathlib import Path

MOCK = Path(__file__).resolve().parent.parent / "mocks" / "insights" / "index.html"
CHARTS = ["sankey", "race", "waterfall", "brackets", "rental", "moves"]
SETTINGS = "localStorage.setItem('taxtrace-theme', '{theme}'); localStorage.setItem('taxtrace-width', '{size}');"
DRAWN = f"document.querySelectorAll('.ix-card .ix-svg').length >= {len(CHARTS)}"
# a card's chart: [its id, the drawing's width and height]
SIZE = """c => { const r = c.querySelector('svg.ix-svg')?.getBoundingClientRect();
  return [c.dataset.id, r ? Math.round(r.width) : 0, r ? Math.round(r.height) : 0]; }"""
BARS_SHOWN = """c => [...c.querySelectorAll('.wbar')]
  .filter(b => b.getBoundingClientRect().height && getComputedStyle(b).opacity > .9).length"""
FINISHED = "document.querySelector('.ix-card[data-id=race] .ix-finish:not([hidden]) b')"


def card(chart: str, inside: str = "") -> str:
    return f".ix-card[data-id={chart}] {inside}".strip()


def run(out: Path) -> list[str]:
    from playwright.sync_api import sync_playwright

    out.mkdir(parents=True, exist_ok=True)
    problems: list[str] = []

    def check(ok: bool, what: str) -> None:
        print(("ok    " if ok else "FAIL  ") + what)
        if not ok:
            problems.append(what)

    with sync_playwright() as p:
        browser = p.chromium.launch()

        def page_at(width: int, height: int, theme: str = "light", size: str = ""):
            ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=2)
            ctx.add_init_script(SETTINGS.format(theme=theme, size=size))
            page = ctx.new_page()
            errors: list[str] = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("console", lambda m: m.type == "error" and errors.append(m.text))
            page.on("request", lambda r: not r.url.startswith(("file:", "data:")) and errors.append(f"net: {r.url}"))
            page.goto(MOCK.as_uri())
            page.wait_for_function(DRAWN, timeout=8000)
            return page, errors

        # light, Standard width: everything draws; the race runs to its finish
        page, errors = page_at(1440, 900)
        page.wait_for_timeout(1500)
        drawn = page.eval_on_selector_all(".ix-card", f"cs => cs.map({SIZE})")
        full = [d for d, *_ in drawn] == CHARTS and all(w > 200 and hh > 150 for _, w, hh in drawn)
        check(full, f"every chart draws, full size: {drawn}")
        page.locator(card("race")).scroll_into_view_if_needed()
        page.wait_for_timeout(2600)
        mid = page.text_content(card("race", ".ix-bigyear"))
        check(mid not in ("2021", ""), f"the race moves on its own (at {mid} after 2.6 s)")
        page.locator(card("race")).screenshot(path=str(out / "race-mid.png"))
        page.wait_for_function(FINISHED, timeout=12000)
        finish = page.inner_text(card("race", ".ix-finish"))
        check("climbed" in finish, f"the race finishes and names a climber: {finish!r}")
        page.locator(card("race")).screenshot(path=str(out / "race-end.png"))
        # drag the years back, then wages in
        page.locator(card("race", ".ix-ticks button"), has_text="2023").click()
        check(page.text_content(card("race", ".ix-bigyear")) == "2023", "a year under the scrubber jumps to it")
        page.locator(".ix-card[data-id=race] .ix-wages").click()
        bars = page.eval_on_selector_all(".ix-card[data-id=race] .rbar", "bs => bs.length")
        check(bars == 10, f"the Wages switch adds wages to the race ({bars} bars)")
        # hover a Sankey band and a box
        page.evaluate("scrollTo(0, 0)")
        band = page.locator(".ix-card[data-id=sankey] .lnk").nth(11)
        band.hover()
        page.wait_for_timeout(250)
        said = page.inner_text(".ix-tip")
        check("$" in said and "%" in said, f"hovering a band says its amount and share: {said!r}")
        page.locator(".ix-card[data-id=sankey]").screenshot(path=str(out / "sankey-hover.png"))
        page.locator(".ix-card[data-id=sankey] .node").nth(9).hover()
        page.wait_for_timeout(250)
        said = page.inner_text(".ix-tip")
        check("Take-home" in said and "%" in said, f"hovering a box says its amount and share: {said!r}")
        page.mouse.move(5, 5)
        # the what-if, and a ticked move
        page.locator(".ix-card[data-id=waterfall] .switch").click()
        verdict = page.inner_text(".ix-card[data-id=waterfall] .ix-verdict")
        check("still to pay" in verdict, f"the what-if turns the refund into a bill: {verdict!r}")
        page.locator(".ix-card[data-id=waterfall] .switch").click()
        page.wait_for_timeout(900)
        shown = page.eval_on_selector(card("waterfall"), f"c => [({SIZE})(c), ({BARS_SHOWN})(c)]")
        check(shown[0][2] > 150 and shown[1] >= 12, f"the waterfall draws again after the what-if: {shown}")
        before = page.inner_text(".ix-card[data-id=moves] .ix-movetotal .n")
        bubble = page.locator(".ix-card[data-id=moves] .bub").first
        bubble.click(force=True)  # the bubbles bob gently, so they're never "stable" to Playwright
        after = page.inner_text(".ix-card[data-id=moves] .ix-movetotal .n")
        check(before != after, f"ticking a move lowers what's on the table: {before} to {after}")
        page.locator(".ix-card[data-id=moves] .bub").first.click(force=True)
        page.wait_for_timeout(400)
        page.screenshot(path=str(out / "light-standard.png"), full_page=True)
        # open large, step, close
        page.locator(".ix-card[data-id=sankey] .ix-open").click()
        page.wait_for_timeout(700)
        check(page.is_visible("dialog.ix-modal[open]"), "a card opens large")
        page.screenshot(path=str(out / "modal-sankey.png"))
        page.keyboard.press("ArrowRight")
        page.wait_for_timeout(3000)
        title = page.inner_text("#ix-m-title")
        stepped = title.startswith("The race") and "2 of 6" in page.inner_text(".ix-count")
        check(stepped, f"the arrow steps to the next chart: {title!r}")
        page.screenshot(path=str(out / "modal-race.png"))
        for n in range(4):
            page.keyboard.press("ArrowRight")
            page.wait_for_timeout(600)
            page.screenshot(path=str(out / f"modal-{CHARTS[2 + n]}.png"))
        page.keyboard.press("Escape")
        page.wait_for_timeout(300)
        check(not page.is_visible("dialog.ix-modal[open]"), "Esc closes the large view")
        check(not errors, f"no page errors or network requests at Standard: {errors}")

        # dark, Wide
        page, errors = page_at(2200, 1300, "dark", "wide")
        page.wait_for_timeout(1500)
        page.screenshot(path=str(out / "dark-wide.png"), full_page=True)
        page.locator(".ix-card[data-id=rental]").click()
        page.wait_for_timeout(700)
        page.screenshot(path=str(out / "dark-modal-rental.png"))
        check(not errors, f"no page errors or network requests in dark at Wide: {errors}")

        # a narrow window, light and dark
        for theme in ("light", "dark"):
            page, errors = page_at(760, 1000, theme)
            page.wait_for_timeout(1500)
            page.screenshot(path=str(out / f"narrow-{theme}.png"), full_page=True)
            spill = page.evaluate("document.documentElement.scrollWidth - innerWidth")
            check(spill <= 0, f"nothing spills sideways at 760px in {theme} ({spill}px)")
            check(not errors, f"no page errors or network requests at 760px in {theme}: {errors}")
        browser.close()
    return problems


if __name__ == "__main__":
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/tmp/insights-mock-shots")
    failed = run(folder)
    print(f"screenshots in {folder}")
    sys.exit(1 if failed else 0)
