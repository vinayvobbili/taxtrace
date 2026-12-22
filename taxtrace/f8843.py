"""Form 8843 for an F-1 or J-1 student: the questionnaire's answers, the checks on them, and which form field gets what.

taxtrace files nothing. The answers become a filled copy of the IRS's own 2026 Form 8843 (f8843_form.py) that the
person prints, signs and mails themselves. Everything happens on this computer: the passport number and the taxpayer
ID, if the person gives them, go onto the PDF and are never saved, logged or put in a message.

What it covers: a student (Parts I and III), under an F, J, M or Q visa. Teachers, trainees (Part II), athletes (IV)
and a medical condition (V) are not asked for; the form's own instructions say which parts those need.

The days-present reasoning follows the form's instructions: the substantial presence test counts every day of this year,
a third of last year's and a sixth of the year before's, and a student does not count the days present as an exempt
individual, for at most 5 calendar years. Days in a student year on another visa (H-4 or B-2 before the student status
began, H-1B after a change) count: they are asked year by year, with the residency check's own counting
(presence.assess). This year's are required when it is the first student year or the status changed in it, since line
4b is the days present less them: a blank there is never read as none.

Line 1a is the visa of the most recent entry (a B-2 or H-4 before a change in the country), line 1b the status on
31 December with the date of any change and the status before it, as the form's instructions ask. That status need
not be a student one (an F-1 student who changed to H-1B in October files Form 8843 for the student part): the F, J, M
or Q letter is checked on the student visa, never by making the person write a status they no longer hold.

Only the form's own year is filled: its lines name the years (4a's three, line 11's six), so another year's answers
would land in the wrong boxes. The answers are not written by this module; the page keeps them, but for the passport
number and taxpayer ID, in the browser's own storage.
"""

from __future__ import annotations

import re
from calendar import isleap
from dataclasses import dataclass, field
from datetime import date, timedelta
from fractions import Fraction

from . import f8843_form, presence

FORM_YEAR = 2026  # the latest Form 8843 on irs.gov: "Created 5/11/26"
SOURCE = "https://www.irs.gov/pub/irs-pdf/f8843.pdf"
MAIL_TO = "Department of the Treasury, Internal Revenue Service Center, Austin, TX 73301-0215"
LETTERS = ("F", "J", "M", "Q")
TEACHER_ANSWERS = ("yes", "no", "unsure")
WITH_1040NR = "Information provided on Form 1040-NR"  # line 1a's words, as the instructions give them
PRIOR_YEARS = range(2020, 2026)  # lines 11 asks for the six years before the form's year
P1 = "topmostSubform[0].Page1[0]."

# Each question's field, by the line of the form it fills (checked against the form's own boxes: tests/test_f8843.py)
LINE = {
    "first": "f1_4[0]", "last": "f1_5[0]", "tin": "f1_6[0]", "abroad": "f1_7[0]", "us_address": "f1_8[0]",
    "1a": "f1_9[0]", "1b": "f1_10[0]", "2": "f1_11[0]", "3a": "f1_12[0]", "3b": "f1_13[0]",
    "4a_cur": "f1_14[0]", "4a_prev": "f1_15[0]", "4a_prev2": "f1_16[0]", "4b": "f1_17[0]",
    "9": "f1_26[0]", "10": "f1_27[0]", "14": "f1_34[0]",
}
LINE11 = {2020: "f1_28[0]", 2021: "f1_29[0]", 2022: "f1_30[0]", 2023: "f1_31[0]", 2024: "f1_32[0]", 2025: "f1_33[0]"}
YES_NO = {12: ("c1_2[0]", "c1_2[1]"), 13: ("c1_3[0]", "c1_3[1]")}  # the form's two boxes: Yes, No


class Invalid(ValueError):
    """An answer that can't be right; the message says which one, never what was typed."""


