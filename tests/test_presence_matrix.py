"""Every combination of the answers that decide the day count, through both the residency check and Form 8843: line
4b is filled only from days the person entered, and the two never give opposite answers. A made-up student at Initech
University in Boulder, CO; every day count and date is invented.

Varied: this year's days present given or blank; the visa on 31 December (F-1, or H-1B after a change); a change of
status dated this year, before it, or none; each year's days not as a student given or blank; the first student year;
Form 8843 attached to a 1040-NR or not; the J or Q researcher answer; outside the US on 1 January; left for good.
"""

from __future__ import annotations

from itertools import product

from test_f8843 import STUDENT

from taxtrace import f8843
from taxtrace import residency as r

YEAR = 2026
DAYS = {2026: 365, 2025: 365, 2024: 366}
NOT_STUDENT = {2026: 92, 2025: 300, 2024: 300}  # a third of 2025's or a sixth of 2024's can tip the total past 183
PREVIOUS = {"F-1": "H-4", "H-1B": "F-1"}  # the status before the change
CHANGES = {"this": f"changed 10/01/{YEAR} from ", "before": f"changed 10/01/{YEAR - 1} from ", "none": ""}
TRI = (None, True, False)


def cases():
    for (days_blank, visa, change, given, first, with_nr, teacher, away, left) in product(
            (False, True), ("F-1", "H-1B"), CHANGES, product((False, True), repeat=3), (2023, 2024, 2026),
            (False, True), ("no", "yes", "unsure"), TRI, TRI):
        days = {y: n for y, n in DAYS.items() if not (days_blank and y == YEAR)}
        not_student = {y: NOT_STUDENT[y] for y, on in zip(DAYS, given, strict=True) if on}
        yield days, visa, change, not_student, first, with_nr, teacher, away, left


def residency_answer(days, visa, change, not_student, first, teacher, away, left):
    student = visa == "F-1"
    last = None if student else {"this": YEAR, "before": YEAR - 1, "none": None}[change]
    a = r.Answers(year=YEAR, visa=r.STUDENT if student else r.OTHER, before=None if student else r.STUDENT,
                  first_year=first, last_year=last, days=dict(days), changed_status=change == "this",
                  not_student=dict(not_student), away_jan1=away, left_for_good=left, teacher_before=teacher)
    try:
        return r.decide(a)
    except r.Invalid:
        return None


def form_answer(days, visa, change, not_student, first, with_nr, teacher):
    note = CHANGES[change] + PREVIOUS[visa] if CHANGES[change] else ""
    answers = {**STUDENT, "visa": visa, "entry_visa": PREVIOUS[visa] if note else "F-1", "entry_date": "2023-08-10",
               "status_note": note, "with_1040nr": with_nr, "first_exempt_year": first, "teacher_before": teacher,
               "days_present": {str(y): n for y, n in days.items()},
               "not_student": {str(y): n for y, n in not_student.items()}}
    try:
        return f8843.build(f8843.Answers.from_json(answers))
    except f8843.Invalid:
        return None


def test_line_4b_comes_only_from_entered_days_and_the_two_tools_never_disagree():
    seen = {"both answer": 0, "form only": 0, "check only": 0, "both refuse": 0}
    for days, visa, change, not_student, first, with_nr, teacher, away, left in cases():
        check = residency_answer(days, visa, change, not_student, first, teacher, away, left)
        form = form_answer(days, visa, change, not_student, first, with_nr, teacher)
        case = (days, visa, change, not_student, first, with_nr, teacher, away, left)
        seen[{(True, True): "both answer", (False, True): "form only", (True, False): "check only",
              (False, False): "both refuse"}[(check is not None, form is not None)]] += 1
        if form is None:
            assert check is None or check.outcome != r.NR, case  # told to file Form 8843, which then refuses
            continue
        # a student all year by their own answers is the only one whose blank count is none
        all_year = visa == "F-1" and change != "this" and first != YEAR
        assert YEAR in not_student or all_year, case
        assert form.excluded == days[YEAR] - not_student.get(YEAR, 0), case
        if check is not None and check.counted:  # a check that sent them to a professional uncounted has no verdict
            assert form.resident == check.meets_test, case
            assert not form.unsure or check.outcome == r.PRO, case
    assert sum(seen.values()) == 15552 and all(seen.values()), seen
