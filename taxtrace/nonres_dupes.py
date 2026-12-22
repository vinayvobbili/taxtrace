"""One form, counted once on the hand-off sheet: a corrected 1098-T or an amended 1042-S replaces the one it corrects,
and the same form saved twice (Copy B and Copy C as two PDFs, a portal download kept in two folders) counts once.

A 1098-T is the same form when the school (its EIN, else its name), the student's TIN and the year match; a corrected
one has its CORRECTED box checked. A 1042-S is the same form when its unique form identifier matches (the 1042-S
instructions, "Amended Forms": "The amended form must have the same unique form identifier as the original form that is
being amended"), or, when none was read, the withholding agent's EIN, the income code and the year; the highest
amendment number wins. Whatever is dropped is flagged, never silently: two forms that look alike but differ, with no
correction to say which one stands, are both kept and flagged instead.

Flags here are shown in the masked view too, so they name no school, amount or ID.
"""

from __future__ import annotations

import re
from typing import NamedTuple


class Flag(NamedTuple):  # the hand-off sheet's own Flag's fields: nonres.build turns each into one
    kind: str
    title: str
    text: str
    url: str = ""


INSTRUCTIONS_1042S = "https://www.irs.gov/instructions/i1042s"
INSTRUCTIONS_1098T = "https://www.irs.gov/instructions/i1098et"


def _digits(value: str) -> str:
    return re.sub(r"\D", "", value or "")


def _face(row: dict) -> tuple:
    """What the form says, without where on the page it sits: two readings of one form have the same face."""
    amounts = {box: (v or {}).get("amount") for box, v in (row.get("amounts") or {}).items()}
    codes = {box: (v or {}).get("quote") for box, v in (row.get("codes") or {}).items()}
    return (row.get("year"), tuple(sorted(amounts.items())), tuple(sorted(codes.items())),
            tuple(sorted((row.get("flags") or {}).items())), _digits(row.get("student_tin", "")))


def _key_1098t(row: dict) -> tuple | None:
    school = _digits(row.get("filer_tin", "")) or (row.get("filer") or "").strip().lower()
    return ("1098-T", school, _digits(row.get("student_tin", "")), row.get("year")) if school else None


def _key_1042s(row: dict) -> tuple | None:
    if ufi := row.get("unique_id"):
        return ("1042-S", "id", ufi)
    codes = row.get("codes") or {}
    ein = _digits((codes.get("12a") or {}).get("quote", ""))
    income = (codes.get("1") or {}).get("quote", "")
    return ("1042-S", ein, income, row.get("year")) if ein and income else None


def _rank(row: dict) -> int:
    """How late a version of a form is: a 1042-S's amendment number (an amended one with none read is 1), a corrected
    1098-T 1, an original 0."""
    if row.get("form") == "1042-S":
        return int(row.get("amendment") or 0) or (1 if row.get("amended") else 0)
    return 1 if row.get("corrected") else 0


def _once(rows: list[dict]) -> tuple[list[dict], int]:
    """The rows with repeats of the same face left out, and how many were."""
    seen, kept = set(), []
    for r in rows:
        if (face := _face(r)) not in seen:
            seen.add(face)
            kept.append(r)
    return kept, len(rows) - len(kept)


def pick(rows: list[dict]) -> tuple[list[dict], list[Flag]]:
    """The rows the sheet uses, and a flag for each kind of form left out or in doubt."""
    groups: dict[tuple, list[dict]] = {}
    out: list[dict] = []
    for r in rows:
        key = _key_1098t(r) if r.get("form") == "1098-T" else _key_1042s(r) if r.get("form") == "1042-S" else None
        if key is None:
            out.append(r)
        else:
            groups.setdefault(key, []).append(r)
    replaced, repeats, unclear = set(), set(), set()
    for (form, *_), group in groups.items():
        latest = max(map(_rank, group))
        current = [r for r in group if _rank(r) == latest]
        if len(current) < len(group):
            replaced.add(form)
        current, dropped = _once(current)
        if dropped:
            repeats.add(form)
        if len(current) > 1:
            unclear.add(form)
        out += current
    flags = [Flag("duplicate", f"{'A corrected' if form == '1098-T' else 'An amended'} {form} replaces an earlier one",
                  f"Only the {'corrected' if form == '1098-T' else 'latest amended'} {form} is on this sheet: it "
                  "replaces the one it corrects in full. Keep both for your records.",
                  INSTRUCTIONS_1098T if form == "1098-T" else INSTRUCTIONS_1042S) for form in sorted(replaced)]
    flags += [Flag("duplicate", f"The same {form} was read from two files",
                   f"Two files hold the same {form} (a second copy, or the same download kept twice): it is counted "
                   "once here.") for form in sorted(repeats)]
    flags += [Flag("duplicate", f"Two different {form}s look like one form",
                   f"They come from the same payer for the same year but their amounts differ, and neither is marked "
                   f"{'CORRECTED' if form == '1098-T' else 'AMENDED'}. Both are on this sheet: if one replaces the "
                   "other, enter only the newer one, or ask the payer.",
                   INSTRUCTIONS_1098T if form == "1098-T" else INSTRUCTIONS_1042S) for form in sorted(unclear)]
    return out, flags
