"""Where a number comes from, for the chat: the document and page behind a field of the entry sheet.

A question such as "where does my mortgage interest come from?" or "which page has my box 1 wages?" is answered from
what taxtrace already traced, never from a model reading a document: each row of the year's entry sheet (and each
1042-S line of a student's hand-off sheet) names the reading's file and page. The question is matched to those rows by
their own words and by the form and box it names; nothing is guessed. A question that matches nothing gets no page.

A model may phrase the answer, from `context`: each field's label, its form and box, the document's name (masked as the
document list is for that model) and the page. No amount, name or ID reaches it. The page itself gets `for_page`, with
the document's place in the workspace so it can open that page, on this computer only.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from . import entry, redact, text, workspace

MAX_CITED = 4  # fields named at once: more than this and the question wasn't about one thing
MAX_LISTED = 30  # fields listed for a model when nothing matched, so it can say what can be traced
SHOWN = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}  # the page opens
MAGIC = {"application/pdf": b"%PDF-", "image/png": b"\x89PNG", "image/jpeg": b"\xff\xd8\xff"}  # how each one starts
CITED: set[str] = set()  # documents a chat answer cited while this server runs: the only ones the page may open

# What a section of the entry sheet is, by the start of its title: the form or schedule its rows were read from.
SECTIONS = (("Wages (Form W-2)", "Form W-2"), ("Interest (1099-INT)", "Form 1099-INT"),
            ("Dividends (1099-DIV)", "Form 1099-DIV"), ("Education (Form 1098-T)", "Form 1098-T"),
            ("K-1:", "Schedule K-1"), ("Rental (Schedule E)", "Schedule E"),
            ("Stock and property sales", "Form 8949"), ("Foreign interest", "Schedule B"),
            ("Foreign tax credit", "Form 1116"), ("North Carolina", "Form D-400"),
            ("Qualified business income", "Form 8995"))
HOME_LOAN = "Home loan"  # a deductions row read off a Form 1098

# Asking where something comes from, rather than how a rule works: one of these phrases, or "which/what" with one of
# PLACES ("which page has my box 1 wages?"), or "where" with one of FIND ("where can I find my wages?").
COME_FROM = ("come from", "comes from", "came from", "coming from", "source of", "sources of", "traced to")
PLACES = {"document", "documents", "page", "pages", "file", "files", "pdf", "statement"}
FIND = {"find", "see", "shown", "shows", "printed", "read"}
# Words that say nothing about which field: the question's frame, not its subject.
STOP = {"a", "an", "and", "any", "are", "box", "boxes", "can", "come", "comes", "came", "coming", "did", "do", "does",
        "document", "documents", "figure", "file", "files", "find", "for", "form", "forms", "from", "get", "got", "has",
        "have", "here", "how", "i", "in", "is", "it", "its", "line", "me", "my", "number", "of", "on", "our", "page",
        "pages", "pdf", "read", "see", "show", "shown", "shows", "source", "sources", "taxtrace", "that", "the", "this",
        "to", "traced", "value", "was", "what", "where", "which", "who", "year", "amount", "printed", "statement",
        "sheet", "entry", "tell", "please", "you", "your", "we", "us"}
ALIASES = {"salary": "wage", "paycheck": "wage", "earning": "wage", "withholding": "withheld",
           "fellowship": "scholarship", "grant": "scholarship", "home": "mortgage"}
# A form named in a question: a fixed format, so a pattern reads it.
FORM_NAMED = re.compile(r"\b(W-?2|1099-?(?:INT|DIV|B|R|MISC|NEC|G)\b|1099|1098-?T|1098|1042-?S|K-?1|"
                        r"Schedule\s+[BE])\b", re.I)
BOX_NAMED = re.compile(r"\bbox(?:es)?\s+(\d{1,2}[a-z]?)\b", re.I)
YEAR_NAMED = re.compile(r"\b(20\d\d)\b")
BOX_ROW = re.compile(r"\b[Bb]ox (\d{1,2}[a-z]?(?: code [A-Z]{1,2})?)(?:, (.*))?$")  # "Box 1, Wages, tips..."
LINE_ROW = re.compile(r"^Line (\d{1,2}[a-z]?), (.*)$")  # "Line 14, Repairs"
SOURCE = re.compile(r"^(?P<file>.+?) p(?P<page>\d+)$")  # entry.py's "<file> p<page>"
NONRES_SOURCE = re.compile(r"^1042-S box(?:es)? (?P<box>.+)$")


@dataclass(frozen=True)
class Field:
    """One traced field: its words, the form and box it was read from, the reading's file and page, and the
    document's place in the workspace ("" when no document there has that name)."""

    sheet: str  # "Entry sheet", or "Hand-off sheet" for a student's 1042-S
    label: str
    form: str
    box: str  # "box 1", "line 14" or ""
    file: str
    page: int | None
    path: str = ""
    words: frozenset[str] = frozenset()
    about: frozenset[str] = frozenset()  # its section's words: a weaker match than its own


