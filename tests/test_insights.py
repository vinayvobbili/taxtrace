"""The Insights screen's figures (taxtrace/insights.py) and charts (insights_charts.py): every chart balances to the
lines it was drawn from, what's worked out is marked so, and a missing year or line says why. Made-up returns for an
invented Initech employee in Boulder, CO."""

from __future__ import annotations

import http.client
import importlib.util
import json
import shutil
import subprocess
import sys
import threading
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from taxtrace import brackets, cli, insights, tax, web, workspace

TODAY = date(2026, 11, 15)
HISTORY = Path(__file__).resolve().parents[1] / "scripts" / "videos" / "demo_history.py"


def save(home: Path, folder: str, name: str, data) -> None:
    (home / folder).mkdir(parents=True, exist_ok=True)
    (home / folder / name).write_text(json.dumps(data))


def lines(**by_number: int) -> dict:
    return {k.removeprefix("l"): str(v) for k, v in by_number.items()}


def filed(year: int, f1040: dict, rentals: tuple = (), assets: tuple = ()) -> dict:
    return {"file": f"{year} Return Initech.pdf", "year": year, "f1040": {"lines": f1040, "pages": {}},
            "rentals": list(rentals), "assets": list(assets)}


def schedule_e(rent: int, **costs: int) -> dict:
    """A property's Schedule E: line 3's rent and its costs by line (l12 interest, l16 taxes, l18 depreciation...)."""
    out = {"3": {"line": 3, "amount": str(rent)}}
    out.update({k.removeprefix("l"): {"line": int(k[1:]), "amount": str(v)} for k, v in costs.items()})
    total = sum(costs.values())
    return {"address": "12 Aspen Court, Boulder, CO", "lines": out, "total_expenses": str(total),
            "income_or_loss": str(rent - total)}


W2_2024 = {"form": "W-2", "file": "2024 W-2 Initech.pdf", "year": 2024, "copy_of": None,
           "amounts": {"1": {"amount": "90000.00"}, "2": {"amount": "11000.00"}, "4": {"amount": "6014.00"},
                       "6": {"amount": "1407.00"}, "17": {"amount": "3800.00"}},
           "box_12": {"D": {"amount": "6000.00"}, "W": {"amount": "1000.00"}}}
# 2024: wages 90,000, interest 1,000, dividends 500, a gain of 2,000 and a rental netting 2,000 (rent 20,000, bills
# 15,000, depreciation 3,000); single, standard deduction 14,600
RETURN_2024 = filed(2024, lines(l1z=90000, l2b=1000, l3b=500, l7=2000, l8=2000, l9=95500, l10=0, l11=95500,
                                 l12=14600, l15=80900, l16=12851, l24=12851, l25d=11000, l26=1000, l33=12000,
                                 l37=851),
                    rentals=[schedule_e(20000, l12=9000, l16=3000, l9=1500, l14=1500, l18=3000)],
                    assets=[{"accumulated": "7600"}])


def flows_balance(sk: dict) -> None:
    for node in sk["nodes"]:
        into = sum(link["value"] for link in sk["links"] if link["target"] == node["id"])
        out = sum(link["value"] for link in sk["links"] if link["source"] == node["id"])
        assert into == 0 or out == 0 or into == out, node["id"]
        assert node["value"] == max(into, out), node["id"]
    ends = [n for n in sk["nodes"] if not any(link["source"] == n["id"] for link in sk["links"])]
    assert sum(n["value"] for n in ends) == sk["total"]


def runs_land(fall: dict) -> None:
    for run in (fall["income"], fall["tax"]) + ((fall["tax_without_estimates"],) if fall["estimated"] else ()):
        level = 0
        for step in run:
            if step["kind"] == "total":
                assert step["value"] == level, step
            elif step["kind"] in ("refund", "owe"):
                assert step["value"] == -level, step
            else:
                level = step["value"] if step["kind"] == "start" else level + step["value"]


@pytest.fixture
def home(workspace_home: Path) -> Path:
    save(workspace_home, workspace.CARRYFORWARDS, "2024 Return Initech.json", RETURN_2024)
    save(workspace_home, workspace.FORMS, "2024 W-2 Initech.json", [W2_2024])
    return workspace_home


def year(screen: dict, y: int) -> dict:
    return next(x for x in screen["years"] if x["year"] == y)


