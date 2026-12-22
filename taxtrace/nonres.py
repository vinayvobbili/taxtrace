"""The nonresident hand-off sheet: where each amount on a student's W-2, 1042-S and 1099-INT goes on Form 1040-NR.

taxtrace computes no 1040-NR and files nothing. The sheet is for the free tool the student files with (Sprintax or
GLACIER Tax Prep through the school, a campus VITA site, TaxAct): each value read off a document, with the line or
schedule it belongs to, the document and page it came from, the treaty articles that might apply (a pointer only: the
student decides, never taxtrace), and the mistakes this kind of return most often has.

Lines are as on the IRS's 2026 Form 1040-NR, its Schedule OI and the 2025 instructions (the 2026 ones aren't out):
W-2 box 1 is line 1a and box 2 line 25a; treaty-exempt income is line 1k with Schedule OI item L; a 1042-S for
a scholarship (box 1 income code 16) is Schedule 1 (Form 1040) line 8r, carried to line 8; its box 10 withholding is
line 25g. A nonresident leaves off bank interest (section 871(i)) and can't claim education credits.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import asdict, dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path

from . import codes1042s, nonres_dupes, saved_forms, workspace

INCOME, TAX, TREATY, LEAVE_OFF = "income", "withheld", "treaty", "leave off"
GROUPS = {INCOME: "Income", TAX: "Tax already withheld", TREATY: "Schedule OI, item L (treaty income)",
          LEAVE_OFF: "Not on the 1040-NR"}
IRS = "https://www.irs.gov"
FORM = f"{IRS}/form1040NR"
INSTRUCTIONS = f"{IRS}/instructions/i1040nr"
TREATY_TABLE = f"{IRS}/pub/irs-lbi/tax-treaty-table-2.pdf"
FICA = f"{IRS}/individuals/international-taxpayers/foreign-student-liability-for-social-security-and-medicare-taxes"
SPRINTAX_CONSENT = "https://www.sprintax.com/information-disclosure"

# the IRS's country codes (box 13b) of the two countries with a pointer here, and the articles to check
COUNTRIES = {
    "IN": ("India", ["Article 21(2): students and business apprentices from India may take the standard deduction "
                     "(1040-NR line 12); read who qualifies in the instructions before using it"]),
    "CH": ("China", ["Article 20(c): up to 5,000 a year of pay for personal services (students and trainees)",
                     "Article 20(b): scholarship or fellowship grants"]),
}
COUNTRY_BOX = "1042-S box 13b"
COUNTRY_MASKED = ("Country code on the 1042-S (box 13b)", "**")  # what a masked view says: the country is personal
TREATY_MASKED = "Treaty articles to check, by the 1042-S's country: the page names them"
OTHER_COUNTRY = f"No pointer here for this country: find it in the IRS's treaty table ({TREATY_TABLE})."
WHERE_TO_FILE = [
    ("Sprintax or GLACIER Tax Prep", "Many schools pay for one of them: ask your international student office. Both "
     "prepare the 1040-NR and Form 8843; Sprintax e-files the federal return."),
    ("A campus VITA site", "Free, with volunteers trained for foreign students; many e-file the 1040-NR with "
                           "Form 8843."),
    ("TaxAct", "A paid do-it-yourself 1040-NR that e-files with Form 8843."),
]
SPRINTAX_NOTE = ("Sprintax's optional consent lets it share your Social Security number and tax data with staff and "
                 "affiliates who may be outside the United States. You aren't required to give it; Sprintax says it "
                 "may then change or decline its service, so read the screen and decide.")
STATE_GENERIC = ("Wages earned in a state are usually taxed by it, nonresident or not, so a state return is probable. "
                 "taxtrace only flags it; check the state's own rules and forms.")
WONT = ["Work out your 1040-NR or any tax", "Fill or e-file any return", "Choose a treaty benefit for you",
        "Handle a dual-status year (you arrived or became a resident partway through): see your school's tax office or "
        "a professional", "Prepare or compute a state return", "File a refund claim for Social Security or Medicare "
        "tax withheld by mistake (Form 843 with Form 8316): it names the amount and links the IRS page"]


@dataclass
class Line:
    group: str
    where: str  # the 1040-NR line or schedule, as the form names it
    what: str
    value: str = ""
    doc: str = ""  # the document's file name
    page: int = 0
    source: str = ""  # the form and box it was read from
    note: str = ""


@dataclass
class Flag:
    # "wrong form", "credit", "FICA", "interest", "8843", "state", "treaty", "not placed", "no year", "withholding",
    # "scholarship"
    kind: str
    title: str
    text: str
    url: str = ""


@dataclass
class Sheet:
    year: int
    lines: list[Line] = field(default_factory=list)
    treaty: list[str] = field(default_factory=list)  # pointers, one per article
    flags: list[Flag] = field(default_factory=list)
    documents: dict[str, int] = field(default_factory=dict)  # a form's kind and how many were read
    countries: list = field(default_factory=list, repr=False)  # (row, code, name) of each 1042-S with a country

    def to_json(self) -> dict:
        data = asdict(self)
        data.pop("countries")
        return {**data, "groups": GROUPS, "where_to_file": WHERE_TO_FILE, "sprintax_note": SPRINTAX_NOTE,
                "wont": WONT, "links": {"form": FORM, "instructions": INSTRUCTIONS}}


def load_all(home: Path) -> list[dict]:
    """The saved readings of the forms the sheet uses, copies left out."""
    folder = home / workspace.FORMS
    rows = [row for p in sorted(folder.glob("*.json")) for rows in [json.loads(p.read_text())]
            for row in (rows if isinstance(rows, list) else [rows])] if folder.exists() else []
    rows = [{**r, "form": saved_forms.kind(r)} for r in rows if isinstance(r, dict)]  # an early W-2 names no form
    return [r for r in rows if r.get("copy_of") is None and r["form"] in ("W-2", "1042-S", "1099-INT", "1098-T")]


def load(home: Path, year: int) -> list[dict]:
    """The year's forms, and the ones with no year read: `build` flags those on every year's sheet."""
    return [r for r in load_all(home) if r.get("year") in (year, None)]


def _amount(row: dict, box: str) -> Decimal:
    try:
        return Decimal(str(row.get("amounts", {}).get(box, {}).get("amount") or 0))
    except InvalidOperation:
        return Decimal(0)


def _code(row: dict, box: str) -> str:
    return (row.get("codes", {}).get(box) or {}).get("quote", "")


def _text(value: Decimal) -> str:
    return f"{value:,.2f}"


def _add(sheet: Sheet, row: dict, box: str, group: str, where: str, what: str, note: str = "", form: str = "") -> None:
    value = row.get("amounts", {}).get(box)
    if value is None or value.get("amount") is None:
        return
    sheet.lines.append(Line(group, where, what, _text(_amount(row, box)), row.get("file", ""),
                            value.get("page") or row.get("page", 0), f"{form or row['form']} box {box}", note))


def _w2(sheet: Sheet, row: dict) -> None:
    _add(sheet, row, "1", INCOME, "Form 1040-NR, line 1a", "Wages (W-2 box 1)",
         "If a treaty exempts part of your pay, line 1a gets only the rest: the exempt part is line 1k.")
    _add(sheet, row, "2", TAX, "Form 1040-NR, line 25a", "Federal income tax withheld (W-2 box 2)")
    for box, name in (("4", "Social Security tax"), ("6", "Medicare tax")):
        if _amount(row, box):
            _add(sheet, row, box, LEAVE_OFF, "Not on the 1040-NR", f"{name} withheld (W-2 box {box})",
                 "A nonresident student usually owes none: ask your employer to refund it, then Form 843 with "
                 "Form 8316.")
            if not any(f.kind == "FICA" for f in sheet.flags):
                sheet.flags.append(Flag("FICA", "Social Security or Medicare tax was withheld",
                                        "F-1 and J-1 students are usually exempt from both while nonresident. Ask your "
                                        "employer for the refund first; if it refuses, the IRS claim is Form 843 with "
                                        "Form 8316, sent apart from the 1040-NR. taxtrace doesn't fill them.", FICA))
    if _amount(row, "17"):
        _add(sheet, row, "17", LEAVE_OFF, "The state return, not the 1040-NR", "State income tax withheld (W-2 box 17)")
    if row.get("state") or _amount(row, "17"):
        _state(sheet, row.get("state", ""))


def _state(sheet: Sheet, state: str) -> None:
    if any(f.kind == "state" for f in sheet.flags):
        return
    text = STATE_GENERIC
    if state == "NC":
        text = ("North Carolina taxes a nonresident alien's NC wages: the return is Form D-400 with Schedule PN "
                "(part-year resident and nonresident), and the state gives no standard deduction to a nonresident "
                "alien. How it treats pay a treaty exempts federally isn't settled in the state's own text. "
                "taxtrace flags this and computes nothing.")
    sheet.flags.append(Flag("state", "A state return is probable", text,
                            "https://www.ncdor.gov/taxes-forms/individual-income-tax/individual-income-filing-requirements"
                            if state == "NC" else ""))


def _1042s(sheet: Sheet, row: dict) -> None:
    code, exemption, country = _code(row, "1"), _code(row, "3a"), _code(row, "13b")
    chapter4 = f" Box 4a has chapter 4 code {c}, which isn't the treaty code: only box 3a's 04 is." \
        if (c := _code(row, "4a")) else ""
    if code == codes1042s.SCHOLARSHIP:
        _scholarship(sheet, row, treaty=exemption == codes1042s.TREATY, more=chapter4)
        if not exemption:
            _flag_once(sheet, Flag("not placed", "A scholarship 1042-S has a box 3a taxtrace couldn't read",
                                   "The sheet puts it on line 8r as if no treaty applies. Read box 3a (the exemption "
                                   "code) off the form: code 04 means the payer applied a treaty, and the part a "
                                   "treaty exempts goes on line 1k with Schedule OI item L instead.", INSTRUCTIONS))
    elif code in codes1042s.PAY and exemption == codes1042s.TREATY:
        _add(sheet, row, "2", TREATY, "Form 1040-NR, line 1k, only if you claim a treaty exemption for it",
             f"Pay on a 1042-S (income code {code})",
             "Not line 1a. If a treaty exempts it, it is the exempt amount for Schedule OI item L, column (d): "
             "your decision, not taxtrace's.")
    elif code in codes1042s.PAY and not exemption:
        _add(sheet, row, "2", INCOME, "Not placed: ask the payer or the tool you file with",
             f"Pay on a 1042-S (income code {code}, exemption code not read)",
             "Box 3a couldn't be read, so the sheet can't tell whether the payer treated this pay as exempt under a "
             "treaty (code 04) or not. Read box 3a off the form." + chapter4)
        _flag_once(sheet, Flag("not placed", "A 1042-S for pay has a box 3a taxtrace couldn't read",
                               "Read box 3a (the exemption code) off the form. Only code 04 is a treaty exemption, "
                               "which goes on line 1k with Schedule OI item L if a treaty does exempt the pay; any "
                               "other code means the payer didn't treat it as exempt, so ask why it isn't on a W-2.",
                               INSTRUCTIONS))
    elif code in codes1042s.PAY:
        _add(sheet, row, "2", INCOME, "Not placed: ask the payer or the tool you file with",
             f"Pay on a 1042-S (income code {code}, exemption code {codes1042s.exemption(exemption)})",
             "Box 3a isn't 04, so the payer didn't treat this pay as exempt under a treaty. It goes on line 1k only if "
             "a treaty does exempt it; otherwise it is taxable, so ask why it isn't on a W-2.")
    else:
        what = f"income code {codes1042s.income(code)}" if code else "an income code taxtrace couldn't read"
        _add(sheet, row, "2", INCOME, "Not placed: ask the tool you file with", f"Income on a 1042-S with {what}",
             "taxtrace places only scholarships and pay (income codes 16 to 20).")
        sheet.flags.append(Flag("not placed", f"A 1042-S has {what}",
                                "taxtrace places only scholarships and pay (income codes 16 to 20), so this form's "
                                "income has no line here. Don't leave it off: enter the form in the tool you file with "
                                "or ask your school's tax office.", INSTRUCTIONS))
    printed = row.get("amounts", {}).get("10") or {}
    credit = "10" if printed.get("amount") is not None else "7a"  # a printed 0.00 is the credit: box 7a was repaid
    _add(sheet, row, credit, TAX, "Form 1040-NR, line 25g", "Tax withheld on the 1042-S "
         f"(box {credit})", "Attach the 1042-S to the front of the return.", "1042-S")
    _check_credit(sheet, row, credit)
    if country:
        name, pointers = COUNTRIES.get(country, (country, []))
        sheet.countries.append((row, country, name))  # item L's country line: once, when a line is a treaty candidate
        for p in pointers or [OTHER_COUNTRY]:
            text = f"{name}, {p}" if pointers else p
            if text not in sheet.treaty:
                sheet.treaty.append(text)
    if exemption == codes1042s.TREATY:
        _flag_once(sheet, Flag("treaty", "The payer used the tax treaty exemption code (box 3a, code 04)",
                               "It withheld less or nothing because of a treaty. Whether the treaty applies to you is "
                               "your call with the filing tool: item L asks for the article, the months claimed in "
                               "earlier years and the amount.", INSTRUCTIONS))


def _digits(value: str) -> str:
    return "".join(c for c in value or "" if c.isdigit())


def _country_lines(sheet: Sheet) -> None:
    """Schedule OI item L's country, once per country, and only when a line is a treaty candidate."""
    if not any(x.group == TREATY for x in sheet.lines):
        return
    shown = set()
    for row, country, name in sheet.countries:
        if country not in shown:
            shown.add(country)
            sheet.lines.append(Line(TREATY, "Schedule OI, item L, column (a): country", "Country code on the 1042-S "
                                    f"(box 13b): {name}", country, row.get("file", ""), row.get("page", 0),
                                    COUNTRY_BOX, "The treaty country is the one you lived in before coming: "
                                    "check it."))