@dataclass
class Citation:
    """What a where-question resolved to: the fields it matched, or why there is no page to name."""

    year: int | None
    fields: list[Field] = field(default_factory=list)
    why: str = ""
    known: list[Field] = field(default_factory=list)  # every field of the year, for a model to list when none matched


def _words(text_: str) -> set[str]:
    out = set()
    for w in re.findall(r"[a-z][a-z0-9]*", text_.lower()):
        w = w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w
        out.add(ALIASES.get(w, w))
    return out


def asks_where(question: str) -> bool:
    """Whether `question` asks where a figure comes from or which document or page shows it."""
    q = " " + " ".join(re.findall(r"[a-z0-9'-]+", question.lower())) + " "
    words = set(q.split())
    if any(f" {p} " in q for p in COME_FROM):
        return True
    if words & {"which", "what"} and words & PLACES:
        return True
    return "where" in words and bool(words & FIND)


def _form_key(name: str) -> str:
    """'Form 1099-INT', '1099int' and 'Schedule K-1' alike: the form's letters and digits, upper case."""
    return re.sub(r"[^0-9A-Z]", "", re.sub(r"^(?:Form|Schedule)\s+(?=\S*\d)", "", name.strip(), flags=re.I).upper())


def documents(home: Path | None = None) -> dict[str, Path]:
    """The workspace's documents by their place in it, as the chat's document list names them."""
    root = home or workspace.home()
    found = {_rel(d, root): d for d in text.documents(workspace.sources())}
    return {rel: d for rel, d in found.items() if not any(part.startswith(".") for part in Path(rel).parts)}


def _rel(doc: Path, root: Path) -> str:
    return str(doc.relative_to(root)) if doc.is_relative_to(root) else doc.name


def _place(file: str, year: int, docs: dict[str, Path]) -> str:
    """The document a reading's file name points to: the one of that name, the year's folder first."""
    named = [rel for rel, p in docs.items() if p.name == file]
    in_year = [rel for rel in named if str(year) in Path(rel).parts[:-1]]
    pick = in_year or named
    return pick[0] if len(pick) == 1 else ""


def _section_form(title: str, what: str) -> str:
    if what.startswith(HOME_LOAN):
        return "Form 1098"
    return next((form for start, form in SECTIONS if title.startswith(start)), "")


def _split(what: str) -> tuple[str, str]:
    """A row's words as (box or line, label): 'Box 1, Wages, tips' -> ('box 1', 'Wages, tips')."""
    if m := BOX_ROW.search(what):
        return f"box {m.group(1)}", (m.group(2) or "").strip()
    if m := LINE_ROW.match(what):
        return f"line {m.group(1)}", m.group(2).strip()
    return "", what.strip()


def _source(source: str) -> tuple[str, int | None]:
    if m := SOURCE.match(source.strip()):
        return m.group("file"), int(m.group("page"))
    return source.strip(), None


