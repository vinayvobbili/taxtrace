"""Cash on hand: the money logic, the masked CLI and the page's API. Made-up accounts and amounts only."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from conftest import printed

from taxtrace import cash, cli, web, workspace

TODAY = date(2031, 4, 10)


def snap(day, *specs):
    return cash.Snapshot(day, tuple(cash.account(s, kind=k) for s, k in specs))


def test_spendable_is_taxable_cash_less_the_targets_and_retirement_is_left_out():
    s = snap(date(2031, 4, 7), ("1111=30000", "taxable"), ("2222=5000", "taxable"), ("3333=9000", "retirement"))
    found = cash.summary(s, [cash.bucket("April tax bill=12000:8000"), cash.bucket("Rental reserve=10000")], TODAY)
    assert (found["taxable"], found["retirement"], found["targets"], found["free"]) == (35000, 9000, 22000, 13000)
    assert (found["set_aside"], found["age_days"]) == (8000, 3)
    short = cash.summary(s, [cash.bucket("Roof=40000")], TODAY)
    assert short["free"] == -5000


def test_the_newest_snapshot_wins_and_one_day_merges(workspace_home):
    cash.save_accounts(workspace_home, date(2031, 3, 1), [cash.account("1111=100")])
    cash.save_accounts(workspace_home, date(2031, 4, 1), [cash.account("1111=900", "Initech Checking")])
    cash.save_accounts(workspace_home, date(2031, 4, 1), [cash.account("2222=50", kind="retirement")])
    cash.save_accounts(workspace_home, date(2031, 2, 1), [cash.account("1111=1")])
    newest = cash.newest(cash.load_snapshots(workspace_home))
    assert newest.on == date(2031, 4, 1)
    assert {a.last4: a.amount for a in newest.accounts} == {"1111": Decimal(900), "2222": Decimal(50)}


@pytest.mark.parametrize("spec", ["12345=10", "000012345678=10", "12-4=10", "1234", "1234=ten"])
def test_a_long_account_number_or_a_bad_amount_is_refused(spec):
    with pytest.raises(ValueError) as err:
        cash.account(spec)
    assert "12345" not in str(err.value)  # the refusal never echoes a number


def test_the_cli_refuses_a_full_number_and_writes_nothing(workspace_home, capsys):
    assert cli.main(["cash", "--set", "9876543210=500"]) == 2
    assert "last 4" in capsys.readouterr().err
    assert not (workspace_home / workspace.CASH).exists()


def test_the_cli_keeps_cash_and_prints_it_masked(workspace_home, capsys):
    assert cli.main(["cash", "--set", "4821=18,400", "--label", "Initech Checking", "--date", "2031-04-07"]) == 0
    assert cli.main(["cash", "--set", "0156=9500", "--kind", "retirement", "--date", "2031-04-07",
                     "--bucket", "April tax bill=12000:8000"]) == 0
    capsys.readouterr()
    assert cli.main(["cash"]) == 0
    out = printed(capsys)
    assert "...4821" in out and "...0156" in out and "free after" in out
    assert not any(n in out for n in ("18,400", "9,500", "12,000", "8,000", "6,400"))
    assert "##,###.##" in out
    assert (workspace_home / workspace.CASH / "snapshots.json").exists()


def test_the_page_gets_real_amounts_only_from_its_own_api_and_the_folder_is_no_source(workspace_home):
    cash.save_accounts(workspace_home, date(2031, 4, 7), [cash.account("4821=18400")])
    cash.save_buckets(workspace_home, [cash.bucket("Rental reserve=10000")])
    assert workspace.CASH in workspace.DERIVED and workspace.sources() == []
    screen = web.cash_screen(today=TODAY)
    assert (screen["taxable"], screen["free"], screen["age_days"]) == (18400, 8400, 3)
    assert web.cash_screen(today=TODAY, demo=True)["taxable"] == 44400  # the made-up household, not this workspace
    assert web.cash_screen(today=TODAY) == cash.summary(cash.newest(cash.load_snapshots(workspace_home)),
                                                        cash.load_buckets(workspace_home), TODAY)


def test_taxtrace_cash_runs_end_to_end_masked(workspace_home: Path, capsys):
    assert cli.main(["cash"]) == 0
    assert "no cash recorded" in capsys.readouterr().out
    assert cli.main(["cash", "--set", "4821=18400", "--bucket", "Reserve=10000"]) == 0
    assert "18,400" not in capsys.readouterr().out