@dataclass
class Answers:
    first_name: str = ""
    last_name: str = ""
    visa: str = "F-1"  # the status on the last day of the year (line 1b), as on the I-94: H-1B after a change
    entry_visa: str = ""  # the visa type of the most recent entry (line 1a); blank: the same as `visa`
    # the F, J, M or Q visa of the student status (line 11's letter); blank: `visa` or `entry_visa`, whichever is one
    student_visa: str = ""
    changed_status: bool = False  # the status changed this year (the residency check's answer): line 1b needs the note
    entry_date: str = ""  # the most recent entry to the United States, YYYY-MM-DD
    status_note: str = ""  # only if the status changed: "date of change and previous status"
    citizenship: str = ""
    passport_country: str = ""
    home_address: str = ""  # address in the country of residence
    us_address: str = ""
    school: str = ""  # name, address and telephone number of the school
    director: str = ""  # name, address and telephone of the program director (the school's international office)
    days_present: dict[int, int] = field(default_factory=dict)  # this year and the two before
    # each year's days in the United States not as a student: before the student status began (a B-2 or H-4 stay) or
    # after it ended (a change to H-1B); a year left out is not answered. This year's is required (0 if none) when it
    # is the first student year or the status changed in it: line 4b is the days present less these.
    not_student: dict[int, int] = field(default_factory=dict)
    first_exempt_year: int = 0  # the first calendar year of any part spent in F, J, M or Q status
    gap_years: list[int] = field(default_factory=list)  # years since then with no part of the year in that status
    # since the first year, any part of a year as a J or Q teacher, trainee or researcher rather than a student:
    # "yes", "no" or "unsure"; those years follow the 2-of-6 rule, which is a professional's call
    teacher_before: str = ""
    prior_visas: dict[int, str] = field(default_factory=dict)  # a year's letter, where it wasn't the current visa's
    no_intent: bool = False  # past 5 years: claims the exclusion by showing no intent to stay permanently
    applied_green_card: bool = False
    green_card_note: str = ""
    year: int = FORM_YEAR
    with_1040nr: bool = False  # filed together with a 1040-NR: its Schedule OI carries lines 1a to 4a
    tin: str = ""  # never saved
    passport_number: str = ""  # never saved

    SECRET = ("tin", "passport_number")

    @classmethod
    def from_json(cls, data: dict) -> Answers:
        clean = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        try:
            clean["prior_visas"] = {int(y): v for y, v in (clean.get("prior_visas") or {}).items() if v}
            for k in ("days_present", "not_student"):
                clean[k] = {int(y): int(v) for y, v in (clean.get(k) or {}).items() if v not in ("", None)}
            for k in ("year", "first_exempt_year"):
                clean[k] = int(clean.get(k) or (FORM_YEAR if k == "year" else 0))
            clean["gap_years"] = [int(y) for y in clean.get("gap_years") or []]
            if data.get("days_not_exempt") not in ("", None):  # an earlier page's one answer, for this year
                clean["not_student"].setdefault(clean["year"], int(data["days_not_exempt"]))
        except (TypeError, ValueError, AttributeError):  # Python's own message would repeat what was typed
            raise Invalid("each day count and year is a whole number") from None
        return cls(**clean)

    def to_saved(self) -> dict:
        """What may be kept between visits: everything but the passport number and the taxpayer ID."""
        return {k: v for k, v in self.__dict__.items() if k not in self.SECRET}


@dataclass
class Result:
    values: dict[str, str | bool]  # the form's field names to what goes in
    exempt_years: list[int]
    excluded: int  # line 4b
    counted: dict[int, Fraction]  # each year's days that count towards the substantial presence test
    total: Fraction
    resident: bool  # the substantial presence test is met after the exclusion
    over_five: bool  # line 12 is Yes
    notes: list[str]
    unsure: bool = False  # the first student year's days not as a student weren't given, and they decide the test


def show(x: Fraction) -> str:
    """A day count as people write it: 120, or 33.3 for a third of 100."""
    return str(int(x)) if x.denominator == 1 else f"{float(x):.1f}"


def mmddyyyy(iso: str) -> str:
    try:
        d = date.fromisoformat(iso)
    except ValueError:
        raise Invalid("the date of entry needs a real date") from None
    return d.strftime("%m/%d/%Y")


def exempt_years(a: Answers) -> list[int]:
    """The calendar years, up to this one, with any part in student status."""
    if not 1990 < a.first_exempt_year <= a.year:
        raise Invalid("the first year in F, J, M or Q status must be a year up to the tax year")
    gone = set(a.gap_years)
    return [y for y in range(a.first_exempt_year, a.year + 1) if y not in gone or y == a.year]


def note_years(a: Answers) -> set[int]:
    """The years line 1b's note dates the change in (a fixed date format, so a pattern reads it)."""
    dates = re.findall(r"\b\d{1,2}/\d{1,2}/(\d{4})\b|\b(\d{4})-\d{2}-\d{2}\b", a.status_note)
    return {int(us or iso) for us, iso in dates}