def _flag_once(sheet: Sheet, flag: Flag) -> None:
    """A flag several forms raise, shown once."""
    if not any((f.kind, f.title) == (flag.kind, flag.title) for f in sheet.flags):
        sheet.flags.append(flag)


def _check_credit(sheet: Sheet, row: dict, credit: str) -> None:
    """Line 25g takes box 10, the total credit. One that isn't box 7a, or isn't read, is worth a look at the form: a
    misread 0.00 would cost the whole credit without a word."""
    if credit == "7a" and _amount(row, "7a"):
        _flag_once(sheet, Flag("withholding", "A 1042-S's box 10 couldn't be read",
                               "Line 25g shows box 7a instead. The withholding credit is box 10 (box 7a with boxes 8 "
                               "and 9): check it on the form.", INSTRUCTIONS))
    elif credit == "10" and "7a" in row.get("amounts", {}) and _amount(row, "10") != _amount(row, "7a"):
        _flag_once(sheet, Flag("withholding", "A 1042-S's box 10 isn't its box 7a",
                               "Line 25g takes box 10, the withholding credit. It differs from box 7a, the tax "
                               "withheld: check boxes 8, 9 and 11 on the form, and that box 10 was read right.",
                               INSTRUCTIONS))


def _tuition(sheet: Sheet, row: dict) -> None:
    """A 1098-T whose scholarships (box 5) are more than the tuition paid (box 1): the rest may be taxable."""
    over = _amount(row, "5") - _amount(row, "1")
    if over <= 0:
        return
    sheet.lines.append(Line(INCOME, "Schedule 1 (Form 1040), line 8r, carried to Form 1040-NR line 8, if taxable",
                            "Scholarships above the tuition paid (1098-T box 5 less box 1)", _text(over),
                            row.get("file", ""), row.get("page", 0), "1098-T boxes 5 and 1",
                            "For a degree candidate, what paid for more than tuition, fees and required course costs "
                            "is taxable unless a treaty exempts it or it comes from outside the US. If a 1042-S "
                            "(income code 16) reports the same scholarship, it is the same money: enter it once."))
    _flag_once(sheet, Flag("scholarship", "A 1098-T shows more scholarship than tuition",
                           "The part above tuition and required costs may be taxable income: Schedule 1 line 8r, "
                           "then 1040-NR line 8, unless a treaty exempts it. Schools often send no 1042-S for it.",
                           INSTRUCTIONS))