def test_a_filed_year_flows_to_the_dollar_and_lands_on_its_lines(home):
    y = year(insights.build(home, TODAY), 2024)
    sk, fall = y["sankey"], y["waterfall"]
    flows_balance(sk)
    # wages come in before the 401(k) and HSA took their share; everything that came in is line 9 plus that and the
    # rental's costs (only its net is on line 8)
    assert sk["total"] == 95500 + 7000 + 18000
    nodes = {n["id"]: n["value"] for n in sk["nodes"]}
    assert nodes["wages"] == 97000 and nodes["pretax"] == 7000 and nodes["rentCash"] == 15000
    assert nodes["depreciation"] == 3000 and nodes["deductions"] == 14600 and nodes["taxable"] == 80900
    assert "other" not in nodes and "losses" not in nodes
    assert nodes["federal"] == 12851 and nodes["fica"] == 7421 and nodes["state"] == 3800
    assert sk["take_home"] == 80900 + 14600 + 3000 - 12851 - 7421 - 3800 and sk["taxes"] == 12851 + 7421 + 3800
    runs_land(fall)
    assert [s["value"] for s in fall["income"] if s["kind"] == "total"] == [95500, 80900]
    assert next(s for s in fall["tax"] if s["kind"] == "total")["value"] == 12851
    assert fall["end"] == 12000 - 12851 == y["lines"]["balance"]
    assert fall["end_without_estimates"] == 11000 - 12851


def test_worked_out_lines_are_marked_and_the_filing_status_comes_from_line_12(home):
    y = year(insights.build(home, TODAY), 2024)
    assert y["lines"]["deductions"] == 14600 and y["derived"]["deductions"] == "line 11 less line 15"
    assert y["derived"]["balance"].startswith("line 33 less line 24")
    assert "credits" not in y["derived"]  # none on the return: nothing to say
    assert y["filing"] == "single" and not y["itemized"]
    assert y["derived"]["state"].startswith("withheld from pay")


def test_the_brackets_hold_the_taxable_income_slice_by_slice(home):
    steps = year(insights.build(home, TODAY), 2024)["brackets"]
    assert sum(b["filled"] for b in steps["bands"]) == 80900
    assert steps["top_rate"] == 0.22 and steps["room"] == 100525 - 80900 and steps["next_rate"] == 0.24
    assert abs(steps["on_steps"] - 12851) <= 1 and not steps["preferred"]
    assert steps["overall"] == pytest.approx(12851 / 80900)


def test_the_years_2025_and_2026_match_the_tax_build(home):
    for (y, filing), (standard, steps) in tax.BRACKETS.items():
        assert brackets.STANDARD[y][filing] == standard
        assert brackets.table(y, filing) == [(start, Decimal(rate)) for start, rate in steps]


def test_a_year_missing_line_15_or_with_nothing_says_why_and_is_left_out(home):
    save(home, workspace.CARRYFORWARDS, "2022 Return Initech.json",
         filed(2022, lines(l1=80000, l9=80000, l11=80000, l24=8000)))
    screen = insights.build(home, TODAY)
    assert [y["year"] for y in screen["years"]] == [2024]
    cover = {c["year"]: c for c in screen["coverage"]}
    assert list(cover) == [2022, 2023, 2024, 2025, 2026]
    assert cover[2022]["status"] == "partial" and "line 15" in cover[2022]["words"]
    assert cover[2023]["status"] == cover[2025]["status"] == cover[2026]["status"] == "none"
    assert cover[2024]["status"] == "filed" and cover[2024]["file"] == "2024 Return Initech.pdf"


def test_without_the_wages_line_the_flow_still_balances_and_says_so(home):
    save(home, workspace.CARRYFORWARDS, "2023 Return Initech.json",
         filed(2023, lines(l2b=400, l9=60400, l11=60400, l12=13850, l15=46550, l24=5400, l25d=6000, l33=6000)))
    y = year(insights.build(home, TODAY), 2023)
    flows_balance(y["sankey"])
    nodes = {n["id"]: n for n in y["sankey"]["nodes"]}
    assert nodes["other"]["value"] == 60000 and "wages line wasn't read" in nodes["other"]["note"]
    assert any("wages line" in m for m in y["missing"])
    assert any(m.startswith("Social Security") for m in y["missing"])  # no 2023 W-2