def entry_year(a: Answers) -> int | None:
    """The year of line 1a's entry date (None when blank, as it may be with a 1040-NR)."""
    try:
        return date.fromisoformat(a.entry_date).year if a.entry_date else None
    except ValueError:
        raise Invalid("the date of entry needs a real date") from None


def entered_on_another_visa(a: Answers) -> bool:
    """Line 1a's visa isn't a student one: the student status began later, by a change of status in the US."""
    return bool(a.entry_visa.strip()) and not is_student(a.entry_visa)


def entered_this_year_on_another_visa(a: Answers) -> bool:
    """An entry in the form's year on a B-2, H-1B or other visa: at least that day wasn't as a student, so with a
    student status on 31 December the status changed in the year, whatever line 1b's note says."""
    return entered_on_another_visa(a) and entry_year(a) == a.year


def changed_this_year(a: Answers) -> bool:
    """A change of status in the form's year: the box ticked, an entry this year on another visa, or line 1b's note
    dated this year (one dated in an earlier year isn't, and one with no date it can read is taken to be this
    year's)."""
    if a.changed_status or entered_this_year_on_another_visa(a):
        return True
    if not a.status_note.strip():
        return False
    years = note_years(a)
    return not years or a.year in years


def student_all_year(a: Answers) -> bool:
    """By the person's own answers, in student status all of the form's year: a student visa on 31 December, no change
    in the year, not the first student year (which may have begun on B-2 or H-4), and line 1a's entry either on a
    student visa or before the year (an entry on B-2 or H-1B with no date may be this year's)."""
    entry_before = (entry_year(a) or a.year) < a.year
    return (is_student(a.visa) and not changed_this_year(a) and a.first_exempt_year != a.year
            and (not entered_on_another_visa(a) or entry_before))


def days_not_student(a: Answers) -> int:
    """This year's days in the US not as a student, which line 4b leaves out: only ever what was entered, or none for
    someone in student status all year. Line 4b is filled from nothing else, so a missing answer can't turn every day
    of the year into an exempt one."""
    if (n := a.not_student.get(a.year)) is not None:
        return n
    if student_all_year(a):
        return 0
    entry = a.entry_visa.strip().upper()
    why = (f"you entered on {entry} in {a.year}" if entered_this_year_on_another_visa(a)
           else "your status changed this year" if changed_this_year(a)
           else f"{a.year} is your first student year" if a.first_exempt_year == a.year
           else "your status on December 31 isn't a student one" if not is_student(a.visa)
           else f"you entered on {entry} and line 1a has no date for it")
    raise Invalid(f"line 4b needs the days of {a.year} you were in the US not as a student, because {why}: the days "
                  "before your student status began (on B-2 or H-4, say) or after it ended. Enter 0 if you arrived on "
                  "your student visa and kept it all year")


def is_student(visa: str) -> bool:
    return visa.strip()[:1].upper() in LETTERS


def student_letter(a: Answers) -> str:
    """Line 11's letter: the student visa given, else the 31 December status or the entry visa, whichever is one (an
    F-1 student who changed to H-1B entered on F-1); "" when none is."""
    given = a.student_visa.strip() or next((v for v in (a.visa, a.entry_visa) if is_student(v)), "")
    return given[:1].upper()


def is_q(a: Answers) -> bool:
    return student_letter(a) == "Q"


