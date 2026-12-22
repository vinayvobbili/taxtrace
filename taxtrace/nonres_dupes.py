"""One form, counted once on the hand-off sheet: a corrected 1098-T or 1099-INT or an amended 1042-S replaces the one it
corrects, and the same form saved twice (Copy B and Copy C as two PDFs, a W-2 from the payroll portal and from email)
counts once. A doubled W-2 would double line 25a's credit, which the IRS then bills back.

Which readings are the same form:
- a W-2: the employer's EIN (box b; its name when none was read), the employee's SSN's last four digits and the year;
- a 1099-INT: the payer's TIN, the account and the year;
- a 1098-T: the school's EIN (else its name), the student's TIN and the year;
- a 1042-S: its unique form identifier (the 1042-S instructions, "Amended Forms": "The amended form must have the same
  unique form identifier as the original form that is being amended"), or, when none was read, the withholding agent's
  EIN, the income code and the year. An amended form whose identifier was read on only one side of the pair falls back
  to that second key: it replaces an original only when exactly one form could be the one it amends, and is flagged
  instead when several could.
A form with no payer ID read has no key, but the same form (every amount and code alike) read twice still counts once,
with a flag that says it may be two.

The latest version wins: a 1042-S's amendment number, a CORRECTED box. A W-2c corrects only the boxes it shows, so it
replaces nothing here: a W-2c and its W-2 are both kept, with a flag naming the W-2c. Whatever is dropped is flagged,
never silently: two forms that look alike but differ, with no correction to say which one stands, are both kept and
flagged instead.

Flags here are shown in the masked view too, so they name no payer, amount or ID.
"""

from __future__ import annotations

import re
from typing import NamedTuple


class Flag(NamedTuple):  # the hand-off sheet's own Flag's fields: nonres.build turns each into one
    kind: str
    title: str
    text: str
    url: str = ""


INSTRUCTIONS = {
    "1042-S": "https://www.irs.gov/instructions/i1042s",
    "1098-T": "https://www.irs.gov/instructions/i1098et",
    "1099-INT": "https://www.irs.gov/instructions/i1099int",
    "W-2": "https://www.irs.gov/instructions/iw2w3",
}
INSTRUCTIONS_1042S = INSTRUCTIONS["1042-S"]
INSTRUCTIONS_1098T = INSTRUCTIONS["1098-T"]
MARK = {"1042-S": "AMENDED", "W-2": "a W-2c"}  # what says a version is the later one; CORRECTED for the others


def _digits(value: str) -> str:
    return re.sub(r"\D", "", value or "")


def _code(row: dict, box: str) -> str:
    return ((row.get("codes") or {}).get(box) or {}).get("quote", "")


def _face(row: dict) -> tuple:
    """What the form says, without where on the page it sits: two readings of one form have the same face."""
    def boxes(name: str, part: str) -> tuple:
        return tuple(sorted((box, (v or {}).get(part)) for box, v in (row.get(name) or {}).items()))
    return (row.get("year"), boxes("amounts", "amount"), boxes("codes", "quote"), boxes("box_12", "amount"),
            tuple(sorted((row.get("flags") or {}).items())), _digits(row.get("student_tin", "")),
            row.get("employee", ""), row.get("account", ""), row.get("state", ""))


def _fallback_1042s(row: dict) -> tuple | None:
    ein, income = _digits(_code(row, "12a")), _code(row, "1")
    return ("1042-S", ein, income, row.get("year")) if ein and income else None


def _key(row: dict) -> tuple | None:
    form, year = row.get("form"), row.get("year")
    if form == "1042-S":
        return ("1042-S", "id", ufi) if (ufi := row.get("unique_id")) else _fallback_1042s(row)
    if form == "1098-T":
        school = _digits(row.get("filer_tin", "")) or (row.get("filer") or "").strip().lower()
        return ("1098-T", school, _digits(row.get("student_tin", "")), year) if school else None
    if form == "W-2":
        employer = _digits(row.get("ein", "")) or (row.get("employer") or "").strip().lower()
        return ("W-2", employer, _digits(row.get("employee", "")), year) if employer else None
    if form == "1099-INT":
        payer = _digits(row.get("payer_tin", ""))
        return ("1099-INT", payer, row.get("account", ""), year) if payer else None
    return None


def _rank(row: dict) -> int:
    """How late a version of a form is: a 1042-S's amendment number (an amended one with none read is 1), a corrected
    1098-T or 1099-INT 1, an original 0."""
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


def _originals(rows: list[dict]) -> int:
    """How many different unamended forms the rows hold."""
    return len(_once([r for r in rows if _rank(r) == 0])[0])


