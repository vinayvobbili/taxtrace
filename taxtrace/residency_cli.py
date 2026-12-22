"""`taxtrace residency`: which federal return fits a student on a visa (1040-NR, Form 8843 only, a regular 1040, or a
professional), with the counting shown. The same check as the page's Residency tab; nothing is read or saved."""

from __future__ import annotations

import argparse
import sys

from . import residency


def cmd_residency(args: argparse.Namespace) -> int:
    """Applies the substantial presence test and the 5-year student rule (IRS Publication 519) to your answers and says
    which return fits, line by line. General information, not a determination: it refuses dual-status years, treaty
    choices, Form 8840 and resident elections."""
    try:
        days = [int(d) for d in args.days.split(",")]
        if len(days) != 3:
            raise ValueError
    except ValueError:
        print("--days takes three whole numbers: this year, last year, the year before (300,280,120)", file=sys.stderr)
        return 2
    a = residency.Answers(year=args.year, visa=args.visa, before=args.before, first_year=args.first_year,
                          last_year=args.last_year, gap_years=args.away,
                          days=dict(zip([args.year, args.year - 1, args.year - 2], days, strict=True)),
                          changed_status=args.changed_status, both_student=args.both_student,
                          away_jan1=args.away_jan1, left_for_good=args.left_for_good, green_card=args.green_card,
                          teacher_before=args.teacher_before or "", entry_visa=args.entry_visa or "",
                          entry_date=args.entry_date or "", us_income=not args.no_income)
    counted = (args.year, args.year - 1, args.year - 2)
    try:
        for given in args.not_exempt:  # 92 is the last student year's; 2025=243 names the year
            year, _, n = given.rpartition("=")
            a.not_student[int(year) if year else residency.last_student_year(a)] = int(n)
    except ValueError:
        print("--not-exempt takes days (92) or a year and its days (2025=243)", file=sys.stderr)
        return 2
    if outside := sorted(set(a.not_student) - set(counted)):  # it would be left out of the count without a word
        print(f"--not-exempt: {outside[0]} isn't one of the three years the test counts "
              f"({counted[2]} to {counted[0]})", file=sys.stderr)
        return 2
    try:
        r = residency.decide(a)
    except residency.Invalid as e:
        print(f"taxtrace residency: {e}", file=sys.stderr)
        return 2
    print(r.headline)
    print()
    for s in r.steps:
        print(f"  {s}")
    for n in r.notes:
        print(f"  ! {n}")
    print("\nThis check never decides:")
    for w in residency.WONT:
        print(f"  - {w}")
    print(f"\n{residency.DISCLAIMER}\n{residency.SOURCE}")
    return 0


def register(sub) -> None:
    p = sub.add_parser("residency", help="students on a visa: which federal return fits (1040-NR, 8843, 1040), with "
                                         "the day counting shown", description=cmd_residency.__doc__)
    p.add_argument("--year", type=int, required=True, help="the tax year, such as 2026")
    p.add_argument("--visa", choices=residency.VISAS, default=residency.STUDENT,
                   help="student: F-1, J-1, M-1 or Q-1 (or F-2, J-2, M-2 with one); teacher: a J or Q teacher, "
                        "trainee or researcher; other: any other visa now, H-1B say, whatever you had before "
                        "(default: student)")
    p.add_argument("--before", choices=residency.BEFORE,
                   help="with --visa other: what you were at any time in the tax year or the two before it, before "
                        "the visa you have now (student needs --first-year, --last-year and --not-exempt)")
    p.add_argument("--first-year", type=int, help="students: the first calendar year in the US on an F, J, M or Q visa")
    p.add_argument("--last-year", type=int,
                   help="with --before student: the last calendar year with any part on the student visa")
    p.add_argument("--away", type=int, action="append", default=[], metavar="YEAR",
                   help="students: a year since then with no day in that status (repeatable)")
    p.add_argument("--days", required=True, help="days in the US: this year, last year, the year before (300,280,120)")
    p.add_argument("--changed-status", action="store_true", help="your visa status changed this year")
    p.add_argument("--both-student", action="store_true",
                   help="with --changed-status: from one student visa to another (F-1 to J-1)")
    p.add_argument("--not-exempt", action="append", default=[], metavar="[YEAR=]DAYS",
                   help="days in the US not as a student (on H-4 or B-2 before the student visa, or after a change): "
                        "DAYS for this year (or --last-year), YEAR=DAYS for another student year in the three "
                        "(repeatable: --not-exempt 92 --not-exempt 2025=243)")
    p.add_argument("--away-jan1", action=argparse.BooleanOptionalAction,
                   help="you were (or, with --no-away-jan1, weren't) outside the US on 1 January; asked when you meet "
                        "the test")
    p.add_argument("--left-for-good", action=argparse.BooleanOptionalAction,
                   help="you left (or, with --no-left-for-good, didn't leave) the US for good this year; asked when "
                        "you meet the test")
    p.add_argument("--teacher-before", choices=residency.TEACHER_ANSWERS,
                   help="students: since --first-year, any part of a year in the US as a J or Q teacher, trainee or "
                        "researcher rather than a student (asked when the first year is before the last student year)")
    p.add_argument("--entry-visa", metavar="VISA",
                   help="students: the visa you last entered the US on (Form 8843 line 1a), B-2 or H-4 say, if not "
                        "your student visa: that year's days not as a student are then asked")
    p.add_argument("--entry-date", metavar="YYYY-MM-DD", help="students: the date you last entered the US")
    p.add_argument("--green-card", choices=residency.GREEN_CARDS, default=residency.GREEN_NO,
                   help="no, all_year, or in_year (got or gave it up during the year)")
    p.add_argument("--no-income", action="store_true", help="no US income (bank interest alone doesn't count)")
    p.set_defaults(func=cmd_residency)
