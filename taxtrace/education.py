"""What a year's Forms 1098-T (`f1098t`) add to the entry sheet and the moves: the boxes to type, and the credit's note.

taxtrace only reads and checks the form. Whether a student can claim the American Opportunity or Lifetime Learning
credit, and for how much, is the return's (Form 8863), so the moves list it without a figure.
"""

from __future__ import annotations

from decimal import Decimal

from .f1098t import BOXES, FLAGS

NOTE = ("Education credits (the American Opportunity and Lifetime Learning credits) generally need US resident status "
        "for tax purposes: a nonresident alien generally can't claim them. taxtrace only reads and checks this form, "
        "it never files, and it doesn't work out the credit (Form 8863).")
MOVE = ("an education credit on Form 8863 from the 1098-T (the American Opportunity or Lifetime Learning credit; "
        "generally for US residents for tax purposes only)")
FLAG_BOXES = {attr: box for box, attr in FLAGS.items()}


def year_forms(forms: list[dict], year: int) -> list[dict]:
    """The year's 1098-Ts as saved by `taxtrace 1098t`, a repeated copy left out."""
    return [f for f in forms if f.get("form") == "1098-T" and f.get("year") == year and f.get("copy_of") is None]


def rows(saved: dict) -> list[tuple[str, object, str]]:
    """One saved form's boxes as (what, value, page): its amounts, then its three checkboxes as Yes, No or unread."""
    out = [(f"Box {box}, {BOXES[box]}", Decimal(str(value.get("amount"))), value.get("page"))
           for box, value in saved.get("amounts", {}).items()]
    for attr, box in FLAG_BOXES.items():
        flag = saved.get("flags", {}).get(attr)
        out.append((f"Box {box}, {BOXES[box]}", "" if flag is None else "Yes" if flag else "No", saved.get("page")))
    return out
