"""A document's text, page by page, with the layout kept so columns still line up.

Every later step quotes from these pages, so this is the one place text comes out of a file: a value's
quote is checked against exactly what this returns.

A scanned PDF has pictures of pages and no text. Given an `ocr_cache` folder, such a file goes through
ocrmypdf (Tesseract, on this machine) once, and the searchable copy is kept there under the original's
sha256: OCR isn't byte-for-byte repeatable, and a quote must keep matching the text it was checked against.
A picture (a phone's photo or screenshot of a statement, as one arrives in a chat) goes the same way, as a
one-page PDF.
"""

from __future__ import annotations

import hashlib
import logging
import re
import shutil
import subprocess
import tempfile
import zipfile
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from xml.etree import ElementTree

TEXT_SUFFIXES = {".txt", ".csv", ".tsv"}
PDF_SUFFIXES = {".pdf"}
OFFICE_SUFFIXES = {".docx", ".xlsx"}  # zip files of XML, read with the standard library
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png"}  # read through OCR only
SUPPORTED = TEXT_SUFFIXES | PDF_SUFFIXES | OFFICE_SUFFIXES | IMAGE_SUFFIXES
# A picture from a phone rarely says how big it prints; ocrmypdf needs a resolution to lay out its page.
IMAGE_DPI = 150
WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
SHEET = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
RELS = "{http://schemas.openxmlformats.org/package/2006/relationships}"
REL_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
CELL = " | "  # between a table's or a sheet's cells
# A page with less text than this is a picture of a page (or blank, which OCR leaves blank).
OCR_MIN_CHARS = 20
# pdfminer warns about each font a PDF describes loosely ("Could not get FontBBox"), and the text still reads
logging.getLogger("pdfminer").setLevel(logging.ERROR)


# Words any English page is full of; a page of OCR noise (a sheet fed upside down) has hardly any.
COMMON_WORDS = frozenset("""an and are as at be by for from has have if in into is it its of on or that the this to
was were will with you your not no all any can may per than then there their they we our us who which what when where
how date total amount paid account year period page number name address""".split())
MIN_WORDS = 12  # a page with fewer words says too little to judge
READS_BADLY = 0.08  # a page with a smaller share of common words is tried again turned over
READS_BETTER = 0.12  # the turned reading must beat the first by this much to be kept...
READS_WELL = 0.2  # ...and be at least this much common words (prose has a third), so a table isn't turned by chance


class UnsupportedDocument(ValueError):
    pass


class Locked(UnsupportedDocument):
    """A password-protected PDF, and the password given (if any) didn't open it."""


class Pages(list):
    """A PDF's page texts; `rotated` holds the numbers (from 1) of the pages that were read turned 180 degrees."""

    def __init__(self, found=(), rotated=()):
        super().__init__(found)
        self.rotated = list(rotated)


def pages(path: Path, password: str | None = None, ocr_cache: Path | None = None) -> list[str]:
    suffix = path.suffix.lower()
    if suffix in PDF_SUFFIXES:
        found = _pdf_pages(path, password)
        # A locked file can't go through ocrmypdf; its text layer is what there is.
        if ocr_cache is not None and password is None and needs_ocr(found):
            try:
                found = _pdf_pages(ocr(path, ocr_cache), None)
            except UnsupportedDocument:
                # without ocrmypdf (or when it fails) a document with some text still reads; one blank page
                # among typed ones shouldn't cost the rest
                if not has_text(found):
                    raise
            else:
                return _upright(path, found, ocr_cache)
        return Pages(found)
    if suffix in IMAGE_SUFFIXES:
        return _pdf_pages(layer(path, ocr_cache), None)
    if suffix in TEXT_SUFFIXES:
        return [path.read_text(errors="replace")]
    if suffix in OFFICE_SUFFIXES:
        try:
            with zipfile.ZipFile(path) as z:
                return [_docx(z)] if suffix == ".docx" else _xlsx(z)
        except (zipfile.BadZipFile, KeyError, ElementTree.ParseError):
            # a password-protected Office file isn't a zip at all, but an encrypted container
            raise UnsupportedDocument(f"{suffix}: not a readable file (damaged, or password-protected)") from None
    raise UnsupportedDocument(f"{path.suffix or 'no extension'}: not readable yet")


def _docx(z: zipfile.ZipFile) -> str:
    """A Word document's text, one line per paragraph and per table row (its cells apart), as one page."""
    body = ElementTree.fromstring(z.read("word/document.xml")).find(f"{WORD}body")
    return "\n".join(_blocks(body)) if body is not None else ""


