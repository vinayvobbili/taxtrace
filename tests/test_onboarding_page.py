"""The welcome walk-through in a real browser: it opens by itself in an empty workspace, Skip is remembered across a
reload, and Settings brings it back. Skipped where Playwright or its browser is missing."""

import threading

import pytest

from taxtrace import web


@pytest.fixture
def server(workspace_home):  # an empty workspace
    srv = web.serve(0, open_browser=False, token="t0ken")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv
    srv.shutdown()
    srv.server_close()


def test_first_run_opens_skip_is_kept_and_settings_reopens_it(server):
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except playwright.Error as e:
            pytest.skip(f"no browser: {e}")
        page = browser.new_page()
        page.goto(server.url)
        dialog = page.locator("dialog.welcome[open]")
        dialog.wait_for()
        page.get_by_role("button", name="Skip the tour").click()
        dialog.wait_for(state="detached")
        page.reload()
        page.wait_for_load_state("networkidle")
        assert page.locator("dialog.welcome").count() == 0  # skipped: it does not open again by itself
        page.goto(server.url + "#settings")
        page.get_by_role("button", name="Take the tour").click()
        page.locator("dialog.welcome[open]").wait_for()
        page.get_by_role("button", name="Next").click()
        assert "1040-NR" in page.locator("dialog.welcome").inner_text()  # "who it is for" says what is not covered
        browser.close()
