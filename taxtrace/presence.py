"""The substantial presence test's day counting, shared by the residency check (residency.py) and Form 8843 (f8843.py)
so the two never disagree (IRS Publication 519, chapter 1; Form 8843's instructions).

The test counts every day of this year, a third of last year's and a sixth of the year before's. A day present as an
exempt individual (a student in one of their first 5 calendar years) doesn't count, but a day in the same year on
another visa does: an H-4 or B-2 stay before the student status began, or H-1B days after a change. So each exempt year
in the window counts only its days not as a student.

Those days can be unknown, and a blank is never read as none where they may be many: in the first student year
(someone who arrived on F-1 in August has none, someone on H-4 or B-2 until then has months of them), and in the tax
year when the status changed in it. `unsure_years` names such years, `bounds` counts them both ways (none, and every
day), and `assess` says whether the unanswered days could change the answer. A year wholly in student status has none,
so a blank there is none.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

WEIGHTS = (Fraction(1), Fraction(1, 3), Fraction(1, 6))  # this year, last year, the year before


def window(year: int) -> list[int]:
    return [year, year - 1, year - 2]


def counted(year: int, days: dict[int, int], exempt: list[int], not_student: dict[int, int | None],
            count_all: tuple[int, ...] = ()) -> dict[int, Fraction]:
    """Each year's days towards the test, weighted: an exempt year counts only its days not as a student (none when
    not answered), a year in `count_all` or not exempt counts every day."""
    out = {}
    for y, w in zip(window(year), WEIGHTS, strict=True):
        n = days[y] if y not in exempt or y in count_all else not_student.get(y) or 0
        out[y] = w * max(n, 0)
    return out


def meets(year: int, by_year: dict[int, Fraction]) -> bool:
    """At least 31 days this year and 183 over the three years, as weighted."""
    return by_year[year] >= 31 and sum(by_year.values(), Fraction(0)) >= 183


def unsure_years(year: int, first_year: int, exempt: list[int], not_student: dict[int, int | None],
                 changed: bool = False, asked: tuple[int, ...] = ()) -> list[int]:
    """The exempt years in the window whose days not as a student weren't given and may be many: the first student
    year (days before the student status began), and the tax year itself when the status changed in it. `asked` are
    years whose answer is required elsewhere."""
    return [y for y in window(year) if y in exempt and y not in asked and not_student.get(y) is None
            and (y == first_year or (y == year and changed))]


def bounds(year: int, days: dict[int, int], exempt: list[int], not_student: dict[int, int | None],
           unsure: list[int]) -> tuple[dict[int, Fraction], dict[int, Fraction]]:
    """The counts with the unsure years' unanswered days taken as none, and as every day of those years."""
    return counted(year, days, exempt, not_student), counted(year, days, exempt, not_student, tuple(unsure))


def could_flip(year: int, low: dict[int, Fraction], high: dict[int, Fraction]) -> bool:
    """Whether the unanswered days decide the test: met with them all counted, not met with none."""
    return meets(year, high) and not meets(year, low)


@dataclass
class Assessment:
    counted: dict[int, Fraction]  # each year's weighted days, an unanswered year's days taken as none
    met: bool  # the test is met on those counts
    unsure: list[int]  # the years whose days not as a student weren't given and may be many
    doubt: bool  # counting those years' days could meet the test: the answer turns on them


def assess(year: int, days: dict[int, int], exempt: list[int], not_student: dict[int, int | None], first_year: int,
           changed: bool = False, asked: tuple[int, ...] = ()) -> Assessment:
    """The one place both the residency check and Form 8843 count the test, on the same facts."""
    unsure = unsure_years(year, first_year, exempt, not_student, changed, asked)
    low, high = bounds(year, days, exempt, not_student, unsure)
    return Assessment(low, meets(year, low), unsure, bool(unsure) and could_flip(year, low, high))
