"""The last entry to the United States, its visa and date (Form 8843's line 1a), read the same way by Form 8843 and the
residency check, so the two never disagree.

An entry on a visa that isn't a student one (B-2, H-4, H-1B) means the student status began later, by a change of
status in the US: the days from that entry to the change aren't a student's, and they count towards the substantial
presence test (IRS Publication 519, chapter 1; Form 8843's instructions, lines 1a, 1b and 4b). So wherever such an
entry falls in an exempt year of the test, that year's days not as a student are asked, never taken as none: this
year's when the entry was this year or has no date, and last year's or the year before's when it was then.
"""

from __future__ import annotations

import re
from datetime import date

LETTERS = ("F", "J", "M", "Q")  # the student visas (a J or Q visa may also be a teacher's, trainee's or researcher's)
VISA_TYPE = re.compile(r"[A-Za-z0-9][A-Za-z0-9 /-]{0,9}")


class Problem(ValueError):
    """An entry answer that can't be right, or a count it makes necessary: each tool raises it as its own Invalid."""


def is_student(visa: str) -> bool:
    return visa.strip()[:1].upper() in LETTERS


def is_jq(visa: str) -> bool:
    """A J or Q visa: a student's, or a teacher's, trainee's or researcher's (the 2-of-6 rule)."""
    return visa.strip()[:1].upper() in ("J", "Q")


def year_of(entry_date: str) -> int | None:
    """The entry date's year (YYYY-MM-DD), None when blank."""
    try:
        return date.fromisoformat(entry_date).year if entry_date else None
    except ValueError:
        raise Problem("the date of entry needs a real date") from None


def on_another_visa(entry_visa: str) -> bool:
    """The entry was on a visa that isn't a student one: the student status began later, in the US."""
    return bool(entry_visa.strip()) and not is_student(entry_visa)


def this_year_on_another(entry_visa: str, entry_date: str, year: int) -> bool:
    """An entry in `year` on another visa: with a student status on 31 December, the status changed in the year."""
    return on_another_visa(entry_visa) and year_of(entry_date) == year


def maybe_this_year(entry_visa: str, entry_date: str, year: int) -> bool:
    """An entry on another visa this year or on a date not given (which may be this year's)."""
    return on_another_visa(entry_visa) and year_of(entry_date) in (None, year)


def check(entry_visa: str, entry_date: str, year: int, exempt: list[int], not_student: dict[int, int],
          student_now: bool) -> None:
    """Raises Problem for an entry that can't be right, or for the days not as a student it makes necessary. `exempt`
    are the test's years whose student days don't count; `student_now` is a student status on 31 December."""
    visa = entry_visa.strip()
    if visa and not VISA_TYPE.fullmatch(visa):
        raise Problem("the visa you entered on is a visa type, such as B-2, H-4 or F-1")
    when = year_of(entry_date)
    if when is not None and when > year:
        raise Problem(f"the date you last entered is after {year}: give the last entry up to December 31 {year}")
    if not on_another_visa(entry_visa):
        return
    entry = visa.upper()
    if when is not None and year - 2 <= when < year and when in exempt and not_student.get(when) is None:
        raise Problem(f"you entered on {entry} in {when}, so some of {when} wasn't as a student: the days of {when} "
                      "you were in the US not as a student are needed (they count towards the test)")
    if year not in exempt or when not in (None, year):
        return
    if when == year and not_student.get(year) == 0:
        raise Problem(f"you entered on {entry} in {year}, so at least the days from that entry to your change of "
                      f"status weren't as a student: the days of {year} not as a student need that count, not 0")
    if student_now and not_student.get(year) is None:
        how = f"in {year}" if when else "and gave no date for that entry"
        raise Problem(f"the days of {year} you were in the US not as a student are needed, because you entered on "
                      f"{entry} {how}: the days from that entry to your change of status count towards the test")