def check(a: Answers) -> None:
    if a.year != FORM_YEAR:
        raise Invalid(f"taxtrace fills only the {FORM_YEAR} Form 8843; for {a.year} use that year's form from irs.gov")
    # a Q visa's student fills only lines 10 to 14 of Part III: line 10 then names the exchange program's director
    school = ("program director", a.director) if is_q(a) else ("school", a.school)
    for what, value in (("first name", a.first_name), ("last name", a.last_name), school,
                        ("citizenship", a.citizenship)):
        if not value.strip():
            raise Invalid(f"the {what} is needed")
    if a.student_visa.strip() and not is_student(a.student_visa):
        raise Invalid("the student visa is F, J, M or Q (for example F-1)")
    if not student_letter(a):
        raise Invalid("say which student visa you held (F-1, J-1, M-1 or Q-1): neither your status on December 31 "
                      "nor the visa you entered on is one")
    if not a.visa.strip():
        raise Invalid("your visa status on December 31 is needed (line 1b)")
    # a student status on 31 December after entering on B-2 or H-1B came from a change in the US: line 1b says when
    changed = a.changed_status or not is_student(a.visa) or entered_on_another_visa(a)
    if changed and not a.status_note.strip() and not a.with_1040nr:
        raise Invalid("line 1b needs the date your status changed and the status before it, for example: changed "
                      "10/01/2026 from F-1")
    if any(y > a.year for y in note_years(a)):
        raise Invalid(f"the change of status is dated after {a.year}: line 1b gives the status on December 31 "
                      f"{a.year}")
    if not is_student(a.visa) and note_years(a) and a.year not in note_years(a) and not a.changed_status:
        raise Invalid(f"your status on December 31 isn't a student one and it changed before {a.year}, so you had no "
                      f"days as a student in {a.year}: you don't file a {a.year} Form 8843, and every day counts "
                      "towards the test. The residency check says which return fits")
    for year in (a.year, a.year - 1, a.year - 2):
        days = a.days_present.get(year)
        if days is None:
            raise Invalid(f"the days present in {year} are needed (0 if none)")
        if not 0 <= days <= (366 if isleap(year) else 365):
            raise Invalid(f"the days present in {year} can't be more than the days in the year")
        if not 0 <= a.not_student.get(year, 0) <= days:
            raise Invalid(f"days not as a student in {year} can't be more than the days present in {year}")
    if not a.with_1040nr and not a.entry_date:
        raise Invalid("the date you last entered the United States is needed")
    if a.entry_visa.strip() and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 /-]{0,9}", a.entry_visa.strip()):
        raise Invalid("the visa you entered on is a visa type, such as B-2, H-4 or F-1")
    _check_entry(a)
    days_not_student(a)  # refuses when line 4b would need a count that wasn't entered
    # a J or Q visa may be a teacher's, trainee's or researcher's (Part II, not Part III) in any year, the first too
    if a.first_exempt_year and (a.first_exempt_year < a.year or student_letter(a) in ("J", "Q")) \
            and a.teacher_before not in TEACHER_ANSWERS:
        since = f"since {a.first_exempt_year}" if a.first_exempt_year < a.year else f"in {a.year}"
        raise Invalid(f"say whether, {since}, you were in the US as a J or Q teacher, trainee or researcher rather "
                      "than a student (or not sure)")


def _check_entry(a: Answers) -> None:
    """Line 1a's entry against line 1b and line 4b: an entry is before the form's year ends, and one this year on B-2
    or H-1B means the change to a student status was this year, with at least the day of entry not as a student."""
    year = entry_year(a)
    if year is not None and year > a.year:
        raise Invalid(f"the date you last entered is after {a.year}: line 1a gives the last entry up to December 31 "
                      f"{a.year}")
    entry = a.entry_visa.strip().upper()
    # an entry on B-2 or H-4 in an earlier exempt year of the test: that year's days before the change count, and a
    # blank there would be taken as none
    if (entered_on_another_visa(a) and year is not None and a.year - 2 <= year < a.year
            and year in exempt_years(a)[:5] and a.not_student.get(year) is None):
        raise Invalid(f"you entered on {entry} in {year}, so some of {year} wasn't as a student: the days of {year} "
                      "you were in the US not as a student are needed (they count towards the test)")
    if not entered_this_year_on_another_visa(a):
        return
    if note_years(a) and a.year not in note_years(a) and not a.changed_status:
        raise Invalid(f"you entered on {entry} in {a.year}, so your status changed in {a.year}, but line 1b's note "
                      "dates the change before it: correct one of them")
    if a.not_student.get(a.year) == 0:
        raise Invalid(f"you entered on {entry} in {a.year}, so at least the days from that entry to your change of "
                      f"status weren't as a student: line 4b needs that count, not 0")


