"""The residency check from a made-up F-1 student at Initech University, Boulder, CO: the substantial presence
arithmetic, the 5-year student rule's edges and each refusal. Every year and day count is invented."""

from __future__ import annotations

import http.client
import json
import threading
from fractions import Fraction

import pytest

from taxtrace import cli, web
from taxtrace import residency as r

BASE = {"year": 2026, "visa": "student", "first_year": 2024, "days": {"2026": 300, "2025": 300, "2024": 120}}


def decide(**more) -> r.Result:
    return r.decide(r.Answers.from_json({**BASE, **more}))


def test_inside_five_years_with_income_is_1040nr_with_8843():
    got = decide()
    assert got.outcome == r.NR and "8843" in got.headline
    assert got.exempt_years == [2024, 2025, 2026] and got.total == 0 and not got.meets_test


def test_no_income_inside_five_years_is_8843_only():
    assert decide(us_income=False).outcome == r.ONLY_8843


@pytest.mark.parametrize(("first", "outcome"), [(2026, r.NR), (2022, r.NR), (2021, r.RESIDENT)])
def test_first_fifth_and_sixth_student_years(first, outcome):
    """2026 as student year 1 and year 5 stay exempt; year 6 counts every day."""
    days = {"2026": 140, "2025": 0, "2024": 0} if first == 2026 else BASE["days"]  # arrived in August 2026
    got = decide(first_year=first, days=days)
    assert got.outcome == outcome
    if outcome == r.RESIDENT:
        assert got.counted == {2026: 300, 2025: 0, 2024: 0} and got.meets_test  # 2025 and 2024 were years 5 and 4
        assert "unless you can show you don't intend to stay" in got.headline


def test_the_weighted_sum_counts_prior_years_past_the_fifth():
    got = decide(first_year=2019, days={"2026": 120, "2025": 120, "2024": 120})
    assert got.counted == {2026: 120, 2025: 40, 2024: 20} and got.total == 180 and not got.meets_test
    got = decide(first_year=2019, days={"2026": 123, "2025": 120, "2024": 120})
    assert got.total == 183 and got.meets_test and got.outcome == r.RESIDENT


def test_fractions_stay_exact_until_shown():
    got = decide(visa="other", days={"2026": 100, "2025": 100, "2024": 100}, first_year=None)
    assert got.total == Fraction(100) + Fraction(100, 3) + Fraction(100, 6)
    assert got.to_json()["counted"] == {"2026": "100", "2025": "33.3", "2024": "16.7"}


def test_under_31_days_this_year_never_meets_the_test():
    got = decide(visa="other", first_year=None, days={"2026": 30, "2025": 365, "2024": 366})
    assert got.total > 183 and not got.meets_test


def test_a_year_away_is_not_one_of_the_five():
    assert decide(first_year=2021, gap_years=[2023]).outcome == r.NR


def test_status_change_in_an_exempt_year():
    """Days after an F-1 to work-visa change count; under 183 it is a whole nonresident year, over it dual-status."""
    got = decide(changed_status=True, days_not_exempt=100)
    assert got.counted[2026] == 100 and got.outcome == r.NR and any("status changed" in n for n in got.notes)
    assert decide(changed_status=True, days_not_exempt=200).outcome == r.PRO


@pytest.mark.parametrize("more", [
    {"green_card": "in_year"},  # a green card gained or given up mid-year
    {"visa": "teacher"},  # the 2-of-6 teacher and trainee rule
    {"first_year": 2021, "left_for_good": True},  # a resident who left: residency ends mid-year
    {"first_year": 2021, "away_jan1": True},  # first resident year, arrived after 1 January
    {"first_year": 2019, "days": {"2026": 20, "2025": 300, "2024": 300}},  # resident last year, not this year
])
def test_dual_status_and_out_of_scope_cases_are_refused(more):
    got = decide(**more)
    assert got.outcome == r.PRO and got.headline == r.HEADLINES[r.PRO]


def test_resident_last_year_away_on_jan1_stays_a_resident():
    got = decide(first_year=2019, away_jan1=True)
    assert got.outcome == r.RESIDENT


def test_green_card_all_year_is_a_resident_and_other_visas_count_every_day():
    assert decide(green_card="all_year").outcome == r.RESIDENT
    got = decide(visa="other", first_year=None, us_income=False, days={"2026": 60, "2025": 0, "2024": 0})
    assert got.outcome == r.NONE


def test_every_answer_lists_what_it_wont_decide():
    out = decide().to_json()
    assert len(out["wont"]) == 4 and "not a determination" in out["disclaimer"]


def test_the_page_api_wants_its_token_and_names_a_missing_answer(server):
    assert call(server, BASE, token="wrong")[0] == 403
    status, data = call(server, BASE)
    assert status == 200 and data["outcome"] == r.NR and data["counted"] == {"2026": "0", "2025": "0", "2024": "0"}
    status, data = call(server, {**BASE, "days": {"2026": 300}})
    assert status == 400 and "2025" in data["error"]


def test_the_command_prints_the_reasoning(capsys):
    assert cli.main(["residency", "--year", "2026", "--first-year", "2021", "--days", "300,300,120"]) == 0
    out = capsys.readouterr().out
    assert out.startswith(r.STUDENT_RESIDENT) and "2026: all 300 days = 300." in out and "never decides" in out


@pytest.fixture
def server():
    srv = web.serve(0, open_browser=False, token="t0ken")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv
    srv.shutdown()
    srv.server_close()


def call(srv, body, token="t0ken"):
    port = srv.server_address[1]
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    conn.request("POST", "/api/residency", json.dumps(body),
                 {"Host": f"{web.APP_HOST}:{port}", "X-Taxtrace-Token": token, "Content-Type": "application/json"})
    resp = conn.getresponse()
    return resp.status, json.loads(resp.read())


@pytest.mark.parametrize("more", [
    {"days": {"2026": 367, "2025": 0, "2024": 0}}, {"days": {"2026": 10}}, {"first_year": 2027},
    {"first_year": None}, {"days_not_exempt": 400}, {"visa": "h1b"}, {"gap_years": [2026]},
])
def test_impossible_answers_are_refused(more):
    with pytest.raises(r.Invalid):
        decide(**more)
