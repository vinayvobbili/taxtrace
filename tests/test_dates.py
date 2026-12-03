from __future__ import annotations

from datetime import date
from pathlib import Path

from conftest import make_pdf

from taxtrace import cli, text


def test_dates_reads_both_shapes_inside_the_window():
    page = ("November_ 5, 2026      Customer Number\n"
            "Effective date: 03/01/2027\n"
            "Date of Birth: 01/02/2026\n"
            "Pat Example 04/09/1981 and 13/45/2026\n")
    assert text.dates(page, 2025, 2031) == [(date(2026, 11, 5), "November_ 5, 2026 Customer Number"),
                                            (date(2027, 3, 1), "Effective date: 03/01/2027")]


def test_dates_command_shows_the_date_and_masks_the_line(tmp_path: Path, capsys):
    year = date.today().year
    doc = make_pdf(tmp_path / "mail.pdf", [[f"Initech notice dated 06/15/{year}", "Amount due 4,321.00",
                                            f"DOB 02/03/{year}"]])
    assert cli.main(["dates", str(doc)]) == 0
    out = capsys.readouterr().out
    assert f"p1 {year}-06-15: " in out
    assert "Initech" not in out and "4,321" not in out and "-02-03" not in out


def test_the_same_letter_about_two_accounts_is_not_a_repeat(tmp_path: Path, capsys):
    def letter(number: str) -> list[str]:
        return ["Asset Transfer Notification", "This notice applies to the following account",
                f"Account # {number}", "We are writing to confirm that the following activity occurred in your account"]

    doc = make_pdf(tmp_path / "mail.pdf", [letter("XXX-XX111-1-1"), letter("XXX-XX222-1-1"), letter("XXX-XX111-1-1")])
    assert cli.main(["outline", str(doc)]) == 0
    out = capsys.readouterr().out
    assert "  p3 repeats p1\n" in out and "p2 repeats" not in out
    assert text.account_numbers("Acct No. 9000 1234 and your account number is online") == {"90001234"}