def _blocks(parent: ElementTree.Element) -> Iterator[str]:
    for child in parent:
        if child.tag == f"{WORD}p":
            yield _paragraph(child)
        elif child.tag == f"{WORD}tbl":
            for row in child.iter(f"{WORD}tr"):
                yield CELL.join(" ".join(map(_paragraph, cell.iter(f"{WORD}p"))) for cell in row.findall(f"{WORD}tc"))
        elif child.tag == f"{WORD}sdt" and (content := child.find(f"{WORD}sdtContent")) is not None:
            yield from _blocks(content)  # a form's fill-in field: the answer is inside


def _paragraph(p: ElementTree.Element) -> str:
    return "".join((e.text or "") if e.tag == f"{WORD}t" else "\t" for e in p.iter()
                   if e.tag in (f"{WORD}t", f"{WORD}tab"))


def _xlsx(z: zipfile.ZipFile) -> list[str]:
    """A workbook's sheets, one page each: its name, then one line per row with the cells apart, as stored."""
    names = set(z.namelist())
    shared = [] if "xl/sharedStrings.xml" not in names else [
        "".join(t.text or "" for t in si.iter(f"{SHEET}t"))
        for si in ElementTree.fromstring(z.read("xl/sharedStrings.xml")).findall(f"{SHEET}si")]
    targets = {r.get("Id"): r.get("Target", "") for r in
               ElementTree.fromstring(z.read("xl/_rels/workbook.xml.rels")).findall(f"{RELS}Relationship")}
    found = []
    for sheet in ElementTree.fromstring(z.read("xl/workbook.xml")).iter(f"{SHEET}sheet"):
        target = targets.get(sheet.get(REL_ID), "")
        rows = []
        for row in ElementTree.fromstring(z.read(target.lstrip("/") if target.startswith("/") else f"xl/{target}")
                                          ).iter(f"{SHEET}row"):
            cells: dict[int, str] = {}
            for c in row.findall(f"{SHEET}c"):
                kind, v = c.get("t"), c.find(f"{SHEET}v")
                value = ("".join(t.text or "" for t in c.iter(f"{SHEET}t")) if kind == "inlineStr"
                         else "" if v is None or v.text is None else shared[int(v.text)] if kind == "s" else v.text)
                cells[_column(c.get("r", ""), len(cells))] = value
            if any(cells.values()):
                rows.append(CELL.join(cells.get(n, "") for n in range(max(cells) + 1)).rstrip(" |"))
        found.append("\n".join([f"[{sheet.get('name', '')}]", *rows]))
    return found


def _column(ref: str, default: int) -> int:
    """'C7' as 2: a cell's column from its reference, or the next column when it has none."""
    letters = "".join(ch for ch in ref if ch.isalpha())
    n = 0
    for ch in letters.upper():
        n = n * 26 + ord(ch) - ord("A") + 1
    return n - 1 if letters else default


def _pdf_pages(path: Path, password: str | None) -> list[str]:
    with _opened(path, password) as doc:
        return [page.extract_text(layout=True, x_density=_x_density(page)) or "" for page in doc.pages]


@contextmanager
def _opened(path: Path, password: str | None):
    """The PDF open in pdfplumber. A password pdfminer turns down gets another try with qpdf, then PDFium (Chrome's
    engine), which forgives what some banks' generators get wrong, as Preview and Acrobat do: the copy either
    decrypts lives in a temporary folder only while it's read."""
    import pdfplumber
    from pdfminer.pdfdocument import PDFPasswordIncorrect
    from pdfplumber.utils.exceptions import PdfminerException

    try:
        doc = pdfplumber.open(path, password=password or "")
    except PdfminerException as err:
        # pdfplumber wraps pdfminer's error as the first argument.
        if not (err.args and isinstance(err.args[0], PDFPasswordIncorrect)):
            raise UnsupportedDocument("not a readable PDF (a web page saved as .pdf, or a damaged file)") from None
    else:
        try:
            with doc:
                yield doc
        except PdfminerException:  # some generators' encryption opens, and fails only when a page is read
            raise UnsupportedDocument("not a readable PDF (its pages can't be decrypted)") from None
        return
    if password is None:
        raise Locked("password-protected")
    with tempfile.TemporaryDirectory(prefix="taxtrace-") as tmp:
        plain = Path(tmp) / "decrypted.pdf"
        if not (_qpdf_decrypt(path, password, plain) or _pdfium_decrypt(path, password, plain)):
            raise Locked("the stored password doesn't open it")
        with pdfplumber.open(plain) as doc:
            yield doc