def _scholarship(sheet: Sheet, row: dict, treaty: bool, more: str = "") -> None:
    """Box 2 of a scholarship's 1042-S: line 8r, or line 1k for what a treaty exempts, never both. `more` is added to
    the line 8r entry's note."""
    what = "Scholarship or fellowship (1042-S box 2, income code 16)"
    line_8r = "Schedule 1 (Form 1040), line 8r, carried to Form 1040-NR line 8"
    costs = ("Only what paid for more than tuition, fees and required course costs is taxable for a degree candidate; "
             "box 2 may not show those costs.")
    if not treaty:
        _add(sheet, row, "2", INCOME, line_8r, what,
             f"{costs} If a treaty exempts it, line 1k and item L instead.{more}")
        return
    _add(sheet, row, "2", INCOME, f"Either {line_8r}", what,
         f"For any part no treaty exempts. The same money as the line 1k entry: never enter it on both. {costs}")
    _add(sheet, row, "2", TREATY, "Or Form 1040-NR, line 1k, with Schedule OI item L", what,
         "For the part you claim a treaty exempts (item L, column (d)), instead of line 8r: your decision, not "
         "taxtrace's.")


def _interest(sheet: Sheet, row: dict) -> None:
    _add(sheet, row, "1", LEAVE_OFF, "Not on the 1040-NR", "Bank interest (1099-INT box 1)",
         "Interest from a US bank or credit union isn't taxed for a nonresident (section 871(i)).")
    if _amount(row, "4"):  # the interest is left off, but tax withheld from it is still a credit
        _add(sheet, row, "4", TAX, "Form 1040-NR, line 25b", "Backup withholding on bank interest (1099-INT box 4)",
             "Tax withheld on Forms 1099 is a credit on line 25b even though the interest isn't on the return.")
        _flag_once(sheet, Flag("withholding", "A bank withheld tax from interest (1099-INT box 4)",
                               "Claim it on Form 1040-NR line 25b. A 1099-INT to a nonresident usually means the bank "
                               "treats you as a US person (a W-9 on file) or has no form from you, and with no valid "
                               "taxpayer ID it withholds 24%. Give it a Form W-8BEN so it treats you as a "
                               "nonresident.",
                               INSTRUCTIONS))
    if not any(f.kind == "interest" for f in sheet.flags):
        sheet.flags.append(Flag("interest", "Don't pay tax on bank interest",
                                "Interest from a US bank, savings and loan or credit union isn't taxable for a "
                                "nonresident unless it ties to a US business, and it isn't reported on the 1040-NR.",
                                INSTRUCTIONS))


