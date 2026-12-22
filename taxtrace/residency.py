"""The residency check for students on a visa: which federal return fits, from a few answers, with the counting shown.

It follows IRS Publication 519 (U.S. Tax Guide for Aliens), chapter 1, and counts days with the helpers Form 8843 uses
too (f8843.exempt_years, presence.counted), so the check and the form never disagree:

- The substantial presence test: present at least 31 days this year, and at least 183 days over three years counting
  every day of this year, a third of last year's and a sixth of the year before's. Any part of a day is a day.
- Days present as an exempt individual don't count. A student on an F, J, M or Q visa is exempt unless they have been
  exempt as a teacher, trainee or student for any part of more than 5 calendar years; any part of a year is a year.
  Past 5 years a student can still be exempt by showing they don't intend to stay (a statement with Form 8843): the
  check says so and leaves it to the student and a professional.
- Someone on another visa now (F-1 to H-1B, say) was exempt while a student: those years count the same way, less the
  days after the change. J or Q teacher, trainee or researcher time, now or (for a student) in any year since the
  first, goes to a professional: those years follow the 2-of-6 rule.
- An exempt year still counts its days on another visa (H-4 or B-2 before the student status began, a work visa after a
  change), asked year by year. When the first student year's such days, or this year's after a change, aren't given
  and counting them all would decide the test, the answer is a professional's (presence.assess, as Form 8843 counts).
  The last entry's visa and date are asked as Form 8843 asks them (arrival.check): an entry on B-2 or H-4 in an
  exempt year of the test makes that year's days not as a student a required answer, on both.
- Residency under the test starts on the first day present in the year (a resident the year before is one from
  1 January); a resident who leaves, or someone who arrives mid-year and meets the test, is dual-status. Being away
  on 1 January and leaving for good are asked, never assumed No; no day here last year means arriving this year.
- Residency under the test is decided year by year: a resident last year who doesn't meet the test this year is a
  nonresident for the whole year (last year's residency ended by 31 December).
- A green card holder at any time in the year is a resident under the green card test.

It is general information, not a determination, and it says so. It refuses, with its reason, whatever needs a
professional: a dual-status year, a green card gained or given up in the year, the J/Q teacher and trainee rule (2 of
the 6 preceding years), treaty choices, Form 8840 (closer connection), the first-year choice and electing resident
status with a spouse. Nothing is stored: the answers come in and the reasoning goes out.
"""

from __future__ import annotations

from calendar import isleap
from dataclasses import dataclass, field, replace
from fractions import Fraction

from . import arrival, f8843, presence

SOURCE = "https://www.irs.gov/publications/p519"

# The visa answers. "student" covers F-1, J-1, M-1 and Q-1 students and a spouse or child with them (F-2, J-2, M-2).
STUDENT, TEACHER, OTHER = "student", "teacher", "other"
VISAS = (STUDENT, TEACHER, OTHER)
# On another visa now: the exempt status held at any time in the three years the test counts
NEITHER = "neither"
BEFORE = (STUDENT, TEACHER, NEITHER)
GREEN_NO, GREEN_ALL_YEAR, GREEN_IN_YEAR = "no", "all_year", "in_year"
GREEN_CARDS = (GREEN_NO, GREEN_ALL_YEAR, GREEN_IN_YEAR)
TEACHER_ANSWERS = f8843.TEACHER_ANSWERS  # yes, no, unsure
STUDENT_YEARS = 5  # calendar years a student stays exempt (any part of a year is a year)
WEIGHTS = presence.WEIGHTS  # this year, last year, the year before

# The outcomes, each with the plain-English headline the page and the command print
NR, ONLY_8843, NONE, RESIDENT, PRO = "1040nr", "8843_only", "none", "1040", "professional"
HEADLINES = {
    NR: "Probably a nonresident: file Form 1040-NR",
    ONLY_8843: "Probably a nonresident with no US income: file Form 8843 only",
    NONE: "Probably a nonresident with no US income: no federal return looks due",
    RESIDENT: "Probably a resident for tax purposes: file a regular Form 1040",
    PRO: "Dual-status or unclear: see a professional or your school's tax office",
}
NR_8843 = "Probably a nonresident: file Form 1040-NR, with Form 8843"
STUDENT_RESIDENT = ("Likely a resident for tax purposes (a regular Form 1040), unless you can show you don't intend to "
                    "stay: see a professional")

