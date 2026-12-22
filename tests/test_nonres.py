"""The nonresident hand-off sheet and the 1042-S reader, for a made-up student at Initech University. Every value is
invented."""

from __future__ import annotations

import asyncio
import json
import re
from decimal import Decimal
from pathlib import Path

import pytest
from conftest import printed
from test_k1 import draw
from test_w2 import irs_copy

from taxtrace import cli, f1042s, k1, nonres, saved_forms, text

AGENT = "Initech University"
# (x, top, text) at the IRS form's label positions; the values are invented
FORM_1042S = [
    (54, 32, "Form"), (70, 32, "1042-S"), (408, 31, "2026"),
    (142, 34.5, "Foreign Person’s U.S. Source Income Subject to Withholding"),
    (54.4, 73.2, "1"), (60.2, 73.3, "Income"), (60.4, 81.3, "code"), (56, 92, "16"),
    (90.4, 73.2, "2"), (98.2, 73.3, "Gross income"), (92, 92, "9,000.00"),
    (148, 74.2, "3"), (157.7, 74.3, "Chapter indicator."),
    (148, 86.2, "3a"), (157.9, 86.3, "Exemption code"), (212, 86.3, "04"),
    (148, 98.2, "3b"), (158.1, 98.3, "Tax rate"), (190, 98.3, "14.00"),
    (234.4, 86.2, "4a"), (244.3, 86.3, "Exemption code"), (234.4, 98.2, "4b"), (244.5, 98.3, "Tax rate"),
    (313.6, 73.2, "13i"), (327, 73.3, "Recipient’s U.S. TIN, if any"),
    (54.4, 110.2, "5"), (62.2, 110.3, "Withholding allowance"),
    (54.4, 122.2, "6"), (62.2, 122.3, "Net income"),
    (54.4, 134.2, "7a"), (66.2, 134.3, "Federal tax withheld"), (56, 141, "1,260.00"),
    (54.4, 147.8, "7b"), (66.5, 147.9, "Check if federal tax withheld was not deposited"),
    (54.4, 230.2, "8"), (62, 230.3, "Tax withheld by other agents"),
    (212.8, 241.2, "10"), (224, 241.3, "Total withholding credit"), (214, 252, "1,260.00"),
    (54.4, 277.2, "11"), (66, 277.3, "Tax paid by withholding agent"),
    (54.4, 301.2, "12a"), (70.1, 301.3, "Withholding agent’s EIN"), (56, 313, "88-1234567"),
    (54.4, 325.2, "12d"), (70.4, 325.3, "Withholding agent’s name"), (72, 337, AGENT),
    (54.4, 349.2, "12e"), (70.1, 349.3, "Withholding agent’s global intermediary"),
    (54.4, 469.2, "13a"), (70, 469.3, "Recipient’s name"),
    (205.6, 469.2, "13b"), (217.7, 469.3, "Recipient’s country code"), (207, 481, "IN"),
    (313.6, 469.2, "17a"), (327, 469.3, "State income tax withheld"),
    (54.4, 493.2, "13c"), (70, 493.3, "Address (number and street)"),
]
SECRETS = ["9,000", "1,260", "24,000", "1,488", "348", "38.00", "88-1234567", AGENT]


def amount(value: str, page: int = 1) -> dict:
    return {"amount": value, "page": page, "top": 1.0, "x0": 1.0, "quote": value}


def rows() -> list[dict]:
    return [
        {"form": "W-2", "file": "2026 W-2 Initech Payroll.pdf", "page": 1, "year": 2026, "state": "NC",
         "employer": "Initech Payroll", "amounts": {"1": amount("24000.00"), "2": amount("1200.00"),
                                                    "4": amount("1488.00"), "6": amount("348.00"),
                                                    "17": amount("600.00")}},
        {"form": "1042-S", "file": "2026 1042-S.pdf", "page": 1, "year": 2026,
         "codes": {"1": {"quote": "16"}, "13b": {"quote": "IN"}, "3a": {"quote": "04"}},
         "amounts": {"2": amount("9000.00"), "10": amount("1260.00")}},
        {"form": "1099-INT", "file": "2026 Bank 1099.pdf", "page": 2, "year": 2026, "amounts": {"1": amount("38.00")}},
        {"form": "1098-T", "file": "2026 1098-T.pdf", "page": 1, "year": 2026, "amounts": {}},
    ]


