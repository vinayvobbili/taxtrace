"""The page's Form 8843 helper: what the questionnaire shows beforehand (/api/8843/info), the days-present reasoning for
the answers so far (/api/8843/check) and the filled PDF (/api/8843/pdf). Nothing is stored, logged or sent anywhere: the
passport number and taxpayer ID in an answer go onto the PDF that goes back to this browser, and that is all."""

from __future__ import annotations

from fractions import Fraction

from . import f8843


def _days(x: Fraction) -> str:
    return str(int(x)) if x.denominator == 1 else f"{float(x):.1f}"


def info() -> dict:
    due = f8843.due_dates()
    fmt = lambda d: f"{d:%B} {d.day}, {d.year}"  # noqa: E731
    return {"year": f8843.FORM_YEAR, "source": f8843.SOURCE, "mail_to": f8843.MAIL_TO,
            "due_no_wages": fmt(due["no_wages"]), "due_with_wages": fmt(due["with_wages"]),
            "prior_years": [f8843.FORM_YEAR - 2, f8843.FORM_YEAR - 1, f8843.FORM_YEAR]}


def check(body: dict) -> dict:
    """The exclusion and the test's arithmetic for the answers, or the one answer that can't be right (a 400)."""
    r = f8843.build(f8843.Answers.from_json(body))
    return {"excluded": r.excluded, "exempt_years": r.exempt_years, "over_five": r.over_five, "resident": r.resident,
            "counted": {str(y): _days(d) for y, d in r.counted.items()}, "total": _days(r.total), "notes": r.notes,
            "unsure": r.unsure}


def pdf(body: dict) -> bytes:
    return f8843.make_pdf(f8843.Answers.from_json(body))