def test_an_itemized_year_has_no_inferred_status_and_the_staircase_asks_for_it(home):
    save(home, workspace.CARRYFORWARDS, "2023 Return Initech.json",
         filed(2023, lines(l1z=70000, l9=70000, l11=70000, l12=21000, l15=49000, l24=6200, l33=7000)))
    y = year(insights.build(home, TODAY), 2023)
    assert y["itemized"] and y["filing"] is None
    assert "filing status isn't known" in y["brackets"]["missing"]
    assert next(n for n in y["sankey"]["nodes"] if n["id"] == "deductions")["end"]  # spent, so not take-home
    flows_balance(y["sankey"])
    save(home, workspace.FOREIGN, "2023-confirmed.json", {"filing": "joint"})
    assert year(insights.build(home, TODAY), 2023)["brackets"]["filing"] == "joint"


def test_the_year_being_built_is_projected_and_its_payments_come_from_the_estimates(home):
    save(home, workspace.AGI, "2026.json", {"parts": [
        {"line": "1z", "what": "Wages", "amount": "100000", "status": "ready"},
        {"line": "2b", "what": "Interest", "amount": "800", "status": "estimate"},
        {"line": "7", "what": "Capital gain", "amount": None, "status": "missing"},
        {"line": "11", "what": "AGI", "amount": "100800", "status": "estimate"}]})
    save(home, workspace.TAX, "2026.json", {"lines": [
        {"line": "15", "what": "Taxable income", "amount": "84700", "status": "estimate"},
        {"line": "24", "what": "Total tax", "amount": "13500", "status": "estimate"}]})
    save(home, workspace.ESTIMATES, "2026.json", {"withheld": "12000", "withholding_from": "the pay stub",
                                                    "payments": {"2026-09-15": "1000"}, "applied": "500"})
    y = year(insights.build(home, TODAY), 2026)
    assert y["kind"] == "built" and y["projected"]
    assert y["lines"]["withheld"] == 12000 and y["lines"]["estimated"] == 1500
    assert y["waterfall"]["end"] == 12000 + 1500 - 13500
    assert any("line 7" in m for m in y["missing"])
    runs_land(y["waterfall"])


def test_the_rental_scorecard_climbs_from_the_filed_schedule(home):
    save(home, workspace.SCHEDULE_E, "2026.json", {**schedule_e(21000, l12=8800, l18=3000), "questions": ["taxes?"]})
    save(home, workspace.AGI, "2026.json", {"parts": [{"line": "11", "what": "AGI", "amount": "99000",
                                                       "status": "estimate"}]})
    r = insights.build(home, TODAY)["rental"]
    assert [row["year"] for row in r["rows"]] == [2024, 2026]
    first, built = r["rows"]
    assert first["accumulated"] == 7600 and not first["accumulated_derived"]
    assert first["kept"] == 20000 - 15000 and first["taxed"] == 2000 and first["costs"] == 18000
    assert built["accumulated"] == 7600 + 3000 and built["accumulated_derived"]
    assert any("1 question open" in n for n in r["notes"])


def test_the_moves_are_biggest_saving_first_and_count_the_days(home):
    save(home, workspace.MOVES, "2026.json", {"moves": [
        {"key": "charity", "name": "Give to charity", "by": "2026-12-31", "amount": "2000", "saving": "440"},
        {"key": "401k", "name": "Top up the 401(k)", "by": "2026-12-15", "amount": "5000", "saving": "1100"},
        {"key": "hsa", "name": "Fill the HSA", "by": "2026-11-20", "amount": "1000", "saving": "220", "done": True}]})
    m = insights.build(home, TODAY)["moves"]
    assert [x["key"] for x in m["moves"]] == ["401k", "charity", "hsa"]
    assert m["days_left"] == 30 and m["moves"][0]["rate"] == 0.22


def test_an_empty_workspace_has_nothing_and_says_where_to_start(workspace_home):
    screen = insights.build(workspace_home, TODAY)
    assert screen["years"] == [] and screen["coverage"] == [] and screen["shown"] is None
    assert "missing" in screen["race"] and "missing" in screen["rental"] and "missing" in screen["moves"]