def build(year: int, rows: list[dict]) -> Sheet:
    """The hand-off sheet for a year from the saved readings of its W-2s, 1042-Ss, 1099-INTs and 1098-Ts."""
    sheet = Sheet(year)
    undated = Counter(r.get("form") for r in rows if r.get("year") is None)
    rows = [r for r in rows if r.get("year") is not None]
    if undated:
        kinds = ", ".join(f"{n} {kind}" for kind, n in undated.items())
        sheet.flags.append(Flag("no year", f"Read with no tax year, so not on this sheet: {kinds}",
                                "taxtrace couldn't find the year printed on the form. Look at it: if it is for "
                                f"{year}, add its amounts yourself."))
    rows, dropped = nonres_dupes.pick(rows)
    sheet.flags += [Flag(*f) for f in dropped]
    for kind, fn in (("W-2", _w2), ("1042-S", _1042s), ("1099-INT", _interest)):
        found = [r for r in rows if r.get("form") == kind]
        sheet.documents[kind] = len(found)
        for row in found:
            fn(sheet, row)
    _country_lines(sheet)
    tuition = [r for r in rows if r.get("form") == "1098-T"]
    sheet.documents["1098-T"] = len(tuition)
    schools = {_digits(_code(r, "12a")) for r in rows if r.get("form") == "1042-S"
               and _code(r, "1") == codes1042s.SCHOLARSHIP} - {""}
    for row in tuition:
        if _digits(row.get("filer_tin", "")) in schools:  # the school's own 1042-S reports the taxable part
            _flag_once(sheet, Flag("scholarship", "A 1098-T and a scholarship 1042-S come from the same school",
                                   "The sheet shows the scholarship once, from the 1042-S (income code 16): the "
                                   "1098-T's scholarship above tuition is the same money. Check the 1042-S's box 2 "
                                   "against the 1098-T.", INSTRUCTIONS))
            continue
        _tuition(sheet, row)
    sheet.flags.insert(0, Flag("wrong form", "Check you are a nonresident before you file a 1040-NR",
                               "This sheet is for a nonresident's Form 1040-NR. Run the residency check first: after "
                               "5 calendar years on an F, J, M or Q visa, or with days on another visa, you may be a "
                               "resident for tax who files a regular 1040 instead. A nonresident can't use a 1040: "
                               "it claims the standard deduction and credits a nonresident can't take.", FORM))
    if sheet.documents["1098-T"]:
        sheet.flags.append(Flag("credit", "A 1098-T can't be used for an education credit",
                                "A 1040-NR filer can't claim the American opportunity or lifetime learning credit. "
                                "Keep the 1098-T for your records.", INSTRUCTIONS))
    sheet.flags.append(Flag("8843", "Form 8843 is separate and easy to miss",
                            "A student on an F, J, M or Q visa who leaves their days out of the residency count (the "
                            "first 5 calendar years, or later with a statement) files Form 8843, even with no income, "
                            "and so does a spouse or child with them (F-2, J-2, M-2). With a return it goes with it; "
                            "with none it's mailed alone."))
    return sheet