def build(a: Answers) -> Result:
    check(a)
    years = exempt_years(a)
    over_five = len(years) > 5
    notes: list[str] = []
    claims = not over_five or a.no_intent
    excluded = a.days_present[a.year] - days_not_student(a) if claims else 0
    if over_five and not a.no_intent:
        notes.append("You were exempt in more than 5 calendar years, so you can't exclude this year's days unless you "
                     "show you don't intend to live in the United States permanently. Line 4b is 0.")
    if over_five and a.no_intent:
        notes.append("Line 12 is Yes: attach a statement of the facts showing you don't intend to live in the United "
                     "States permanently (a closer connection to your home country; no step to become a permanent "
                     "resident). The form says so.")
    if a.applied_green_card:
        notes.append("Line 13 is Yes: explain it on line 14.")
    # a year past the fifth was not exempt, so its days count; this year's are left out whenever line 4b claims them
    exempt = sorted({y for y in years[:5] if y >= a.year - 2} | ({a.year} if claims else set()))
    count = presence.assess(a.year, a.days_present, exempt, a.not_student, a.first_exempt_year,
                            changed=changed_this_year(a))
    doubt = count.doubt
    if doubt:
        notes.append(f"Your days in {count.unsure[0]} before your student status began (on H-4 or B-2, say) weren't "
                     "given, and they count towards the test: with them you could be a resident. Enter them, or see "
                     "your school's tax office or a professional.")
    if a.teacher_before in ("yes", "unsure"):
        doubt = True
        notes.append("Years as a J or Q teacher, trainee or researcher follow another rule: they are exempt only if "
                     "you weren't exempt in 2 of the 6 years before, and they count towards the 5 student years. "
                     "Whether your days count, and what line 4b and line 12 should say, is for your school's tax "
                     "office or a professional.")
    counted = count.counted
    total = sum(counted.values(), Fraction(0))
    resident = count.met
    visa = a.visa.strip().upper()
    letter = student_letter(a)
    entry_visa = a.entry_visa.strip().upper() or visa
    v: dict[str, str | bool] = {}

    def put(key: str, value: str) -> None:
        if value.strip():
            v[P1 + LINE[key]] = value.strip()

    put("first", a.first_name)
    put("last", a.last_name)
    put("tin", a.tin)
    if not a.with_1040nr:  # the form: "Fill in your addresses only if you are filing this form by itself"
        put("abroad", a.home_address)
        put("us_address", a.us_address)
    if a.with_1040nr:
        put("1a", WITH_1040NR)
    else:  # the visa of the most recent entry; line 1b has the status after any change since
        put("1a", f"{entry_visa}, entered {mmddyyyy(a.entry_date)}")
        # the status on 31 December, and after a change also its date and the status before it
        put("1b", f"{visa}; {a.status_note.strip()}" if a.status_note.strip() else visa)
        put("2", a.citizenship)
        put("3a", a.passport_country)
        put("3b", a.passport_number)
        put("4a_cur", str(a.days_present[a.year]))
        put("4a_prev", str(a.days_present[a.year - 1]))
        put("4a_prev2", str(a.days_present[a.year - 2]))
    put("4b", str(excluded))
    if not is_q(a):  # a Q visa fills only lines 10 to 14 of Part III
        put("9", a.school)
    put("10", a.director)
    for y, field_name in LINE11.items():
        if y in years:  # the letter the person gave for the year, else the visa's own
            v[P1 + field_name] = (a.prior_visas.get(y) or letter)[:1].upper()
    v[P1 + YES_NO[12][0 if over_five else 1]] = True
    v[P1 + YES_NO[13][0 if a.applied_green_card else 1]] = True
    if a.applied_green_card:
        put("14", a.green_card_note)
    return Result(v, years, excluded, counted, total, resident, over_five, notes, doubt)


def make_pdf(a: Answers) -> bytes:
    values = build(a).values
    line_1a = P1 + LINE["1a"]  # the 1040-NR phrase is wider than its box at the form's own font size
    return f8843_form.fill(values, fit={line_1a} if values.get(line_1a) == WITH_1040NR else set())


def due_dates(year: int = FORM_YEAR) -> dict[str, date]:
    """The filing dates for `year`'s return: April 15 after the year ends if wages had tax withheld, and June 15 (the
    15th day of the 6th month) if not, which is also the date for Form 8843 by itself. A Saturday or Sunday moves to
    Monday; a legal holiday on a weekday isn't checked (Pub. 519: "file by the next business day")."""
    def next_business(d: date) -> date:
        return d + timedelta(days={5: 2, 6: 1}.get(d.weekday(), 0))
    return {"with_wages": next_business(date(year + 1, 4, 15)), "no_wages": next_business(date(year + 1, 6, 15))}