def _qpdf_decrypt(path: Path, password: str, out: Path) -> bool:
    """Whether qpdf (if installed) opened `path` with `password` and wrote it to `out` without the lock. The password
    goes in on stdin, never in the command line where other processes could see it."""
    exe = shutil.which("qpdf")
    if exe is None:
        return False
    run = subprocess.run([exe, "--decrypt", "--password-file=-", str(path), str(out)], input=password + "\n",
                         capture_output=True, text=True)
    return run.returncode in (0, 3) and out.exists()  # 3: written, with warnings


def _pdfium_decrypt(path: Path, password: str, out: Path) -> bool:
    """Whether PDFium (if its library loads) opened `path` with `password` and saved it to `out` without the lock."""
    try:
        import pypdfium2 as pdfium
        import pypdfium2.raw as pdfium_c
    except ImportError:  # a pypdfium2 built without its binary
        return False

    try:
        doc = pdfium.PdfDocument(path, password=password)
    except pdfium.PdfiumError:
        return False
    try:
        doc.save(out, flags=pdfium_c.FPDF_REMOVE_SECURITY)
    finally:
        doc.close()
    return out.exists()


def _x_density(page) -> float:
    """Points per character column for layout text: pdfplumber's 7.25, or the page's median glyph width if wider.

    OCR text layers use glyphs wider than 7.25 points, and on the default grid every letter gets a column of its
    own ("F o r m 8 5 8 2"). Printed forms are narrower, and keep the default.
    """
    from statistics import median

    widths = [c["width"] for c in page.chars if c["text"].strip()]
    return max(7.25, median(widths)) if widths else 7.25


def needs_ocr(found: list[str]) -> bool:
    return any(len(page.strip()) < OCR_MIN_CHARS for page in found)


def has_text(found: list[str]) -> bool:
    return any(len(page.strip()) >= OCR_MIN_CHARS for page in found)


def layer(path: Path, ocr_cache: Path | None) -> Path:
    """The PDF whose text layer stands for `path`: the file itself, or for a picture its OCR copy, which the words
    of a form are placed by as well as its pages read."""
    if path.suffix.lower() not in IMAGE_SUFFIXES:
        return path
    if ocr_cache is None:
        raise UnsupportedDocument(f"{path.suffix}: a picture, read only through OCR")
    return ocr(path, ocr_cache)


def ocr(path: Path, cache: Path) -> Path:
    """A searchable copy of a scanned PDF or a picture, made once and kept in `cache` under the original's sha256."""
    out = cache / f"{hashlib.sha256(path.read_bytes()).hexdigest()}.pdf"
    if out.exists():
        return out
    exe = shutil.which("ocrmypdf")
    if exe is None:
        raise UnsupportedDocument("a scan with no text layer; install ocrmypdf to read it (brew install ocrmypdf)")
    cache.mkdir(parents=True, exist_ok=True)
    part = out.with_suffix(".part")
    # --skip-text leaves pages that have text alone; --output-type pdf skips PDF/A, which needs Ghostscript.
    # a phone's picture is small: drawn at 300 dpi for Tesseract (--rotate-pages turned a statement on its side)
    picture = ["--image-dpi", str(IMAGE_DPI), "--oversample", "300"] if path.suffix.lower() in IMAGE_SUFFIXES else []
    run = subprocess.run([exe, "--skip-text", "--output-type", "pdf", "--optimize", "0", "--quiet", *picture,
                          str(path), str(part)], capture_output=True)
    if run.returncode != 0:
        part.unlink(missing_ok=True)
        raise UnsupportedDocument(f"OCR failed (ocrmypdf exit {run.returncode})")  # its stderr names the file
    part.replace(out)
    return out


def common_share(page: str) -> float:
    """The share of a page's words that are common English ones: near 0 for OCR noise, a third or more for prose
    (1.0 for a page too short to judge)."""
    found = [w for w in re.findall(r"[a-z]+", page.lower()) if len(w) >= 2]  # stray letters are noise either way
    return sum(w in COMMON_WORDS for w in found) / len(found) if len(found) >= MIN_WORDS else 1.0


