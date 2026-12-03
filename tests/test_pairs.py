from __future__ import annotations

from pathlib import Path

from conftest import make_pdf

from taxtrace import cli, text

COVER = ["Initech Insurance cover letter", "Enclosed is the statement you requested", "Reference 55501234"]
LEDGER = ["Illustration ledger of annual values", "Year Premium Value", "11 1,200.00 18,450.00"]
STATEMENT = ["Year to date statement of activity", "Monthly charges deducted", "Balance 7,310.55"]


def test_pages_pair_whatever_their_order_and_extras_are_left_over():
    reference = ["\n".join(p) for p in (COVER, LEDGER, STATEMENT)]
    scan = ["\n".join(p) for p in (STATEMENT, ["PO Box envelope"], COVER, LEDGER)]
    found = text.counterparts(reference, scan)
    assert [(p.page, p.other) for p in found] == [(1, 3), (2, 4), (3, 1)]
    assert all(p.words == 1.0 and p.figures == 1.0 for p in found)


def test_one_scanned_page_stands_for_one_reference_page_only():
    page = "\n".join(LEDGER)
    found = text.counterparts([page, page], [page])
    assert [p.other for p in found] == [1, None]


def test_command_names_the_missing_page_and_prints_no_values(tmp_path: Path, capsys):
    reference = make_pdf(tmp_path / "email.pdf", [COVER, LEDGER, STATEMENT])
    scan = make_pdf(tmp_path / "scan.pdf", [LEDGER, COVER])
    assert cli.main(["pairs", str(reference), str(scan)]) == 1
    out = capsys.readouterr().out
    assert "p1 -> copy p2: words 100%" in out and "p3: NO COUNTERPART" in out
    assert "2 of 3 reference pages have a counterpart" in out
    assert "Initech" not in out and "55501234" not in out and "18,450" not in out
    assert cli.main(["pairs", str(scan), str(reference)]) == 0
    assert "only in the copy: p3" in capsys.readouterr().out