def fields(year: int, home: Path | None = None, docs: dict[str, Path] | None = None) -> list[Field]:
    """Every field of the year's entry sheet read off a document, with its page, and a student's 1042-S lines from
    the hand-off sheet. Rows from a command or a filed return (no document of their own) aren't here."""
    from . import cli, nonres

    home = home or workspace.home()
    docs = documents(home) if docs is None else docs
    sheet = cli.entry_sheet(home, year)
    out: list[Field] = []
    for section in sheet.sections:
        for row in section.rows:
            file, page = _source(row.source)
            if not row.source or row.status == entry.MISSING or Path(file).suffix.lower() not in text.SUPPORTED:
                continue
            box, label = _split(row.what)
            form = _section_form(section.title, row.what)
            out.append(Field("Entry sheet", label or box, form, box, file, page, _place(file, year, docs),
                             frozenset(_words(f"{label} {form}")), frozenset(_words(section.title))))
    for line in nonres.build(year, nonres.load(home, year)).lines:
        if not (m := NONRES_SOURCE.match(line.source)) or not line.doc:
            continue
        label = re.sub(r"\s*\([^)]*\)$", "", line.what)
        out.append(Field("Hand-off sheet", label, "Form 1042-S", f"box {m.group('box')}", line.doc,
                         line.page or None, _place(line.doc, year, docs), frozenset(_words(f"{label} 1042-S")),
                         frozenset(_words(line.where))))
    return out


def _years(home: Path) -> list[int]:
    from . import cli

    return sorted({int(r["year"]) for r in [*cli._forms(home), *cli._k1s(home)] if str(r.get("year", "")).isdigit()})


def match(question: str, found: list[Field]) -> list[Field]:
    """The fields `question` is about: those of the form and box it names, then those sharing the most of its words
    (a field's own words count more than its section's). None when no word or form of it fits a field."""
    forms = {_form_key(m) for m in FORM_NAMED.findall(question)}
    boxes = {b.lower() for b in BOX_NAMED.findall(question)}
    pool = found
    if forms:
        pool = [f for f in pool if any(_form_key(f.form) == k or (k == "1099" and _form_key(f.form).startswith(k))
                                       for k in forms)]
    if boxes:
        pool = [f for f in pool if f.box.startswith("box ") and f.box.split(" ")[1].lower() in boxes]
    asked = _words(FORM_NAMED.sub(" ", question)) - STOP
    scored = [(len(asked & f.words) + 0.5 * len(asked & f.about - f.words), f) for f in pool]
    best = max((s for s, _ in scored), default=0)
    if best == 0:
        return pool[:MAX_CITED] if (forms or boxes) and pool and len(pool) <= MAX_CITED else []
    top = [f for s, f in scored if s == best]
    return top if len(top) <= MAX_CITED else []


def resolve(question: str, home: Path | None = None) -> Citation | None:
    """What a where-question points to, or None when `question` doesn't ask where something comes from."""
    if not asks_where(question):
        return None
    home = home or workspace.home()
    years = _years(home)
    if not years:
        return Citation(None, why="Nothing has been read off your documents yet, so there is no page to point to: "
                                  "`taxtrace w2`, `1098`, `1099` and the other readers trace each value to its page.")
    named = [int(y) for y in YEAR_NAMED.findall(question) if int(y) in years]
    year = named[-1] if named else years[-1]
    found = fields(year, home)
    hits = match(question, found)
    if not hits:
        return Citation(year, why=f"No field on your {year} entry sheet matches this question, so taxtrace can't "
                                  "point to a document page for it. Name the form or box (\"box 1 of my W-2\").",
                        known=found)
    return Citation(year, hits)


def describe(f: Field, doc: str) -> str:
    """'Entry sheet: interest income (Form 1099-INT box 1), from <doc>, page 3'."""
    label = f.label[:1].lower() + f.label[1:] if f.label[:2] != f.label[:2].upper() else f.label
    where = " ".join(p for p in (f.form, f.box) if p)
    page = f", page {f.page}" if f.page else " (page not recorded)"
    return f"{f.sheet}: {label}" + (f" ({where})" if where else "") + f", from {doc}{page}"


