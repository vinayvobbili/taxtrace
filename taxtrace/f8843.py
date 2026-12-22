"""Form 8843 for an F-1 or J-1 student: the questionnaire's answers, the checks on them, and which form field gets what.

taxtrace files nothing. The answers become a filled copy of the IRS's own 2026 Form 8843 (f8843_form.py) that the
person prints, signs and mails themselves. Everything happens on this computer: the passport number and the taxpayer
ID, if the person gives them, go onto the PDF and are never saved, logged or put in a message.

What it covers: a student (Parts I and III), under an F, J, M or Q visa. Teachers, trainees (Part II), athletes (IV)
and a medical condition (V) are not asked for; the form's own instructions say which parts those need.

The days-present reasoning follows the form's instructions: the substantial presence test counts every day of this year,
a third of last year's and a sixth of the year before's, and a student does not count the days present as an exempt
individual, for at most 5 calendar years. Days in a student year on another visa (H-4 or B-2 before the student status
began, H-1B after a change) count: they are asked year by year, with the residency check's own counting (presence.py).

Only the form's own year is filled: its lines name the years (4a's three, line 11's six), so another year's answers
would land in the wrong boxes. The answers are not written by this module; the page keeps them, but for the passport
number and taxpayer ID, in the browser's own storage.
"""

from __future__ import annotations

from calendar import isleap
from dataclasses import dataclass, field
from datetime import date, timedelta
from fractions import Fraction

from . import f8843_form, presence

FORM_YEAR = 2026  # the latest Form 8843 on irs.gov: "Created 5/11/26"
SOURCE = "https://www.irs.gov/pub/irs-pdf/f8843.pdf"
MAIL_TO = "Department of the Treasury, Internal Revenue Service Center, Austin, TX 73301-0215"
LETTERS = ("F", "J", "M", "Q")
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
    visa: str = "F-1"  # the visa type, as on the I-94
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
    # after it ended (a change to H-1B); a year left out is not answered, and none this year when not answered
    not_student: dict[int, int] = field(default_factory=dict)
    first_exempt_year: int = 0  # the first calendar year of any part spent in F, J, M or Q status
    gap_years: list[int] = field(default_factory=list)  # years since then with no part of the year in that status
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
        clean["prior_visas"] = {int(y): v for y, v in (clean.get("prior_visas") or {}).items() if v}
        for k in ("days_present", "not_student"):
            clean[k] = {int(y): int(v) for y, v in (clean.get(k) or {}).items() if v not in ("", None)}
        for k in ("year", "first_exempt_year"):
            clean[k] = int(clean.get(k) or (FORM_YEAR if k == "year" else 0))
        clean["gap_years"] = [int(y) for y in clean.get("gap_years") or []]
        if data.get("days_not_exempt") not in ("", None):  # an earlier page's one answer, for this year
            clean["not_student"].setdefault(clean["year"], int(data["days_not_exempt"]))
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


def is_q(a: Answers) -> bool:
    return a.visa.strip()[:1].upper() == "Q"


def check(a: Answers) -> None:
    if a.year != FORM_YEAR:
        raise Invalid(f"taxtrace fills only the {FORM_YEAR} Form 8843; for {a.year} use that year's form from irs.gov")
    # a Q visa's student fills only lines 10 to 14 of Part III: line 10 then names the exchange program's director
    school = ("program director", a.director) if is_q(a) else ("school", a.school)
    for what, value in (("first name", a.first_name), ("last name", a.last_name), school,
                        ("citizenship", a.citizenship)):
        if not value.strip():
            raise Invalid(f"the {what} is needed")
    if a.visa.strip()[:1].upper() not in LETTERS:
        raise Invalid("a student's visa is F, J, M or Q (for example F-1)")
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


def build(a: Answers) -> Result:
    check(a)
    years = exempt_years(a)
    over_five = len(years) > 5
    notes: list[str] = []
    claims = not over_five or a.no_intent
    excluded = a.days_present[a.year] - a.not_student.get(a.year, 0) if claims else 0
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
    unsure = presence.unsure_years(a.year, a.first_exempt_year, exempt, a.not_student)
    low, high = presence.bounds(a.year, a.days_present, exempt, a.not_student, unsure)
    doubt = presence.could_flip(a.year, low, high)
    if doubt:
        notes.append(f"Your days in {unsure[0]} before your student status began (on H-4 or B-2, say) weren't given, "
                     "and they count towards the test: with them you could be a resident. Enter them, or see your "
                     "school's tax office or a professional.")
    counted = low
    total = sum(counted.values(), Fraction(0))
    resident = presence.meets(a.year, counted)
    visa = a.visa.strip().upper()
    letter = visa[0]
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
        put("1a", "Information provided on Form 1040-NR")
    else:
        put("1a", f"{visa}, entered {mmddyyyy(a.entry_date)}")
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
    return f8843_form.fill(build(a).values)


def due_dates(year: int = FORM_YEAR) -> dict[str, date]:
    """The filing dates for `year`'s return: April 15 after the year ends if wages had tax withheld, and June 15 (the
    15th day of the 6th month) if not, which is also the date for Form 8843 by itself. A Saturday or Sunday moves to
    Monday; a legal holiday on a weekday isn't checked (Pub. 519: "file by the next business day")."""
    def next_business(d: date) -> date:
        return d + timedelta(days={5: 2, 6: 1}.get(d.weekday(), 0))
    return {"with_wages": next_business(date(year + 1, 4, 15)), "no_wages": next_business(date(year + 1, 6, 15))}
