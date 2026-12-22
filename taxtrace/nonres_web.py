"""The hand-off sheet for the page (real values, for the person's own screen) and for the MCP server (masked)."""

from __future__ import annotations

from datetime import date

from . import nonres, nonres_cli, review, workspace


def _sheet(year: int | None) -> tuple[nonres.Sheet, list[int]]:
    home = workspace.outside_git(workspace.home())
    years = sorted({r["year"] for r in nonres.load_all(home) if isinstance(r.get("year"), int)})
    year = year or nonres_cli.latest_year(home) or date.today().year
    return nonres.build(year, nonres.load(home, year)), years


def screen(year: int | None = None) -> dict:
    """The sheet with its values, for the page. Nothing is read from a document or written here."""
    sheet, years = _sheet(year)
    return {**sheet.to_json(), "years": years}


def masked_view(year: int | None = None) -> dict:
    """The sheet an assistant may see: lines, line numbers and flags as they are; every value and name masked."""
    sheet, years = _sheet(year)
    return {**nonres.masked(sheet, review.masker()), "years": years,
            "empty": not sheet.lines and not any(sheet.documents.values())
            and not any(f.kind == "no year" for f in sheet.flags)}