def _doc_name(f: Field, terms: list[str], masked: bool) -> str:
    name = f.path or f.file
    return redact.redact(name, terms, bare_years=True).text if masked else name


def _label(f: Field, terms: list[str]) -> Field:
    """`f` with its label masked: a label is the form's own words, but a row can carry a payer's or a place's name."""
    return Field(f.sheet, redact.redact(f.label, terms).text.strip(), f.form, f.box, f.file, f.page, f.path)


def context(cite: Citation, terms: list[str], masked: bool) -> str:
    """The "where it comes from" part of a model's instructions: labels (masked), forms and boxes, the document as
    the document list names it to that model (masked for a cloud one), and pages. Never a value."""
    head = "## Where it comes from (traced by taxtrace: cite only what is listed here)\n"
    if cite.fields:
        lines = [f"- {describe(_label(f, terms), _doc_name(f, terms, masked))}" for f in cite.fields]
        return (head + "The user asked where a figure comes from. taxtrace traced it on their own computer:\n"
                + "\n".join(lines) + "\nName the document and page exactly as listed, and the field. You aren't given "
                "the amount: don't state one. The page shows the value beside your answer, with a link that opens "
                "that document page. Don't name any other document or page.")
    listed = [f"- {_label(f, terms).label} ({' '.join(p for p in (f.form, f.box) if p)})"
              for f in cite.known[:MAX_LISTED]]
    return (head + "The user asked where a figure comes from, and taxtrace found no traced field that matches: "
            + cite.why + " Say so plainly, and never guess a document or a page."
            + ("\nFields taxtrace can trace for the year:\n" + "\n".join(listed) if listed else ""))


def for_page(cite: Citation) -> dict:
    """What the page shows under the answer: each field with its document's real name and place, to open that page.
    It stays on this computer: none of it goes to a model."""
    return {"year": cite.year, "why": cite.why,
            "fields": [{"text": describe(f, f.path or f.file), "doc": f.path or f.file, "path": f.path,
                        "page": f.page, "opens": bool(f.path) and Path(f.path).suffix.lower() in SHOWN}
                       for f in cite.fields]}


def plain(cite: Citation) -> str:
    """The answer taxtrace gives itself when no model can: the traced fields, or why there is none."""
    if not cite.fields:
        return cite.why
    return "From what taxtrace traced:\n\n" + "\n".join(f"- {describe(f, f.path or f.file)}" for f in cite.fields)


def remember(cite: Citation) -> None:
    """Let the page open the documents this answer cited, for as long as this server runs (`document`)."""
    CITED.update(f.path for f in cite.fields if f.path)


def document(path: str, home: Path | None = None) -> tuple[bytes, str]:
    """A cited document's bytes and type, for the page to open. Only a document a chat answer cited while this server
    runs (`remember`), still in the chat's list, inside the workspace with no symlink on the way, and one the browser
    shows itself (a PDF or a picture, by its name and its first bytes). Errors never name a path."""
    if path not in CITED:
        raise ValueError("only a document a chat answer cited opens on the page")
    root = home or workspace.home()
    if documents(root).get(path) is None:
        raise ValueError("no such document in the workspace")
    parts = Path(path).parts
    if any((root.joinpath(*parts[:i])).is_symlink() for i in range(1, len(parts) + 1)):
        raise ValueError("a linked document doesn't open on the page")
    try:
        real = root.joinpath(*parts).resolve(strict=True)
        inside = real.is_relative_to(root.resolve(strict=True))
        kind = SHOWN.get(real.suffix.lower())
        data = real.read_bytes() if inside and kind else b""
    except OSError:
        raise ValueError("couldn't read that document") from None
    if not inside:
        raise ValueError("no such document in the workspace")
    if kind is None:
        raise ValueError("only a PDF or a picture opens on the page")
    if not data.startswith(MAGIC[kind]):
        raise ValueError("that document isn't the PDF or picture its name says")
    return data, kind
