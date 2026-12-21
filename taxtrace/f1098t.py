"""Form 1098-T, Tuition Statement: what a school received for a student's tuition and what it paid in aid, read by where
it sits.

The layout is the IRS's current one (Rev. 2026): box 1 payments received for qualified tuition and related expenses,
boxes 2 and 3 reserved (printed as bare numbers, never read), box 4 adjustments made for a prior year, box 5
scholarships or grants, box 6 adjustments to scholarships or grants for a prior year, box 7 checked when box 1 includes
amounts for an academic period beginning January to March of the next year, box 8 checked for at least a half-time
student, box 9 checked for a graduate student and box 10 insurance contract reimbursements or refunds. Like the 1098
(`f1098`) it's read from words and their positions: each box is found by its number and the first words of its label,
and its value is what sits under that label. The calendar year is the one printed beside "Form 1098-T".

Only the last four digits of the student's TIN are kept. The checks say whether a value was read and traced to its page;
what the amounts mean for an education credit (Form 8863) is left as questions: taxtrace reads and checks, it never
files, and it doesn't work out the credit.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from decimal import Decimal

from .f1098 import AMOUNT, Label, _inside, _label
from .k1 import EIN, MARKS, ROW, TIN, Value, _marked
from .prior import YEAR, Check, Question, _rows, amount

BOXES = {
    "1": "Payments received for qualified tuition and related expenses", "4": "Adjustments made for a prior year",
    "5": "Scholarships or grants", "6": "Adjustments to scholarships or grants for a prior year",
    "7": "Checked if the amount in box 1 includes amounts for an academic period beginning January-March of next year",
    "8": "Checked if at least half-time student", "9": "Checked if a graduate student",
    "10": "Ins. contract reimb./refund",
}
LABELS = {  # the first words of each box's label, as the form prints them
    "1": "Payments received for", "4": "Adjustments made for", "5": "Scholarships or grants",
    "6": "Adjustments to", "7": "Checked if the amount", "8": "Checked if at least", "9": "Checked if a graduate",
    "10": "Ins. contract reimb",
}
FIELDS = {"filer": "FILER'S name", "filer_tin": "FILER'S employer identification", "student_tin": "STUDENT'S TIN",
          "student": "STUDENT'S name", "account": "Service Provider/Acct"}
AMOUNTS = ("1", "4", "5", "6", "10")
FLAGS = {"7": "next_year_term", "8": "half_time", "9": "graduate"}
DOWN = 28.0  # points: how far below its label the last row's value or checkbox can sit
WIDTH = 130.0  # points: how far right of its label a checkbox's mark can sit
TITLE = 60.0  # points: how far from "Form 1098-T" the year printed beside it can sit
SMALL = re.compile(r"^\d{1,2}$")  # a reserved box's bare number, not an amount


@dataclass
class F1098T:
    file: str
    page: int
    year: int | None = None
    filer: str = ""  # the school
    filer_tin: str = ""  # as printed, "12-3456789"
    student: str = ""
    student_tin: str = ""  # the last four digits only
    account: str = ""
    corrected: bool = False
    amounts: dict[str, Value] = field(default_factory=dict)  # boxes 1, 4, 5, 6 and 10
    flags: dict[str, bool | None] = field(default_factory=dict)  # boxes 7, 8, 9: None when the box wasn't found
    copy_of: int | None = None
    checks: list[Check] = field(default_factory=list)
    questions: list[Question] = field(default_factory=list)

    def check(self, what: str, ok: bool, quote: str = "") -> None:
        """`what` names boxes only; the amounts go in `quote`, which is printed masked."""
        self.checks.append(Check(what, ok, self.page, quote))

    def ask(self, question: str, quote: str = "") -> None:
        self.questions.append(Question(question, self.page, quote))

    @property
    def failed(self) -> list[Check]:
        return [c for c in self.checks if not c.ok]

    def amount(self, box: str) -> Decimal:
        value = self.amounts.get(box)
        return value.amount if value is not None and value.amount is not None else Decimal(0)

    def values(self) -> list[Value]:
        """Every value read off the form, for `k1.verify`."""
        return list(self.amounts.values())

    def to_json(self) -> dict:
        out = asdict(self)
        out["form"] = "1098-T"
        out["amounts"] = {box: {**{k: str(v) if isinstance(v, Decimal) else v for k, v in value.items()},
                                "label": BOXES[box]} for box, value in out["amounts"].items()}
        return out


def is_form(page_text: str) -> bool:
    """Whether a page's text (`text.pages`) could be a Form 1098-T."""
    squeezed = re.sub(r"[^a-z0-9]", "", page_text.lower())
    return "1098t" in squeezed and ("qualifiedtuition" in squeezed or "tuitionstatement" in squeezed)


