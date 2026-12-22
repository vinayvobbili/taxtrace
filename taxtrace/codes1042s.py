"""Form 1042-S's codes in words: box 1's income codes and box 3a's chapter 3 exemption codes (the form's 2027
instructions, appendices A and B). Only exemption code 04 is a tax treaty; 00 is tax withheld at 30%, and 02 is a
reduced rate or exemption in the tax code itself, such as the 14% on an F or J student's scholarship."""

from __future__ import annotations

SCHOLARSHIP = "16"
PAY = {"17": "independent personal services", "18": "dependent personal services (wages)", "19": "teaching",
       "20": "studying and training"}
# the other income a student is likeliest to see on one; any other code is shown by its number
OTHER_INCOME = {"06": "dividends", "09": "capital gains", "12": "royalties", "15": "pensions", "23": "other income",
                "28": "gambling winnings", "29": "deposit interest", "42": "earnings as an artist or athlete",
                "43": "earnings as an artist or athlete"}

TREATY = "04"
ORDINARY = {"00", "02", TREATY}  # withheld at 30%, reduced or exempt under the tax code, reduced or exempt by a treaty
EXEMPTIONS = {"01": "effectively connected income", "03": "income not from US sources"}


def income(code: str) -> str:
    """An income code with its meaning, where it has one here: "23 (other income)"."""
    name = PAY.get(code) or OTHER_INCOME.get(code)
    return f"{code} ({name})" if name else code


def exemption(code: str) -> str:
    return f"{code} ({EXEMPTIONS[code]})" if code in EXEMPTIONS else code
