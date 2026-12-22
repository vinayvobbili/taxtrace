"""Form 8843 from a made-up student: Initech University, Boulder, CO. Every name, address and number is invented."""

from __future__ import annotations

import io
import json
from datetime import date
from fractions import Fraction

import pytest
from pypdf import PdfReader

from taxtrace import cli, f8843, f8843_form

P1 = f8843.P1
STUDENT = {
    "first_name": "Sam Q", "last_name": "Example", "visa": "F-1", "entry_date": "2025-08-15",
    "citizenship": "Freedonia", "passport_country": "Freedonia", "home_address": "1 Demo Road, Exampleville, Freedonia",
    "school": "Initech University, 100 Campus Way, Boulder, CO 80000, phone on file",
    "director": "Pat Sample, Office of International Students, same address, phone on file",
    "days_present": {"2026": 300, "2025": 150, "2024": 60}, "first_exempt_year": 2024, "teacher_before": "no",
}


def answers(**more) -> f8843.Answers:
    return f8843.Answers.from_json({**STUDENT, **more})


def filled(pdf: bytes) -> dict:
    got = PdfReader(io.BytesIO(pdf)).get_fields()
    return {k.split(".")[-1]: v.get("/V") for k, v in got.items() if v.get("/V") not in (None, "", "/Off")}


def test_a_student_inside_five_years_excludes_every_day_and_is_not_a_resident():
    r = f8843.build(answers())
    assert r.exempt_years == [2024, 2025, 2026] and not r.over_five
    assert r.excluded == 300
    assert r.counted == {2026: 0, 2025: 0, 2024: 0} and not r.resident
    v = filled(f8843.make_pdf(answers()))
    assert v["f1_4[0]"] == "Sam Q" and v["f1_9[0]"] == "F-1, entered 08/15/2025"
    assert (v["f1_14[0]"], v["f1_15[0]"], v["f1_16[0]"], v["f1_17[0]"]) == ("300", "150", "60", "300")
    assert v["f1_26[0]"].startswith("Initech University")
    assert (v["f1_32[0]"], v["f1_33[0]"]) == ("F", "F")  # 2024 and 2025
    assert not {"f1_28[0]", "f1_29[0]", "f1_30[0]", "f1_31[0]"} & set(v)  # 2020 to 2023: not yet a student
    assert (v["c1_2[1]"], v["c1_3[1]"]) == ("/2", "/2")  # line 12 No, line 13 No
    assert "c1_1[0]" not in v and "c1_1[1]" not in v  # line 8 is for teachers and trainees


def test_days_before_the_student_status_still_count():
    r = f8843.build(answers(not_student={"2026": 20}))
    assert r.excluded == 280 and r.counted[2026] == 20


def test_past_five_calendar_years_excludes_nothing_unless_no_intent_is_shown():
    a = answers(first_exempt_year=2021)
    r = f8843.build(a)
    assert r.over_five and r.excluded == 0
    assert r.counted == {2026: 300, 2025: 0, 2024: 0} and r.resident  # earlier years were exempt days
    assert any("Line 4b is 0" in n for n in r.notes)
    v = filled(f8843.make_pdf(a))
    assert v["c1_2[0]"] == "/1" and v["f1_17[0]"] == "0"
    r = f8843.build(answers(first_exempt_year=2021, no_intent=True))
    assert r.excluded == 300 and any("attach a statement" in n for n in r.notes)


def test_a_prior_year_past_the_fifth_counts_its_days():
    r = f8843.build(answers(first_exempt_year=2020, days_present={"2026": 300, "2025": 300, "2024": 300}))
    assert r.counted == {2026: 300, 2025: 100, 2024: 0}  # 2025 was student year 6, 2024 year 5


def test_a_year_away_is_not_one_of_the_five():
    assert f8843.exempt_years(answers(first_exempt_year=2021, gap_years=[2023])) == [2021, 2022, 2024, 2025, 2026]
    assert not f8843.build(answers(first_exempt_year=2021, gap_years=[2023])).over_five


