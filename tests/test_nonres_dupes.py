"""One form counted once on the hand-off sheet, and every document's readings kept apart: a made-up student at Initech
University in Boulder, CO, with 1042-Ss drawn by scripts/make-1042s-fixture. Every value is invented."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from test_nonres import amount, form_1042s

from taxtrace import cli, nonres, saved_forms

FIXTURE = Path(__file__).resolve().parent.parent / "scripts" / "make-1042s-fixture"


def fixture(path: Path, *forms: str) -> Path:
    """A made-up 1042-S PDF, one page per form spec (scripts/make-1042s-fixture)."""
    args = [a for spec in forms for a in ("--form", spec)]
    subprocess.run([sys.executable, str(FIXTURE), str(path), *args], check=True, capture_output=True)
    return path


def sheet(home: Path, year: int = 2026) -> nonres.Sheet:
    return nonres.build(year, nonres.load(home, year))


def income(s: nonres.Sheet) -> list[tuple[str, str]]:
    return [(x.source, x.value) for x in s.lines if x.group in (nonres.INCOME, nonres.TAX)]


def test_an_amended_1042s_in_the_same_pdf_replaces_the_original(tmp_path: Path, workspace_home: Path):
    path = fixture(tmp_path / "2026 1042-S.pdf", "3a=00,ufi=1000000001",
                   "3a=00,ufi=1000000001,amended=1,amendment=1,2=8000.00,7a=1120.00,10=1120.00")
    assert cli.main(["1042s", str(path)]) == 0
    s = sheet(workspace_home)
    assert income(s) == [("1042-S box 2", "8,000.00"), ("1042-S box 10", "1,120.00")]  # one 25g credit, not two
    assert s.documents["1042-S"] == 1 and "duplicate" in [f.kind for f in s.flags]


def test_copy_b_and_copy_c_saved_as_two_pdfs_count_once(tmp_path: Path, workspace_home: Path):
    for copy in ("B", "C"):
        cli.main(["1042s", str(fixture(workspace_home / "2026" / f"1042-S copy {copy}.pdf", "3a=00"))])
    s = sheet(workspace_home)
    assert [v for src, v in income(s) if src == "1042-S box 10"] == ["1,260.00"]
    assert any(f.title == "The same 1042-S was read from two files" for f in s.flags)


def test_a_chapter_4_code_beside_3a_is_not_read_as_3a_and_box_10_apart_from_7a_is_flagged(tmp_path: Path):
    path = fixture(tmp_path / "2026 1042-S.pdf", "3a=02,4a=15,7a=1260.00,10=1000.00")
    from taxtrace import f1042s, text

    (f,) = f1042s.read(path.name, {1: text.words(path, 1)})
    assert f.code("3a") == "02" and "4a" not in f.codes
    s = nonres.build(2026, [f.to_json()])
    assert "A 1042-S's box 10 isn't its box 7a" in [x.title for x in s.flags]


def test_two_different_1042s_in_one_pdf_both_count(tmp_path: Path, workspace_home: Path):
    path = fixture(tmp_path / "2026 Initech 1042-S.pdf", "1=16,ufi=1000000001",
                   "1=19,3a=04,2=4000.00,7a=0.00,10=0.00,ufi=1000000002")
    assert cli.main(["1042s", str(path)]) == 0
    s = sheet(workspace_home)
    assert s.documents["1042-S"] == 2 and not any(f.kind == "duplicate" for f in s.flags)


def test_same_named_documents_in_two_folders_keep_both_readings(tmp_path: Path, workspace_home: Path):
    """A 1042-S.pdf in each school's folder: each reading is kept under its own path; re-reading replaces its own."""
    first = fixture(workspace_home / "2026" / "initech" / "1042-S.pdf", "2=9000.00,12a=88-1234567")
    second = fixture(workspace_home / "2026" / "globex" / "1042-S.pdf", "2=5000.00,12a=88-7654321,agent=Globex")
    for _ in range(2):
        assert cli.main(["1042s", str(first), str(second)]) == 0
    files = sorted((workspace_home / "forms").glob("1042-S*.json"))
    assert len(files) == 2 and {saved_forms.stem(p) for p in files} == {"1042-S"}
    assert sorted(v for src, v in income(sheet(workspace_home)) if src == "1042-S box 2") == ["5,000.00", "9,000.00"]


