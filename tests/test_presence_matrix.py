"""Every combination of the answers that decide the day count, through both the residency check and Form 8843: line
4b is filled only from days the person entered, the two never give opposite answers, and a form the check sends the
person to never refuses them for good. A made-up student at Initech University in Boulder, CO; every day count and
date is invented.

Two matrices, each for a common and a leap tax year:
- presence: this year's days present given or blank; the visa on 31 December (F-1, or H-1B after a change); a change
  of status dated this year, before it, or none; each year's days not as a student given or blank; the first student
  year; Form 8843 attached to a 1040-NR or not; the J or Q researcher answer; outside the US on 1 January; left for
  good; US income or none.
- entry: line 1a's entry visa (a student one, B-2, H-1B, H-4, J-1 as a student or researcher, another) and date (before
  the test's 3 years, last year, this year, blank) beside the visa on 31 December (F-1, J-1 or H-1B); the change
  note; this year's and the earlier years' days not as a student given or blank; the first student year as year 1 to
  7; a 1040-NR; the researcher answer; the days present (every day, a short stay near the 31 and 183 edges, the
  earlier years blank); US income or none.
"""

from __future__ import annotations

from calendar import isleap
from dataclasses import dataclass, replace
from itertools import product

import pytest
from test_f8843 import STUDENT

from taxtrace import f8843
from taxtrace import residency as r

YEARS = (2026, 2028)  # 2028 is a leap year
TRI = (None, True, False)
STUDENT_VISAS = ("F-1", "J-1")


@dataclass(frozen=True)
class Case:
    year: int
    days: dict  # days present by year; a year left out is blank
    visa: str  # the status on 31 December
    entry_visa: str
    entry: str  # line 1a's date: "before" the test's 3 years, "last" year, "in" the year, or "blank"
    change: str  # line 1b's note: dated "this" year, "before" it, or "none"
    not_student: dict  # days not as a student by year; a year left out is blank
    first: int
    with_nr: bool
    teacher: str
    us_income: bool
    away: bool | None = False
    left: bool | None = False

    @property
    def student_now(self) -> bool:
        return self.visa in STUDENT_VISAS

    @property
    def entered_on_another(self) -> bool:
        return self.entry_visa not in STUDENT_VISAS

    @property
    def changed_this_year(self) -> bool:
        """The facts behind the answers: a note dated this year, or an entry on another visa this year (or on a date
        not given, which may be this year) before a student status on 31 December."""
        if self.change == "this":
            return True
        return self.student_now and self.entered_on_another and not self.entered_earlier and self.change != "before"

    @property
    def entered_earlier(self) -> bool:
        return self.entry in ("before", "last")

    @property
    def contradictory(self) -> bool:
        """Answers no one could truly give: an entry this year on another visa with the change dated before it, or
        (now on H-1B) an entry this year on a student visa after a change dated last year."""
        return self.entry == "in" and self.change == "before" and (self.entered_on_another or not self.student_now)

    @property
    def student_all_year(self) -> bool:
        return self.student_now and not self.changed_this_year and self.first != self.year and (
            not self.entered_on_another or self.entered_earlier)


def days_in(y: int) -> int:
    return 366 if isleap(y) else 365


def full(year: int) -> dict:
    return {y: days_in(y) for y in (year, year - 1, year - 2)}


def student_visa(c: Case) -> str:
    """The student visa held: the one on 31 December, else the one entered on, else an F-1 before a change to H-1B."""
    return c.visa if c.student_now else "F-1" if c.entered_on_another else c.entry_visa


def previous(c: Case) -> str:
    """The status before the change line 1b's note names: on H-1B now, the student visa held before it."""
    if not c.student_now:
        return student_visa(c)
    return c.entry_visa if c.entry_visa != c.visa else "H-4"


def entry_date(c: Case) -> str:
    return {"before": f"{c.year - 3}-08-10", "last": f"{c.year - 1}-03-15", "in": f"{c.year}-01-20",
            "blank": ""}[c.entry]


def presence_cases(year: int):
    """The first matrix: the change of status and the days not as a student, with every residency start answer."""
    ns = {year: 92, year - 1: 300, year - 2: 300}  # a third of last year's or a sixth of the year before's can tip 183
    for (days_blank, visa, change, given, first, with_nr, teacher, away, left, income) in product(
            (False, True), ("F-1", "H-1B"), ("this", "before", "none"), product((False, True), repeat=3),
            (year - 3, year - 2, year), (False, True), ("no", "yes", "unsure"), TRI, TRI, (True, False)):
        days = {y: n for y, n in full(year).items() if not (days_blank and y == year)}
        not_student = {y: ns[y] for y, on in zip(ns, given, strict=True) if on}
        entry_visa = ("H-4" if visa == "F-1" else "F-1") if change != "none" else "F-1"
        yield Case(year, days, visa, entry_visa, "before", change, not_student, first, with_nr, teacher, income, away,
                   left)


def entry_cases(year: int, visa: str):
    """The second matrix: line 1a's entry beside line 1b, the first student year from 1 to 7 and the days present."""
    short = {year: 150, year - 1: 180, year - 2: 90}  # 30 days this year not as a student: under the 31-day minimum
    profiles = {"full": full(year), "short": short, "earlier blank": {year: days_in(year)}}
    for (entry_visa, entry, change, given_now, given_before, n, with_nr, teacher, days, income) in product(
            ("F-1", "J-1", "B-2", "H-1B", "H-4", "O-1"), ("before", "last", "in", "blank"),
            ("this", "before", "none"), (False, True), (False, True), range(1, 8), (False, True),
            ("no", "yes", "unsure"), profiles, (True, False)):
        if entry == "blank" and not with_nr:
            continue  # line 1a's date is needed without a 1040-NR: a blank there is only ever refused
        given = profiles[days]
        not_student = {y: (30 if days == "short" else 92) if y == year else 60
                       for y in (year, year - 1, year - 2) if (given_now if y == year else given_before)}
        yield Case(year, dict(given), visa, entry_visa, entry, change, not_student, year - n + 1, with_nr, teacher,
                   income)