# What this check never decides, shown with every answer
WONT = [
    "Dual-status years (a resident for part of the year): their rules differ line by line.",
    "Tax treaty benefits: whether an article applies to you is for your school's tax office or a professional.",
    "Form 8840, the closer connection exception.",
    "The first-year choice, and electing resident status with a US citizen or resident spouse.",
]
DISCLAIMER = ("General information from IRS Publication 519, not a determination of your status. Check it with your "
              "school's international or tax office before you file.")


class Invalid(ValueError):
    """An answer that can't be right: the page shows it beside the form, the command prints it."""


@dataclass
class Answers:
    year: int  # the tax year being filed
    visa: str = STUDENT
    before: str | None = None  # on another visa now: student, teacher or neither in this year and the two before
    first_year: int | None = None  # the first calendar year in the US on an F, J, M or Q visa (any part of it)
    last_year: int | None = None  # on another visa now: the last calendar year with any part on the student visa
    gap_years: list[int] = field(default_factory=list)  # years since then with no day at all in that status
    days: dict[int, int] = field(default_factory=dict)  # days present: this year and the two before
    changed_status: bool = False  # the visa status changed this year (F-1 to H-1B, say)
    both_student: bool = False  # it changed from one student visa to another (F-1 to J-1), so no day stopped counting
    # each student year's days in the US not as a student (on H-4 or B-2 before the student visa, on a work visa after
    # a change), by year; a year left out is not answered
    not_student: dict[int, int] = field(default_factory=dict)
    # outside the US on 1 January, here (or back) later in the year; None: not answered, asked when it decides
    away_jan1: bool | None = None
    left_for_good: bool | None = None  # left the US for good this year; None: not answered
    # a student: since the first year, any part of a year as a J or Q teacher, trainee or researcher rather than a
    # student ("yes", "no" or "unsure", as on Form 8843); those years follow the 2-of-6 rule
    teacher_before: str = ""
    # the last entry to the US, as Form 8843's line 1a asks it: an entry on B-2 or H-4 means the student status began
    # later, so that year's days not as a student are asked (arrival.check); blank: not given
    entry_visa: str = ""
    entry_date: str = ""  # YYYY-MM-DD
    green_card: str = GREEN_NO
    us_income: bool = True  # wages, a taxable scholarship or a 1042-S; bank interest alone doesn't count

    @classmethod
    def from_json(cls, data: dict) -> Answers:
        def number(key: str) -> int | None:
            value = data.get(key)
            return int(value) if value not in (None, "") else None

        def yes_no(key: str) -> bool | None:
            value = data.get(key)
            return value if isinstance(value, bool) else None

        try:
            a = cls(year=int(data["year"]), visa=str(data.get("visa") or STUDENT), before=data.get("before") or None,
                    first_year=number("first_year"), last_year=number("last_year"),
                    gap_years=sorted({int(y) for y in data.get("gap_years") or []}),
                    days=by_year(data.get("days")), changed_status=data.get("changed_status") is True,
                    both_student=data.get("both_student") is True, not_student=by_year(data.get("not_student")),
                    away_jan1=yes_no("away_jan1"), left_for_good=yes_no("left_for_good"),
                    teacher_before=str(data.get("teacher_before") or ""),
                    entry_visa=str(data.get("entry_visa") or ""), entry_date=str(data.get("entry_date") or ""),
                    green_card=str(data.get("green_card") or GREEN_NO), us_income=data.get("us_income") is not False)
            legacy = number("days_not_exempt")  # an earlier page's one answer, for the last student year
        except (KeyError, TypeError, ValueError) as e:
            raise Invalid("each answer is a whole number or a yes or no") from e
        if legacy is not None:
            a.not_student.setdefault(last_student_year(a), legacy)
        return a


