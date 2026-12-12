"""The Insights screen's figures, year by year, from what taxtrace already saved: nothing is read from a document here,
nothing is written, and nothing goes to a model (the page shows it on this computer only, as it shows the moves).

A year comes from one of two places. A filed year is its return as `prior` saved it (carryforwards/<return>.json):
Form 1040's lines, each Schedule E property, the depreciation schedule and the D-400. The year being prepared is its
builds (agi/, tax/, schedule-e/, d400/, estimates/), marked projected while any of their lines is an estimate. The
year's W-2s (forms/) add what a return doesn't print: the 401(k) and HSA put in before tax (box 12) and Social
Security and Medicare (boxes 4 and 6). Where a figure can be worked out from the lines read (the deductions as line
11 less line 15, what's owed as line 24 less line 33), it is, and it's marked derived with how; what can't be is None,
with the reason in plain words. Every amount is in whole dollars.
"""

from __future__ import annotations

import json
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

from . import brackets, workspace

PRETAX_401K = ("D", "E", "F", "G", "S")  # box 12's codes for pay put in a retirement plan before tax
PRETAX_HSA = ("W",)  # box 12's code for HSA money through payroll
# a filed year's Form 1040 lines, by what they hold: the first number the return has wins (2025 on, then 2021 to 2024)
LINE_NAMES = {
    "wages": ("1z", "1"), "interest": ("2b",), "dividends": ("3b",), "gains": ("7", "7a"), "schedule_1": ("8",),
    "total": ("9",), "adjustments": ("10",), "agi": ("11", "11a", "11b"), "deduction": ("12e", "12", "12a", "12c"),
    "qbi": ("13a", "13"), "taxable": ("15",), "tax": ("16",), "line_18": ("18",), "child_credit": ("19",),
    "credits_3": ("20",), "line_22": ("22",), "other_taxes": ("23",), "total_tax": ("24",), "withheld": ("25d",),
    "estimated": ("26",), "refundable": ("32",), "payments": ("33",), "overpaid": ("34",),
}
# a filed return leaves a line with nothing on it empty, so an unread line among these is zero
EMPTY_IS_ZERO = ("interest", "dividends", "gains", "schedule_1", "adjustments", "qbi", "child_credit", "credits_3",
                 "other_taxes", "estimated", "refundable")
NEEDED = {"agi": "line 11 (adjusted gross income)", "taxable": "line 15 (taxable income)",
          "total_tax": "line 24 (total tax)"}


def dollars(value: object) -> int | None:
    """A saved amount ("1234.56", 1234, Decimal) in whole dollars, None when there is none."""
    if value is None or value == "":
        return None
    try:
        return int(Decimal(str(value)).quantize(Decimal(1), ROUND_HALF_UP))
    except (InvalidOperation, ValueError):
        return None


def _load(path: Path) -> dict | list | None:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def _rows(folder: Path) -> list[dict]:
    return [row for p in sorted(folder.glob("*.json")) if isinstance(rows := _load(p), (list, dict))
            for row in (rows if isinstance(rows, list) else [rows]) if isinstance(row, dict)] if folder.is_dir() else []


def _by_year(folder: Path) -> dict[int, dict]:
    """A build folder's <year>.json files, by year."""
    return {int(p.stem): data for p in sorted(folder.glob("[0-9][0-9][0-9][0-9].json"))
            if isinstance(data := _load(p), dict)} if folder.is_dir() else {}


def gather(home: Path) -> dict:
    """Everything the screen reads, from the workspace's saved files."""
    carried = home / workspace.CARRYFORWARDS
    returns = [r for p in sorted(carried.glob("*.json")) if not p.name.startswith("projected-")
               and isinstance(r := _load(p), dict) and r.get("year")] if carried.is_dir() else []
    projected = {int(p.stem.removeprefix("projected-")): r for p in sorted(carried.glob("projected-*.json"))
                 if p.stem.removeprefix("projected-").isdigit() and isinstance(r := _load(p), dict)} \
        if carried.is_dir() else {}
    filing = {int(p.name[:4]): (_load(p) or {}).get("filing", "")
              for p in sorted((home / workspace.FOREIGN).glob("[0-9][0-9][0-9][0-9]-confirmed.json"))} \
        if (home / workspace.FOREIGN).is_dir() else {}
    return {"returns": returns, "projected": projected, "forms": _rows(home / workspace.FORMS), "filing": filing,
            **{name: _by_year(home / folder) for name, folder in (
                ("agi", workspace.AGI), ("tax", workspace.TAX), ("rental", workspace.SCHEDULE_E),
                ("d400", workspace.D400), ("estimates", workspace.ESTIMATES), ("moves", workspace.MOVES))}}