def residency_answers(c: Case) -> r.Answers:
    """The same facts as the residency check asks them: the change box ticked when line 1b dates the change this year,
    and line 1a's entry given as it is (the check reads it by the form's rules)."""
    last = {"this": c.year, "before": c.year - 1, "none": c.year if c.entry == "in" else None}[c.change]
    return r.Answers(year=c.year, visa=r.STUDENT if c.student_now else r.OTHER,
                     before=None if c.student_now else r.STUDENT, first_year=c.first,
                     last_year=None if c.student_now else last, days=dict(c.days),
                     changed_status=c.student_now and c.change == "this",
                     both_student=c.change == "this" and previous(c) in STUDENT_VISAS, not_student=dict(c.not_student),
                     away_jan1=c.away, left_for_good=c.left, teacher_before=c.teacher, us_income=c.us_income,
                     entry_visa=c.entry_visa, entry_date=entry_date(c))


def residency_answer(c: Case):
    try:
        return r.decide(residency_answers(c))
    except r.Invalid:
        return None


def entry_count_missing(c: Case) -> bool:
    """Line 1a's entry on another visa fell in an exempt year of the test (this year's when the date is blank), for a
    student on 31 December, and that year's days not as a student weren't given: both tools must ask for them."""
    if not (c.student_now and c.entered_on_another) or c.entry == "before" or len(c.days) < 3:
        return False
    when = c.year - 1 if c.entry == "last" else c.year
    return when not in c.not_student and when in r.exempt_years(residency_answers(c))


def form_answer(c: Case):
    note = {"this": f"changed 10/01/{c.year} from ", "before": f"changed 10/01/{c.year - 1} from "}.get(c.change)
    answers = {**STUDENT, "year": c.year, "visa": c.visa, "entry_visa": c.entry_visa, "entry_date": entry_date(c),
               "student_visa": student_visa(c),
               "status_note": note + previous(c) if note else "", "with_1040nr": c.with_nr,
               "first_exempt_year": c.first, "teacher_before": c.teacher,
               "days_present": {str(y): n for y, n in c.days.items()},
               "not_student": {str(y): n for y, n in c.not_student.items()}}
    try:
        return f8843.build(f8843.Answers.from_json(answers))
    except f8843.Invalid:
        return None


def sends_to_8843(check) -> bool:
    """The check's answer has the person file Form 8843: on its own, or with the 1040-NR."""
    return check is not None and (check.outcome == r.ONLY_8843 or check.headline == r.NR_8843)


def completed(c: Case) -> Case:
    """The answers a refusal asks for, added the way the facts say: every year's days not as a student, and line 1b's
    note dated this year after a change in it (or in a first student year), else last year."""
    counts = {y: (30 if y == c.year else 60) for y in c.days} | dict(c.not_student)
    change = c.change if c.change != "none" else "this" if c.changed_this_year or c.first == c.year else "before"
    return replace(c, not_student=counts, change=change)


def verify(c: Case, seen: dict) -> None:
    check, form = residency_answer(c), form_answer(c)
    seen[(check is not None, form is not None)] += 1
    if entry_count_missing(c):  # the entry's days are asked by both, never taken as none by either
        assert check is None and form is None, c
    if form is None:
        if sends_to_8843(check) and not c.contradictory:
            # told to file Form 8843, which refuses: only for an answer still to give, never for good
            fixed = completed(c)
            assert form_answer(fixed) is not None or fixed.contradictory or len(fixed.days) < 3, c
        return
    # line 4b from a blank count only for a student all year by their own answers
    assert c.year in c.not_student or c.student_all_year, c
    assert form.excluded in (0, c.days[c.year] - c.not_student.get(c.year, 0)), c
    if not form.over_five:
        assert form.excluded == c.days[c.year] - c.not_student.get(c.year, 0), c
    if check is not None and check.counted:  # a check that sent them to a professional uncounted has no verdict
        assert form.resident == check.meets_test, c
        assert not form.unsure or check.outcome == r.PRO, c


@pytest.fixture
def form_year(request, monkeypatch):
    """Form 8843's year set to the case's, so the leap year runs through the same rules."""
    monkeypatch.setattr(f8843, "FORM_YEAR", request.param)
    return request.param


@pytest.mark.parametrize("form_year", YEARS, indirect=True)
def test_line_4b_comes_only_from_entered_days_and_the_two_tools_never_disagree(form_year):
    seen = dict.fromkeys(product((True, False), repeat=2), 0)
    for c in presence_cases(form_year):
        verify(c, seen)
    assert sum(seen.values()) == 31104 and all(seen.values()), seen


@pytest.mark.parametrize("visa", ("F-1", "J-1", "H-1B"))  # the status on 31 December
@pytest.mark.parametrize("form_year", YEARS, indirect=True)
def test_line_1a_entry_and_the_first_year_never_give_line_4b_from_a_blank(form_year, visa):
    seen = dict.fromkeys(product((True, False), repeat=2), 0)
    for c in entry_cases(form_year, visa):
        verify(c, seen)
    assert sum(seen.values()) == 63504 and seen[True, True] and seen[False, False], seen
