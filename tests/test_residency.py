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

BASE = {"year": 2026, "visa": "student", "first_year": 2024, "days": {"2026": 300, "2025": 300, "2024": 120},
        "teacher_before": "no"}
STAYED = {"away_jan1": False, "left_for_good": False}  # here on 1 January and still here: asked when the test is met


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
    got = decide(first_year=first, days=days, **STAYED)
    assert got.outcome == outcome
    if outcome == r.RESIDENT:
        assert got.counted == {2026: 300, 2025: 0, 2024: 0} and got.meets_test  # 2025 and 2024 were years 5 and 4
        assert "unless you can show you don't intend to stay" in got.headline


def test_the_weighted_sum_counts_prior_years_past_the_fifth():
    got = decide(first_year=2019, days={"2026": 120, "2025": 120, "2024": 120})
    assert got.counted == {2026: 120, 2025: 40, 2024: 20} and got.total == 180 and not got.meets_test
    got = decide(first_year=2019, days={"2026": 123, "2025": 120, "2024": 120}, **STAYED)
    assert got.total == 183 and got.meets_test and got.outcome == r.RESIDENT


def test_fractions_stay_exact_until_shown():
    got = decide(visa="other", before="neither", days={"2026": 100, "2025": 100, "2024": 100}, first_year=None)
    assert got.total == Fraction(100) + Fraction(100, 3) + Fraction(100, 6)
    assert got.to_json()["counted"] == {"2026": "100", "2025": "33.3", "2024": "16.7"}


def test_under_31_days_this_year_never_meets_the_test():
    got = decide(visa="other", before="neither", first_year=None, days={"2026": 30, "2025": 365, "2024": 366})
    assert got.total > 183 and not got.meets_test


def test_a_year_away_is_not_one_of_the_five():
    assert decide(first_year=2021, gap_years=[2023]).outcome == r.NR


def test_status_change_in_an_exempt_year():
    """Days after an F-1 to work-visa change count; under 183 it is a whole nonresident year, over it dual-status."""
    got = decide(changed_status=True, days_not_exempt=100)
    assert got.counted[2026] == 100 and got.outcome == r.NR and any("status changed" in n for n in got.notes)
    assert decide(changed_status=True, days_not_exempt=200).outcome == r.PRO


FULL = {"2026": 365, "2025": 365, "2024": 365}
WORK_VISA = {"visa": "other", "before": "student", "first_year": 2023, "last_year": 2026, "days": FULL}


def test_a_student_who_changed_to_a_work_visa_is_not_a_full_year_resident():
    """F-1 to H-1B on 1 October: 92 days count, the F-1 days don't. Past 183 it is dual-status, never a 1040."""
    got = decide(**WORK_VISA, changed_status=True, days_not_exempt=92)
    assert got.total == 92 and got.outcome == r.NR and "8843" in got.headline
    assert decide(**WORK_VISA, days_not_exempt=200).outcome == r.PRO


def test_a_change_in_an_earlier_year_counts_that_years_days_after_it():
    """F-1 to H-1B on 1 October 2025: 2025's 92 days on the work visa count at a third, 2024's not at all."""
    days = {"2026": 160, "2025": 365, "2024": 366}
    got = decide(**{**WORK_VISA, "last_year": 2025, "days": days}, days_not_exempt=92, **STAYED)
    assert got.counted == {2026: 160, 2025: Fraction(92, 3), 2024: 0} and got.meets_test
    got = decide(**{**WORK_VISA, "last_year": 2025, "days": days}, days_not_exempt=0)
    assert got.total == 160 and got.outcome == r.NR and "8843" not in got.headline


H4_F1_H1B = ["residency", "--year", "2026", "--visa", "other", "--before", "student", "--first-year", "2025",
             "--last-year", "2026", "--days", "365,365,366", "--not-exempt", "92", "--teacher-before", "no"]


def test_days_on_another_visa_before_the_first_student_year_count(capsys):
    """H-4 until 31 August 2025, F-1 from 1 September, H-1B from 1 October 2026. 2025's 243 H-4 days count at a
    third: 92 + 81 + 61 = 234 meets the test. Unasked, the check can't call it a nonresident year."""
    assert cli.main(H4_F1_H1B) == 0
    out = capsys.readouterr().out
    assert out.startswith(r.HEADLINES[r.PRO]) and "turns on them" in out
    assert cli.main([*H4_F1_H1B, "--not-exempt", "2025=243"]) == 0
    out = capsys.readouterr().out
    assert "2025: 243 of your 365 days were not as a student: 1/3 of 243 = 81." in out and "Total 234" in out
    assert not out.startswith(r.NR_8843) and not out.startswith(r.HEADLINES[r.NR])


@pytest.mark.parametrize(("given", "said"), [("-5", "0 or more"), ("2020=50", "isn't one of the three years")])
def test_odd_days_not_as_a_student_are_refused_by_name(given, said, capsys):
    """A negative count, or a year the test doesn't count (which would be left out without a word)."""
    assert cli.main([*H4_F1_H1B[:-4], "--not-exempt", given, "--teacher-before", "no"]) == 2
    assert said in capsys.readouterr().err


