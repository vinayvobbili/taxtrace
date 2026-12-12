"""The made-up household's past years, for the Insights screen: five filed returns (2021 to 2025) as `taxtrace prior`
saves them, with a rental duplex from mid-2022, and the 2024 and 2025 W-2s as `taxtrace w2` saves them.

    python scripts/videos/demo_history.py FOLDER     # add the past years to the workspace in FOLDER

Every figure is invented, and every line is worked out from a few inputs the way the forms add them up (line 9 is
lines 1z to 8, line 15 is line 11 less the year's standard deduction, line 16 is the year's brackets on line 15), so
the charts built on them agree. The returns are written with taxtrace's own classes and `to_json`, so they're in
exactly the shape the readers save. The 2021 to 2023 returns are drawn into prior-returns too (2024's arrives later,
on the Import screen; 2025's comes with the preparer's export).
"""

from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE.parents[1]) not in sys.path:
    sys.path.insert(0, str(HERE.parents[1]))

from taxtrace import brackets, f1040, filed, prior, schedule_e  # noqa: E402

FILING = "single"
DUPLEX = "48 Juniper Lane, Boulder, CO"
PLACED = "06/15/2022"
BUILDING = 220_000  # the duplex's depreciable basis; the land (50,000 of the 270,000) isn't depreciated
# 27.5 years, mid-month: June's first year, then a full one
FIRST_YEAR_RATE, RATE = Decimal("0.01970"), Decimal("0.03636")
# each year's inputs: wages (W-2 box 1), interest, dividends, capital gain or loss, withheld, estimated payments
YEARS = {
    2021: (78_000, 200, 600, 4_000, 12_000, 0),
    2022: (84_000, 400, 800, -3_000, 11_500, 0),
    2023: (90_000, 1_600, 1_000, 1_500, 12_600, 0),
    2024: (96_000, 2_200, 1_200, 6_000, 15_000, 1_000),
    2025: (104_000, 1_900, 1_400, 2_500, 15_800, 1_000),
}
# the duplex's year: rent, mortgage interest, property tax, insurance, repairs (Schedule E lines 3, 12, 16, 9, 14)
RENTAL = {
    2022: (9_000, 3_600, 1_000, 500, 300),
    2023: (19_200, 7_000, 2_000, 1_000, 700),
    2024: (20_400, 6_800, 2_100, 1_050, 900),
    2025: (21_600, 6_600, 2_200, 1_100, 600),
}
# box 12's pre-tax pay on the W-2s read: the 401(k) (code D) and the HSA through payroll (code W)
W2_PRETAX = {2024: (12_000, 3_000), 2025: (13_000, 3_200)}
STATE_RATE = Decimal("0.044")  # Colorado's flat rate, for box 17


def return_name(year: int) -> str:
    return f"{year} Tax Return Rivera signed.pdf"


def depreciation(year: int) -> tuple[int, int]:
    """The duplex's depreciation taken before `year` and in it."""
    def taken(y: int) -> int:
        return int((BUILDING * (FIRST_YEAR_RATE if y == 2022 else RATE)).quantize(Decimal(1)))
    return sum(taken(y) for y in range(2022, year)), taken(year)


def rental(year: int) -> schedule_e.Rental | None:
    if year not in RENTAL:
        return None
    rent, interest, taxes, insurance, repairs = RENTAL[year]
    name = return_name(year)
    found = schedule_e.Rental(DUPLEX, year, kind="2", fair_rental_days=200 if year == 2022 else 365,
                              personal_use_days=0)
    costs = ((9, insurance), (12, interest), (14, repairs), (16, taxes), (18, depreciation(year)[1]))
    for n, amount in ((3, rent), *costs):
        found.lines[n] = schedule_e.Line(n, Decimal(amount), "filed return", name, 5, f"{n} {amount:,}.",
                                         schedule_e.LINES[n])
    found.lines[20] = schedule_e.Line(20, found.expenses, "filed return", name, 5, f"20 {found.expenses:,}.")
    return found


