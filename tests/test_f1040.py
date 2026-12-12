"""Form 1040's lines the next year's estimated tax goes by, from a made-up return printed the way a preparer's
software prints the 2025 form: page 2 opens by repeating the adjusted gross income (line 11b)."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from conftest import make_pdf

from taxtrace import f1040, prior, text

PAGE_1 = [  # the title drawn as a picture, not text, as a preparer's print can have it
    "Your first name and middle initial      Last name           Your social security number",
    "Jordan Q.                               Quillfeather        XXX-XX-4410",
    "Filing Status   X Married filing jointly",
    "1a  Total amount from Form(s) W-2, box 1 ..........................  1a   190,000",
    "z   Add lines 1a through 1h ......................................  1z   190,000",
    "2a  Tax-exempt interest ....  2a  15     b  Taxable interest ........  2b   40",
    "3a  Qualified dividends ....  3a  1,900  b  Ordinary dividends ......  3b   2,500",
    "7a  Capital gain or (loss). Attach Schedule D if required ............  7a   1,300",
    "8   Additional income from Schedule 1, line 10 .......................  8    4,160",
    "9   Add lines 1z, 2b, 3b, 4b, 5b, 6b, 7a, and 8. This is your total income ....  9   198,000",
    "10  Adjustments to income from Schedule 1, line 26 ...................  10   0",
    "11a Subtract line 10 from line 9. This is your adjusted gross income ......  11a  198,000",
]
PAGE_2 = [
    "Form 1040 (2025)   Jordan Q. Quillfeather   XXX-XX-4410    Page 2",
    "Tax and  11b Amount from line 11a (adjusted gross income) ...........  11b  198,000",
    "24  Add lines 22 and 23. This is your total tax ....................  24   32,000",
    "a Form(s) W-2 ...................................  25a  33,500",
    "d Add lines 25a through 25c ..............................  25d  33,500",
    "26  2025 estimated tax payments and amount applied from 2024 return ....  26",
    "32  Add lines 27a, 28, 29, 30, and 31. These are your total other payments and refundable credits  32  0",
    "33  Add lines 25d, 26, and 32. These are your total payments ........  33   33,500",
    "Refund 34 If line 33 is more than line 24, subtract line 24. This is the amount you overpaid  34  1,500",
    "35a Amount of line 34 you want refunded to you ..........  35a  1,200",
    "Direct deposit?  b Routing number  0 0 0 0 0 0 0 0 0",
    "36  Amount of line 34 you want applied to your 2026 estimated tax ....  36   300",
    "38  Estimated tax penalty (see instructions) ..........  38",
]
WORKSHEET = ["Form 1040   Explanation Worksheet (This page is not filed with the return.)",
             "11. QBI amount carried to Form 8995 ..........  11  4,410"]
D_400 = ["D-400 (25) Individual Income Tax Return 2025   North Carolina Department of Revenue",
         "6   Federal adjusted gross income (Form 1040, line 11) ........  6   198,000"]
SCHEDULE_3 = ["Schedule 3 (Form 1040) 2025   Jordan Q. Quillfeather   Page 2",
              "11  Excess social security and tier 1 RRTA tax withheld ......  11  410",
              "15  Add lines 9 through 12 and 14. Enter here and on Form 1040, line 31 ....  15  410"]


def test_each_line_is_read_by_its_number_and_label(tmp_path: Path):
    path = make_pdf(tmp_path / "2025 Return.pdf", [PAGE_1, PAGE_2, SCHEDULE_3, WORKSHEET, D_400])
    filed, checks = f1040.read(text.pages(path))
    assert filed.pages == [1, 2]  # a schedule's page 2, the preparer's worksheet and NC's return aren't the form
    assert filed.lines == {"1z": 190000, "2b": 40, "3b": 2500, "7a": 1300, "8": 4160, "9": 198000, "10": 0,
                           "11a": 198000, "11b": 198000, "1a": 190000, "3a": 1900, "24": 32000, "25d": 33500, "32": 0,
                           "33": 33500, "34": 1500, "36": 300}
    assert filed.agi == Decimal(198000) and filed.line("26") == 0
    assert [c.what for c in checks if not c.ok] == [] and len(checks) == 6


def test_a_sum_that_doesnt_add_up_fails_and_prior_saves_the_lines(tmp_path: Path):
    off = [row.replace("1,500", "1,510") for row in PAGE_2]
    path = make_pdf(tmp_path / "2025 Return.pdf", [PAGE_1, off])
    found = prior.read(path.name, text.pages(path))
    assert [c.what for c in found.failed] == ["Form 1040: line 34 is line 33 less line 24, zero at least"]
    assert found.to_json()["f1040"]["lines"]["24"] == "32000"


PAGE_2021 = [  # the 2021 form: one wages line, "other income" on line 8, the deduction on 12a and 12c
    "Filing Status   X Single",
    "1   Wages, salaries, tips, etc. Attach Form(s) W-2 ......................  1    78,000",
    "2a  Tax-exempt interest ....  2a  0      b  Taxable interest ........  2b   200",
    "7   Capital gain or (loss). Attach Schedule D if required ............  7    4,000",
    "8   Other income from Schedule 1, line 10 ............................  8    0",
    "9   Add lines 1, 2b, 3b, 4b, 5b, 6b, 7, and 8. This is your total income ....  9   82,200",
    "11  Subtract line 10 from line 9. This is your adjusted gross income ......  11   82,200",
    "12a Standard deduction or itemized deductions (from Schedule A) ...  12a  12,550",
    "c   Add lines 12a and 12b .........................................  12c  12,550",
    "14  Add lines 12c and 13 ..........................................  14   12,550",
    "15  Subtract line 14 from line 11. If zero or less, enter -0-. This is your taxable income  15  69,650",
]
PAGE_2022 = [  # 2022 to 2024: the deduction is line 12, the QBI deduction 13
    "z   Add lines 1a through 1h ......................................  1z   84,000",
    "9   Add lines 1z, 2b, 3b, 4b, 5b, 6b, 7, and 8. This is your total income ....  9   84,000",
    "12  Standard deduction or itemized deductions (from Schedule A) ...  12   12,950",
    "13  Qualified business income deduction from Form 8995 or Form 8995-A ...  13   0",
    "14  Add lines 12 and 13 ...........................................  14   12,950",
]


def test_the_2021_to_2024_forms_are_read_in_their_own_words(tmp_path: Path):
    path = make_pdf(tmp_path / "2021 Return.pdf", [PAGE_2021])
    filed, _ = f1040.read(text.pages(path))
    assert filed.lines == {"1": 78000, "2b": 200, "7": 4000, "8": 0, "9": 82200, "11": 82200, "12a": 12550,
                           "12c": 12550, "14": 12550, "15": 69650}
    path = make_pdf(tmp_path / "2022 Return.pdf", [PAGE_2022])
    assert f1040.read(text.pages(path))[0].lines == {"1z": 84000, "9": 84000, "12": 12950, "13": 0, "14": 12950}


def test_a_return_without_the_form_has_none(tmp_path: Path):
    path = make_pdf(tmp_path / "2025 Return.pdf", [WORKSHEET])
    assert f1040.read(text.pages(path)) == (None, [])
