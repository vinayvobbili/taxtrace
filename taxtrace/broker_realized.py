"""A broker's "Realized Gain/Loss" CSV export: one file per account per term.

The file is found by its header, not its name: `Symbol(CUSIP),Security Description,Quantity,Date Acquired,Date Sold,
Proceeds,Cost Basis,Short Term Gain/Loss` (the last column says "Long Term" in the long-term file). A data row has a
quoted, comma-grouped amount like "$26,880.36", a gain like "+$6,882.17" or " -$2,375.04", a trailing comma, and a
Date Acquired that can read "Unknown". Blank lines, the legal disclaimer and the "Date downloaded" line after the
rows are ignored. The account's code sits in the file name (`Realized_Gain_Loss_Account_X00001234_shortTerm.csv`);
only its last four characters are ever kept.

The same page downloaded for all accounts at once is one file for both terms: an `Account` column first, then the
same columns, then `Short Term Gain/Loss,Long Term Gain/Loss`, with each row's gain in one of the two. It is split
into one `Realized` per account and term, the account again cut to its last four characters as each row is read.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

HEADER = ("symbol(cusip)", "security description", "quantity", "date acquired", "date sold", "proceeds", "cost basis")
TERM = re.compile(r"^(short|long) term gain/loss$", re.IGNORECASE)
ACCOUNT = re.compile(r"account_([A-Za-z0-9]+)_(?:short|long)term", re.IGNORECASE)


@dataclass
class Lot:
    symbol: str
    sold: date
    gain: Decimal


@dataclass
class Realized:
    account: str  # the last four characters of the account's code, never more
    term: str  # "short" or "long"
    lots: list[Lot] = field(default_factory=list)

    @property
    def total(self) -> Decimal:
        return sum((lot.gain for lot in self.lots), Decimal(0))

    @property
    def losses(self) -> list[tuple[str, date]]:
        """Each sale at a loss: its symbol and the day sold."""
        return [(lot.symbol, lot.sold) for lot in self.lots if lot.gain < 0 and lot.symbol]


def is_realized(content: str) -> bool:
    return _header(content.lstrip("﻿").splitlines()) is not None


def account_of(name: str) -> str:
    """The last four characters of the account code in a file's name, '????' when there is none."""
    m = ACCOUNT.search(name)
    return m.group(1)[-4:] if m else "????"


def read(name: str, content: str) -> Realized | None:
    """One account's realized sales for one term, or None when the content isn't this export."""
    lines = content.lstrip("﻿").splitlines()
    found = _header(lines)
    if found is None:
        return None
    start, term = found
    out = Realized(account_of(name), term)
    for row in csv.reader(lines[start + 1:]):
        sold, gain = (_day(row[4]), _amount(row[7])) if len(row) >= 8 else (None, None)
        if sold is None or gain is None:  # blank lines, the disclaimer and the download stamp
            continue
        out.lots.append(Lot(row[0].partition("(")[0].strip().upper(), sold, gain))
    return out


def read_all(name: str, content: str) -> list[Realized]:
    """Every account and term in a file: one per-account, per-term export, or the combined one."""
    if found := read(name, content):
        return [found]
    return read_combined(content) or []


def read_combined(content: str) -> list[Realized] | None:
    """The all-accounts export, one `Realized` per account and term (sorted), or None when the content isn't it."""
    lines = content.lstrip("﻿").splitlines()
    start = next((i for i, line in enumerate(lines) if line.strip()), None)
    cells = [c.strip().lower() for c in next(csv.reader([lines[start]]), [])] if start is not None else []
    if cells[:1] != ["account"] or tuple(cells[1:8]) != HEADER or not {"short term gain/loss",
                                                                      "long term gain/loss"} <= set(cells):
        return None
    column = {"short": cells.index("short term gain/loss"), "long": cells.index("long term gain/loss")}
    found: dict[tuple[str, str], Realized] = {}
    for row in csv.reader(lines[start + 1:]):
        sold = _day(row[5]) if len(row) > 5 else None
        account = re.sub(r"[^A-Za-z0-9]", "", row[0])[-4:] if row else ""
        for term, i in column.items():
            gain = _amount(row[i]) if sold and account and i < len(row) else None
            if gain is not None:
                lots = found.setdefault((account, term), Realized(account, term)).lots
                lots.append(Lot(row[1].partition("(")[0].strip().upper(), sold, gain))
    return [found[key] for key in sorted(found)]


def first_line(content: str) -> str:
    """A file's first line with anything on it, every digit shown as #: enough to say why it wasn't read without
    showing an account number or an amount."""
    line = next((ln for ln in content.lstrip("﻿").splitlines() if ln.strip()), "")
    return re.sub(r"\d", "#", line.strip())[:200]


def _header(lines: list[str]) -> tuple[int, str] | None:
    for i, line in enumerate(lines):
        if not line.strip():
            continue
        cells = [c.strip().lower() for c in next(csv.reader([line]), [])]
        last = next((c for c in cells if TERM.match(c)), "")
        if tuple(cells[:7]) == HEADER and last:
            return i, last.split()[0]
        return None  # the header is the first line with anything on it
    return None


def _day(text: str) -> date | None:
    try:
        return datetime.strptime(text.strip(), "%m/%d/%Y").date()
    except ValueError:
        return None


def _amount(text: str) -> Decimal | None:
    """'+$6,882.17' and ' -$2,375.04' (a leading space, a minus, a dollar sign)."""
    cleaned = text.strip().replace("$", "").replace(",", "").replace(" ", "")
    if not re.fullmatch(r"[+-]?\d+(\.\d+)?", cleaned):
        return None
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None
