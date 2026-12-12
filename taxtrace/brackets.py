"""The federal income tax brackets and standard deductions for 2021 to 2026, for the Insights screen's staircase.

Public figures, from the IRS's yearly inflation adjustments (each year's newsroom release names its revenue procedure):

- 2021: Rev. Proc. 2020-45, https://www.irs.gov/newsroom/irs-provides-tax-inflation-adjustments-for-tax-year-2021
- 2022: Rev. Proc. 2021-45, https://www.irs.gov/newsroom/irs-provides-tax-inflation-adjustments-for-tax-year-2022
- 2023: Rev. Proc. 2022-38, https://www.irs.gov/newsroom/irs-provides-tax-inflation-adjustments-for-tax-year-2023
- 2024: Rev. Proc. 2023-34, https://www.irs.gov/newsroom/irs-provides-tax-inflation-adjustments-for-tax-year-2024
- 2025 and 2026: taxtrace's own tables (`tax.BRACKETS`, from Rev. Proc. 2024-40 and 2025-32, with 2025's standard
  deduction as the One Big Beautiful Bill Act set it); a test keeps the two in step.

Joint and single returns have brackets (as `tax` does); the standard deductions of the other two statuses are here only
to recognise a filed return's line 12 for what it is.
"""

from __future__ import annotations

from decimal import Decimal

RATES = ("0.10", "0.12", "0.22", "0.24", "0.32", "0.35", "0.37")
# where each rate starts, 10% to 37%: (year, filing) -> thresholds
STARTS = {
    (2021, "joint"): (0, 19900, 81050, 172750, 329850, 418850, 628300),
    (2021, "single"): (0, 9950, 40525, 86375, 164925, 209425, 523600),
    (2022, "joint"): (0, 20550, 83550, 178150, 340100, 431900, 647850),
    (2022, "single"): (0, 10275, 41775, 89075, 170050, 215950, 539900),
    (2023, "joint"): (0, 22000, 89450, 190750, 364200, 462500, 693750),
    (2023, "single"): (0, 11000, 44725, 95375, 182100, 231250, 578125),
    (2024, "joint"): (0, 23200, 94300, 201050, 383900, 487450, 731200),
    (2024, "single"): (0, 11600, 47150, 100525, 191950, 243725, 609350),
    (2025, "joint"): (0, 23850, 96950, 206700, 394600, 501050, 751600),
    (2025, "single"): (0, 11925, 48475, 103350, 197300, 250525, 626350),
    (2026, "joint"): (0, 24800, 100800, 211400, 403550, 512450, 768700),
    (2026, "single"): (0, 12400, 50400, 105700, 201775, 256225, 640600),
}
STANDARD = {  # year -> filing -> the standard deduction (separate is single's)
    2021: {"joint": 25100, "single": 12550, "separate": 12550, "head": 18800},
    2022: {"joint": 25900, "single": 12950, "separate": 12950, "head": 19400},
    2023: {"joint": 27700, "single": 13850, "separate": 13850, "head": 20800},
    2024: {"joint": 29200, "single": 14600, "separate": 14600, "head": 21900},
    2025: {"joint": 31500, "single": 15750, "separate": 15750, "head": 23625},
    2026: {"joint": 32200, "single": 16100, "separate": 16100, "head": 24150},
}
NAMES = {"joint": "married filing jointly", "single": "single", "separate": "married filing separately",
         "head": "head of household"}


def table(year: int, filing: str) -> list[tuple[int, Decimal]] | None:
    """The year's brackets for a filing status, (where the rate starts, rate); None when taxtrace has none."""
    starts = STARTS.get((year, filing))
    return None if starts is None else [(start, Decimal(rate)) for start, rate in zip(starts, RATES, strict=True)]


def filing_from_deduction(year: int, deduction: int | None) -> str | None:
    """The filing status a standard deduction on line 12 points to; None when it's no year's standard deduction
    (itemized, or a year taxtrace hasn't the figures for). Single and separate share one: single is said."""
    if deduction is None or year not in STANDARD:
        return None
    return next((f for f, amount in STANDARD[year].items() if abs(amount - deduction) <= 1), None)


def bands(taxable: int, year: int, filing: str) -> list[dict] | None:
    """How far a taxable income climbs each bracket: each step's start and end, its rate, the slice of income in it
    and the tax on that slice (whole dollars). The slices add up to the taxable income."""
    steps = table(year, filing)
    if steps is None:
        return None
    out = []
    for i, (start, rate) in enumerate(steps):
        end = steps[i + 1][0] if i + 1 < len(steps) else None
        filled = max(0, min(taxable, end if end is not None else taxable) - start)
        out.append({"from": start, "to": end, "rate": float(rate), "filled": filled,
                    "tax": int((filled * rate).to_integral_value())})
    return out