def by_year(answers) -> dict[int, int]:
    """{"2026": "92"} as {2026: 92}, the years left blank left out."""
    return {int(y): int(v) for y, v in (answers or {}).items() if v not in (None, "")}


@dataclass
class Result:
    outcome: str
    headline: str
    steps: list[str]  # the reasoning, line by line
    notes: list[str]  # flags: what to check, what taxtrace won't decide here
    exempt_years: list[int]  # of the three years, the ones whose student days don't count
    counted: dict[int, Fraction]  # each year's weighted days towards the test
    total: Fraction
    meets_test: bool

    def to_json(self) -> dict:
        return {"outcome": self.outcome, "headline": self.headline, "steps": self.steps, "notes": self.notes,
                "exempt_years": self.exempt_years, "counted": {str(y): show(d) for y, d in self.counted.items()},
                "total": show(self.total), "meets_test": self.meets_test, "wont": WONT, "disclaimer": DISCLAIMER,
                "source": SOURCE}


def show(x: Fraction) -> str:
    """A day count as people write it: 120, or 33.3 for a third of 100."""
    return str(int(x)) if x.denominator == 1 else f"{float(x):.1f}"


def years_of(a: Answers) -> list[int]:
    return [a.year, a.year - 1, a.year - 2]


def check(a: Answers) -> None:
    if not 1991 <= a.year <= 2100:
        raise Invalid("the tax year is four digits, such as 2026")
    if a.visa not in VISAS:
        raise Invalid("pick a visa: a student visa, a J or Q teacher or trainee, or another one")
    if a.green_card not in GREEN_CARDS:
        raise Invalid("pick a green card answer")
    try:
        arrival.year_of(a.entry_date)
    except arrival.Problem as e:
        raise Invalid(str(e)) from None
    if a.green_card != GREEN_NO or was_teacher(a):  # decided without the days, which the page doesn't ask for then
        return
    for y in years_of(a):
        d = a.days.get(y)
        if d is None:
            raise Invalid(f"the days you were in the US in {y} are needed (0 if none)")
        if not 0 <= d <= (366 if isleap(y) else 365):
            raise Invalid(f"{y} had {366 if isleap(y) else 365} days: the days in the US can't be more")
    if a.visa == OTHER and a.before not in BEFORE:
        raise Invalid(f"say whether you were on a student visa, or a J or Q teacher or trainee, at any time in "
                      f"{a.year - 2} to {a.year}, before the visa you have now (or neither)")
    if not was_student(a):
        return
    if a.first_year is None:
        raise Invalid("the first year you were in the US on an F, J, M or Q visa is needed")
    if not 1991 <= a.first_year <= a.year:
        raise Invalid(f"the first year on a student visa is a year up to {a.year}")
    if a.visa == OTHER:
        if a.last_year is None:
            raise Invalid("the last year with any part on the student visa is needed")
        if not max(a.first_year, a.year - 2) <= a.last_year <= a.year:
            raise Invalid(f"the last year on the student visa is from {max(a.first_year, a.year - 2)} to {a.year}")
    last = last_student_year(a)
    if any(not a.first_year < y < last for y in a.gap_years):
        raise Invalid("a year away is after the first year and before the last one on a student visa")
    for y, n in a.not_student.items():
        if n < 0:
            raise Invalid("days in the US not as a student are a whole number of 0 or more")
        if y in years_of(a) and n > a.days[y]:
            raise Invalid(f"days in the US not as a student can't be more than the days in the US in {y}")
    if a.teacher_before not in ("", *TEACHER_ANSWERS):
        raise Invalid("the teacher, trainee or researcher answer is yes, no or not sure")
    try:  # the entry's rules are Form 8843's own, so the two ask for the same days
        arrival.check(a.entry_visa, a.entry_date, a.year, exempt_years(a), a.not_student, a.visa == STUDENT)
    except arrival.Problem as e:
        raise Invalid(str(e)) from None
    # a J or Q visa may be a teacher's, trainee's or researcher's in any year, the first too (as Form 8843 asks)
    if (a.first_year < last or arrival.is_jq(a.entry_visa)) and not a.teacher_before:
        since = f"since {a.first_year}" if a.first_year < last else f"in {a.first_year}"
        raise Invalid(f"say whether, {since}, you were in the US as a J or Q teacher, trainee or researcher rather "
                      "than a student (or not sure)")
    if last in exempt_years(a) and a.days[last]:
        _check_change(a, last)


