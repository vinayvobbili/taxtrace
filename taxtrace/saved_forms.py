"""Saving a document's readings in <workspace>/forms/<document>.json, one file shared by every reader of the document.

One PDF can hold a W-2, a 1042-S and a 1098-T, each read by its own command. Each command replaces only its own kinds
of form in the file and keeps the rest.
"""

from __future__ import annotations

import json
from pathlib import Path


def _kind(row: dict) -> str:
    """A saved row's form; a W-2 saved by an early version doesn't name it."""
    return row.get("form") or ("W-2" if "employer" in row and "amounts" in row else "")


def _others(path: Path, kinds: set[str]) -> list[dict]:
    """The rows other readers saved in the file. One that can't be read is written afresh."""
    try:
        saved = json.loads(path.read_text())
    except (FileNotFoundError, ValueError):
        return []
    rows = saved if isinstance(saved, list) else [saved]
    return [r for r in rows if isinstance(r, dict) and _kind(r) and _kind(r) not in kinds]


def save(folder: Path, stem: str, rows: list[dict], kinds: set[str]) -> None:
    """Write the forms just read from the document named `stem`, in place of its earlier ones of the same `kinds`."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{stem}.json"
    path.write_text(json.dumps([*_others(path, kinds), *rows], indent=2) + "\n")


def save_one(folder: Path, stem: str, row: dict) -> None:
    """The same for a reader with one form a document (a pay stub): alone in its file, it isn't in a list."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{stem}.json"
    others = _others(path, {_kind(row)})
    path.write_text(json.dumps([*others, row] if others else row, indent=2) + "\n")