def filed_return(year: int) -> prior.Carryforwards:
    """The year's return as `prior` reads it: Form 1040's lines, Schedules 1 and E, and the depreciation schedule."""
    wages, interest, dividends, gains, withheld, estimated = YEARS[year]
    home = rental(year)
    net = int(home.amount(3) - home.expenses) if home else 0
    total = wages + interest + dividends + gains + net
    deduction = brackets.STANDARD[year][FILING]
    taxable = max(0, total - deduction)
    tax = sum(b["tax"] for b in brackets.bands(taxable, year, FILING))
    payments = withheld + estimated
    wage_line = "1" if year == 2021 else "1z"
    deduction_line = "12a" if year == 2021 else "12e" if year >= 2025 else "12"
    lines = {wage_line: wages, "2b": interest, "3b": dividends, "7": gains, "8": net, "9": total, "10": 0,
             "11": total, deduction_line: deduction, "15": taxable, "16": tax, "18": tax, "22": tax, "24": tax,
             "25d": withheld, "26": estimated, "32": 0, "33": payments, "34": max(0, payments - tax)}
    found = prior.Carryforwards(return_name(year), year)
    found.f1040 = f1040.Filed({k: Decimal(v) for k, v in lines.items()}, [1, 2])
    found.schedule_1 = filed.Schedule({"5": Decimal(net), "10": Decimal(net)}, [3])
    if home:
        found.rentals = [home]
        found.schedule_e = filed.Schedule({"23a": home.amount(3), "23c": home.amount(12), "23d": home.amount(18),
                                           "23e": home.expenses, "26": Decimal(net)}, [5])
        before, now = depreciation(year)
        found.assets = [prior.Asset("1", "Duplex building", "RENTAL PROPERTY", PLACED, Decimal(270_000),
                                    Decimal(BUILDING), Decimal(before), Decimal(now), "S/L", "MM", Decimal("27.5"),
                                    RATE, 7, f"1 Duplex building {PLACED} 270,000 {BUILDING:,} S/L MM 27.5")]
    return found


def w2(year: int) -> dict:
    """The year's W-2 as `taxtrace w2` saves it: its boxes and box 12's codes."""
    wages, *_, withheld, _ = YEARS[year]
    k401, hsa = W2_PRETAX[year]
    social = wages + k401  # the 401(k) is Social Security and Medicare wages; payroll HSA money isn't

    def value(amount: Decimal | int, label: str) -> dict:
        amount = Decimal(amount).quantize(Decimal("0.01"))
        return {"amount": str(amount), "page": 1, "quote": f"{amount:,}", "label": label}

    boxes = {"1": wages, "2": withheld, "3": social, "4": Decimal(social) * Decimal("0.062"), "5": social,
             "6": Decimal(social) * Decimal("0.0145"), "16": wages, "17": Decimal(wages) * STATE_RATE}
    return {"form": "W-2", "file": f"{year} W-2 Initech.pdf", "page": 1, "year": year, "ein": "88-7654321",
            "employer": "Initech Payroll Services", "employee": "4410", "state": "CO",
            "amounts": {box: value(amount, f"box {box}") for box, amount in boxes.items()},
            "box_12": {"D": value(k401, "box 12"), "W": value(hsa, "box 12")}, "copy_of": None,
            "checks": [], "questions": []}


def write(home: Path, draw=None) -> list[Path]:
    """The past years into the workspace at `home`: carryforwards/<return>.json for 2021 to 2025, the 2024 and 2025
    W-2s in forms/, and (with `draw`, demo.draw) the 2021 to 2023 returns' PDFs in prior-returns. The paths written."""
    out = []
    for year in YEARS:
        path = home / "carryforwards" / f"{Path(return_name(year)).stem}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(filed_return(year).to_json(), indent=2) + "\n", encoding="utf-8")
        out.append(path)
    for year in W2_PRETAX:
        path = home / "forms" / f"{year} W-2 Initech.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps([w2(year)], indent=2) + "\n", encoding="utf-8")
        out.append(path)
    if draw:
        for year in (2021, 2022, 2023):
            face = [f"Form 1040    U.S. Individual Income Tax Return    {year}", "Pat Rivera    Boulder, CO"]
            out.append(draw(home / "prior-returns" / return_name(year), [face]))
    return out


if __name__ == "__main__":
    for written in write(Path(sys.argv[1]).expanduser()):
        print(written)