def test_the_1042s_is_read_by_where_each_value_sits(tmp_path: Path):
    path = draw(tmp_path / "2026 1042-S.pdf", [FORM_1042S])
    pages = text.pages(path)
    assert f1042s.is_form(pages[0])
    words = {1: text.words(path, 1)}
    (f,) = f1042s.read(path.name, words)
    assert {b: v.quote for b, v in f.codes.items()} == {"1": "16", "3a": "04", "3b": "14.00", "12a": "88-1234567",
                                                        "13b": "IN"}
    assert {b: v.amount for b, v in f.amounts.items()} == {"2": Decimal("9000.00"), "7a": Decimal("1260.00"),
                                                           "10": Decimal("1260.00")}
    assert (f.year, f.agent, f.failed) == (2026, AGENT, [])
    assert k1.verify(f, words[1]) == []
    assert [q.text.split(":")[0] for q in f.questions] == ["box 3a has exemption code 04, a tax treaty"]


@pytest.mark.parametrize(("code", "asked"), [("00", 0), ("02", 0), ("04", 1), ("03", 1)])
def test_only_exemption_code_04_is_called_a_treaty(tmp_path: Path, code: str, asked: int):
    face = [(x, top, code if phrase == "04" else phrase) for x, top, phrase in FORM_1042S]
    path = draw(tmp_path / "2026 1042-S.pdf", [face])
    (f,) = f1042s.read(path.name, {1: text.words(path, 1)})
    assert len(f.questions) == asked and f.code("3a") == code
    sheet = nonres.build(2026, [f.to_json()])
    assert any(x.kind == "treaty" for x in sheet.flags) == (code == "04")
    # a treaty scholarship shows both places as alternatives; any other only line 8r
    assert [x.where.split()[0] for x in sheet.lines if x.source == "1042-S box 2"] == (
        ["Either", "Or"] if code == "04" else ["Schedule"])


def form_1042s(codes: dict[str, str], amounts: dict[str, str], year: int | None = 2026) -> dict:
    return {"form": "1042-S", "file": "2026 1042-S.pdf", "page": 1, "year": year,
            "codes": {box: {"quote": code} for box, code in codes.items()},
            "amounts": {box: amount(value) for box, value in amounts.items()}}


def test_a_printed_zero_in_box_10_is_the_credit_and_is_flagged():
    def withheld(amounts):
        sheet = nonres.build(2026, [form_1042s({"1": "16", "3a": "04"}, amounts)])
        flags = [f.title for f in sheet.flags if f.kind == "withholding"]
        return [(x.source, x.value) for x in sheet.lines if x.group == nonres.TAX], flags
    zero = withheld({"7a": "1120.00", "10": "0.00"})
    assert zero == ([("1042-S box 10", "0.00")], ["A 1042-S's box 10 isn't its box 7a"])
    assert withheld({"7a": "140.00"}) == ([("1042-S box 7a", "140.00")], ["A 1042-S's box 10 couldn't be read"])
    assert withheld({"7a": "140.00", "10": "140.00"})[1] == []


def test_pay_with_an_unread_exemption_code_is_not_placed_as_treaty_income():
    sheet = nonres.build(2026, [form_1042s({"1": "19", "3b": "30.00"}, {"2": "4000.00", "7a": "1200.00"})])
    (pay,) = [x for x in sheet.lines if x.source == "1042-S box 2"]
    assert (pay.group, pay.where) == (nonres.INCOME, "Not placed: ask the payer or the tool you file with")
    assert "line 1k" not in pay.where and "not placed" in [f.kind for f in sheet.flags]


def test_a_1098t_with_more_scholarship_than_tuition_shows_the_rest():
    tuition = {"form": "1098-T", "file": "2026 1098-T.pdf", "page": 1, "year": 2026,
               "amounts": {"1": amount("20000.00"), "5": amount("30000.00")}}
    sheet = nonres.build(2026, [tuition])
    assert [(x.value, x.source) for x in sheet.lines] == [("10,000.00", "1098-T boxes 5 and 1")]
    assert "line 8r" in sheet.lines[0].where and "scholarship" in [f.kind for f in sheet.flags]