def read(name: str, pages: dict[int, list[dict]]) -> list[F1098T]:
    """The 1098-Ts among a document's pages, given each page's words by page number; a repeat counts once."""
    found = [f for n, words in sorted(pages.items()) if (f := form(name, n, words)) is not None]
    for n, later in enumerate(found):
        if first := next((f for f in found[:n] if f.copy_of is None and _same(f, later)), None):
            later.copy_of = first.page
            later.questions.clear()
    return found


def _same(a: F1098T, b: F1098T) -> bool:
    return (a.filer_tin, a.student_tin, a.year) == (b.filer_tin, b.student_tin, b.year) and \
        {n: v.quote for n, v in a.amounts.items()} == {n: v.quote for n, v in b.amounts.items()} and \
        a.flags == b.flags


def _street_rows(rows: list[list[dict]]) -> list[float]:
    """The tops of the rows that read "Street address": the filer's first, the student's second."""
    return [row[i]["top"] for row in rows for i, w in enumerate(row)
            if w["text"] == "Street" and i + 1 < len(row) and row[i + 1]["text"] == "address"]


def form(name: str, page: int, words: list[dict]) -> F1098T | None:
    """One Form 1098-T, or None if the page has no box 1 and box 4 labels."""
    rows = _rows(words, 1.5)
    labels = {box: found for box, phrase in LABELS.items() if (found := _label(rows, box, phrase, True))}
    if "1" not in labels or "4" not in labels:
        return None
    labels |= {key: found for key, phrase in FIELDS.items() if (found := _label(rows, key, phrase, False))}
    for key, label in labels.items():  # a box ends where the next box's label starts, right of it or under it
        label.right = min([label.right, *(o.left for o in labels.values()
                                          if abs(o.top - label.top) <= ROW and o.left > label.left)])
        label.right = min(label.right, label.left + (130 if key in FIELDS else 160))  # not into the side panel
    streets = _street_rows(rows)
    for key, label in labels.items():
        under = [o.top for o in labels.values() if o.top > label.top + 2 and o.left < label.right
                 and label.left < o.right]
        if key in ("filer", "student"):  # a name sits above the "Street address" line under it
            under += [t for t in streets if t > label.top + 2 and label.left < 296]
        label.bottom = min(under, default=label.top + DOWN)
    f = F1098T(file=name, page=page)
    for box in AMOUNTS:
        if box in labels and (found := _amount(labels[box], words)) is not None:
            f.amounts[box] = Value(amount(AMOUNT.match(found["text"]).group(1)), page, found["top"], found["x0"],
                                   found["text"])
    for box, attr in FLAGS.items():
        f.flags[attr] = _checked(labels[box], words) if box in labels else None
    _fields(f, labels, words, rows)
    _checks(f)
    return f


def _amount(label: Label, words: list[dict]) -> dict | None:
    """The first amount under a label, past the reserved box numbers printed beside it (a lone "2" or "3")."""
    for w in _inside(label, words):
        if (m := AMOUNT.match(w["text"])) and not m.group(2) and not (SMALL.match(w["text"])
                                                                      and w["x0"] < label.left + 8):
            return w
    return None