def test_the_made_up_household_draws_every_chart_every_year(workspace_home):
    spec = importlib.util.spec_from_file_location("demo_history_under_test", HISTORY)
    history = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = history
    try:
        spec.loader.exec_module(history)
        history.write(workspace_home)
    finally:
        sys.modules.pop(spec.name, None)
    screen = insights.build(workspace_home, TODAY)
    assert [y["year"] for y in screen["years"]] == [2021, 2022, 2023, 2024, 2025]
    for y in screen["years"]:
        for chart in ("sankey", "waterfall", "brackets"):
            assert "missing" not in y[chart], (y["year"], chart, y[chart].get("missing"))
        flows_balance(y["sankey"])
        runs_land(y["waterfall"])
        assert abs(y["brackets"]["on_steps"] - y["lines"]["tax"]) <= 1  # line 16 is the brackets on line 15
    assert screen["race"]["years"] == [2021, 2022, 2023, 2024, 2025]
    assert [r["year"] for r in screen["rental"]["rows"]] == [2022, 2023, 2024, 2025]


PURE = (("insights-kit.js", "// -- the money words"), ("insights-race.js", "// -- the passes"),
        ("insights-moves.js", "// -- the packing"))


def _page_js(probe: str):
    """`probe`'s value from the page's pure chart helpers, run in node."""
    page = Path(web.__file__).parent / "static" / "page"
    end = lambda start: start.replace("-- ", "-- end of ")  # noqa: E731
    code = "".join((page / name).read_text().split(start)[1].split("\n", 1)[1].split(end(start))[0]
                   for name, start in PURE)
    run = subprocess.run(["node", "-e", code + f"console.log(JSON.stringify({probe}));"],
                         capture_output=True, text=True, check=True)
    return json.loads(run.stdout)


@pytest.mark.skipif(shutil.which("node") is None, reason="node isn't installed")
def test_the_page_helpers_round_pass_and_pack_as_drawn():
    short, steps, wrapped, passes, circles = _page_js(
        "[[135000, 8700, 900, -2500].map(ixK), [900, 4000, 23000, 140000, 0].map(t => ixStep(t)),"
        " ixWrap('Give to charity in cash', 10),"
        " ixOvertakes([{key: 'rent', label: 'Rent', values: [0, 9000, 20000]},"
        "              {key: 'k401', label: '401(k)', values: [null, 12000, 13000]},"
        "              {key: 'gains', label: 'Gains', values: [4000, 0, 6000]}], [2021, 2022, 2023]),"
        " packCircles([60, 40, 30], 600, 300)]")
    assert short == ["$135K", "$8.7K", "$900", "−$2.5K"]
    assert steps == [500, 1000, 5000, 50000, 1000]  # at most five gridlines, never below 500
    assert wrapped == ["Give to", "charity in", "cash"]
    # a year a figure isn't known for doesn't race: 401(k)'s first year is unknown, so 2022 has no pass of it
    assert [(p["year"], p["label"], p["passed"]) for p in passes] == [
        (2022, "Rent", ["Gains"]), (2023, "Rent", ["401(k)"])]
    for i, a in enumerate(circles):  # inside the box, and none overlapping
        assert a["r"] <= a["x"] <= 600 - a["r"] and a["r"] <= a["y"] <= 300 - a["r"]
        for b in circles[i + 1:]:
            assert ((a["x"] - b["x"]) ** 2 + (a["y"] - b["y"]) ** 2) ** 0.5 >= a["r"] + b["r"]


def test_the_page_gets_the_screen_with_its_token_only(home):
    srv = web.serve(0, open_browser=False, token="t0ken")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        def get(token: str) -> tuple[int, dict]:
            port = srv.server_address[1]
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            conn.request("GET", "/api/insights", headers={"Host": f"{web.APP_HOST}:{port}", "X-Taxtrace-Token": token})
            r = conn.getresponse()
            return r.status, json.loads(r.read())

        status, data = get("t0ken")
        assert status == 200 and data["shown"] == 2024 and data["years"][0]["sankey"]["total"] == 120500
        assert get("wrong")[0] == 403
    finally:
        srv.shutdown()
        srv.server_close()


def test_the_command_says_what_can_be_drawn_without_an_amount(home, capsys):
    assert cli.main(["insights"]) == 0
    out = capsys.readouterr().out
    assert "2024  filed" in out and "2024: sankey, waterfall, brackets" in out
    assert "2026  none" in out and "rental: ready" in out
    for amount in ("95,500", "95500", "12,851", "12851", "Initech"):
        assert amount not in out