def test_two_treaty_forms_flag_the_treaty_once_and_an_early_w2_is_kept(workspace_home: Path):
    sheet = nonres.build(2026, [form_1042s({"1": "16", "3a": "04"}, {"2": "100.00"})] * 2)
    assert [f.kind for f in sheet.flags].count("treaty") == 1
    forms = workspace_home / "forms"
    forms.mkdir(parents=True)
    early = {"file": "w2.pdf", "page": 1, "year": 2026, "employer": "Initech", "amounts": {"1": amount("500.00")}}
    (forms / "w2.json").write_text(json.dumps([early]))
    assert [x.value for x in nonres.build(2026, nonres.load(workspace_home, 2026)).lines] == ["500.00"]


def test_income_the_sheet_cannot_place_and_forms_with_no_year_are_flagged(workspace_home: Path):
    sheet = nonres.build(2026, [form_1042s({"1": "23"}, {"2": "500.00"})])
    assert ("Not placed: ask the tool you file with", "500.00") in [(x.where, x.value) for x in sheet.lines]
    assert "not placed" in [f.kind for f in sheet.flags]
    forms = workspace_home / "forms"
    forms.mkdir(parents=True)
    (forms / "undated.json").write_text(json.dumps([form_1042s({"1": "16"}, {"2": "700.00"}, year=None)]))
    sheet = nonres.build(2026, nonres.load(workspace_home, 2026))
    assert sheet.lines == [] and "1 1042-S" in next(f.title for f in sheet.flags if f.kind == "no year")


def test_the_country_shows_nowhere_masked(tmp_path: Path, workspace_home: Path, capsys):
    path = draw(tmp_path / "2026 1042-S.pdf", [FORM_1042S])
    assert cli.main(["1042s", str(path), "--layout"]) == 0 and cli.main(["handoff"]) == 0
    out = printed(capsys)
    assert "box 13b: ** at" in out and "(box 13b) = **" in out
    assert "India" not in out and not re.search(r"\bIN\b", out)
    views = [nonres.masked(nonres.build(2026, [form_1042s({"1": "16", "13b": c}, {})]), lambda s, names=False: s)
             for c in ("IN", "CH", "FR")]
    assert views[0] == views[1] == views[2]


def test_readers_of_one_pdf_keep_each_others_forms(tmp_path: Path, workspace_home: Path):
    path = draw(tmp_path / "2026 Combined.pdf", [irs_copy(), FORM_1042S])
    saved = workspace_home / "forms" / "2026 Combined.json"
    for command in ("w2", "1042s", "w2"):  # a second reading replaces its own forms only
        cli.main([command, str(path)])
    assert sorted(r["form"] for r in json.loads(saved.read_text())) == ["1042-S", "W-2"]


def test_a_file_saved_before_forms_were_named_is_replaced_not_doubled(tmp_path: Path):
    path = tmp_path / "forms" / "old.json"
    path.parent.mkdir()
    path.write_text(json.dumps([{"employer": "Initech", "amounts": {}}, {"form": "1098-T"}]))
    saved_forms.save(tmp_path / "forms", tmp_path / "old.pdf", [{"form": "W-2"}], {"W-2"})
    assert [r["form"] for r in json.loads(path.read_text())] == ["1098-T", "W-2"]
    saved_forms.save_one(tmp_path / "forms", tmp_path / "stub.pdf", {"form": "paystub"})
    assert json.loads((tmp_path / "forms" / "stub.json").read_text()) == {"form": "paystub", "source": "stub.pdf"}


def test_each_amount_lands_on_its_line():
    sheet = nonres.build(2026, rows())
    by_line = {(x.where, x.source): x.value for x in sheet.lines}
    assert by_line["Form 1040-NR, line 1a", "W-2 box 1"] == "24,000.00"
    assert by_line["Form 1040-NR, line 25a", "W-2 box 2"] == "1,200.00"
    assert by_line["Form 1040-NR, line 25g", "1042-S box 10"] == "1,260.00"
    scholarship = next(x for x in sheet.lines if "line 8r" in x.where)
    assert (scholarship.value, scholarship.source) == ("9,000.00", "1042-S box 2")
    assert by_line["Not on the 1040-NR", "1099-INT box 1"] == "38.00"
    assert {x.source for x in sheet.lines if x.group == nonres.LEAVE_OFF} == {
        "W-2 box 4", "W-2 box 6", "W-2 box 17", "1099-INT box 1"}


