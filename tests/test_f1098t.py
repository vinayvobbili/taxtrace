"""Forms 1098-T on the IRS's own Copy B page, with made-up values: see scripts/make-1098t-fixture."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

from taxtrace import f1098t, k1

SAMPLES = json.loads((Path(__file__).parent / "data" / "f1098t-irs-words.json").read_text(encoding="utf-8"))


def sample_pdf(path: Path, kind: str = "undergraduate", swap: dict[str, str] | None = None) -> Path:
    """The sample's words drawn back onto a page at their own places, the words of a phrase together so the PDF reads
    as the printed one does: a PDF the readers can open. `swap` changes words (another school's name and EIN)."""
    from test_k1 import draw

    phrases: list[list[dict]] = []
    words = [{**w, "text": (swap or {}).get(w["text"], w["text"])} for w in SAMPLES[kind]]
    for w in sorted(words, key=lambda w: (round(w["top"]), w["x0"])):
        last = phrases[-1][-1] if phrases else None
        if last and abs(w["top"] - last["top"]) <= 1.5 and 0 <= w["x0"] - last["x1"] <= 3:
            phrases[-1].append(w)
        else:
            phrases.append([w])
    return draw(path, [[(p[0]["x0"], p[0]["top"], " ".join(w["text"] for w in p)) for p in phrases]])


def read(kind: str, change=None) -> f1098t.F1098T:
    words = [dict(w) for w in SAMPLES[kind]]
    if change:
        change(words)
    assert f1098t.is_form(" ".join(w["text"] for w in words))
    (found,) = f1098t.read("1098-T.pdf", {1: words})
    return found


def set_text(words: list[dict], old: str, new: str) -> None:
    next(w for w in words if w["text"] == old).update(text=new)


def test_an_undergraduates_boxes_are_read_where_the_irs_prints_them():
    f = read("undergraduate")
    assert {box: v.amount for box, v in f.amounts.items()} == {"1": Decimal("12000.00"), "5": Decimal("4000.00")}
    assert f.flags == {"next_year_term": False, "half_time": True, "graduate": False}
    assert (f.year, f.filer, f.filer_tin, f.student, f.student_tin, f.account) == (
        2026, "Initech University", "88-7654321", "Sasha Tolliver", "4410", "0004471")
    assert f.failed == [] and f.questions == [] and not f.corrected
    assert k1.verify(f, SAMPLES["undergraduate"]) == []  # every value is still at its place on its page


def test_a_graduate_students_flags_and_prior_year_adjustment_are_read_and_asked_about():
    f = read("graduate")
    assert f.flags == {"next_year_term": True, "half_time": True, "graduate": True}
    assert {box: v.amount for box, v in f.amounts.items()} == {
        "1": Decimal("9500.00"), "4": Decimal("500.00"), "5": Decimal("2000.00")}
    assert f.failed == []
    assert [q.text.split(":")[0].split(" is ")[0] for q in f.questions] == ["box 4", "box 7", "box 9"]


def test_scholarships_above_the_payments_are_a_question_not_a_failure():
    f = read("undergraduate", lambda words: set_text(words, "4,000.00", "15,000.00"))
    assert f.failed == []
    assert any(q.text.startswith("box 5") for q in f.questions)


def test_a_full_scholarship_with_no_box_1_asks_but_passes():
    f = read("undergraduate", lambda words: set_text(words, "12,000.00", "0.00"))
    assert f.failed == [] and any(q.text.startswith("box 5") for q in f.questions)


def test_no_amount_in_box_1_or_5_fails():
    def blank(words: list[dict]) -> None:
        for old in ("12,000.00", "4,000.00"):
            words.remove(next(w for w in words if w["text"] == old))

    assert [c.what for c in read("undergraduate", blank).failed] == ["box 1 or box 5 has an amount"]


def test_the_reserved_boxes_2_and_3_are_never_read_as_an_amount():
    def blank(words: list[dict]) -> None:
        words.remove(next(w for w in words if w["text"] == "12,000.00"))

    assert "1" not in read("undergraduate", blank).amounts


def test_an_unchecked_half_time_box_for_an_undergraduate_asks():
    f = read("undergraduate", lambda words: words.remove(next(w for w in words if w["text"] == "X")))
    assert f.flags["half_time"] is False
    assert [q.text.split(":")[0] for q in f.questions] == ["box 8 isn't checked"]


def test_a_second_copy_counts_once():
    words = SAMPLES["undergraduate"]
    first, copy = f1098t.read("1098-T.pdf", {1: words, 2: words})
    assert copy.copy_of == 1 and copy.questions == [] and first.copy_of is None


def test_the_command_saves_the_form_and_the_sheet_and_moves_use_it(workspace_home, capsys):
    from taxtrace import cli, entry, moves

    sample_pdf(workspace_home / "2026" / "Initech University 1098-T.pdf", "graduate")
    assert cli.main(["1098t", "2026"]) == 0
    printed = capsys.readouterr().out
    assert "Form 1098-T" in printed and "never files" in printed and "Initech" not in printed
    saved = json.loads(next((workspace_home / "forms").glob("*.json")).read_text())
    assert [(f["form"], f["year"], f["flags"]["graduate"]) for f in saved] == [("1098-T", 2026, True)]
    sheet = entry.build(2026, forms=saved, k1s=[], returns=[], today=entry.date(2026, 11, 4))
    (education,) = [s for s in sheet.sections if s.title.startswith("Education")]
    got = {r.what.split(",")[0]: (r.value, r.status) for r in education.rows}
    assert got["Box 1"] == ("9,500.00", entry.READY) and got["Box 9"] == ("Yes", entry.READY)
    assert "nonresident alien" in education.notes[0] and "never files" in education.notes[0]
    later = entry.build(2027, forms=saved, k1s=[], returns=[], today=entry.date(2027, 11, 4))
    assert any(c.startswith("1098-T: Initech University") for c in later.coming)
    assert not any("1098-T" in line for line in moves.build(2026, stub=None, returns=[]).at_the_return)
    assert any("1098-T" in line for line in moves.build(2026, stub=None, returns=[], tuition=True).at_the_return)


def test_a_page_that_isnt_a_1098t_is_not_one():
    assert not f1098t.is_form("Form 1098 Mortgage Interest Statement Outstanding mortgage principal")
    assert f1098t.form("x.pdf", 1, [{"text": "Tuition", "x0": 10.0, "x1": 40.0, "top": 10.0}]) is None
