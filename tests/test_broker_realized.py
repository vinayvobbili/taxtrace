"""A broker's Realized Gain/Loss CSV export, laid out the way it is written, for made-up securities and a made-up
account. Every value and name is invented."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from conftest import printed

from taxtrace import broker_realized, cli

HEADER = "Symbol(CUSIP),Security Description,Quantity,Date Acquired,Date Sold,Proceeds,Cost Basis,"
SHORT = HEADER + "Short Term Gain/Loss\n" + "\n".join([
    'GBX(111111111),GLOBEX CORP COM,"1,000.5000",12/10/2025,01/28/2026,"$11,000.00","$10,000.00","+$1,000.00",',
    'GBX(111111111),GLOBEX CORP COM,10.0000,Unknown,01/28/2026,$500.00,$600.00, -$100.00,',
    'UMB(222222222),UMBRELLA CORP COM,20.0000,03/01/2026,03/09/2026,"$2,000.00","$4,500.00"," -$2,500.00",',
]) + '\n\n\n"The data and information in this spreadsheet is provided to you solely for your use."\n' \
    '"Date downloaded Dec-15-2026 1:30 p.m. ET"\n'
LONG = HEADER + "Long Term Gain/Loss\n" \
    'INTC(333333333),INITECH INC COM,5.0000,01/02/2020,06/01/2026,"$3,000.00","$1,000.00","+$2,000.00",\n\n' \
    '"Date downloaded Dec-15-2026 1:30 p.m. ET"\n'


COMBINED = "Account," + HEADER + "Short Term Gain/Loss,Long Term Gain/Loss\n" + "\n".join([
    'X10001111,GBX(111111111),GLOBEX CORP COM,10.0000,02/01/2026,05/01/2026,"$2,000.00","$1,000.00","+$1,000.00",,',
    'X10001111,UMB(222222222),UMBRELLA CORP COM,10.0000,01/02/2020,05/01/2026,$500.00,$800.00,, -$300.00,',
    'Z20002222,INTC(333333333),INITECH INC COM,5.0000,03/01/2026,12/01/2026,$100.00,$600.00, -$500.00,,',
    'Z20002222,GBX(111111111),GLOBEX CORP COM,5.0000,01/02/2019,12/01/2026,"$4,000.00","$1,000.00",,"+$3,000.00",',
]) + '\n\n"Date downloaded Dec-15-2026 1:30 p.m. ET"\n'


def test_the_all_accounts_export_splits_into_each_account_and_term_with_their_totals():
    found = broker_realized.read_all("all-accounts.csv", COMBINED)
    assert [(r.account, r.term, r.total) for r in found] == [
        ("1111", "long", Decimal("-300.00")), ("1111", "short", Decimal("1000.00")),
        ("2222", "long", Decimal("3000.00")), ("2222", "short", Decimal("-500.00"))]
    assert sum(r.total for r in found) == 3200 and "X1000" not in repr(found)
    assert broker_realized.read_all("x.csv", SHORT)[0].total == Decimal("-1600.00")
    assert broker_realized.read_combined(SHORT) is None


def test_a_run_that_would_lose_what_the_saved_year_holds_writes_nothing(tmp_path: Path, workspace_home: Path, capsys):
    combined, odd = tmp_path / "all-accounts.csv", tmp_path / "odd.csv"
    combined.write_text(COMBINED)
    odd.write_text("Account,Holder,Balance\nX10001111,Globex,100\n")
    saved = workspace_home / "sales" / "2026.json"
    assert cli.main(["sales", "--year", "2026", str(combined)]) == 0
    before = saved.read_text()
    assert cli.main(["sales", "--year", "2026", str(odd)]) == 2  # not understood: the saved year stays
    assert cli.main(["sales", "--year", "2026", "--confirm", "distributions=100"]) == 2  # no files: it would lose both
    err = capsys.readouterr().err
    assert saved.read_text() == before and "first line: Account,Holder,Balance" in err and "...1111, ...2222" in err
    assert "X1000" not in err
    assert cli.main(["sales", "--year", "2026", "--replace"]) == 0 and "accounts_read\": []" in saved.read_text()


def test_the_export_is_found_by_its_header_and_summed_per_term_with_only_four_characters_of_the_account():
    short = broker_realized.read("Realized_Gain_Loss_Account_X00001234_shortTerm.csv", SHORT)
    assert broker_realized.is_realized(SHORT) and not broker_realized.is_realized("Run Date,Action,Symbol\n")
    assert (short.account, short.term, len(short.lots)) == ("1234", "short", 3)
    assert short.total == Decimal("-1600.00")
    assert short.losses == [("GBX", date(2026, 1, 28)), ("UMB", date(2026, 3, 9))]
    assert broker_realized.read("any name.csv", LONG).total == 2000
    assert broker_realized.read("x.csv", "Run Date,Action,Symbol\n1,2,3\n") is None


def test_room_is_withheld_until_every_account_is_confirmed_read(tmp_path: Path, workspace_home: Path, capsys):
    short = tmp_path / "Realized_Gain_Loss_Account_X00001234_shortTerm.csv"
    long = tmp_path / "Realized_Gain_Loss_Account_X00001234_longTerm.csv"
    short.write_text(SHORT)
    long.write_text(LONG)
    args = ["sales", "--year", "2026", str(short), str(long)]
    assert cli.main([*args, "--confirm", "realized_short=9"]) == 0
    out = printed(capsys)
    assert "1 account(s) read: ...1234" in out and "counting only the 1 account(s) read" in out
    assert "against other income" not in out and "other taxable accounts" in out and "totals are used" in out
    saved = json.loads((workspace_home / "sales" / "2026.json").read_text())
    assert Decimal(saved["short"]) == -1600 and Decimal(saved["long"]) == 2000
    assert saved["accounts_read"][0]["account"] == "1234" and "X0000" not in json.dumps(saved)
    assert {w["sold"] for w in saved["windows"]} == {"2026-01-28", "2026-03-09"}
    assert cli.main([*args, "--confirm", "other_short=-300", "--confirm", "other_long=-100"]) == 0
    printed(capsys)
    saved =json.loads((workspace_home / "sales" / "2026.json").read_text())  # no-file account adds, not replaces
    assert Decimal(saved["short"]) == -1900 and Decimal(saved["long"]) == 1900
    assert cli.main([*args, "--confirm", "accounts_complete=yes"]) == 0
    out = printed(capsys)  # kept from the run before: confirming it again isn't needed
    assert "against other income" in out and "counting only" not in out