def test_an_old_name_keyed_file_is_claimed_and_never_doubled(tmp_path: Path):
    old = tmp_path / "forms" / "1098-T.json"
    old.parent.mkdir()
    old.write_text(json.dumps([{"form": "1098-T", "year": 2026, "amounts": {}}, {"form": "W-2", "amounts": {}}]))
    doc = tmp_path / "2026" / "initech" / "1098-T.pdf"
    assert saved_forms.save(tmp_path / "forms", doc, [{"form": "1098-T", "year": 2026}], {"1098-T"}) == old
    rows = json.loads(old.read_text())
    assert [r["form"] for r in rows] == ["W-2", "1098-T"] and rows[1]["source"] == "2026/initech/1098-T.pdf"
    other = saved_forms.save(tmp_path / "forms", tmp_path / "2026" / "globex" / "1098-T.pdf", [{"form": "1098-T"}],
                             {"1098-T"})
    assert other != old and saved_forms.stem(other) == "1098-T"


def tuition(**more) -> dict:
    return {"form": "1098-T", "file": "1098-T.pdf", "page": 1, "year": 2026, "filer_tin": "88-7654321",
            "student_tin": "4410", **more}


def test_a_corrected_1098t_replaces_the_original():
    original = tuition(amounts={"1": amount("12000.00"), "5": amount("20000.00")})
    corrected = tuition(corrected=True, amounts={"1": amount("12000.00"), "5": amount("18000.00")})
    s = nonres.build(2026, [original, corrected])
    assert [x.value for x in s.lines] == ["6,000.00"] and s.documents["1098-T"] == 1
    assert "A corrected 1098-T replaces an earlier one" in [f.title for f in s.flags]


def test_a_1098t_and_the_same_schools_scholarship_1042s_show_one_line():
    scholarship = form_1042s({"1": "16", "3a": "02", "12a": "88-7654321"}, {"2": "8000.00", "10": "1120.00"})
    s = nonres.build(2026, [tuition(amounts={"1": amount("12000.00"), "5": amount("20000.00")}), scholarship])
    assert [x.source for x in s.lines if x.group == nonres.INCOME] == ["1042-S box 2"]
    assert "A 1098-T and a scholarship 1042-S come from the same school" in [f.title for f in s.flags]


def test_backup_withholding_on_bank_interest_is_a_line_25b_credit():
    interest = {"form": "1099-INT", "file": "bank.pdf", "page": 1, "year": 2026,
                "amounts": {"1": amount("45.12"), "4": amount("10.83")}}
    s = nonres.build(2026, [interest])
    assert [(x.where, x.value) for x in s.lines if x.group == nonres.TAX] == [("Form 1040-NR, line 25b", "10.83")]
    assert any("W-8BEN" in f.text for f in s.flags)


def test_the_country_line_shows_once_and_only_beside_a_treaty_line():
    treaty = [form_1042s({"1": "16", "3a": "04", "13b": "IN"}, {"2": "100.00"})] * 4
    s = nonres.build(2026, [{**r, "file": f"{n}.pdf", "unique_id": str(n)} for n, r in enumerate(treaty)])
    assert [x.source for x in s.lines].count(nonres.COUNTRY_BOX) == 1
    plain = nonres.build(2026, [form_1042s({"1": "16", "3a": "02", "13b": "IN"}, {"2": "100.00"})])
    assert nonres.COUNTRY_BOX not in [x.source for x in plain.lines]