# -- one year's lines


def _filed_lines(ret: dict) -> dict[str, int]:
    raw = {k: dollars(v) for k, v in ((ret.get("f1040") or {}).get("lines") or {}).items()}
    out = {}
    for name, numbers in LINE_NAMES.items():
        found = next((raw[n] for n in numbers if raw.get(n) is not None), None)
        if found is None and name in EMPTY_IS_ZERO:
            found = 0
        if found is not None:
            out[name] = found
    return out


def _built_lines(year: int, saved: dict) -> tuple[dict[str, int], bool, list[str]]:
    """A year being prepared: its `agi` parts and `tax` lines by name; whether any is an estimate; what's missing."""
    numbers = {n: name for name, ns in LINE_NAMES.items() for n in ns}
    out, estimate, missing = {}, False, []
    agi = saved["agi"].get(year) or {}
    for part in agi.get("parts", []):
        name = numbers.get(part.get("line", ""))
        if name and (amount := dollars(part.get("amount"))) is not None:
            out[name] = amount
            estimate |= part.get("status") != "ready"
        elif name:
            missing.append(f"line {part.get('line')} ({str(part.get('what', '')).lower()}) isn't worked out yet")
    for line in (saved["tax"].get(year) or {}).get("lines", []):
        name = numbers.get(line.get("line", ""))
        if name and (amount := dollars(line.get("amount"))) is not None:
            out[name] = amount
            estimate |= line.get("status") != "ready"
    return out, estimate, missing


def _derive(lines: dict[str, int], derived: dict[str, str]) -> None:
    """The lines that follow from others, each marked with how it was worked out."""
    def put(name: str, value: int, how: str) -> None:
        lines[name] = value
        derived[name] = how

    parts = ("wages", "interest", "dividends", "gains", "schedule_1")
    if "total" not in lines and all(p in lines for p in parts):
        put("total", sum(lines[p] for p in parts), "lines 1z, 2b, 3b, 7 and 8 added up")
    if "agi" not in lines and "total" in lines:
        put("agi", lines["total"] - lines.get("adjustments", 0), "line 9 less line 10")
    if "agi" in lines and "taxable" in lines:
        put("deductions", lines["agi"] - lines["taxable"], "line 11 less line 15")
    if "total_tax" not in lines and "line_22" in lines:
        put("total_tax", lines["line_22"] + lines.get("other_taxes", 0), "line 22 plus line 23")
    if "line_22" in lines and ("line_18" in lines or "tax" in lines):
        credits, how = lines.get("line_18", lines.get("tax", 0)) - lines["line_22"], "line 18 less line 22"
    else:
        credits, how = lines.get("child_credit", 0) + lines.get("credits_3", 0), "lines 19 and 20 added up"
    if credits:
        put("credits", credits, how)
    if "payments" not in lines and "withheld" in lines:
        put("payments", lines["withheld"] + lines.get("estimated", 0) + lines.get("refundable", 0),
            "lines 25d, 26 and 32 added up")
    if "payments" in lines and "total_tax" in lines:
        put("balance", lines["payments"] - lines["total_tax"], "line 33 less line 24: a refund above zero, owed below")


# -- what the W-2s, the pay stub and the state return add


def _w2s(forms: list[dict], year: int) -> list[dict]:
    return [f for f in forms if f.get("year") == year and f.get("copy_of") is None
            and (f.get("form") == "W-2" or ("employer" in f and "amounts" in f and "form" not in f))]


def _box(form: dict, box: str) -> int:
    return dollars(((form.get("amounts") or {}).get(box) or {}).get("amount")) or 0


def _code(form: dict, codes: tuple[str, ...]) -> int:
    return sum(dollars(((form.get("box_12") or {}).get(c) or {}).get("amount")) or 0 for c in codes)


