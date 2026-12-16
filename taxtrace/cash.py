"""Cash on hand: dated snapshots of the cash in each account, and the set-asides (a tax bill, a reserve) that
claim some of it. What's left over is what's free to spend.

Kept in <workspace>/cash/ (snapshots.json, buckets.json), never read as documents. An account is its last 4
characters only: a longer number is refused, so a full account number can't land in the workspace. The Budget tab
shows the amounts; the CLI prints them masked (`cmd_cash`) and no MCP tool or chat path reads this folder.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

KINDS = ("taxable", "retirement")
SNAPSHOTS, BUCKETS = "snapshots.json", "buckets.json"
LAST4 = re.compile(r"[A-Za-z0-9]{1,4}")


@dataclass(frozen=True)
class Account:
    last4: str
    kind: str
    amount: Decimal
    label: str = ""


@dataclass(frozen=True)
class Bucket:
    name: str
    target: Decimal
    set_aside: Decimal = Decimal(0)


@dataclass(frozen=True)
class Snapshot:
    on: date
    accounts: tuple[Account, ...]


def money(text: str) -> Decimal:
    """An amount as typed: `$12,500`, `-40.5`."""
    try:
        value = Decimal(text.strip().replace(",", "").replace("$", ""))
    except InvalidOperation:
        raise ValueError(f"{text!r} isn't an amount") from None
    if not value.is_finite():
        raise ValueError(f"{text!r} isn't an amount")
    return value


def last4(text: str) -> str:
    """The account's last 4 characters. A longer input is refused without being echoed: it may be a whole number."""
    text = text.strip()
    if len(text) > 4:
        raise ValueError(f"give only the last 4 characters of the account number, not {len(text)} of them")
    if not LAST4.fullmatch(text):
        raise ValueError("an account is its last 4 letters or digits")
    return text


def account(spec: str, label: str = "", kind: str = "taxable") -> Account:
    """`LAST4=AMOUNT` -> an account."""
    key, sep, amount = spec.partition("=")
    if not sep:
        raise ValueError(f"{spec!r}: write it as LAST4=AMOUNT")
    if kind not in KINDS:
        raise ValueError(f"the kind is one of {', '.join(KINDS)}, not {kind!r}")
    return Account(last4(key), kind, money(amount), label.strip())


def bucket(spec: str) -> Bucket:
    """`NAME=TARGET[:SETASIDE]` -> a set-aside."""
    name, sep, rest = spec.partition("=")
    if not sep or not name.strip():
        raise ValueError(f"{spec!r}: write it as NAME=TARGET[:SETASIDE]")
    target, _, aside = rest.partition(":")
    return Bucket(name.strip(), money(target), money(aside) if aside.strip() else Decimal(0))


def _folder(home: Path) -> Path:
    from . import workspace

    return home / workspace.CASH


def _read(path: Path) -> list:
    return json.loads(path.read_text()) if path.exists() else []


def load_snapshots(home: Path) -> list[Snapshot]:
    """Every snapshot, oldest first."""
    found = [Snapshot(date.fromisoformat(s["date"]),
                      tuple(Account(a["last4"], a["kind"], Decimal(a["amount"]), a.get("label", ""))
                            for a in s["accounts"]))
             for s in _read(_folder(home) / SNAPSHOTS)]
    return sorted(found, key=lambda s: s.on)


def load_buckets(home: Path) -> list[Bucket]:
    return [Bucket(b["name"], Decimal(b["target"]), Decimal(b["set_aside"])) for b in _read(_folder(home) / BUCKETS)]


def _write(path: Path, rows: list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rows, indent=2) + "\n")


def save_accounts(home: Path, on: date, accounts: list[Account]) -> Snapshot:
    """The cash on `on`: what was already kept for that day stays, an account given again replaces its entry."""
    snaps = {s.on: s for s in load_snapshots(home)}
    kept = {a.last4: a for a in snaps[on].accounts} if on in snaps else {}
    snaps[on] = Snapshot(on, tuple((kept | {a.last4: a for a in accounts}).values()))
    _write(_folder(home) / SNAPSHOTS, [{"date": s.on.isoformat(), "accounts": [
        {"last4": a.last4, "kind": a.kind, "amount": str(a.amount), "label": a.label} for a in s.accounts]}
        for s in sorted(snaps.values(), key=lambda s: s.on)])
    return snaps[on]


def save_buckets(home: Path, new: list[Bucket]) -> list[Bucket]:
    """A bucket given again (same name, any case) replaces the old one."""
    kept = {b.name.lower(): b for b in load_buckets(home)} | {b.name.lower(): b for b in new}
    _write(_folder(home) / BUCKETS, [{"name": b.name, "target": str(b.target), "set_aside": str(b.set_aside)}
                                     for b in kept.values()])
    return list(kept.values())


def newest(snapshots: list[Snapshot]) -> Snapshot | None:
    return max(snapshots, key=lambda s: s.on, default=None)


def summary(snapshot: Snapshot | None, buckets: list[Bucket], today: date) -> dict:
    """What the page shows. Spendable is the taxable cash less the sum of the targets; retirement cash is listed but
    never counted; a negative `free` is the shortfall against the targets."""
    if snapshot is None:
        return {"source": "none", "buckets": [_bucket(b) for b in buckets]}
    taxable = sum((a.amount for a in snapshot.accounts if a.kind == "taxable"), Decimal(0))
    retirement = sum((a.amount for a in snapshot.accounts if a.kind == "retirement"), Decimal(0))
    targets = sum((b.target for b in buckets), Decimal(0))
    return {"source": "workspace", "as_of": snapshot.on.isoformat(), "age_days": max((today - snapshot.on).days, 0),
            "accounts": [{"last4": a.last4, "label": a.label, "kind": a.kind, "amount": float(a.amount)}
                         for a in snapshot.accounts],
            "taxable": float(taxable), "retirement": float(retirement), "targets": float(targets),
            "set_aside": float(sum((b.set_aside for b in buckets), Decimal(0))), "free": float(taxable - targets),
            "buckets": [_bucket(b) for b in buckets]}


def _bucket(b: Bucket) -> dict:
    return {"name": b.name, "target": float(b.target), "set_aside": float(b.set_aside)}


def demo(today: date) -> dict:
    """A made-up household's cash, for the page's Demo data switch."""
    on = date.fromordinal(today.toordinal() - 3)
    snap = Snapshot(on, (Account("4821", "taxable", Decimal(18400), "Initech Checking"),
                         Account("7730", "taxable", Decimal(26000), "Globex Savings"),
                         Account("0156", "retirement", Decimal(9500), "Umbrella IRA cash")))
    return summary(snap, [Bucket("April tax bill", Decimal(12000), Decimal(8000)),
                          Bucket("Rental reserve", Decimal(10000), Decimal(10000))], today)