def _upright(path: Path, found: list[str], ocr_cache: Path) -> Pages:
    """`found` with each page that reads as garbage tried again turned 180 degrees (a stack scanned with some sheets
    fed upside down), keeping whichever reading has more real words. All such pages go through OCR in one run, and
    only they do, so a clean scan costs nothing more."""
    bad = [n for n, page in enumerate(found, 1) if common_share(page) < READS_BADLY]
    exe = shutil.which("qpdf") if bad else None
    if exe is None:
        return Pages(found)
    with tempfile.TemporaryDirectory(prefix="taxtrace-") as tmp:
        turned = Path(tmp) / "turned.pdf"
        run = subprocess.run([exe, "--deterministic-id", f"--rotate=+180:{','.join(map(str, bad))}", "--", str(path),
                              str(turned)], capture_output=True)
        if run.returncode not in (0, 3):  # 3: qpdf's warnings only
            return Pages(found)
        try:
            retry = _pdf_pages(ocr(turned, ocr_cache), None)
        except UnsupportedDocument:
            return Pages(found)
    rotated = [n for n in bad if n <= len(retry)
               and common_share(retry[n - 1]) >= READS_WELL
               and common_share(retry[n - 1]) > common_share(found[n - 1]) + READS_BETTER]
    return Pages([retry[n - 1] if n in rotated else page for n, page in enumerate(found, 1)], rotated)


def words(path: Path, page: int, password: str | None = None) -> list[dict]:
    """One PDF page's words with where they sit (points from the top left): what a parser of a printed form, whose
    values aren't in reading order next to their labels, places them by."""
    with _opened(path, password) as doc:
        found = doc.pages[page - 1].extract_words(keep_blank_chars=False, use_text_flow=False)
    return [{"text": w["text"], "x0": round(w["x0"], 1), "x1": round(w["x1"], 1), "top": round(w["top"], 1)}
            for w in found]


def marks(path: Path, page: int, password: str | None = None) -> list[dict]:
    """One PDF page's drawn shapes (boxes, lines, curves) with where they sit: a checkbox's tick is often drawn, not
    printed as a letter, so the words alone can't say which box is checked."""
    with _opened(path, password) as doc:
        p = doc.pages[page - 1]
        shapes = [("box", s) for s in p.rects] + [("line", s) for s in p.lines] + [("curve", s) for s in p.curves]
        return [{"kind": kind, "x0": round(s["x0"], 1), "x1": round(s["x1"], 1), "top": round(s["top"], 1),
                 "bottom": round(s["bottom"], 1), "filled": bool(s.get("fill"))} for kind, s in shapes]


def _noise(line: str) -> bool:
    """A scanner's or barcode's line: tokens of '#', '*' and a stray letter ('###*#E | ***#e'). A line reads as prose
    with a whole word of 4+ letters, two whole words of 2+, or a figure of 3+ digits standing alone."""
    tokens = [t.strip(",.;:()") for t in line.split()]
    alpha = [t for t in tokens if t.isalpha()]
    return not (any(len(t) >= 4 for t in alpha) or sum(len(t) >= 2 for t in alpha) >= 2
                or any(sum(c.isdigit() for c in t) >= 3 and t.replace(",", "").replace(".", "").isalnum()
                       for t in tokens))


def headings(page: str, lines: int = 2) -> list[str]:
    """A page's first meaningful lines, which on a tax form name the form, with column gaps closed up. Blank lines
    and scanner noise (a barcode read as '#*#*;;') are skipped."""
    found = [" ".join(ln.split()) for ln in page.splitlines() if ln.strip()]
    return [ln for ln in found if not _noise(ln)][:lines]


# "Account # 123-456", "Acct No. XXXX1234": the number a letter is about, which masking hides
ACCOUNT = re.compile(r"\b(?:account|acct)\.?[ \t]*(?:#|no\.|number)[ \t]*:?[ \t]*([0-9Xx*]+(?:[- ]?[0-9Xx*]+)*)", re.I)
MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
          "november", "december")
# "November 5, 2026" (a scan may leave a speck after the month: "November_ 5, 2026") or "11/05/2026"
DATE = re.compile(rf"(?<![A-Za-z])(?P<month>{'|'.join(MONTHS)})[\s._]{{1,3}}(?P<day>\d{{1,2}})\s?[,.]?\s*"
                  r"(?P<year>\d{4})(?!\d)|(?<![\d/])(?P<m>\d{1,2})/(?P<d>\d{1,2})/(?P<y>\d{4})(?!\d)", re.I)
BIRTH = re.compile(r"birth|\bDOB\b|\bborn\b", re.I)


def account_numbers(page: str) -> set[str]:
    """The account numbers a page names after "Account #" and the like, without their dashes and spaces."""
    return {re.sub(r"[- ]", "", found).upper() for found in ACCOUNT.findall(page) if re.search(r"\d", found)}