def test_flags_and_treaty_pointers_name_but_never_choose():
    sheet = nonres.build(2026, rows())
    assert [f.kind for f in sheet.flags] == ["wrong form", "FICA", "state", "treaty", "interest", "credit", "8843"]
    assert "D-400 with Schedule PN" in next(f.text for f in sheet.flags if f.kind == "state")
    assert sheet.treaty == [next(t for t in sheet.treaty if t.startswith("India, Article 21(2)"))]
    assert not any("line 1k" in x.where and x.group != nonres.TREATY for x in sheet.lines)
    plain = nonres.build(2026, [r for r in rows() if r["form"] == "W-2"])
    assert plain.treaty == [] and "FICA" in [f.kind for f in plain.flags]


def test_the_file_has_real_values_and_the_command_prints_none(workspace_home: Path, capsys):
    forms = workspace_home / "forms"
    forms.mkdir(parents=True)
    (forms / "student.json").write_text(json.dumps(rows()))
    assert cli.main(["handoff"]) == 0
    out = printed(capsys)
    for secret in SECRETS:
        assert secret not in out
    assert "Form 1040-NR, line 1a: Wages (W-2 box 1) = " in out
    sheet = (workspace_home / "handoff" / "2026.md").read_text()
    assert "line 1a: Wages (W-2 box 1) = 24,000.00" in sheet and "Sprintax" in sheet and "won't do" in sheet


def test_1042s_command_prints_no_values(tmp_path: Path, workspace_home: Path, capsys):
    path = draw(tmp_path / "2026 1042-S.pdf", [FORM_1042S])
    assert cli.main(["1042s", str(path), "--layout"]) == 0
    out = printed(capsys)
    for secret in SECRETS:
        assert secret not in out
    assert "2026 Form 1042-S" in out and "4 of 4 checks pass" in out
    saved = json.loads((workspace_home / "forms" / "2026 1042-S.json").read_text())
    assert saved[0]["form"] == "1042-S" and saved[0]["amounts"]["2"]["amount"] == "9000.00"


def test_the_mcp_tool_returns_lines_and_flags_but_no_values(workspace_home: Path):
    mcp = pytest.importorskip("taxtrace.mcp_server")
    forms = workspace_home / "forms"
    forms.mkdir(parents=True)
    (forms / "student.json").write_text(json.dumps(rows()))
    result = asyncio.run(mcp.server.call_tool("get_handoff", {"year": 2026}))
    body = result.content[0].text
    for secret in SECRETS:
        assert secret not in body
    data = json.loads(body)
    assert any(x["where"] == "Form 1040-NR, line 1a" for x in data["lines"])
    assert [x["value"] for x in data["lines"] if not re.fullmatch(r"[#*,.]*", x["value"])] == []
    assert "North Carolina" not in body


def test_the_masked_sheet_has_no_name_id_amount_or_country(workspace_home: Path, capsys):
    forms = workspace_home / "forms"
    forms.mkdir(parents=True)
    (forms / "student.json").write_text(json.dumps(rows()))
    assert cli.main(["handoff", "2026", "--masked"]) == 0
    out = printed(capsys)
    data = json.loads(out)
    for secret in [*SECRETS, "Initech", "India", "North Carolina", "600.00", "24,000.00"]:
        assert secret not in out
    assert not re.search(r"\bIN\b", out) and not (workspace_home / "handoff").exists()
    assert all(re.fullmatch(r"[#*,.]*", x["value"]) for x in data["lines"])
    assert any(x["where"] == "Form 1040-NR, line 1a" for x in data["lines"])


def test_a_failed_check_never_quotes_the_country(tmp_path: Path):
    path = draw(tmp_path / "2026 1042-S.pdf", [FORM_1042S])
    (f,) = f1042s.read(path.name, {1: text.words(path, 1)})
    problems = k1.verify(f, [])  # nothing where it was read: every value is quoted
    assert any("'IN'" in p for p in problems)
    assert not any(re.search(r"\bIN\b", f.hide_country(p)) for p in problems)


def test_1042s_checks_report_passes_without_a_value(workspace_home: Path):
    mcp = pytest.importorskip("taxtrace.mcp_server")
    draw(workspace_home / "2026" / "Initech 1042-S.pdf", [FORM_1042S])
    result = asyncio.run(mcp.server.call_tool("get_form_checks", {"form": "1042-S"}))
    body = result.content[0].text
    out = json.loads(body)
    assert out["forms_found"] == 1 and out["forms_failing"] == 0
    assert (out["forms"][0]["form"], out["forms"][0]["year"]) == ("1042-S", 2026)
    assert out["forms"][0]["checks"] == out["forms"][0]["passed"] > 0
    for secret in SECRETS:
        assert secret not in body