def to_markdown(sheet: Sheet) -> str:
    """The sheet as a page to print or keep: real values, for the student's own use."""
    out = [f"# Nonresident hand-off sheet, {sheet.year}", "",
           "Take this into the tool you file with. taxtrace files nothing and works out no tax.", ""]
    for group, title in GROUPS.items():
        lines = [x for x in sheet.lines if x.group == group]
        if lines:
            out += [f"## {title}", ""]
            out += [f"- {x.where}: {x.what}" + (f" = {x.value}" if x.value else "") +
                    f" ({x.source}, {x.doc} page {x.page})" + (f". {x.note}" if x.note else "") for x in lines]
            out.append("")
    if sheet.treaty:
        out += ["## Treaty articles to check (pointers only)", "", *[f"- {t}" for t in sheet.treaty], ""]
    out += ["## Watch for", "", *[f"- {f.title}: {f.text}" for f in sheet.flags], ""]
    out += ["## Where to file", "", *[f"- {name}: {text}" for name, text in WHERE_TO_FILE], f"- {SPRINTAX_NOTE}", "",
            "## What taxtrace won't do", "", *[f"- {w}" for w in WONT]]
    return "\n".join(out) + "\n"


def masked_entry(line: Line, mask) -> tuple[str, str]:
    """What a line is and its value, for anywhere but the person's own page and file."""
    if line.source == COUNTRY_BOX:
        return COUNTRY_MASKED
    return line.what, mask(line.value) if line.value else ""


def masked(sheet: Sheet, mask) -> dict:
    """The sheet for an assistant: lines and flags as they are, each value and document name masked."""
    data = sheet.to_json()
    for line, own in zip(data["lines"], sheet.lines, strict=True):
        line["what"], line["value"] = masked_entry(own, mask)
        line["doc"] = mask(line["doc"], names=True)
    data["treaty"] = [TREATY_MASKED] if sheet.treaty else []  # no count: it differs by country
    for flag in data["flags"]:
        if flag["kind"] == "state":  # which state is the person's own
            flag["text"], flag["url"] = STATE_GENERIC, ""
    return data