def test_the_substantial_presence_test_weights_the_prior_years():
    a = answers(first_exempt_year=2026, days_present={"2026": 40, "2025": 120, "2024": 60}, days_not_exempt=40)
    r = f8843.build(a)  # all 40 days this year as a visitor, the 2 earlier years not exempt
    assert r.counted == {2026: 40, 2025: Fraction(40), 2024: Fraction(10)} and r.total == 90 and not r.resident


def test_days_on_another_visa_in_an_earlier_student_year_count():
    """H-4 until 31 August 2025, F-1 from 1 September, H-1B from 1 October 2026: 2025's H-4 days count at a third."""
    days = {"2026": 365, "2025": 365, "2024": 366}
    unknown = f8843.build(answers(first_exempt_year=2025, days_present=days, not_student={"2026": 92}))
    assert unknown.excluded == 273 and not unknown.resident and unknown.unsure
    assert any("2025 before your student status began" in n for n in unknown.notes)
    known = f8843.build(answers(first_exempt_year=2025, days_present=days, not_student={"2026": 92, "2025": 243}))
    assert known.counted == {2026: 92, 2025: 81, 2024: 61} and known.resident and not known.unsure


def test_line_1b_keeps_the_current_status_after_a_change():
    v = filled(f8843.make_pdf(answers(status_note="changed 08/20/2025 from B-2")))
    assert v["f1_10[0]"] == "F-1; changed 08/20/2025 from B-2"


def test_line_1a_has_the_visa_entered_on_and_1b_the_status_now():
    """Entered on H-4 on 5 January 2024, F-1 from 20 August 2026 without leaving (the form's own B-2 to F-1 example)."""
    a = answers(entry_visa="H-4", entry_date="2024-01-05", status_note="changed 08/20/2026 from H-4",
                first_exempt_year=2026, not_student={"2026": 231})
    v = filled(f8843.make_pdf(a))
    assert (v["f1_9[0]"], v["f1_10[0]"]) == ("H-4, entered 01/05/2024", "F-1; changed 08/20/2026 from H-4")


def test_a_student_with_researcher_years_is_sent_to_a_professional():
    r = f8843.build(answers(first_exempt_year=2019, teacher_before="yes"))
    assert r.unsure and any("2 of the 6 years" in n for n in r.notes)
    with pytest.raises(f8843.Invalid, match="teacher, trainee or researcher"):
        f8843.build(answers(teacher_before=""))


def test_an_entry_this_year_on_b2_or_h1b_is_a_change_whose_days_must_be_entered():
    """Review U1: line 1a's B-2 (or H-1B) entry in 2026 beside F-1 on 31 December is a change this year, note or not."""
    b2 = {"entry_visa": "B-2", "entry_date": "2026-01-15", "first_exempt_year": 2024, "gap_years": [2025],
          "days_present": {"2026": 350, "2025": 0, "2024": 300}}
    with pytest.raises(f8843.Invalid, match="line 1b needs the date"):
        f8843.build(answers(**b2))
    with pytest.raises(f8843.Invalid, match=r"days of 2026 you were .* needed.*B-2 in 2026"):
        f8843.build(answers(**b2, status_note="changed 05/01/2026 from B-2"))
    h1b = {"entry_visa": "H-1B", "entry_date": "2026-02-01", "with_1040nr": True, "first_exempt_year": 2022,
           "days_present": {"2026": 330, "2025": 365, "2024": 366}}
    with pytest.raises(f8843.Invalid, match="days of 2026 you were in the US not as a student are needed"):
        f8843.build(answers(**h1b))
    with pytest.raises(f8843.Invalid, match="not 0"):
        f8843.build(answers(**h1b, not_student={"2026": 0}))
    assert f8843.build(answers(**h1b, not_student={"2026": 150})).excluded == 180
    with pytest.raises(f8843.Invalid, match="dates the change before it"):
        f8843.build(answers(**b2, status_note="changed 05/01/2025 from B-2", not_student={"2026": 100}))
    last_year = {**h1b, "entry_date": "2025-02-01", "with_1040nr": False, "status_note": "changed 06/01/2025 from H-1B"}
    with pytest.raises(f8843.Invalid, match="days of 2025 you were in the US not as a student are needed"):
        f8843.build(answers(**last_year))  # last year's H-1B days count at a third: a blank isn't none