def _check_change(a: Answers, last: int) -> None:
    """After a change of status in an exempt year, the days not as a student decide the test: never assume none. A
    blank after a change on a student visa is left unanswered (presence.assess: see a professional when it decides);
    none at all after a change to a non-student visa can't be right."""
    n = a.not_student.get(last)
    if a.visa == OTHER:
        if n is None or (last == a.year and not n):
            raise Invalid(f"the days you were in the US in {last} not as a student, from the day your status changed, "
                          "are needed: they count towards the test")
    elif a.changed_status and n == 0 and not a.both_student:
        raise Invalid(f"your status changed: the days you were in the US in {last} not as a student are needed, or "
                      "confirm that both visas were student visas (F-1 to J-1, say)")


def changed_this_year(a: Answers) -> bool:
    """The status changed this year, between a student visa and another: the answer given, or an entry this year on
    B-2 or H-4 (whose days before the change aren't a student's), as Form 8843 reads line 1a."""
    entered = arrival.this_year_on_another(a.entry_visa, a.entry_date, a.year)
    return (a.changed_status and not a.both_student) or entered


def was_student(a: Answers) -> bool:
    return a.visa == STUDENT or (a.visa == OTHER and a.before == STUDENT)


def was_teacher(a: Answers) -> bool:
    return a.visa == TEACHER or (a.visa == OTHER and a.before == TEACHER)


def arrived_this_year(a: Answers) -> bool:
    """No day here last year and not every day of this one: not here on 31 December, so (unless the arrival was on
    1 January itself) not on 1 January either. Residency under the test then starts on the first day present."""
    return a.days.get(a.year - 1) == 0 and a.days.get(a.year, 0) < (366 if isleap(a.year) else 365)


def last_student_year(a: Answers) -> int:
    return a.last_year if a.visa == OTHER and a.last_year else a.year


def _form(a: Answers) -> f8843.Answers:
    """The same facts as Form 8843's answers, so its day counting is the one used here."""
    return f8843.Answers(year=a.year, days_present=dict(a.days), not_student=dict(a.not_student),
                         first_exempt_year=a.first_year or 0, gap_years=list(a.gap_years))


def student_years(a: Answers) -> list[int]:
    """Every calendar year, up to the last on a student visa, with any part in that status (the years away left
    out)."""
    return f8843.exempt_years(replace(_form(a), year=last_student_year(a))) if was_student(a) else []


def exempt_years(a: Answers) -> list[int]:
    """Of this year and the two before, the ones inside the first 5 student years: their student days don't count."""
    return [y for y in student_years(a)[:STUDENT_YEARS] if y >= a.year - 2]


def days_counted(a: Answers) -> dict[int, Fraction]:
    """Each year's days towards the substantial presence test, weighted: an exempt year counts only its days not as a
    student (before the student visa, or after a change); every other year counts all its days."""
    return presence.counted(a.year, a.days, exempt_years(a), a.not_student)


def assess(a: Answers) -> presence.Assessment:
    """The test on the answers, counted the way Form 8843 counts it (presence.assess): the first student year's and,
    after a change, this year's unanswered days not as a student are unsure."""
    changed = a.visa == STUDENT and changed_this_year(a)
    return presence.assess(a.year, a.days, exempt_years(a), a.not_student, a.first_year or 0, changed=changed,
                           asked=(last_student_year(a),) if a.visa == OTHER else ())


def unsure_years(a: Answers) -> list[int]:
    """The exempt years whose days not as a student weren't given and may be many."""
    return assess(a).unsure


