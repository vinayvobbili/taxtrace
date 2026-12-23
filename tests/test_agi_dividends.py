"""Line 3b from the broker's confirmed year-to-date dividends, until a 1099-DIV is read. Every value is invented."""

from __future__ import annotations

from decimal import Decimal

import pytest

from taxtrace import agi, tax

W2 = {"form": "W-2", "file": "w2.pdf", "year": 2026, "employee": "4410",
      "amounts": {"1": {"amount": "150000"}, "5": {"amount": "150000"}}}
DIV = {"form": "1099-DIV", "file": "globex-1099.pdf", "year": 2026,
       "amounts": {"1a": {"amount": "3000"}, "1b": {"amount": "2000"}}}
SALES = {"from_forms": True, "net": "0", "short": "0", "long": "0", "distributions": "0"}
KEPT = {"children": "0", "property_tax": "0", "charity": "0"}


def federal(*forms: dict, **confirmed: str) -> agi.Agi:
    return agi.build(2026, forms=list(forms), k1s=[], returns=[], filing="joint", sales=SALES,
                     rental={"income_or_loss": "0"}, found={}, confirmed=confirmed)


def total_tax(income: agi.Agi, *forms: dict) -> Decimal:
    return tax.build(2026, agi=income, forms=list(forms), k1s=[], filing="joint", sales=SALES, found=None,
                     confirmed=KEPT).amount("24")


def test_confirmed_dividends_fill_line_3b_and_are_ordinary_until_qualified_is_confirmed():
    plain = federal(W2)
    ytd = federal(W2, ordinary_dividends="4000")
    assert ytd.line("3b").amount == Decimal(4000)
    assert ytd.line("3b").status == agi.ESTIMATE and agi.YEAR_TO_DATE in ytd.line("3b").sources
    assert ytd.total == plain.total + 4000
    assert ytd.qualified == 0
    as_ordinary = total_tax(ytd, W2)
    assert as_ordinary - total_tax(plain, W2) == 880  # 4,000 at 22%: none of it at the lower rates
    qualified = federal(W2, ordinary_dividends="4000", qualified_dividends="3000")
    assert qualified.qualified == 3000
    assert total_tax(qualified, W2) == as_ordinary - 210  # 3,000 at 15% instead of 22%


def test_a_1099_div_read_wins_and_the_confirmed_figures_are_not_added():
    income = federal(W2, DIV, ordinary_dividends="4000", qualified_dividends="3000")
    assert income.line("3b").amount == Decimal(3000)
    assert income.line("3b").status == agi.READY
    assert income.qualified == 0  # the 1099-DIV's box 1b is the qualified part, not the confirmed figure
    assert any("1099-DIV is read" in q for q in income.questions)
    assert total_tax(income, W2, DIV) == total_tax(federal(W2, DIV), W2, DIV)


@pytest.mark.parametrize("spec", ["ordinary_dividends=-5", "ordinary_dividends=abc", "dividends=10",
                                  "ordinary_dividends"])
def test_a_bad_confirmation_is_refused(spec):
    with pytest.raises(ValueError):
        agi.confirmation(spec)
    assert agi.confirmation("ordinary_dividends=4,000") == ("ordinary_dividends", "4000")