@pytest.mark.parametrize("more", [
    {"visa": "other", "first_year": None, "days": FULL, "changed_status": True},  # says nothing of student time
    {**WORK_VISA, "last_year": None}, WORK_VISA, {**WORK_VISA, "days_not_exempt": 0},
    {"changed_status": True, "days_not_exempt": 0},  # a change, and no day counted
])
def test_a_status_change_is_asked_about_never_assumed(more):
    with pytest.raises(r.Invalid):
        decide(**more)
    blank = decide(changed_status=True)  # unanswered after a change, and the days could decide it
    assert blank.outcome == r.PRO and "turns on them" in blank.steps[-1]


def test_one_student_visa_to_another_has_no_days_to_count():
    assert decide(changed_status=True, both_student=True).outcome == r.NR


def test_resident_last_year_who_does_not_meet_the_test_is_a_nonresident():
    """The IRS's own residency examples (M, J-1 to F-1): residency ended on 31 December of the year before."""
    got = decide(first_year=2019, days={"2026": 20, "2025": 300, "2024": 300})
    assert got.outcome == r.NR and any("doesn't carry over" in s for s in got.steps)


def test_a_green_card_answer_needs_no_days():
    assert decide(green_card="all_year", first_year=None, days={}).outcome == r.RESIDENT


@pytest.mark.parametrize("more", [
    {"green_card": "in_year"},  # a green card gained or given up mid-year
    {"visa": "teacher"},  # the 2-of-6 teacher and trainee rule
    {"first_year": 2021, "left_for_good": True},  # a resident who left: residency ends mid-year
    {"first_year": 2021, "away_jan1": True},  # first resident year, arrived after 1 January
    {"visa": "other", "before": "teacher"},  # teacher or trainee time in the three years
])
def test_dual_status_and_out_of_scope_cases_are_refused(more):
    got = decide(**more)
    assert got.outcome == r.PRO and got.headline == r.HEADLINES[r.PRO]


def test_someone_who_arrived_this_year_is_never_a_whole_year_resident(capsys):
    """An H-1B who first arrived in March 2026 (300, 0, 0): residency starts on the arrival day, so dual-status, even
    with "away on 1 January" left blank. Blank where it decides, the answer is asked for, never taken as No."""
    assert cli.main(["residency", "--year", "2026", "--visa", "other", "--before", "neither", "--days", "300,0,0"]) == 0
    assert capsys.readouterr().out.startswith(r.HEADLINES[r.PRO])
    here = {"visa": "other", "before": "neither", "first_year": None, "days": {"2026": 300, "2025": 100, "2024": 0}}
    with pytest.raises(r.Invalid, match="left the US for good"):
        decide(**here)
    with pytest.raises(r.Invalid, match="January 1"):
        decide(**here, left_for_good=False)
    assert decide(**here, **STAYED).outcome == r.RESIDENT


def test_earlier_years_as_a_researcher_go_to_a_professional():
    """F-1 2019 to 2022, away 2023, J-1 researcher 2024 and 2025, F-1 again in 2026: the researcher years follow the
    2-of-6 rule (2024 counts 366/6 = 61, so 100 + 22 + 61 = 183), which this check doesn't count."""
    more = {"first_year": 2019, "gap_years": [2023], "days": {"2026": 100, "2025": 66, "2024": 366}}
    with pytest.raises(r.Invalid, match="teacher, trainee or"):
        decide(**{**more, "teacher_before": ""})
    for answer in ("yes", "unsure"):
        assert decide(**more, teacher_before=answer).outcome == r.PRO


def test_an_entry_on_another_visa_asks_for_its_days_as_form_8843_does(capsys):
    """Review U1's facts on the check: entered on B-2 on 15 January 2026, F-1 by December, no change box ticked. The
    check asks for the B-2 days, as the form does, instead of counting none of them."""
    args = ["residency", "--year", "2026", "--first-year", "2024", "--away", "2025", "--days", "350,0,300",
            "--teacher-before", "no", "--entry-visa", "B-2", "--entry-date", "2026-01-15"]
    assert cli.main(args) == 2
    assert "days of 2026 you were in the US not as a student are needed" in capsys.readouterr().err
    assert cli.main([*args, "--not-exempt", "200"]) == 0
    assert capsys.readouterr().out.startswith(r.HEADLINES[r.PRO])  # part student, part not, and met: dual-status
    with pytest.raises(r.Invalid, match="in 2026, you were in the US as a J or Q"):  # a first-year J-1 researcher?
        decide(first_year=2026, days={"2026": 200, "2025": 0, "2024": 0}, entry_visa="J-1", entry_date="2026-01-10",
               teacher_before="")


def test_resident_last_year_away_on_jan1_stays_a_resident():
    got = decide(first_year=2019, away_jan1=True, left_for_good=False)
    assert got.outcome == r.RESIDENT


def test_green_card_all_year_is_a_resident_and_other_visas_count_every_day():
    assert decide(green_card="all_year").outcome == r.RESIDENT
    days = {"2026": 60, "2025": 0, "2024": 0}
    got = decide(visa="other", before="neither", first_year=None, us_income=False, days=days)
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
    assert cli.main(["residency", "--year", "2026", "--first-year", "2021", "--days", "300,300,120",
                     "--teacher-before", "no", "--no-away-jan1", "--no-left-for-good"]) == 0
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
