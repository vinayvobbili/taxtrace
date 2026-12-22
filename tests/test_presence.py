"""The residency check and Form 8843 on the same made-up facts: one day count (presence.assess), so they never disagree.
Each case is a student at Initech University in Boulder, CO; every date and day count is invented."""

from __future__ import annotations

import json

import pytest
from test_f8843 import STUDENT

from taxtrace import cli, f8843
from taxtrace import residency as r

DAYS = {"2026": 365, "2025": 365, "2024": 366}
# (name, the residency check's answers, Form 8843's answers for the same facts)
CASES = {
    # H-4 from 1 January, F-1 from 20 August 2026 without leaving: 231 days on H-4 that count
    "H-4 to F-1": ({"first_year": 2026, "days": DAYS, "changed_status": True},
                   {"first_exempt_year": 2026, "days_present": DAYS, "status_note": "changed 08/20/2026 from H-4"}),
    # 150 days on B-2 early in 2026 and 120 in 2025, then a new F-1 in August: no change of status in the country
    "B-2 then F-1": ({"first_year": 2026, "days": {"2026": 290, "2025": 120, "2024": 0}},
                     {"first_exempt_year": 2026, "days_present": {"2026": 290, "2025": 120, "2024": 0}}),
}


def both(name: str, not_student: dict | None = None):
    """Each side's answer: the residency outcome and whether it meets the test; Form 8843's refusal, or whether it
    counts the person a resident and whether it is unsure."""
    res, form = CASES[name]
    check = r.decide(r.Answers.from_json({"year": 2026, "visa": "student", **res, "not_student": not_student or {},
                                          "away_jan1": False, "left_for_good": False}))
    try:
        built = f8843.build(f8843.Answers.from_json({**STUDENT, **form, "not_student": not_student or {}}))
        return check, (built.resident, built.unsure, built.excluded)
    except f8843.Invalid as e:
        return check, str(e)


@pytest.mark.parametrize("name", list(CASES))
def test_a_blank_days_not_as_a_student_is_never_none(name):
    """Unanswered, the check sends the person to a professional and the form won't fill line 4b; it says what to
    enter."""
    check, form = both(name)
    assert check.outcome == r.PRO and not check.meets_test
    assert isinstance(form, str) and "line 4b needs the days of 2026" in form


@pytest.mark.parametrize(("name", "days", "excluded"), [("H-4 to F-1", 231, 134), ("B-2 then F-1", 150, 140)])
def test_answered_both_count_the_days_and_agree(name, days, excluded):
    """231 + 365/3 + 366/6 and 150 + 120/3 both meet the test while part of the year was a student's: dual-status."""
    check, form = both(name, {"2026": days})
    assert check.meets_test and check.outcome == r.PRO
    assert form == (True, False, excluded)


def test_arriving_on_the_student_visa_is_an_explicit_zero_and_both_say_nonresident():
    check, form = both("B-2 then F-1", {"2026": 0})
    assert check.outcome == r.NR and not check.meets_test and form == (False, False, 290)


def test_the_residency_command_on_the_b2_case(capsys):
    args = ["residency", "--year", "2026", "--first-year", "2026", "--days", "290,120,0"]
    assert cli.main(args) == 0 and capsys.readouterr().out.startswith(r.HEADLINES[r.PRO])
    assert cli.main([*args, "--not-exempt", "150"]) == 0 and capsys.readouterr().out.startswith(r.HEADLINES[r.PRO])


def test_an_f1_student_who_changed_to_h1b_gets_the_form_the_check_sends_them_to(tmp_path, capsys):
    """F-1 from 2023, H-1B from 1 October 2026 (OPT to H-1B): the check says 1040-NR with Form 8843, and the form
    fills with the true 31 December status on line 1b, the F-1 entry on 1a and 365 less 92 H-1B days on 4b."""
    args = ["residency", "--year", "2026", "--visa", "other", "--before", "student", "--first-year", "2023",
            "--last-year", "2026", "--days", "365,365,366", "--not-exempt", "92", "--teacher-before", "no"]
    assert cli.main(args) == 0 and capsys.readouterr().out.startswith(r.HEADLINES[r.NR])
    answers = {**STUDENT, "visa": "H-1B", "entry_visa": "F-1", "entry_date": "2023-08-10", "first_exempt_year": 2023,
               "status_note": "changed 10/01/2026 from F-1", "days_present": DAYS, "not_student": {"2026": 92}}
    path = tmp_path / "answers.json"
    path.write_text(json.dumps(answers))
    assert cli.main(["8843", "check", str(path)]) == 0
    out = capsys.readouterr().out
    assert "line 4b 273" in out and "not a resident under the test" in out
    assert "line 1a: F-1, entered 08/10/2023" in out and "line 1b: H-1B; changed 10/01/2026 from F-1" in out
    with pytest.raises(f8843.Invalid, match="date your status changed"):  # the H-1B status needs line 1b's note
        f8843.build(f8843.Answers.from_json({**answers, "status_note": ""}))


def test_the_residency_checks_status_change_makes_line_4b_ask(capsys):
    """Carried from the residency page, a change this year needs this year's days not as a student, in year 3 too."""
    answers = {**STUDENT, "first_exempt_year": 2024, "days_present": DAYS, "changed_status": True,
               "status_note": "changed 06/01/2026 from F-1"}
    with pytest.raises(f8843.Invalid, match="line 4b needs the days of 2026"):
        f8843.build(f8843.Answers.from_json(answers))
    with pytest.raises(f8843.Invalid, match="date your status changed"):
        f8843.build(f8843.Answers.from_json({**answers, "status_note": ""}))


def test_the_8843_check_command_prints_lines_but_no_names(tmp_path, capsys):
    path = tmp_path / "answers.json"
    path.write_text(json.dumps({**STUDENT, **CASES["H-4 to F-1"][1], "entry_visa": "H-4", "entry_date": "2024-01-05",
                                "visa": "F-1", "tin": "TEST-TIN-01", "not_student": {"2026": 231}}))
    assert cli.main(["8843", "check", str(path)]) == 0
    out = capsys.readouterr().out
    assert "line 4b 134" in out and "a resident under the test" in out
    assert "line 1a: H-4, entered 01/05/2024" in out and "line 1b: F-1; changed 08/20/2026 from H-4" in out
    assert "Sam" not in out and "Initech" not in out and "TEST-TIN" not in out and not list(tmp_path.glob("*.pdf"))
    path.write_text(json.dumps({**STUDENT, **CASES["H-4 to F-1"][1]}))
    assert cli.main(["8843", "check", str(path)]) == 2 and "refused: line 4b needs" in capsys.readouterr().out