def _counting_lines(a: Answers, counted: dict[int, Fraction], exempt: list[int]) -> list[str]:
    nth = {y: i + 1 for i, y in enumerate(student_years(a))}
    unsure, lines = unsure_years(a), []
    for y, w in zip(years_of(a), WEIGHTS, strict=True):
        part = "all" if w == 1 else f"1/{w.denominator} of"
        n = a.not_student.get(y)
        if y in exempt and n:
            lines.append(f"{y}: {n} of your {a.days[y]} days were not as a student: {part} {n} = {show(counted[y])}.")
        elif y in exempt:
            why = (" (your days in the US not as a student weren't given)" if y in unsure
                   else " (no days on another visa given, so none)" if n is None else "")
            lines.append(f"{y}: student year {nth[y]} of {STUDENT_YEARS}, exempt, so its days as a student don't "
                         f"count{why}: 0.")
        else:
            lines.append(f"{y}: {part} {a.days[y]} days = {show(counted[y])}.")
    return lines


def _done(outcome: str, steps, notes, exempt, counted, met, headline: str = "") -> Result:
    return Result(outcome, headline or HEADLINES[outcome], steps, notes, exempt, counted,
                  sum(counted.values(), Fraction(0)), met)


def decide(a: Answers) -> Result:
    """Which federal return fits the answers, with the reasoning line by line."""
    check(a)
    steps: list[str] = []
    notes: list[str] = []
    if a.green_card == GREEN_IN_YEAR:
        steps.append("You got or gave up a green card during the year: you were a resident for part of it only, a "
                     "dual-status year.")
        return _done(PRO, steps, notes, [], {}, False)
    if a.green_card == GREEN_ALL_YEAR:
        steps.append("You held a green card all year: you are a resident under the green card test, whatever the days.")
        notes.append("A school's Sprintax or GLACIER code is for nonresidents: those tools won't prepare a resident "
                     "return.")
        return _done(RESIDENT, steps, notes, [], {}, True)
    if was_teacher(a):
        steps.append("A J or Q teacher, trainee or researcher is exempt unless exempt in 2 of the 6 years before this "
                     "one, a different rule from a student's, and this check doesn't count it.")
        return _done(PRO, steps, notes, [], {}, False)
    if was_student(a) and a.teacher_before in ("yes", "unsure"):
        steps.append(f"Since {a.first_year} you were{' perhaps' if a.teacher_before == 'unsure' else ''} in the US as "
                     "a J or Q teacher, trainee or researcher for part of the time. Those years are exempt only if you "
                     "weren't exempt in 2 of the 6 years before each, and exempt ones count towards the 5 student "
                     "years: a different rule from a student's, and this check doesn't count it.")
        return _done(PRO, steps, notes, [], {}, False)

    exempt = exempt_years(a)
    past_five = False
    if was_student(a):
        last, n = last_student_year(a), len(student_years(a))
        over = n > STUDENT_YEARS
        past_five = over and last == a.year
        away = f" (not counting {', '.join(map(str, a.gap_years))}, with no day in that status)" if a.gap_years else ""
        steps.append(f"First year on a student visa: {a.first_year}{away}. {last} is your student year {n}. A "
                     f"student is exempt for {STUDENT_YEARS} calendar years, and any part of a year counts as a whole "
                     "year.")
        steps.append(f"{last} is past the {STUDENT_YEARS} exempt years: every day you were here counts." if over
                     else f"{last} is an exempt year: your days as a student don't count towards the test.")
        if last != a.year:
            steps.append(f"You weren't a student in {a.year}: every day you were here in {a.year} counts.")
    else:
        steps.append("Your visa doesn't make you an exempt individual: every day you were here counts.")

    count = assess(a)
    counted = count.counted
    total = sum(counted.values(), Fraction(0))
    steps.append("The substantial presence test counts all of this year's days, a third of last year's and a sixth of "
                 "the year before's:")
    steps += _counting_lines(a, counted, exempt)
    this_year = counted[a.year]
    met = count.met
    if count.doubt:
        years = " and ".join(map(str, count.unsure))
        why = " and ".join([*([f"{a.first_year} is your first student year"] if a.first_year in count.unsure else []),
                            *(["your status changed this year"] if a.year in count.unsure and a.year != a.first_year
                              else [])])
        steps.append(f"Total {show(total)} with none of {years}'s days on another visa counted. Because {why}, you may "
                     "have had days in the US not as a student (on H-4 or B-2 before the student visa, say), and "
                     "those count: with all of them the total would reach 183. The answer turns on them.")
        notes.append(f"Enter the days of {years} you were in the US not as a student (0 if none), or take your dates "
                     "to your school's tax office or a professional.")
        return _done(PRO, steps, notes, exempt, counted, False)
    if this_year < 31:
        steps.append(f"Total {show(total)}. Only {show(this_year)} counted days this year, under 31, so you don't meet "
                     "the test.")
    else:
        verdict = "183 or more, so you meet" if met else "under 183, so you do not meet"
        steps.append(f"Total {show(total)}: {verdict} the test.")

    last_resident_sure = a.year - 1 not in exempt and a.days[a.year - 1] >= 183

    if met:
        if a.year in exempt:  # met on days not as a student alone, so the year is part student, part not
            steps.append("You were a student for only part of the year, so your residency may cover only part of it: "
                         "probably a dual-status year.")
            return _done(PRO, steps, notes, exempt, counted, met)
        if a.left_for_good:
            steps.append("You meet the test and left the US for good this year: your residency ends on the day you "
                         "left, a dual-status year.")
            return _done(PRO, steps, notes, exempt, counted, met)
        arrived = arrived_this_year(a)
        if (a.away_jan1 or arrived) and not last_resident_sure:
            when = ("You weren't in the US at all last year, so you arrived during this one" if arrived and
                    not a.away_jan1 else "You were away on 1 January")
            steps.append(f"Residency under the test starts on your first day here this year. {when}, and the answers "
                         "don't show you were a resident last year, so this is probably a dual-status year.")
            return _done(PRO, steps, notes, exempt, counted, met)
        if a.left_for_good is None:
            raise Invalid("you meet the test: say whether you left the US for good this year")
        if a.away_jan1 is None and not last_resident_sure:
            raise Invalid("you meet the test: say whether you were outside the US on January 1 (it decides when "
                          "residency starts)")
        steps.append("You meet the test from the start of the year, so you would be a resident for the whole year.")
        if this_year < 183:
            notes.append("With under 183 days this year, the closer connection exception (Form 8840) might apply. "
                         "taxtrace doesn't decide it: ask a professional.")
        if past_five:
            notes.append(f"Past {STUDENT_YEARS} calendar years a student can still leave out their days by showing "
                         "they don't intend to live in the US for good and have kept to their visa's terms: Form 8843 "
                         "line 12 Yes, with a statement attached. Whether yours qualifies is for a professional or "
                         "your school's tax office.")
            notes.append("If you do file as a resident, a school's Sprintax or GLACIER code is for nonresidents and "
                         "won't prepare a resident return.")
            return _done(RESIDENT, steps, notes, exempt, counted, met, STUDENT_RESIDENT)
        return _done(RESIDENT, steps, notes, exempt, counted, met)

    steps.append("You don't meet the test, so you would be a nonresident for the whole year." + (
        " Being a resident last year doesn't carry over: that residency ended by 31 December."
        if last_resident_sure else ""))
    this_not_student = a.not_student.get(a.year) or 0
    if a.year in exempt and this_not_student and (changed_this_year(a) or a.changed_status or a.visa == OTHER):
        notes.append("Your status changed this year: days not on a student visa count, so you may be a resident next "
                     "year.")
    claims = a.year in exempt and a.days[a.year] > this_not_student
    if claims:
        steps.append("You left out days as an exempt student, so you file Form 8843 to say so, even with no income.")
    if a.us_income:
        steps.append("You had US income, so you file Form 1040-NR" + (", with Form 8843 attached." if claims else "."))
        notes.append("Bank interest from a US bank isn't taxable for a nonresident: leave it off the 1040-NR.")
        notes.append("A nonresident can't claim the education credits from a Form 1098-T, file jointly or file as head "
                     "of household.")
        return _done(NR, steps, notes, exempt, counted, met, NR_8843 if claims else "")
    steps.append("With no US income there's no 1040-NR to file" + (": Form 8843 goes on its own." if claims else "."))
    return _done(ONLY_8843 if claims else NONE, steps, notes, exempt, counted, met)