def _checked(label: Label, words: list[dict]) -> bool:
    """A check mark in a flag box: in the box's own area, left or right of its label's words."""
    return any(w["text"] in MARKS and label.top - 2 <= w["top"] < label.bottom - 1
               and label.left <= w["x0"] < min(label.right, label.left + WIDTH) for w in words)


def _texts(label: Label | None, words: list[dict]) -> list[str]:
    return [w["text"] for w in _inside(label, words)] if label is not None else []


def _lines(label: Label | None, words: list[dict]) -> str:
    """The first line of text under a name's label."""
    if label is None:
        return ""
    own = _rows([w for w in _inside(label, words)], 1.5)
    return " ".join(w["text"] for w in own[0]) if own else ""


def _fields(f: F1098T, labels: dict[str, Label], words: list[dict], rows: list[list[dict]]) -> None:
    f.filer = _lines(labels.get("filer"), words)
    f.student = _lines(labels.get("student"), words)
    f.filer_tin = next((t for t in _texts(labels.get("filer_tin"), words) if EIN.match(t)), "")
    f.student_tin = next((m.group(1) for t in _texts(labels.get("student_tin"), words)
                          if (m := TIN.match(t))), "")
    f.account = next((t for t in _texts(labels.get("account"), words) if any(c.isdigit() for c in t)), "")
    # "Form1098-T" when a print runs the words together; the year is above box 4, never box 7's "March 2027"
    title = next((w for row in rows for w in row if "1098-t" in w["text"].lower()), None)
    if title is not None:
        near = [w for w in words if YEAR.fullmatch(w["text"]) and abs(w["top"] - title["top"]) <= TITLE
                and w["x0"] > title["x0"] - 80 and w["top"] < labels["4"].top - ROW]
        f.year = int(min(near, key=lambda w: abs(w["top"] - title["top"]))["text"]) if near else None
    if corrected := next((w for w in words if w["text"] == "CORRECTED"), None):
        f.corrected = _marked(words, corrected)


def _checks(f: F1098T) -> None:
    f.check("box 1 or box 5 has an amount", "1" in f.amounts or "5" in f.amounts)
    f.check("the calendar year is printed", f.year is not None)
    f.check("boxes 7, 8 and 9 were found on the page", all(v is not None for v in f.flags.values()))
    if f.amount("1") and f.amount("5"):
        f.check("box 5's scholarships aren't more than box 1's payments", f.amount("5") <= f.amount("1"),
                f"{f.amounts['5'].quote} against {f.amounts['1'].quote}")
    if f.amount("4") and f.amount("1"):
        f.check("box 4's adjustment isn't more than box 1's payments", f.amount("4") <= f.amount("1"),
                f"{f.amounts['4'].quote} against {f.amounts['1'].quote}")
    if f.corrected:
        f.ask("a corrected 1098-T: it replaces the one the school sent first, so read only this one")
    if f.amount("5") > f.amount("1") > 0 or (f.amount("5") and not f.amount("1")):
        f.ask("box 5: scholarships or grants are more than the payments in box 1 (or box 1 is blank): the excess "
              "that paid for anything but tuition and required fees is income, and there is no credit on what "
              "scholarships covered", f.amounts["5"].quote)
    if f.amount("4"):
        f.ask("box 4: payments adjusted for a prior year: it may reduce a credit claimed then, or be income now",
              f.amounts["4"].quote)
    if f.amount("6"):
        f.ask("box 6: scholarships adjusted for a prior year: it may add to the income of that year",
              f.amounts["6"].quote)
    if f.amount("10"):
        f.ask("box 10: insurance reimbursements or refunds lower the expenses that count", f.amounts["10"].quote)
    if f.flags.get("next_year_term"):
        f.ask("box 7 is checked: box 1 includes payments for a term that starts January to March of next year")
    if f.flags.get("graduate"):
        f.ask("box 9 is checked: a graduate student can't claim the American Opportunity credit, only the Lifetime "
              "Learning credit")
    if f.flags.get("half_time") is False and f.flags.get("graduate") is False:
        f.ask("box 8 isn't checked: the American Opportunity credit needs at least half-time enrollment")
