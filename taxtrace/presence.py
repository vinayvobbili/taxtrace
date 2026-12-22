"""The substantial presence test's day counting, shared by the residency check (residency.py) and Form 8843 (f8843.py)
so the two never disagree (IRS Publication 519, chapter 1; Form 8843's instructions).

The test counts every day of this year, a third of last year's and a sixth of the year before's. A day present as an
exempt individual (a student in one of their first 5 calendar years) doesn't count, but a day in the same year on
another visa does: an H-4 or B-2 stay before the student status began, or H-1B days after a change. So each exempt year
in the window counts only its days not as a student.

Those days can be unknown for the first student year when it is earlier than the tax year: someone who arrived on F-1
in August has none, someone on H-4 until then has months of them. `unsure_years` names such a year, and `bounds`
counts it both ways (none, and every day) so a caller can tell whether the unanswered days could change the answer.
"""

from __future__ import annotations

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
                 asked: tuple[int, ...] = ()) -> list[int]:
    """The first student year, when it is an earlier exempt year in the window whose days not as a student weren't
    given: its days before the student status began may count. `asked` are years whose answer is required elsewhere."""
    y = first_year
    return [y] if y < year and y in exempt and y not in asked and not_student.get(y) is None and y in window(year) \
        else []


def bounds(year: int, days: dict[int, int], exempt: list[int], not_student: dict[int, int | None],
           unsure: list[int]) -> tuple[dict[int, Fraction], dict[int, Fraction]]:
    """The counts with the unsure years' unanswered days taken as none, and as every day of those years."""
    return counted(year, days, exempt, not_student), counted(year, days, exempt, not_student, tuple(unsure))


def could_flip(year: int, low: dict[int, Fraction], high: dict[int, Fraction]) -> bool:
    """Whether the unanswered days decide the test: met with them all counted, not met with none."""
    return meets(year, high) and not meets(year, low)
