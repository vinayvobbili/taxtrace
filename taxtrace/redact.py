"""Mask a tax document's text down to its layout, so it can be shown to someone who mustn't see it.

Every digit becomes `#`, so $12,345.67 reads $##,###.##: the shape of a column stays, the value goes.
Every word that isn't in the vocabulary (words the IRS itself prints in lowercase) becomes `*`s of
the same length, so names, streets, towns, banks and employers go without anyone listing them.
Kept on purpose, because they say what a page is and nothing about whose it is:

- a number right after Form, Schedule, Line, Part, Page or Worksheet (`Form 4562`, `Line 22`), the
  letter-dash forms (`W-2`, `K-1`, `D-400`) and the bare form numbers in FORM_NUMBERS (`1099-INT`);
- a year in a date (`06/15/2019`) or after a word that introduces one (`Tax year 2025`), never a
  bare 1900-2099 that could be a whole-dollar amount.

`terms` are masked first, whatever the vocabulary says: names that are also words (Will, Bill, Grace),
or anything else the person wants gone.

`redact_amounts` is the chat's opt-in "amounts" mode: the same masking, except that a number positively
recognised as money ($1,200, 12,480.00, 523.40), a rate (22%) or an ordinary recent date (04/15/2026) is kept.
It's an allowlist: everything else with a digit stays #, so a bare run of digits, an SSN in any spacing, an EIN,
an account, routing or policy number, a phone or a ZIP code never reads as an amount.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from functools import cache
from importlib import resources

# A word is a run of letters in any script (Zoë, Борис, 王), not just A-Z: those would go through unmasked.
TOKEN = re.compile(r"(?P<num>\d+)|(?P<word>[^\W\d_]+)")
LABEL_BEFORE = re.compile(r"(?<![A-Za-z])(?:form|schedule|sch|line|ln|part|page|pg|worksheet)\.?\s*$", re.I)
# W-2, K-1, D-400: the letter-dash forms, named without "Form" more often than with it.
LETTER_FORM_BEFORE = re.compile(r"(?<![A-Za-z])[WKD]-$")
FORM_NUMBERS = frozenset({"1040", "1098", "1099", "1116", "4562", "4797", "6251", "8582", "8606", "8938", "8949",
                          "8959", "8960", "8995"})
YEAR = re.compile(r"(?:19|20)\d\d")
# A year is kept only where it can't be an amount: in a date, or after a word that introduces one.
YEAR_BEFORE = re.compile(r"(?:\d[/-]|(?<![A-Za-z])(?:year|yr|for|ending|beginning|calendar|tax)\.?\s*)$", re.I)


@cache
def vocabulary() -> frozenset[str]:
    data = resources.files("taxtrace") / "data"
    words: set[str] = set()
    for name in ("vocab.txt", "vocab_extra.txt"):
        for line in (data / name).read_text().splitlines():
            line = line.strip().lower()
            if line and not line.startswith("#"):
                words.add(line)
    return frozenset(words)


@dataclass
class Redaction:
    text: str
    words_kept: int = 0
    words_masked: int = 0
    numbers_kept: int = 0
    numbers_masked: int = 0

    @property
    def masked_share(self) -> float:
        words = self.words_kept + self.words_masked
        return self.words_masked / words if words else 0.0


def _in_amount(text: str, start: int, end: int) -> bool:
    """True when a run of digits is glued to more digits by a comma or a decimal point, or follows a $."""
    before, after = text[max(0, start - 2):start], text[end:end + 2]
    return bool(re.search(r"[$]$|\d[.,]$", before) or re.match(r"[.,]\d", after))


def mask_terms(text: str, terms: list[str]) -> str:
    """`text` with each of `terms` (whole words, any case) turned into *s, longest first."""
    for term in sorted({t.strip() for t in terms if t.strip()}, key=len, reverse=True):
        pattern = re.compile(r"(?<![A-Za-z0-9])" + re.escape(term) + r"(?![A-Za-z0-9])", re.I)
        text = pattern.sub(lambda m: re.sub(r"\S", "*", m.group(0)), text)
    return text


def redact(text: str, terms: list[str] | None = None, vocab: frozenset[str] | None = None,
           bare_years: bool = False) -> Redaction:
    """`bare_years` keeps a year standing on its own, for text that holds no amounts: a file name."""
    vocab = vocabulary() if vocab is None else vocab
    text = mask_terms(text, terms or [])
    out = Redaction(text="")

    def swap(m: re.Match) -> str:
        token = m.group(0)
        if m.group("word"):
            if (len(token) == 1 and token.isascii()) or token.lower() in vocab:  # 王 alone is a name
                out.words_kept += 1
                return token
            out.words_masked += 1
            return "*" * len(token)
        if _in_amount(text, m.start(), m.end()):
            out.numbers_masked += 1
            return "#" * len(token)
        named = (LABEL_BEFORE.search(text, 0, m.start()) or LETTER_FORM_BEFORE.search(text, 0, m.start())
                 or token in FORM_NUMBERS)
        year = YEAR.fullmatch(token) and (bare_years or YEAR_BEFORE.search(text, 0, m.start()))
        if named or year:
            out.numbers_kept += 1
            return token
        out.numbers_masked += 1
        return "#" * len(token)

    out.text = TOKEN.sub(swap, text)
    return out


# -- the "amounts" mode: an allowlist of what reads as money, a rate or an ordinary date

# Not glued to a word, a masked run, another number or a "$": "4417$1,200" and "12-3,456" aren't amounts. Without
# a $, a digit and a space before (the tail of "123 45 6789") rule one out too; with one, a single digit may stand
# before ("W-2 $5,000", "box 1 $800"), but not two ("123 45 $6789").
_GLUED_BEFORE = r"(?<![\w#*.,/$@%-])(?<!\d\s[-/.]\s)"  # "123 - 45 - $6789"
_FREE_BEFORE = _GLUED_BEFORE + r"(?<!\d\s)(?<![-/.]\s)"
_FREE_AFTER = r"(?![\w#*/@$%]|[.,]\d|-\d|\s?\d)"
MONEY = re.compile(
    r"(?:" + _GLUED_BEFORE + r"(?<!\d\d\s)(?:-|\()?\$\s?"
    r"(?P<dollars>\d{1,3}(?:\.\d{1,2})?[kKmM]|\d{1,3}(?:,\d{3})+(?:\.\d{2})?|\d{1,7}(?:\.\d{2})?)"  # $85k, $1.2M
    r"|" + _FREE_BEFORE + r"(?:-|\()?"
    r"(?P<plain>\d{1,3}(?:,\d{3})+(?:\.\d{2})?|\d{1,7}\.\d{2}))"  # no $: grouped by commas, or with cents
    + _FREE_AFTER)
# A year kept on its own stands free the same way: the "2019" of "123-45-2019" is an SSN's tail, not a year.
FREE_YEAR = re.compile(_FREE_BEFORE + r"(?:19|20)\d\d" + _FREE_AFTER)
MAX_LABELLED = 5  # "Line 22", "Form 8949": a longer number after a label is masked, whatever the label says
MAX_DOLLAR_DIGITS = 8  # $99,999,999.99 at most: a 9-digit amount could be an SSN or an EIN written with commas
RATE = re.compile(_FREE_BEFORE + r"\d{1,2}(?:\.\d{1,2})?\s?%")
_MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
DATE = re.compile(
    _FREE_BEFORE + r"(?:(?P<m>\d{1,2})/(?P<d>\d{1,2})(?:/(?P<y>\d{4}|\d{2}))?"
    r"|(?P<iy>\d{4})-(?P<im>\d{2})-(?P<id>\d{2})"
    r"|(?<![A-Za-z])" + _MONTH + r"\s(?P<nd>\d{1,2})(?:,?\s(?P<ny>\d{4}))?)" + _FREE_AFTER, re.I)
# Recent years only: a date further back is more likely someone's birth than a tax deadline.
YEARS_BACK, YEARS_AHEAD = 6, 2
# A date or a year near one of these words is a birth date: masked whatever it looks like.
BIRTH = re.compile(r"birth|born|(?<![A-Za-z])d\.?o\.?b(?![A-Za-z])|(?<![A-Za-z])age(?![A-Za-z])", re.I)
BIRTH_REACH = 60  # characters before a date, on its own line, that a birth word reaches
# Right after one of these (only punctuation between), what looks like money is an identifier: "Policy no. 1,234,567"
ID_BEFORE = re.compile(r"(?<![A-Za-z])(?:ssn|itin|tin|ein|account|acct|a/c|routing|aba|policy|claim|loan|member|id|"
                       r"identification|certificate|contract|card|number|no|num|ref|reference|#)[^\w\n]{0,4}$", re.I)


def _birth_near(text: str, start: int, end: int) -> bool:
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", end)
    line_end = len(text) if line_end < 0 else line_end
    return bool(BIRTH.search(text, max(line_start, start - BIRTH_REACH), min(line_end, end + 20)))


def _ordinary_date(m: re.Match, today: date) -> bool:
    month = m.group("m") or m.group("im")
    day = m.group("d") or m.group("id") or m.group("nd")
    year = m.group("y") or m.group("iy") or m.group("ny")
    if month and not 1 <= int(month) <= 12:
        return False
    if not 1 <= int(day) <= 31:
        return False
    if year:
        full = int(year) + (2000 if len(year) == 2 else 0)
        return today.year - YEARS_BACK <= full <= today.year + YEARS_AHEAD
    return True


def amount_spans(text: str, today: date | None = None) -> list[tuple[int, int]]:
    """Where `text` holds money, a rate or an ordinary date that the "amounts" mode keeps; nothing else."""
    today = today or date.today()
    spans = []
    for m in MONEY.finditer(text):
        whole = (m.group("dollars") or m.group("plain")).split(".")[0]
        if sum(c.isdigit() for c in whole) <= MAX_DOLLAR_DIGITS:
            spans.append(m.span())
    spans += [m.span() for m in RATE.finditer(text)]
    spans += [m.span() for m in DATE.finditer(text) if _ordinary_date(m, today) and not _birth_near(text, *m.span())]
    return [(s, e) for s, e in spans if not ID_BEFORE.search(text, max(0, s - 30), s)]


def redact_amounts(text: str, terms: list[str] | None = None, vocab: frozenset[str] | None = None,
                   today: date | None = None) -> Redaction:
    """`redact` with a bare year kept, except that the digits `amount_spans` finds are kept too, and a year near a
    birth word is masked. Names, places and every other number are masked as before. Fails closed: a number it
    can't place is masked."""
    vocab = vocabulary() if vocab is None else vocab
    text = mask_terms(text, terms or [])
    spans = amount_spans(text, today)
    years = {m.span() for m in FREE_YEAR.finditer(text)}
    out = Redaction(text="")

    def swap(m: re.Match) -> str:
        token = m.group(0)
        if m.group("word"):
            if (len(token) == 1 and token.isascii()) or token.lower() in vocab:  # 王 alone is a name
                out.words_kept += 1
                return token
            out.words_masked += 1
            return "*" * len(token)
        if any(s <= m.start() and m.end() <= e for s, e in spans):
            out.numbers_kept += 1
            return token
        glued = _in_amount(text, m.start(), m.end())  # part of a number that isn't money: "123,45,6789"
        named = not glued and (token in FORM_NUMBERS or (len(token) <= MAX_LABELLED and (
            LABEL_BEFORE.search(text, 0, m.start()) or LETTER_FORM_BEFORE.search(text, 0, m.start()))))
        year = m.span() in years and not _birth_near(text, m.start(), m.end())
        if named or year:
            out.numbers_kept += 1
            return token
        out.numbers_masked += 1
        return "#" * len(token)

    out.text = TOKEN.sub(swap, text)
    return out
