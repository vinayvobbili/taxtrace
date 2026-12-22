"""Saving a document's readings in <workspace>/forms/<document>.json, one file shared by every reader of the document.

One PDF can hold a W-2, a 1042-S and a 1098-T, each read by its own command. Each command replaces only its own kinds
of form in the file and keeps the rest. A reading is keyed by the document's path in the workspace and its kind of
form: each row names its document (`source`), so two documents with the same file name in different folders (a
1098-T.pdf from each school, a 1042-S.pdf in each year's folder) never overwrite each other's readings. The first keeps
the plain <name>.json, the next one gets <name>.<8 hex digits of its path>.json.

A file saved before rows named their document is claimed by the first document of that name read again: its rows of
the kinds just read are replaced (never doubled), the rest keep their place until their own reader runs.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

TAG = re.compile(r"\.[0-9a-f]{8}$")  # the path tag on a second same-named document's file


def kind(row: dict) -> str:
    """A saved row's form; a W-2 saved by an early version doesn't name it."""
    return row.get("form") or ("W-2" if "employer" in row and "amounts" in row else "")


def source(folder: Path, doc: Path) -> str:
    """The document's path in the workspace (the forms folder's parent), or its full path if it is outside."""
    try:
        return doc.resolve().relative_to(folder.parent.resolve()).as_posix()
    except ValueError:
        return doc.resolve().as_posix()


def stem(saved: Path) -> str:
    """The document's file stem a saved file is named after, without a path tag."""
    return TAG.sub("", saved.stem)


def _rows(path: Path) -> list[dict]:
    try:
        saved = json.loads(path.read_text())
    except (FileNotFoundError, ValueError):
        return []
    return [r for r in (saved if isinstance(saved, list) else [saved]) if isinstance(r, dict)]


def path(folder: Path, doc: Path) -> Path:
    """The file a document's readings go in: its name's own file, unless that one holds another document's."""
    plain, own = folder / f"{doc.stem}.json", source(folder, doc)
    sources = {r.get("source") for r in _rows(plain)} - {None}
    if not sources or sources == {own}:
        return plain
    return folder / f"{doc.stem}.{hashlib.sha256(own.encode()).hexdigest()[:8]}.json"


def _others(rows: list[dict], kinds: set[str]) -> list[dict]:
    """The rows other readers saved in the file. One that can't be read is written afresh."""
    return [r for r in rows if kind(r) and kind(r) not in kinds]


def save(folder: Path, doc: Path, rows: list[dict], kinds: set[str]) -> Path:
    """Write the forms just read from `doc`, in place of its earlier ones of the same `kinds`."""
    folder.mkdir(parents=True, exist_ok=True)
    out, own = path(folder, doc), source(folder, doc)
    out.write_text(json.dumps([*_others(_rows(out), kinds), *({**r, "source": own} for r in rows)], indent=2) + "\n")
    return out


def save_one(folder: Path, doc: Path, row: dict) -> Path:
    """The same for a reader with one form a document (a pay stub): alone in its file, it isn't in a list."""
    folder.mkdir(parents=True, exist_ok=True)
    out = path(folder, doc)
    others, mine = _others(_rows(out), {kind(row)}), {**row, "source": source(folder, doc)}
    out.write_text(json.dumps([*others, mine] if others else mine, indent=2) + "\n")
    return out
