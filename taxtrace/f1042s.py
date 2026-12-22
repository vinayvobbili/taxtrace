"""Form 1042-S, Foreign Person's U.S. Source Income Subject to Withholding: what a university or employer reported
paying a nonresident, read by where each value sits under its label.

A student gets one for a scholarship or fellowship (box 1 income code 16) or for pay a treaty exempts from tax (codes
17 to 20). Like the W-2 (`w2`), each box is found by its number and the first words of its label, and its value is the
first word of the right shape under the label, or beside it on its row, before the next label. Read: the income code
(1), gross income (2), the chapter 3 exemption code and tax rate (3a, 3b), the chapter 4 exemption code (4a), federal
tax withheld (7a), the total withholding credit (10), the withholding agent's EIN and name (12a, 12d) and the
recipient's country code (13b); and from the band above box 1, the unique form identifier, the AMENDED box and the
amendment number, so an amended form replaces its original on the hand-off sheet (nonres_dupes). Box 4a's chapter 4
code, beside 3a, is shown on the sheet but never taken for 3a's: only 3a's 04 is the treaty code.

The recipient's name, address, taxpayer ID, date of birth and account number (13a to 13p) are never read. Copies on a
page are the same form: the first is read.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from decimal import Decimal

from . import codes1042s
from .k1 import MARKS, Value
from .prior import YEAR, Check, Question, _rows, amount
from .w2 import DOWN, LEFT, MONEY, NAME_GAP, NEAR_ROW, ROW, Place, _squeezed

# each box: the words of its label, and the shape of its value
BOXES = {
    "1": (("income",), r"\d{2}", "Income code"),
    "2": (("gross", "income"), None, "Gross income"),
    "3a": (("exemption", "code"), r"\d{2}", "Chapter 3 exemption code"),
    "3b": (("tax", "rate"), r"\d{1,2}\.\d{2}", "Chapter 3 tax rate"),
    "4a": (("exemption", "code"), r"\d{2}", "Chapter 4 exemption code"),  # FATCA's, never the treaty code
    "7a": (("federal", "tax", "withheld"), None, "Federal tax withheld"),
    "10": (("total", "withholding", "credit"), None, "Total withholding credit"),
    "12a": (("withholding", "agent's", "EIN"), r"\d{2}-?\d{7}", "Withholding agent's EIN"),
    "13b": (("recipient's", "country", "code"), r"[A-Z]{2}", "Recipient's country code"),
}
CODED = ("1", "3a", "3b", "4a", "12a", "13b")  # boxes that hold a code, a rate or an ID, not an amount
AMOUNTS = ("2", "7a", "10")
NAME_BOX = "12d"
LABEL_START = re.compile(r"^\d{1,2}[a-z]?$")
GLUED = re.compile(r"^(\d{1,2}[a-z]?)([A-Z].*)$")
CHAR = 3.9  # points: about a digit's width at the form's size
GLUE = 6.0 # points: a label's first word starts this close after its box number
TOP = 72.0  # points: the band above box 1 with the title, the unique form identifier and the AMENDED box
BAND = 13.0  # points: how far above or under its label in that band a value can sit
UFI = re.compile(r"\d{10}")  # the unique form identifier: "numeric and exactly 10 digits long"
AMENDMENT = re.compile(r"(?:AMENDMENT)?(?:NO\.)?(\d)")  # its one-digit number, alone or run into its label


@dataclass
class F1042S:
    file: str
    page: int
    year: int | None = None
    agent: str = ""  # the withholding agent's name, box 12d
    unique_id: str = ""  # the unique form identifier: an amended form keeps its original's
    amended: bool = False  # the AMENDED box is checked
    amendment: int = 0  # the amendment number, 1 for the first
    amounts: dict[str, Value] = field(default_factory=dict)
    codes: dict[str, Value] = field(default_factory=dict)  # the income code, exemption code, rate, EIN and country
    copy_of: int | None = None
    checks: list[Check] = field(default_factory=list)
    questions: list[Question] = field(default_factory=list)

    def check(self, what: str, ok: bool, quote: str = "") -> None:
        self.checks.append(Check(what, ok, self.page, quote))

    def ask(self, question: str, quote: str = "") -> None:
        self.questions.append(Question(question, self.page, quote))

    @property
    def failed(self) -> list[Check]:
        return [c for c in self.checks if not c.ok]

    def amount(self, box: str) -> Decimal:
        value = self.amounts.get(box)
        return value.amount if value is not None and value.amount is not None else Decimal(0)

    def code(self, box: str) -> str:
        value = self.codes.get(box)
        return value.quote if value is not None else ""

    def hide_country(self, line: str) -> str:
        """A check's or a question's text with the country code (box 13b) as **: it is the person's own, and the
        masking keeps a code that is also a word (IN)."""
        country = self.code("13b")
        return re.sub(rf"\b{re.escape(country)}\b", "**", line) if country else line

    def values(self) -> list[Value]:
        """Every value read off the form, for `k1.verify`."""
        return [*self.amounts.values(), *self.codes.values()]

    def to_json(self) -> dict:
        out = asdict(self)
        out["form"] = "1042-S"
        for kind in ("amounts", "codes"):
            out[kind] = {box: {k: str(v) if isinstance(v, Decimal) else v for k, v in value.items()}
                         | {"label": BOXES[box][2]} for box, value in out[kind].items()}
        return out


def is_form(page_text: str) -> bool:
    """Whether a page's text (`text.pages`) could hold a 1042-S."""
    return "1042-S" in page_text and "sourceincomesubjecttowithholding" in _squeezed(page_text)