def _match_amended(groups: dict[tuple, list[dict]]) -> set[tuple]:
    """An amended 1042-S whose identifier was read but not its original's, or the other way round, keys apart: join it
    to its original when exactly one form from the same payer, income code and year could be it. The groups whose
    amended form could amend several are returned: they are kept whole and flagged, never guessed."""
    unsure: set[tuple] = set()
    for key in [k for k in groups if k[0] == "1042-S"]:
        group = groups.get(key)
        if not group or max(map(_rank, group)) == 0 or (fallback := _fallback_1042s(group[0])) is None:
            continue  # gone, no amended form in it, or no payer and income code to match on
        by_id = key[1] == "id"
        if by_id and _originals(group):
            continue  # its original shares its identifier: certain
        # the originals keyed apart that it could amend: with no identifier, any; with one, those whose wasn't read
        found = [k for k, rows in groups.items() if k != key and k[0] == "1042-S" and max(map(_rank, rows)) == 0
                 and _fallback_1042s(rows[0]) == fallback and (not by_id or k[1] != "id")]
        candidates = (0 if by_id else _originals(group)) + sum(_originals(groups[k]) for k in found)
        if candidates > 1:
            unsure.add(key)
        elif found:
            group += groups.pop(found[0])
    return unsure


def pick(rows: list[dict]) -> tuple[list[dict], list[Flag]]:
    """The rows the sheet uses, and a flag for each kind of form left out or in doubt."""
    groups: dict[tuple, list[dict]] = {}
    out: list[dict] = []
    for r in rows:
        if (key := _key(r)) is None:
            out.append(r)
        else:
            groups.setdefault(key, []).append(r)
    # with no payer ID read there is no key, but the same face twice is still one form saved twice, most likely
    seen, kept, maybe = set(), [], set()
    for r in out:
        if r.get("form") in INSTRUCTIONS and (face := (r.get("form"), _face(r))) in seen:
            maybe.add(r.get("form"))
            continue
        if r.get("form") in INSTRUCTIONS:
            seen.add(face)
        kept.append(r)
    out = kept
    unmatched = _match_amended(groups)
    replaced, repeats, unclear, w2c = set(), set(), set(), False
    for key, group in groups.items():
        form = key[0]
        latest = max(map(_rank, group)) if key not in unmatched else 0
        current = [r for r in group if _rank(r) == latest] if key not in unmatched else group
        if len(current) < len(group):
            replaced.add(form)
        current, dropped = _once(current)
        if dropped:
            repeats.add(form)
        if len(current) > 1 and key not in unmatched:
            if any(r.get("w2c") for r in current):
                w2c = True
            else:
                unclear.add(form)
        out += current
    flags = [Flag("duplicate", f"{'An amended' if form == '1042-S' else 'A corrected'} {form} replaces an earlier one",
                  f"Only the {'latest amended' if form == '1042-S' else 'corrected'} {form} is on this sheet: it "
                  "replaces the one it corrects in full. Keep both for your records.", INSTRUCTIONS[form])
             for form in sorted(replaced)]
    flags += [Flag("duplicate", f"The same {form} was read from two files",
                   f"Two files hold the same {form} (a second copy, or the same download kept twice): it is counted "
                   "once here.") for form in sorted(repeats)]
    flags += [Flag("duplicate", f"The same {form} may have been read from two files",
                   f"Two files hold a {form} with the same amounts, but its payer's ID couldn't be read to be sure "
                   "they are one form. It is counted once here: if they really are two forms, enter the other one too.",
                   INSTRUCTIONS[form]) for form in sorted(maybe)]
    flags += [Flag("duplicate", f"Two different {form}s look like one form",
                   f"They come from the same payer for the same year but their amounts differ, and neither is marked "
                   f"{MARK.get(form, 'CORRECTED')}. Both are on this sheet: if one replaces the other, enter only the "
                   "newer one, or ask the payer.", INSTRUCTIONS[form]) for form in sorted(unclear)]
    if w2c:
        flags.append(Flag("duplicate", "A W-2c is on this sheet beside the W-2 it corrects",
                          "A W-2c corrects only the boxes it shows, so both are listed here. For each box the W-2c "
                          "shows, enter its corrected amount in place of the W-2's, and enter the employer's W-2 once.",
                          INSTRUCTIONS["W-2"]))
    if unmatched:
        flags.append(Flag("duplicate", "An amended 1042-S couldn't be matched to its original",
                          "The payer sent more than one 1042-S with this income code for the year, and the sheet can't "
                          "tell which one the amended form replaces, so all of them are on it. Enter the amended form "
                          "in place of the one it amends (they share the unique form identifier), not as well as it.",
                          INSTRUCTIONS_1042S))
    return out, flags