def _payroll(fig: dict, forms: list[dict], year: int) -> None:
    """The 401(k), HSA, Social Security and Medicare: from the year's W-2s, or (pre-tax pay only) the pay stub."""
    w2s, derived = _w2s(forms, year), fig["derived"]
    if w2s:
        fig["k401"], fig["hsa"] = sum(_code(f, PRETAX_401K) for f in w2s), sum(_code(f, PRETAX_HSA) for f in w2s)
        fig["fica"] = sum(_box(f, "4") + _box(f, "6") for f in w2s)
        fig["from"]["payroll"] = f"{len(w2s)} W-2{'s' if len(w2s) > 1 else ''} for {year}"
        return
    stub = max((f for f in forms if f.get("form") == "paystub" and f.get("year") == year and f.get("paid")),
               key=lambda f: f["paid"], default=None)
    pretax = dollars(((stub or {}).get("deferred") or {}).get("pretax", {}).get("year_to_date"))
    taxable = dollars(((stub or {}).get("taxable_wages") or {}).get("year_to_date"))
    if pretax and taxable and fig["lines"].get("wages"):
        fig["k401"] = round(pretax * fig["lines"]["wages"] / taxable)
        derived["k401"] = f"the pay stub of {stub['paid']}'s pre-tax pay, at its share of the year's wages"
        fig["from"]["payroll"] = f"the pay stub of {stub['paid']}"
    fig["missing"].append(f"Social Security and Medicare: {year}'s W-2s aren't read yet (boxes 4 and 6)")
    if fig["k401"] is None:
        fig["missing"].append(f"the 401(k) and HSA: {year}'s W-2s aren't read yet (box 12)")


def _state(fig: dict, ret: dict | None, saved: dict, forms: list[dict]) -> None:
    year = fig["year"]
    filed = {k: dollars(v) for k, v in (((ret or {}).get("d400") or {}).get("lines") or {}).items()}
    built = {row.get("line"): dollars(row.get("amount")) for row in (saved["d400"].get(year) or {}).get("lines", [])}
    for lines, where in ((filed, "the filed D-400"), (built, "the D-400 build")):
        found = next((lines[n] for n in ("17", "15") if lines.get(n) is not None), None)
        if found is not None:
            fig["state"], fig["state_kind"], fig["from"]["state"] = found, "tax", where
            return
    withheld = [f for f in _w2s(forms, year) if _box(f, "17")]
    if withheld:
        fig["state"], fig["state_kind"] = sum(_box(f, "17") for f in withheld), "withheld"
        fig["derived"]["state"] = "withheld from pay (W-2 box 17): the year's state return isn't read"
        return
    fig["missing"].append("state income tax: no D-400 read for the year, and no W-2 box 17")


# -- the rentals


RENTAL_LINES = {"rent": (3,), "interest": (12, 13), "taxes": (16,), "insurance": (9,), "repairs": (7, 14),
                "depreciation": (18,)}


def rental(saved: dict) -> dict:
    """One property's year from a saved Schedule E (`schedule_e.Rental.to_json`)."""
    lines = {int(k): dollars((v or {}).get("amount")) or 0 for k, v in (saved.get("lines") or {}).items()
             if str(k).isdigit()}
    out = {k: sum(lines.get(n, 0) for n in ns) for k, ns in RENTAL_LINES.items()}
    expenses = dollars(saved.get("total_expenses"))
    expenses = sum(v for n, v in lines.items() if 5 <= n <= 19) if expenses is None else expenses
    out["other"] = expenses - sum(out[k] for k in ("interest", "taxes", "insurance", "repairs", "depreciation"))
    out["bills"] = expenses - out["depreciation"]
    out["net"] = out["rent"] - expenses
    return {"address": saved.get("address") or "", **out}


def _rentals(fig: dict, ret: dict | None, saved: dict) -> None:
    year = fig["year"]
    props = [rental(r) for r in (ret or {}).get("rentals", [])] if ret else \
        ([rental(saved["rental"][year])] if year in saved["rental"] else [])
    if not props:
        return
    keys = ("rent", "interest", "taxes", "insurance", "repairs", "depreciation", "other", "bills", "net")
    fig["rental"] = {**{k: sum(p[k] for p in props) for k in keys}, "properties": props,
                     "open": 0 if ret else len(saved["rental"][year].get("questions", []))}
    if ret and ret.get("assets"):
        fig["rental"]["accumulated"] = sum(dollars(a.get("accumulated")) or 0 for a in ret["assets"])
        fig["from"]["accumulated"] = "the filed depreciation schedule"
    elif year in saved["projected"]:
        rows = [y for a in saved["projected"][year].get("assets", []) for y in a.get("years", [])
                if y.get("year") == year]
        if rows:
            fig["rental"]["accumulated"] = sum(dollars(y.get("accumulated")) or 0 for y in rows)
            fig["from"]["accumulated"] = "the depreciation schedule rolled forward (projected)"