def _unglued(words: list[dict]) -> list[dict]:
    """The words with a box number apart from its label: the form prints them a point or two apart, and a PDF reader
    can join them ("3aExemption")."""
    out = []
    for w in words:
        if m := GLUED.match(w["text"]):
            cut = w["x0"] + len(m.group(1)) * CHAR
            out += [{**w, "text": m.group(1), "x1": cut}, {**w, "text": m.group(2), "x0": cut}]
        else:
            out.append(w)
    return out


def _labels(rows: list[list[dict]]) -> list[Place]:
    """Every label on the page: a box number with a word right after it. They bound each other's values."""
    found = []
    for row in rows:
        for i, w in enumerate(row[:-1]):
            nxt = row[i + 1]
            if LABEL_START.match(w["text"]) and nxt["text"][:1].isalpha() and nxt["x0"] - w["x1"] < GLUE:
                found.append(Place(w["text"], w["x0"], w["x1"], w["top"]))
    return found


def _targets(rows: list[list[dict]], wanted: dict[str, tuple[str, ...]]) -> dict[str, Place]:
    """The first place each wanted box's number and label words sit together on a row; its x1 ends the label."""
    out: dict[str, Place] = {}
    for row in rows:
        for i, w in enumerate(row):
            for box, label in wanted.items():
                if box in out or w["text"].lower() != box:
                    continue
                words = row[i + 1:i + 1 + len(label)]
                same = len(words) == len(label) and all(_squeezed(a["text"]) == _squeezed(b)
                                                        for a, b in zip(words, label, strict=True))
                if same:
                    out[box] = Place(box, w["x0"], words[-1]["x1"], w["top"])
    return out


def _bound(place: Place, labels: list[Place]) -> None:
    """A box ends at the next label right of it on about its row, and under it in its column."""
    place.right = min([612.0, *(o.x0 - LEFT for o in labels if abs(o.top - place.top) <= NEAR_ROW and o.x0 > place.x1)])
    below = [o.top for o in labels if o.top > place.top + ROW and place.x0 - LEFT <= o.x0 < place.right]
    place.bottom = min([place.top + DOWN, *below])


def _value(place: Place, words: list[dict], shape: re.Pattern) -> dict | None:
    """The first word of the box's shape under its label, or beside it on its row."""
    near = [w for w in words if (place.top + ROW < w["top"] < place.bottom
                                 or (abs(w["top"] - place.top) <= ROW and w["x0"] > place.x1))
            and place.x0 - LEFT <= w["x0"] < place.right and shape.fullmatch(w["text"])]
    return min(near, key=lambda w: (round(w["top"]), w["x0"]), default=None)


def _worth(word: dict, page: int, money: bool) -> Value:
    return Value(amount(word["text"].lstrip("$")) if money else None, page, word["top"], word["x0"], word["text"])


def _agent(rows: list[list[dict]], words: list[dict], labels: list[Place]) -> str:
    """The withholding agent's name: the first row of words under box 12d's label, up to a gap."""
    place = _targets(rows, {NAME_BOX: ("withholding", "agent's", "name")}).get(NAME_BOX)
    if place is None:
        return ""
    _bound(place, labels)
    under = _rows([w for w in words if place.top + ROW < w["top"] < place.bottom
                   and place.x0 - LEFT <= w["x0"] < place.right], 1.5)
    kept: list[dict] = []
    for w in under[0] if under else []:
        if kept and w["x0"] - kept[-1]["x1"] > NAME_GAP:
            break
        kept.append(w)
    return " ".join(w["text"] for w in kept)


