"""The residency page in a real browser, for a person who comes back to it: an earlier version saved its pressed "No"
to "outside the US on January 1" and "left for good" as answers, and they must come back unanswered. A made-up person
on a visa other than a student one, who was really away on January 1. Skipped where Playwright or its browser is
missing."""

import json
import threading

import pytest

from taxtrace import web

OLD = {"year": 2026, "visa": "other", "before": "neither", "green_card": "no", "days": {"2026": 365, "2025": 120,
       "2024": 0}, "gap_years": [], "us_income": True, "last_year": "", "changed_status": False, "both_student": False,
       "away_jan1": False, "left_for_good": False, "not_student": {}}  # no "v": the earlier version's answers


@pytest.fixture
def server(workspace_home):
    srv = web.serve(0, open_browser=False, token="t0ken")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv
    srv.shutdown()
    srv.server_close()


def test_an_earlier_versions_default_no_comes_back_unanswered(server):
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except playwright.Error as e:
            pytest.skip(f"no browser: {e}")
        page = browser.new_page()
        page.goto(server.url)
        page.evaluate("([old]) => { localStorage.setItem('taxtrace-welcome', JSON.stringify({status: 'skipped'}));"
                      " localStorage.setItem('taxtrace-residency-answers', old); }", [json.dumps(OLD)])
        page.goto(server.url + "#residency")
        page.reload()
        away = page.locator(".rs-q", has_text="outside the US on January 1")
        away.wait_for()
        assert away.locator("button[aria-pressed=true]").count() == 0
        result = page.locator("#rs-result")
        result.get_by_text("Still needed").wait_for()  # not "a resident for the whole year"
        away.get_by_role("button", name="Yes").click()
        result.get_by_text("see a professional").wait_for()
        browser.close()