def dates(page: str, first_year: int, last_year: int) -> list[tuple[date, str]]:
    """The dates a page prints whose year is within `first_year`..`last_year`, each with its line (column gaps closed
    up). A line that speaks of a birth is left out whole, and the window keeps out an older birth date elsewhere."""
    found = []
    for line in page.splitlines():
        if BIRTH.search(line):
            continue
        for m in DATE.finditer(line):
            year = int(m["year"] or m["y"])
            month = MONTHS.index(m["month"].lower()) + 1 if m["month"] else int(m["m"])
            if not first_year <= year <= last_year:
                continue
            try:
                when = date(year, month, int(m["day"] or m["d"]))
            except ValueError:  # an OCR slip: 13/45/2026
                continue
            found.append((when, " ".join(line.split())))
    return found


def repeats(pages: list[str], similar: float = 0.9, accounts: list[set[str]] | None = None) -> dict[int, int]:
    """Each page (from 1) whose text repeats an earlier page's, with that page: a stack scanned twice, or a form
    printed again. OCR reads the same sheet a little differently each time, so a likeness of `similar` counts.
    `accounts` holds each page's account numbers (read before masking): pages naming different ones are the same
    form letter about two accounts, not a repeat."""
    from difflib import SequenceMatcher

    seen: list[tuple[int, str]] = []
    found: dict[int, int] = {}
    for n, page in enumerate(pages, 1):
        # noise lines dropped and masked runs closed up, so only the words and figures are compared
        kept = " ".join(ln for ln in page.splitlines() if not _noise(ln))
        flat = re.sub(r"([#*])\1+", r"\1", " ".join(kept.split()))[:4000]
        if len(flat) < OCR_MIN_CHARS:
            continue
        for earlier, other in seen:
            if accounts and accounts[n - 1] and accounts[earlier - 1] and not accounts[n - 1] & accounts[earlier - 1]:
                continue
            # a long dense table reads less alike each time it is scanned: the bar drops with its length
            bar = similar if min(len(flat), len(other)) < 1500 else similar - 0.1
            m = SequenceMatcher(None, flat, other, autojunk=False)
            if m.real_quick_ratio() >= bar and m.quick_ratio() >= bar and m.ratio() >= bar:
                found[n] = earlier
                break
        else:
            seen.append((n, flat))
    return found


@dataclass
class Counterpart:
    """One page of a reference copy and the page of another copy that stands for it (`other` None: none does), with
    the shares of the reference page's words and figures found there (None: the page prints none) and their counts."""

    page: int
    other: int | None
    words: float | None
    figures: float | None
    word_count: int
    figure_count: int


def _tokens(page: str) -> tuple[Counter, Counter]:
    """A page's words (three letters or more, any case) and its figures (two digits or more, commas dropped)."""
    words = Counter(w.lower() for w in re.findall(r"[A-Za-z]{3,}", page))
    figures = Counter(f.replace(",", "") for f in re.findall(r"\d[\d,]*(?:\.\d+)?", page))
    return words, Counter({f: n for f, n in figures.items() if sum(c.isdigit() for c in f) >= 2})


def counterparts(reference: list[str], copy: list[str], least: float = 0.5) -> list[Counterpart]:
    """Each reference page's counterpart in `copy`, one page to one page, the likeliest pairs first: how a scan of a
    mailed packet is checked against the same packet received by email, whatever order its sheets were scanned in.
    Pages pair on the words and figures they share (both ways, so a long page doesn't claim a short one), and a pair
    stands only when at least `least` of those, counted over both pages, are shared."""
    theirs = [_tokens(p) for p in reference]
    ours = [_tokens(p) for p in copy]
    scored = []
    for n, (words, figures) in enumerate(theirs, 1):
        for m, (other_words, other_figures) in enumerate(ours, 1):
            total = sum(c.total() for c in (words, figures, other_words, other_figures))
            if total:
                shared = (words & other_words).total() + (figures & other_figures).total()
                scored.append((2 * shared / total, -abs(n - m), n, m))
    paired: dict[int, int] = {}
    for score, _, n, m in sorted(scored, reverse=True):
        if score >= least and n not in paired and m not in paired.values():
            paired[n] = m
    found = []
    for n, (words, figures) in enumerate(theirs, 1):
        m = paired.get(n)
        other_words, other_figures = ours[m - 1] if m else (Counter(), Counter())
        found.append(Counterpart(
            n, m,
            (words & other_words).total() / words.total() if m and words else None,
            (figures & other_figures).total() / figures.total() if m and figures else None,
            words.total(), figures.total()))
    return found


def documents(paths: list[Path]) -> list[Path]:
    """The supported files among `paths`, folders searched recursively, in a stable order."""
    found: list[Path] = []
    for path in paths:
        if path.is_dir():
            found.extend(p for p in sorted(path.rglob("*")) if p.is_file() and p.suffix.lower() in SUPPORTED)
        elif path.is_file():
            found.append(path)
    return found