def form(name: str, page: int, words: list[dict]) -> F1042S | None:
    """One 1042-S, or None if the page has no income code and no gross income under their labels."""
    rows = _rows(_unglued(words), 1.5)
    labels = _labels(rows)
    places = _targets(rows, {box: label for box, (label, _, _) in BOXES.items()})
    f = F1042S(file=name, page=page)
    for box, place in places.items():
        _bound(place, labels)
        shape = BOXES[box][1]
        word = _value(place, words, re.compile(shape) if shape else MONEY)
        if word is not None:
            (f.codes if box in CODED else f.amounts)[box] = _worth(word, page, box not in CODED)
    if "1" not in f.codes and "2" not in f.amounts:
        return None
    f.agent = _agent(rows, words, labels)
    title = next((w for w in words if w["text"].endswith("1042-S") and w["top"] < 70), None)
    if title:
        near = [w for w in words if abs(w["top"] - title["top"]) <= 30 and YEAR.fullmatch(w["text"])]
        f.year = int(near[0]["text"]) if near else None
    _amended(f, words)
    _checks(f)
    return f


def _word(words: list[dict], text: str, after: dict | None = None) -> dict | None:
    """The first word starting `text` in the form's top band (a reader can run "UNIQUE FORM" together), right after
    `after` on its row if given."""
    return next((w for w in sorted(words, key=lambda w: (w["top"], w["x0"])) if w["text"].startswith(text)
                 and w["top"] < TOP
                 and (after is None or (abs(w["top"] - after["top"]) <= 2 and 0 < w["x0"] - after["x1"] < GLUE))),
                None)


def _amended(f: F1042S, words: list[dict]) -> None:
    """The top band: UNIQUE FORM IDENTIFIER (10 digits by its label), the AMENDED box and AMENDMENT NO. A value sits
    on the label's row or just above or under it, before the next label."""
    unique, amended, number = _word(words, "UNIQUE"), _word(words, "AMENDED"), _word(words, "AMENDMENT")
    near = lambda w, label: abs(w["top"] - label["top"]) <= BAND  # noqa: E731
    if unique is not None:
        end = amended["x0"] if amended is not None else unique["x0"] + 120
        f.unique_id = next((w["text"] for w in words if UFI.fullmatch(w["text"]) and near(w, unique)
                            and unique["x0"] - LEFT <= w["x0"] < end), "")
    if amended is not None:
        end = number["x0"] if number is not None else amended["x1"] + 40
        f.amended = any(w["text"] in MARKS and near(w, amended) and amended["x1"] <= w["x0"] < end for w in words)
    if number is not None:
        no = _word(words, "NO.", number) or number
        found = next((m.group(1) for w in words if (m := AMENDMENT.fullmatch(w["text"])) and near(w, number)
                      and number["x0"] - LEFT <= w["x0"] < no["x1"] + 60), "")
        f.amendment = int(found) if found else 0


def _checks(f: F1042S) -> None:
    f.check("box 1 has an income code", "1" in f.codes)
    f.check("box 2 has the gross income", "2" in f.amounts)
    f.check("the tax year is printed", f.year is not None)
    if "7a" in f.amounts and "2" in f.amounts:
        f.check("box 7a is no more than box 2", f.amount("7a") <= f.amount("2"),
                f"{f.amounts['7a'].quote} against {f.amounts['2'].quote}")
    if f.amended or f.amendment:
        f.ask("an amended 1042-S" + (f" (amendment {f.amendment})" if f.amendment else "") + ": it replaces the form "
              "it amends in full, so the hand-off sheet uses only this one")
    code = f.code("1")
    if code and code != codes1042s.SCHOLARSHIP and code not in codes1042s.PAY:
        f.ask(f"box 1 income code {codes1042s.income(code)} isn't a scholarship or pay for study: the hand-off sheet "
              "doesn't place it", code)
    exemption = f.code("3a")
    if exemption == codes1042s.TREATY:
        f.ask("box 3a has exemption code 04, a tax treaty: the payer withheld less or nothing because of it, so check "
              "that the treaty covers you (Schedule OI, item L) and keep a copy of what you gave the payer", exemption)
    elif exemption and exemption not in codes1042s.ORDINARY:
        f.ask(f"box 3a has exemption code {codes1042s.exemption(exemption)}, which isn't a tax treaty: ask the payer "
              "why it was used", exemption)
    elif not exemption and "1" in f.codes:
        chapter4 = f.code("4a")
        f.ask("box 3a's exemption code couldn't be read, so whether the payer used the treaty code (04) isn't known: "
              "read it off the form" + (f" (box 4a's {chapter4} is the chapter 4 code, a different one)"
                                        if chapter4 else ""), chapter4)


def read(name: str, pages: dict[int, list[dict]]) -> list[F1042S]:
    """The 1042-Ss among a document's pages, given each page's words by page number; a repeat counts once."""
    found = [f for n, words in sorted(pages.items()) if (f := form(name, n, words)) is not None]
    for n, later in enumerate(found):
        if first := next((f for f in found[:n] if f.copy_of is None and _same(f, later)), None):
            later.copy_of = first.page
            later.questions.clear()
    return found


def _same(a: F1042S, b: F1042S) -> bool:
    quotes = lambda f: {k: v.quote for k, v in {**f.amounts, **f.codes}.items()}  # noqa: E731
    return quotes(a) == quotes(b)