# -- the filing status


def _filing(fig: dict, saved: dict) -> None:
    year, lines = fig["year"], fig["lines"]
    if saved["filing"].get(year):
        fig["filing"], fig["filing_from"] = saved["filing"][year], "confirmed"
    elif found := brackets.filing_from_deduction(year, lines.get("deduction")):
        fig["filing"], fig["filing_from"] = found, "the standard deduction on line 12"
    # a deduction that is no status's standard one was itemized: money spent on what Schedule A lists
    fig["itemized"] = lines.get("deduction") is not None and year in brackets.STANDARD and \
        brackets.filing_from_deduction(year, lines["deduction"]) is None


# -- every year


def year_figures(year: int, saved: dict) -> dict:
    """One year's figures: the return's lines by name, what's derived and how, the payroll, state and rental parts,
    and what's missing in plain words."""
    ret = max((r for r in saved["returns"] if r.get("year") == year and r.get("f1040")),
              key=lambda r: len((r.get("f1040") or {}).get("lines") or {}), default=None)
    fig = {"year": year, "kind": "filed" if ret else "built", "projected": False, "lines": {}, "derived": {},
           "from": {}, "missing": [], "k401": None, "hsa": None, "fica": None, "state": None, "state_kind": None,
           "rental": None, "filing": None, "filing_from": None, "itemized": False}
    if ret:
        fig["lines"], fig["from"]["return"] = _filed_lines(ret), ret.get("file", "")
        if "wages" not in fig["lines"]:
            fig["missing"].append("the wages line wasn't read on the filed return: run `taxtrace prior` again, "
                                  "it reads the 2021 to 2024 forms now")
    else:
        fig["lines"], fig["projected"], missing = _built_lines(year, saved)
        fig["missing"] += missing
        fig["from"]["return"] = "the year's builds (`taxtrace agi`, `taxtrace tax`)"
        _payments(fig, saved)
    _derive(fig["lines"], fig["derived"])
    for name, words in NEEDED.items():
        if name not in fig["lines"]:
            fig["missing"].append(f"{words} isn't {'on the filed return as read' if ret else 'built yet'}")
    fig["complete"] = all(name in fig["lines"] for name in NEEDED)
    _payroll(fig, saved["forms"], year)
    _state(fig, ret, saved, saved["forms"])
    _rentals(fig, ret, saved)
    _filing(fig, saved)
    return fig


def _payments(fig: dict, saved: dict) -> None:
    """A year being prepared: what's withheld and paid, from the estimates build or the year's W-2s."""
    year, lines = fig["year"], fig["lines"]
    plan = saved["estimates"].get(year) or {}
    if (withheld := dollars(plan.get("withheld"))) is not None:
        lines["withheld"] = withheld
        fig["derived"]["withheld"] = f"the estimates build ({plan.get('withholding_from') or 'projected'})"
    elif w2s := _w2s(saved["forms"], year):
        lines["withheld"] = sum(_box(f, "2") for f in w2s)
        fig["derived"]["withheld"] = "the year's W-2s, box 2"
    else:
        fig["missing"].append("what's withheld: no estimates build and no W-2 for the year")
    paid = sum(dollars(v) or 0 for v in (plan.get("payments") or {}).values()) + (dollars(plan.get("applied")) or 0)
    lines["estimated"] = paid
    if paid:
        fig["derived"]["estimated"] = "the estimates build's payments and last year's overpayment applied"


def years_of(saved: dict) -> list[int]:
    return sorted({int(r["year"]) for r in saved["returns"] if r.get("f1040")} | set(saved["agi"]) | set(saved["tax"]))


def build(home: Path | None = None, today: date | None = None) -> dict:
    """Every year's figures and the screen's coverage: which years each chart has and why the others are missing."""
    from . import insights_charts

    saved = gather(home or workspace.home())
    years = years_of(saved)
    figures = {y: year_figures(y, saved) for y in years}
    return insights_charts.screen(figures, saved, today or date.today())