def test_a_first_year_j1_is_asked_about_researcher_time():
    """Review U3: a J-1 who arrived this year may be a researcher (Part II), not a student."""
    j1 = {"visa": "J-1", "entry_date": "2026-01-10", "first_exempt_year": 2026, "not_student": {"2026": 0}}
    with pytest.raises(f8843.Invalid, match="in 2026, you were in the US as a J or Q teacher"):
        f8843.build(answers(**j1, teacher_before=""))
    assert f8843.build(answers(**j1, teacher_before="yes")).unsure


def test_addresses_only_when_filed_alone_and_a_q_visa_skips_line_9():
    alone = filled(f8843.make_pdf(answers(us_address="2 Sample Street, Boulder, CO 80000")))
    assert alone["f1_7[0]"].startswith("1 Demo Road") and alone["f1_8[0]"].startswith("2 Sample")
    attached = filled(f8843.make_pdf(answers(with_1040nr=True, entry_date="", us_address="2 Sample Street")))
    assert not {"f1_7[0]", "f1_8[0]"} & set(attached)
    q = filled(f8843.make_pdf(answers(visa="Q-1", school="")))
    assert "f1_26[0]" not in q and q["f1_27[0]"].startswith("Pat Sample")


def test_the_command_fills_only_the_forms_own_year(tmp_path, capsys):
    path = tmp_path / "answers.json"
    path.write_text(json.dumps({**STUDENT, "year": 2025, "days_present": {"2025": 140, "2024": 0, "2023": 0},
                                "first_exempt_year": 2025}))
    assert cli.main(["8843", "fill", str(path), str(tmp_path / "out.pdf")]) == 2
    assert "only the 2026 Form 8843" in capsys.readouterr().err and not (tmp_path / "out.pdf").exists()


def test_passport_and_tin_reach_the_pdf_but_never_the_saved_answers():
    a = answers(passport_number="TESTPASS1", tin="TEST-TIN-01")
    v = filled(f8843.make_pdf(a))
    assert v["f1_13[0]"] == "TESTPASS1" and v["f1_6[0]"] == "TEST-TIN-01"
    assert "TESTPASS1" not in str(a.to_saved()) and "TEST-TIN-01" not in str(a.to_saved())


def test_with_a_1040nr_the_first_lines_point_to_it():
    v = filled(f8843.make_pdf(answers(with_1040nr=True, entry_date="")))
    assert v["f1_9[0]"] == "Information provided on Form 1040-NR" and "f1_14[0]" not in v and v["f1_17[0]"] == "300"


@pytest.mark.parametrize("change, said", [
    ({"days_present": {"2026": 400, "2025": 1, "2024": 1}}, "2026 can't be more"),
    ({"days_present": {"2026": 10, "2025": 1}}, "2024 are needed"),
    ({"visa": "B-2"}, "F-1, J-1, M-1 or Q-1"),
    ({"student_visa": "H-1B"}, "F, J, M or Q"),
    ({"not_student": {"2026": 301}}, "not as a student in 2026"),
    ({"first_exempt_year": 2030}, "first year"),
    ({"entry_date": ""}, "last entered"),
    ({"entry_date": "15/08/2025"}, "real date"),
    ({"days_present": {"2026": "SECRET12", "2025": 1, "2024": 1}}, "whole number"),
])
def test_an_impossible_answer_is_named_without_echoing_it(change, said):
    with pytest.raises(f8843.Invalid, match=said) as e:
        f8843.build(answers(**change))
    assert "SECRET" not in str(e.value)


def test_filing_dates_follow_the_6th_month_rule_and_roll_off_weekends():
    assert f8843.due_dates(2026) == {"with_wages": date(2027, 4, 15), "no_wages": date(2027, 6, 15)}
    assert f8843.due_dates(2027)["with_wages"] == date(2028, 4, 17)  # April 15, 2028 is a Saturday


def test_a_changed_form_cannot_lose_an_answer_silently():
    with pytest.raises(KeyError, match="no field named"):
        f8843_form.fill({"nope": "x"})
    names = {f["name"] for f in f8843_form.fields()}
    assert all(P1 + n in names for n in [*f8843.LINE.values(), *f8843.LINE11.values(), "c1_2[0]", "c1_3[1]"])
