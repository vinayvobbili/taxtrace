#!/usr/bin/env python3
"""A made-up workspace for looking at the Overview's stock sales card: N sales at a loss spread over the last three
months (the recent ones still inside their wash sale windows), beside a job change card. Then:

    TAXTRACE_HOME=DIR taxtrace ui --port 8877
"""

from __future__ import annotations

import argparse
import json
import string
from datetime import date, timedelta
from pathlib import Path

from taxtrace import sales, workspace


def ticker(i: int) -> str:
    return "Z" + string.ascii_uppercase[i // 26 % 26] + string.ascii_uppercase[i % 26]


def build(tickers: int, today: date) -> sales.Totals:
    confirmed = {"realized_short": "-4000", "realized_long": "1000"}
    for i in range(tickers):
        sold = today - timedelta(days=i % 9 * 10)  # a few days, many sales on each
        confirmed[f"loss_{ticker(i).lower()}_{sold.isoformat()}"] = "yes"
    return sales.build(today.year, forms=[], returns=[], confirmed=confirmed, today=today)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path, help="a folder that doesn't exist yet, or an empty one")
    parser.add_argument("--tickers", type=int, default=60)
    args = parser.parse_args(argv)
    if args.folder.exists() and any(args.folder.iterdir()):
        parser.error(f"{args.folder} isn't empty: this only writes a new workspace")
    today = date.today()
    case = {"name": "moving to Initech", "paychecks": 4, "wages": "100000", "balance": "2000", "room": "5000",
            "social_security_back": "0", "loan_cost": "0"}
    for folder, data in ((workspace.SALES, sales.to_json(build(args.tickers, today))),
                         (workspace.JOBCHANGE, {"cases": [case], "questions": []})):
        (args.folder / folder).mkdir(parents=True, exist_ok=True)
        (args.folder / folder / f"{today.year}.json").write_text(json.dumps(data), encoding="utf-8")


if __name__ == "__main__":
    main()
