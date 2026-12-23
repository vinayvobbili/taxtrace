"""taxtrace: prepare a US federal + state return from your own documents, every number traced to its source."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from . import __version__, f8843_cli, importer, redact, saved_forms, text, workspace

PRIVACY_CHOICES = ("masked", "amounts")  # chat.PRIVACY, named here so the parser doesn't import the chat


def cmd_redact(args: argparse.Namespace) -> int:
    """Write each document's layout with the values, names and places masked.

    Only the masked file names and counts are printed, never a document's own name or text, so the output is
    safe to show to whoever is helping with the layout.
    """
    docs = _documents(args)
    if not docs:
        print("no readable documents", file=sys.stderr)
        return 1
    out = workspace.outside_git(Path(args.out) if args.out else workspace.home() / workspace.REDACTED)
    out.mkdir(parents=True, exist_ok=True)
    terms = workspace.redact_terms(Path(args.terms) if args.terms else None)
    written = 0
    for i, doc in enumerate(docs, 1):
        name = f"{i:02d}-{redact.redact(doc.stem, terms, bare_years=True).text}.txt"
        try:
            pages = _open(doc)
        except text.Locked as err:
            print(f"{name}: skipped, {err}; store its password with: {workspace.keychain_hint()}")
            continue
        except text.UnsupportedDocument as err:
            print(f"{name}: skipped, {err}")
            continue
        body, kept, masked = [], 0, 0
        for n, page in enumerate(pages, 1):
            r = redact.redact(page, terms)
            body.append(f"=== page {n} ===\n{r.text}")
            kept, masked = kept + r.words_kept, masked + r.words_masked
        (out / name).write_text("\n".join(body) + "\n")
        written += 1
        share = masked / (kept + masked) if kept + masked else 0.0
        print(f"{name}: {len(pages)} pages, {share:.0%} of words masked")
    print(f"wrote {written} of {len(docs)} files to {out}")
    return 0


def _documents(args: argparse.Namespace) -> list[Path]:
    """The documents named on the command line, or with none named, every one in the workspace.

    A name that isn't a path from here is looked up in the workspace: `2025` is <workspace>/2025.
    """
    home = workspace.home()
    paths = [path if path.exists() or not (home / path).exists() else home / path for path in map(Path, args.paths)]
    return text.documents(paths or workspace.sources())


def _open(doc: Path) -> list[str]:
    """A document's pages, trying each password the Keychain holds for it when it's locked."""
    return _unlocked(doc)[0]


def _unlocked(doc: Path, keychain: bool = True) -> tuple[list[str], str | None]:
    """A document's pages and the password that opened them (None: not locked). With `keychain` off, a locked
    document is skipped (raises `text.Locked`) without asking for its stored password."""
    def passwords():
        yield None  # most files aren't locked: the Keychain is asked only when one is
        if keychain:
            yield from workspace.pdf_passwords(doc)

    failure = text.Locked("password-protected")
    for password in passwords():
        try:
            return text.pages(doc, password, ocr_cache=workspace.ocr_cache()), password
        except text.Locked as err:
            failure = err  # the last says best why: no password stored, or none that opened it
    from . import gate

    if {(workspace.KEYCHAIN_SERVICE, a) for a in (doc.name, workspace.KEYCHAIN_DEFAULT)} & gate.refused:
        raise text.Locked(f"{failure}; the Keychain read wasn't approved (Apple Watch, Touch ID or password)")
    raise failure


def cmd_list(args: argparse.Namespace) -> int:
    """The documents' names, masked, by folder: what's there to read, without opening anything (no Keychain ask).

    --match filters the lines as printed, so what is masked can't be searched for; --offset and --limit take a
    stretch of them. With any of these, a count goes to stderr."""
    terms = workspace.redact_terms()
    home = workspace.home()
    lines = []
    for doc in _documents(args):
        try:
            where = doc.parent.relative_to(home).as_posix()
        except ValueError:
            where = ""
        name = redact.redact(doc.name, terms, bare_years=True).text
        lines.append(f"{where + '/' if where and where != '.' else ''}{name}")
    found = [line for line in lines if not args.match or args.match.search(line)]
    shown = found[args.offset:][:args.limit]
    for line in shown:
        print(line)
    if args.match or args.offset or args.limit is not None:
        span = f", from number {args.offset + 1}" if args.offset and shown else ""
        matching = f" matching, of {len(lines)} documents" if args.match else " documents"
        print(f"listed {len(shown)} of {len(found)}{matching}{span}", file=sys.stderr)
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    """Open a document for you to read, in Chrome at a page: Claude never reads it, you type its password there.

    The name can be a path, or a pattern in the workspace (`prior-returns/2025*Client*`) that matches one file."""
    home = workspace.home()
    path = Path(args.path)
    found = [path] if path.exists() else sorted(home.glob(args.path))
    terms = workspace.redact_terms()
    if len(found) != 1:
        names = ", ".join(redact.redact(p.name, terms, bare_years=True).text for p in found)
        print(f"{args.path}: matches {len(found)} files{': ' + names if names else ''}; name one", file=sys.stderr)
        return 2
    subprocess.run(["open", "-a", "Google Chrome", f"{found[0].resolve().as_uri()}#page={args.page}"], check=True)
    print(f"opened {redact.redact(found[0].name, terms, bare_years=True).text} at page {args.page}")
    return 0


def cmd_outline(args: argparse.Namespace) -> int:
    """Each page's first lines, masked: which forms and worksheets a document holds, and in what order.

    Scanner noise is skipped, a page read turned over is marked (rotated), and repeated pages are listed."""
    terms = workspace.redact_terms()
    for doc in _documents(args):
        name = redact.redact(doc.name, terms, bare_years=True).text
        try:
            pages = _open(doc)
        except text.UnsupportedDocument as err:
            print(f"{name}: skipped, {err}")
            continue
        print(f"{name}: {len(pages)} pages")
        turned = getattr(pages, "rotated", [])
        for n, page in enumerate(pages, 1):
            heads = [redact.redact(h, terms).text for h in text.headings(page, args.lines)]
            line = ' | '.join(heads) if heads else '(blank)'
            if not args.match or args.match.search(line):
                print(f"  p{n}{' (rotated)' if n in turned else ''}: {line}")
        if not args.match:
            for line in _repeat_runs(text.repeats([redact.redact(p, terms).text for p in pages],
                                                  accounts=[text.account_numbers(p) for p in pages])):
                print(f"  {line}")
    return 0


def cmd_dates(args: argparse.Namespace) -> int:
    """Each page's dates, with the masked line each one stands on: when a letter was written, what takes effect when,
    what is due. Dates are the one thing shown as printed. Only last year's through five years on are listed, and no
    line that speaks of a birth, so a birth date stays masked."""
    terms = workspace.redact_terms()
    year = date.today().year
    status = 0
    for doc in _documents(args):
        name = redact.redact(doc.name, terms, bare_years=True).text
        try:
            pages = _open(doc)
        except text.UnsupportedDocument as err:
            print(f"{name}: skipped, {err}")
            status = 1
            continue
        print(f"{name}: {len(pages)} pages")
        for n, page in enumerate(pages, 1):
            for when, line in text.dates(page, year - 1, year + 5):
                print(f"  p{n} {when.isoformat()}: {redact.redact(line, terms).text}")
    return status


def cmd_pairs(args: argparse.Namespace) -> int:
    """Check one copy of a packet against another page by page: a scan of the mailed paper against the emailed file.

    Each page of REFERENCE gets its counterpart in COPY, with the share of its words and figures found there; pages
    with none, and pages only COPY has, are listed. Only page numbers, counts and shares are printed. Exit 1 when a
    reference page has no counterpart."""
    reference, copy = (_open(Path(p)) for p in (args.reference, args.copy))
    found = text.counterparts(reference, copy, args.least)
    print(f"reference: {len(reference)} pages, copy: {len(copy)} pages")

    def share(part: float | None, count: int, what: str) -> str:
        return f"no {what}" if part is None else f"{what} {part:.0%} of {count}"

    for pair in found:
        if pair.other is None:
            print(f"  p{pair.page}: NO COUNTERPART ({pair.word_count} words, {pair.figure_count} figures)")
        else:
            print(f"  p{pair.page} -> copy p{pair.other}: {share(pair.words, pair.word_count, 'words')}, "
                  f"{share(pair.figures, pair.figure_count, 'figures')}")
    extra = sorted(set(range(1, len(copy) + 1)) - {pair.other for pair in found})
    if extra:
        print(f"  only in the copy: {', '.join(f'p{n}' for n in extra)}")
    missing = sum(pair.other is None for pair in found)
    print(f"{len(found) - missing} of {len(found)} reference pages have a counterpart")
    return 1 if missing else 0


def _repeat_runs(repeats: dict[int, int]) -> list[str]:
    """Pages that repeat earlier ones as runs, 'p5-p8 repeat p1-p4': consecutive pages of consecutive pages."""
    runs: list[list[int]] = []  # [first page, last page, the earlier page the first repeats]
    for n in sorted(repeats):
        if runs and runs[-1][1] == n - 1 and repeats[n] == runs[-1][2] + (n - runs[-1][0]):
            runs[-1][1] = n
        else:
            runs.append([n, n, repeats[n]])

    def span(a: int, b: int) -> str:
        return f"p{a}" if a == b else f"p{a}-p{b}"

    return [f"{span(a, b)} repeat{'s' if a == b else ''} {span(first, first + b - a)}" for a, b, first in runs]


def cmd_words(args: argparse.Namespace) -> int:
    """A page's words with their positions, masked: the geometry of a printed form, without its values or names.

    Several files, or every page (--page all), in one run: files sharing a Keychain entry cost one approval."""
    terms = workspace.redact_terms()
    status = 0
    many = len(args.paths) > 1 or not args.page.isdigit()
    for doc in map(Path, args.paths):
        name = redact.redact(doc.name, terms, bare_years=True).text
        try:
            pages, password = _unlocked(doc)
        except text.UnsupportedDocument as err:
            print(f"{name}: {err}", file=sys.stderr)
            status = 1
            continue
        for page in _pages(args.page, len(pages)):
            if many:
                print(f"== {name} page {page}")
            _print_words(text.words(doc, page, password), args, terms)
            if args.marks:
                _print_marks(text.marks(doc, page, password), args)
    return status


def _print_marks(marks: list[dict], args: argparse.Namespace) -> None:
    """The page's drawn shapes in the region, top to bottom: a small filled box or a short crossing line inside a
    checkbox is its tick."""
    for m in sorted((m for m in marks if _within(m["x0"], args.x) and _within(m["top"], args.top)),
                    key=lambda m: (m["top"], m["x0"])):
        print(f"{m['top']:7.1f} mark {m['kind']} {m['x0']:.0f}-{m['x1']:.0f} x {m['top']:.0f}-{m['bottom']:.0f}"
              + (" filled" if m["filled"] else ""))


def _print_words(words: list[dict], args: argparse.Namespace, terms: list[str]) -> None:
    found = sorted((w for w in words if _within(w["x0"], args.x) and _within(w["top"], args.top)),
                   key=lambda w: (w["top"], w["x0"]))
    if not args.rows:
        for w in found:
            print(f"{w['top']:7.1f} {w['x0']:6.1f}-{w['x1']:<6.1f} {redact.redact(w['text'], terms).text}")
        return
    rows: list[list[dict]] = []
    for w in found:  # a row: words whose tops are within 2 points of the row's first
        if rows and w["top"] - rows[-1][0]["top"] <= 2:
            rows[-1].append(w)
        else:
            rows.append([w])
    for row in rows:
        print(f"{row[0]['top']:7.1f} " + " ".join(f"{w['x0']:.0f}:{redact.redact(w['text'], terms).text}"
                                                for w in sorted(row, key=lambda w: w["x0"])))


def _page(spec: str) -> str:
    """A page ('69'), ranges and pages ('19-20,69-70') or all."""
    for part in spec.split(",") if spec != "all" else []:
        first, dash, last = part.partition("-")
        if not (first.isdigit() and int(first) > 0 and (not dash or (last.isdigit() and int(last) >= int(first)))):
            raise argparse.ArgumentTypeError(f"not a page number, pages (19-20,69) or all: {spec}")
    return spec


def _pages(spec: str, count: int) -> list[int]:
    """The pages `_page` took, in order."""
    if spec == "all":
        return list(range(1, count + 1))
    pages = []
    for part in spec.split(","):
        first, _, last = part.partition("-")
        pages += range(int(first), int(last or first) + 1)
    return pages


def _pattern(spec: str) -> re.Pattern:
    try:
        return re.compile(spec, re.I)
    except re.error as err:
        raise argparse.ArgumentTypeError(f"not a regular expression: {err}") from None


def _count(spec: str) -> int:
    if not spec.isdecimal():
        raise argparse.ArgumentTypeError(f"not a count, 0 or more: {spec}")
    return int(spec)


def _range(spec: str) -> tuple[float, float]:
    """'300:450' as (300, 450); either end may be left out ('300:' is from 300 on)."""
    low, _, high = spec.partition(":")
    return float(low or "-inf"), float(high or "inf")


def _within(value: float, bounds: tuple[float, float] | None) -> bool:
    return bounds is None or bounds[0] <= value <= bounds[1]


def cmd_unlock(args: argparse.Namespace) -> int:
    """Say which Keychain entry opens each locked PDF, and what each stored password looks like (never what it is)."""
    docs = _documents(args)
    terms = workspace.redact_terms()
    shown: set[str] = set()
    failed = 0
    for doc in docs:
        name = redact.redact(doc.name, terms, bare_years=True).text
        try:
            text.pages(doc)
            print(f"{name}: not locked")
            continue
        except text.Locked:
            pass
        except text.UnsupportedDocument:
            continue
        opened, tried = None, False
        for account, password in workspace.keychain_entries(doc):
            tried = True
            if account not in shown:
                shown.add(account)
                print(f"  Keychain entry '{redact.redact(account, terms, bare_years=True).text}': "
                      f"{workspace.shape(password)}")
            try:
                text.pages(doc, password)
                opened = account
                break
            except text.Locked:
                continue
        if opened:
            print(f"{name}: opens with '{redact.redact(opened, terms, bare_years=True).text}'")
        else:
            failed += 1
            why = "no stored password opens it" if tried else "no Keychain entry"
            print(f"{name}: locked, {why}; store one with: {workspace.keychain_hint()}")
    return 1 if failed else 0


def cmd_import(args: argparse.Namespace) -> int:
    """Copy folders, zips or single files of documents into the workspace: filed returns to prior-returns/, the rest
    by tax year. File names are printed masked, since a name can carry a person's or a partnership's."""
    home = workspace.outside_git(workspace.home())
    terms = workspace.redact_terms()
    if missing := [Path(s).name for s in args.sources if not Path(s).exists()]:
        for name in missing:
            print(f"{redact.redact(name, terms, bare_years=True).text}: no such file or folder", file=sys.stderr)
        return 1
    placed: list[importer.Placement] = []
    for source in args.sources:
        placed += importer.import_documents(Path(source), home, dry_run=args.dry_run,
                                            year=str(args.year) if args.year else None)
    for p in placed:
        dest, source = (redact.redact(s, terms, bare_years=True).text if s else "-" for s in (p.dest, p.source))
        print(f"{dest:<45} {source}" + ("" if p.dest else f"  ({p.reason})"))
    copied = [p for p in placed if p.dest]
    verb = "would copy" if args.dry_run else "copied"
    print(f"{verb} {len(copied)} of {len(placed)} files into {home}")
    return 0


def cmd_prior(args: argparse.Namespace) -> int:
    """Read each filed return's carryforwards (depreciation, unallowed passive losses) into <workspace>/carryforwards.

    The values go only to that file. What's printed is masked: counts, the checks that failed, the questions, and
    with --layout each line a value was read from, so a layout can be checked without its numbers.
    """
    from . import prior

    home = workspace.outside_git(workspace.home())
    paths = [Path(p) for p in args.paths] or [home / importer.PRIOR_RETURNS]
    terms = workspace.redact_terms()

    def masked(line: str) -> str:
        return redact.redact(line, terms).text.strip()

    out = home / workspace.CARRYFORWARDS
    failed = 0
    returns: list[prior.Carryforwards] = []
    for doc in text.documents(paths):
        name = redact.redact(doc.name, terms, bare_years=True).text
        try:
            pages, password = _unlocked(doc)
        except text.UnsupportedDocument as err:
            print(f"{name}: skipped, {err}")
            continue
        words = {n: text.words(doc, n, password) for n, page in enumerate(pages, 1) if prior.needs_words(page)} \
            if doc.suffix.lower() in text.PDF_SUFFIXES else {}
        found = prior.read(doc.name, pages, words)
        if args.words and doc.suffix.lower() in text.PDF_SUFFIXES:  # in the same run: one Keychain approval
            for n in (n for n in _pages(args.words, len(pages)) if n <= len(pages)):
                print(f"== {name} page {n}")
                _print_words(text.words(doc, n, password), argparse.Namespace(x=None, top=None, rows=True), terms)
        if not (found.assets or found.unallowed or found.activities or found.rentals or found.foreign_tax
                or found.carryovers or found.qbi or found.f1040):
            print(f"{name}: no depreciation schedule, Form 8582 worksheets, foreign tax or other carryover")
            continue
        problems = prior.verify(found, pages)
        returns.append(found)
        out.mkdir(parents=True, exist_ok=True)
        (out / f"{doc.stem}.json").write_text(json.dumps(found.to_json(), indent=2) + "\n")
        bad = found.failed
        failed += bool(bad or problems)
        asset_pages = sorted({a.page for a in found.assets})
        loss_pages = sorted({u.page for u in found.unallowed})
        print(f"{name}: tax year {found.year or '?'}, {len(found.assets)} assets (p{asset_pages}), "
              f"{len(found.unallowed)} activities with unallowed losses (p{loss_pages}), "
              f"{len(found.activities)} passive activities on Worksheets 1 and 3; "
              f"{len(found.checks) - len(bad)} of {len(found.checks)} checks pass, {len(found.questions)} questions"
              + (f"; AMT and book copies skipped (p{found.skipped})" if found.skipped else "")
              + "".join(f"; p{n} is the {y} schedule, skipped" for n, y in found.other_years.items())
              + "".join(f"; Schedule E p{r.lines[3].page if 3 in r.lines else '?'}: lines "
                        f"{', '.join(map(str, sorted(r.lines))) or 'none'}" + (f", line 19's {len(r.other)} items"
                                                                              if r.other else "")
                        for r in found.rentals)
              # the years a carryover arose in, never its amount
              + "".join(f"; {s.name()} p{s.pages}: carryover to {found.year + 1} from "
                        f"{', '.join(map(str, sorted(s.following))) or 'no year'}" for s in found.foreign_tax)
              + (f"; Carryover Worksheet p{sorted({i.page for i in found.carryovers})}: "
                 f"{len(found.carryovers)} items" if found.carryovers else "")
              + (f"; Form 8995 p{found.qbi.pages}: {len(found.qbi.businesses)} businesses, "
                 f"{'a loss carried on' if found.qbi.line(16) else 'no loss carried on'}" if found.qbi else "")
              + (f"; Form 1040 p{found.f1040.pages}: lines {', '.join(found.f1040.lines)}" if found.f1040 else ""))
        for c in bad:
            print(f"  failed, p{c.page}: {masked(c.what)}")
        for p in problems:
            print(f"  failed: {p}")
        for q in found.questions:
            print(f"  question, p{q.page}: {masked(q.text)}" + (f"\n    {masked(q.quote)}" if q.quote else ""))
        if args.layout:
            for a in found.assets:
                # in years of depreciation: shows a first partial year or a gap, with no amount
                years = (f", prior {a.prior / a.annual:.2f} years, current {a.current / a.annual:.2f} years"
                         if a.annual else "")
                print(f"  p{a.page} asset {a.number}, {a.method} {a.convention} {masked(str(a.life))}{years}: "
                      f"{masked(a.quote)}")
            for u in found.unallowed:
                print(f"  p{u.page} unallowed loss: {masked(u.quote)}")
            for v in found.activities:
                used = ", ".join(c for c, x in zip("abcde", (v.net_income, v.net_loss, v.prior_unallowed, v.gain,
                                                             v.loss), strict=True) if x)
                print(f"  p{v.page} Worksheet {v.worksheet} activity, columns {used or 'none'}: {masked(v.quote)}")
            for s in found.foreign_tax:
                print(f"  p{s.pages} {s.name()}: " + "; ".join(
                    f"line {n} from {', '.join(map(str, sorted(y for y, v in s.lines[n].items() if v)))}"
                    for n in sorted(s.lines) if any(s.lines[n].values())))
            for i in found.carryovers:  # which amounts a row has (regular, AMT, taxpayer...), never what they are
                print(f"  p{i.page} carryover, {masked(i.section)}: {masked(i.label)} ({', '.join(i.amounts)})")
            for b in found.qbi.businesses if found.qbi else []:
                print(f"  p{b.page} Form 8995 business, {'income' if b.income >= 0 else 'loss'}: {masked(b.quote)}")
            if found.qbi:
                print(f"  p{found.qbi.pages} Form 8995 lines read: {', '.join(map(str, sorted(found.qbi.lines)))}")
    if links := prior.link(returns):
        bad = [c for c in links if not c.ok]
        failed += bool(bad)
        print(f"across returns: {len(links) - len(bad)} of {len(links)} checks pass")
        for c in bad:  # built from years, an asset number and a ratio, never a document's text or amounts
            print(f"  failed: {c.what}")
    if args.project:
        earlier = [r for r in returns if r.year and r.year < args.project and r.assets]
        if not earlier:
            print(f"no return before {args.project} with a depreciation schedule to roll forward", file=sys.stderr)
            return 1
        latest = max(earlier, key=lambda r: r.year)
        rows = prior.project(latest, args.project)
        target = out / f"projected-{args.project}.json"
        target.write_text(json.dumps({"through": args.project, "projected": True, "assets": rows}, indent=2) + "\n")
        ending = sum(any(y["last"] for y in r["years"]) for r in rows)
        print(f"projected {len(rows)} assets from the {latest.year} return through {args.project}: {target.name}"
              + (f"; {ending} reach the end of their recovery period, check the final year" if ending else "")
              + f". Confirm against the {args.project} return's schedule once it's filed.")
    print(f"wrote to {out}" if out.exists() else "nothing to write")
    return 1 if failed else 0


def _saved(out: Path, read_now: set[str]) -> list[dict]:
    """What earlier runs of `k1` wrote for the documents this one didn't read (by their file names' stems)."""
    rows: list[dict] = []
    for path in sorted(out.glob("*.json")) if out.is_dir() else []:
        if path.stem not in read_now:
            rows += json.loads(path.read_text())
    return rows


def cmd_k1(args: argparse.Namespace) -> int:
    """Read every Schedule K-1 (Form 1065) face into <workspace>/k1: each box and code, and Parts I and II.

    North Carolina's D-403 NC K-1s and the Schedule K-3s are read too. Each NC K-1's line 1 is checked against the
    same partnership's federal K-1, and each K-1 that says a K-3 is attached has to have one, read now or on an
    earlier run. The values go only to that folder. What's printed is masked: which boxes, codes and lines have
    amounts, the checks that failed and the questions, and with --layout each value's text and where it sits.
    """
    from . import k1, k3, nck1

    home = workspace.outside_git(workspace.home())
    terms = workspace.redact_terms()

    def masked(line: str) -> str:
        return redact.redact(line, terms).text.strip()

    def report(head: str, bad: list, problems: list[str], questions: list, extra: tuple[str, ...] = ()) -> int:
        # checks and questions name boxes and lines only, never the document's text: that's in the quotes
        print(head)
        for line in extra:
            print(f"  {line}")
        for c in bad:
            print(f"  failed: {c.what}" + (f" ({masked(c.quote)})" if c.quote else ""))
        for p in problems:
            print(f"  failed: {masked(p)}")
        for q in questions:
            print(f"  question: {q.text}" + (f" ({masked(q.quote)})" if q.quote else ""))
        return bool(bad or problems)

    out = home / workspace.K1
    read_now = []  # (masked name, path, page texts, words by page, federal K-1s, NC K-1s, K-3s)
    for doc in _documents(args):
        name = redact.redact(doc.name, terms, bare_years=True).text
        try:
            pages, password = _unlocked(doc)
        except text.UnsupportedDocument as err:
            print(f"{name}: skipped, {err}")
            continue
        faces = [n for n, page in enumerate(pages, 1) if k1.is_face(page)]
        forms = [n for n, page in enumerate(pages, 1) if nck1.is_form(page)]
        schedules = [n for n, page in enumerate(pages, 1) if k3.is_page(page) and n not in faces]
        if not (faces or forms or schedules) or doc.suffix.lower() not in text.PDF_SUFFIXES:
            continue
        words = {n: text.words(doc, n, password) for n in sorted({*faces, *forms, *schedules})}
        read_now.append((name, doc, pages, words,
                         k1.read(doc.name, {n: words[n] for n in faces}, pages) if faces else [],
                         nck1.read(doc.name, {n: words[n] for n in forms}) if forms else [],
                         k3.read(doc.name, {n: words[n] for n in schedules}, pages) if schedules else []))
    saved = _saved(out, {doc.stem for _, doc, *_ in read_now})
    federal = {(f.ein, f.partner): [(i.box, i.value.amount) for i in f.items if i.value.amount is not None]
               for *_, found, _, _ in read_now for f in found if f.copy_of is None and not f.retirement_plan}
    for row in saved:
        if "form" not in row and row.get("copy_of") is None and not row.get("retirement_plan"):
            federal.setdefault((row["ein"], row["partner"]), [
                (i["box"], Decimal(i["value"]["amount"])) for i in row["items"] if i["value"]["amount"] is not None])
    attached = {(s.ein, s.partner) for *_, threes in read_now for s in threes} | {
        (row["ein"], row["partner"]) for row in saved if row.get("form") == "K-3"}
    for *_, found, ncs, threes in read_now:
        for s in threes:
            if amounts := federal.get((s.ein, s.partner)):
                k3.tie(s, amounts)
            else:
                s.ask("no federal K-1 from this partnership for this partner has been read: run `taxtrace k1` on it "
                      "too, and Part II's interest, dividends and gains are checked against its boxes")
        for f in found:
            if f.k3_attached and f.copy_of is None and not f.retirement_plan and (f.ein, f.partner) not in attached:
                f.ask("box 16: a Schedule K-3 is attached, and none from this partnership for this partner has been "
                      "read: run `taxtrace k1` on it too")
        for nc in ncs:
            if nc.copy_of is not None:
                continue
            if amounts := federal.get((nc.ein, nc.partner)):
                nck1.tie(nc, amounts)
            else:
                nc.ask("no federal K-1 from this partnership for this partner has been read: run `taxtrace k1` "
                       "on it too, and line 1 is checked against it")
    failed = 0
    for name, _, pages, words, found, ncs, threes in read_now:
        for f in found:
            boxes = ", ".join(i.box + (f" {i.code}" if i.code else "") + (" (statement)" if i.statement else "")
                              for i in f.items)
            extra: tuple[str, ...] = ()
            if f.statement:
                counts: dict[str, int] = {}
                for s in f.statement:
                    key = s.box + (f" {s.code}" if s.code else "")
                    counts[key] = counts.get(key, 0) + 1
                totals = sum(bool(s.aggregate) for s in f.statement)
                extra = ("statement amounts: " + ", ".join(f"{k} ×{n}" if n > 1 else k for k, n in counts.items())
                         + (f"; {totals} of them an aggregated group's totals, which repeat its businesses' amounts"
                            if totals else ""),)
            failed += report(
                f"{name} p{f.page}: {f.year or '?'} K-1 from {masked(f.ein) or 'no EIN found'}, "
                f"amounts in {boxes or 'no boxes'}; {len(f.checks) - len(f.failed)} of {len(f.checks)} checks pass, "
                f"{len(f.questions)} questions"
                + ("; a retirement plan's (I2): nothing on it goes on the return" if f.retirement_plan else "")
                + (f"; a second copy of p{f.copy_of}'s, counted once" if f.copy_of else "")
                + ("; final K-1" if f.final else "") + ("; amended" if f.amended else "")
                + ("; Schedule K-3 attached" if f.k3_attached else ""),
                f.failed, k1.verify(f, words[f.page], pages), f.questions, extra)
            if args.layout:
                print(f"  partnership {masked(f.partnership)}; entity {masked(f.entity_type)}; "
                      f"general partner {f.general_partner}, domestic {f.domestic}, publicly traded "
                      f"{f.publicly_traded}, lower-tier {f.lower_tier}, guarantees {f.guaranteed}, "
                      f"built-in gain {f.built_in_gain}")
                for part, rows in (("J", f.shares), ("K1", f.liabilities)):
                    for key, cols in rows.items():
                        print(f"  {part} {key}: " + ", ".join(f"{col} {masked(v.quote)}" for col, v in cols.items()))
                for part, cols in (("L", f.capital), ("N", f.section_704c)):
                    for key, v in cols.items():
                        print(f"  {part} {key}: {masked(v.quote)} at {v.top}, {v.x0}")
                for i in f.items:
                    print(f"  box {i.box}{' ' + i.code if i.code else ''}: {masked(i.value.quote)} at "
                          f"{i.value.top}, {i.value.x0}")
                for s in f.statement:
                    whose = (f" [{s.kind or 'other'} of {masked(s.aggregate)}, the total of "
                             f"{', '.join(masked(m) for m in s.members) or 'no business named'}]" if s.aggregate
                             else f" [{s.kind or 'other'} of {masked(s.business)}]" if s.business else "")
                    print(f"  p{s.page} statement {s.box}{' ' + s.code if s.code else ''} "
                          f"{masked(s.description)!r}{whose}: {masked(s.quote)}")
        for nc in ncs:
            answers = {"resident": nc.resident, "taxed partnership": nc.taxed_partnership,
                       "disregarded entity": nc.disregarded_entity}
            failed += report(
                f"{name} p{nc.page}: {nc.year or '?'} NC K-1 (D-403) from {masked(nc.ein) or 'no FEIN found'}, "
                f"amounts on lines {', '.join(str(n) for n, v in sorted(nc.lines.items()) if v.amount) or 'none'}; "
                f"{len(nc.checks) - len(nc.failed)} of {len(nc.checks)} checks pass, {len(nc.questions)} questions; "
                + ", ".join(f"{k} {'?' if v is None else 'yes' if v else 'no'}" for k, v in answers.items())
                + (f"; a second copy of p{nc.copy_of}'s, counted once" if nc.copy_of else ""),
                nc.failed, k1.verify(nc, words[nc.page]), nc.questions)
            if args.layout:
                print(f"  partnership {masked(nc.partnership)}")
                for n, v in sorted(nc.lines.items()):
                    print(f"  line {n}: {masked(v.quote)} at {v.top}, {v.x0}")
        for s in threes:
            lines = sorted({c.line for c in s.cells})
            foreign = s.foreign_columns()
            failed += report(
                f"{name} p{s.page}: {s.year or '?'} Schedule K-3 from {masked(s.ein) or 'no EIN found'}, parts that "
                f"apply {', '.join(p for p, yes in s.parts.items() if yes) or 'none marked'}; Part II amounts on lines "
                f"{', '.join(map(str, lines)) or 'none'}; {len(s.checks) - len(s.failed)} of {len(s.checks)} checks "
                f"pass, {len(s.questions)} questions",
                s.failed, k3.verify(s, words), s.questions,
                ("foreign source: " + (f"amounts in columns {', '.join(f'({c})' for c in sorted(foreign))}"
                                       if foreign else "none, all of Part II is U.S. source")
                 + f"; foreign taxes: {len(s.foreign_taxes) or 'none'}",))
            if args.layout:
                for c in s.cells:
                    print(f"  p{c.value.page} line {c.line}{' ' + c.row if c.row else ''}"
                          f"{' ' + masked(c.country) if c.country else ''} ({c.column}): {masked(c.value.quote)} at "
                          f"{c.value.top}, {c.value.x0}")
    written: dict[str, list[dict]] = {}  # each document's forms, by its file name's stem
    for _, doc, _, _, found, ncs, threes in read_now:
        if rows := [f.to_json() for f in [*found, *ncs, *threes]]:
            written[doc.stem] = rows
    for stem, rows in written.items():
        out.mkdir(parents=True, exist_ok=True)
        (out / f"{stem}.json").write_text(json.dumps(rows, indent=2) + "\n")
    print(f"wrote to {out}" if written else "no K-1s found")
    return 1 if failed else 0


def cmd_w2(args: argparse.Namespace) -> int:
    """Read every Form W-2 into <workspace>/forms: wages, the tax withheld, box 12's codes and the state's lines, found
    by the words of each box's label, so a payroll company's own layout reads too.

    The values go only to that folder. What's printed is masked: the year, which boxes have amounts, the checks that
    failed and the questions, and with --layout each value's text and where it sits. Only the last four digits of the
    employee's Social Security number are kept.
    """
    from . import k1, w2

    home = workspace.outside_git(workspace.home())
    terms = workspace.redact_terms()

    def masked(line: str) -> str:
        return redact.redact(line, terms).text.strip()

    out, written, failed = home / workspace.FORMS, 0, 0
    for doc in _documents(args):
        name = redact.redact(doc.name, terms, bare_years=True).text
        try:
            pages, password = _unlocked(doc)
        except text.UnsupportedDocument as err:
            print(f"{name}: skipped, {err}")
            continue
        forms = [n for n, page in enumerate(pages, 1) if w2.is_form(page)]
        if not forms or doc.suffix.lower() not in text.PDF_SUFFIXES:
            continue
        words = {n: text.words(doc, n, password) for n in forms}
        found = w2.read(doc.name, words)
        for f in found:
            problems = k1.verify(f, words[f.page])
            failed += bool(f.failed or problems)
            print(f"{name} p{f.page}: {f.year or '?'} Form W-2, amounts in boxes {', '.join(f.amounts) or 'none'}; "
                  f"box 12 codes {', '.join(f.box_12) or 'none'}; "
                  f"{len(f.checks) - len(f.failed)} of {len(f.checks)} checks pass, {len(f.questions)} questions"
                  + (f"; a second copy of p{f.copy_of}'s, counted once" if f.copy_of else ""))
            for c in f.failed:
                print(f"  failed: {c.what}" + (f" ({masked(c.quote)})" if c.quote else ""))
            for p in problems:
                print(f"  failed: {masked(p)}")
            for q in f.questions:
                print(f"  question: {q.text}" + (f" ({masked(q.quote)})" if q.quote else ""))
            if args.layout:
                for box, v in {**f.amounts, **f.box_12}.items():
                    print(f"  box {box}: {masked(v.quote)} at {v.top}, {v.x0}")
        if found:
            saved_forms.save(out, doc, [f.to_json() for f in found], {"W-2"})
            written += 1
    print(f"wrote to {out}" if written else "no W-2s found")
    return 1 if failed else 0


def cmd_1098(args: argparse.Namespace) -> int:
    """Read every Form 1098 (Mortgage Interest Statement) into <workspace>/forms: each box, the lender and the year.

    The values go only to that folder. What's printed is masked: which boxes have amounts, the checks that failed
    and the questions (box 10's other amount, a refund of interest, which property), and with --layout each value's
    text and where it sits.
    """
    from . import f1098, k1

    home = workspace.outside_git(workspace.home())
    terms = workspace.redact_terms()

    def masked(line: str) -> str:
        return redact.redact(line, terms).text.strip()

    out, written, failed = home / workspace.FORMS, 0, 0
    for doc in _documents(args):
        name = redact.redact(doc.name, terms, bare_years=True).text
        try:
            pages, password = _unlocked(doc)
        except text.UnsupportedDocument as err:
            print(f"{name}: skipped, {err}")
            continue
        forms = [n for n, page in enumerate(pages, 1) if f1098.is_form(page)]
        if not forms or doc.suffix.lower() not in text.PDF_SUFFIXES:
            continue
        words = {n: text.words(doc, n, password) for n in forms}
        found = f1098.read(doc.name, words)
        for f in found:
            problems = k1.verify(f, words[f.page])
            failed += bool(f.failed or problems)
            print(f"{name} p{f.page}: {f.year or '?'} Form 1098 from {masked(f.lender_tin) or 'no lender TIN found'}"
                  f", amounts in boxes {', '.join(f.amounts) or 'none'}; {len(f.checks) - len(f.failed)} of "
                  f"{len(f.checks)} checks pass, {len(f.questions)} questions"
                  + ("; corrected" if f.corrected else "")
                  + (f"; a second copy of p{f.copy_of}'s, counted once" if f.copy_of else ""))
            print(f"  property: {masked(f.address) if f.address else 'none in box 8'}"
                  + ("; box 7: the borrower's own address" if f.same_address else ""))
            for c in f.failed:
                print(f"  failed: {c.what}" + (f" ({masked(c.quote)})" if c.quote else ""))
            for p in problems:
                print(f"  failed: {masked(p)}")
            for q in f.questions:
                print(f"  question: {q.text}" + (f" ({masked(q.quote)})" if q.quote else ""))
            if args.layout:
                print(f"  lender {masked(f.lender)}; account {masked(f.account)}; borrower's TIN ending "
                      f"{masked(f.payer) or '?'}; origination {masked(f.origination) or 'none'}, acquisition "
                      f"{masked(f.acquisition) or 'none'}; properties {f.properties or 'not printed'}")
                for box, v in f.amounts.items():
                    print(f"  box {box}: {masked(v.quote)} at {v.top}, {v.x0}")
        if found:
            saved_forms.save(out, doc, [f.to_json() for f in found], {"1098"})
            written += 1
    print(f"wrote to {out}" if written else "no 1098s found")
    return 1 if failed else 0


def cmd_1098t(args: argparse.Namespace) -> int:
    """Read every Form 1098-T (Tuition Statement) into <workspace>/forms: each box, the school and the year.

    The values go only to that folder. What's printed is masked: which boxes have amounts, whether boxes 7, 8 and 9
    are checked, the checks that failed (a value not found on its page) and the
    questions. taxtrace only reads and checks the form: education credits (Form 8863) generally need US resident
    status for tax purposes, and it never files.
    """
    from . import education, f1098t, k1

    home = workspace.outside_git(workspace.home())
    terms = workspace.redact_terms()

    def masked(line: str) -> str:
        return redact.redact(line, terms).text.strip()

    out, written, failed = home / workspace.FORMS, 0, 0
    for doc in _documents(args):
        name = redact.redact(doc.name, terms, bare_years=True).text
        try:
            pages, password = _unlocked(doc)
        except text.UnsupportedDocument as err:
            print(f"{name}: skipped, {err}")
            continue
        forms = [n for n, page in enumerate(pages, 1) if f1098t.is_form(page)]
        if not forms or doc.suffix.lower() not in text.PDF_SUFFIXES:
            continue
        words = {n: text.words(doc, n, password) for n in forms}
        found = f1098t.read(doc.name, words)
        for f in found:
            problems = k1.verify(f, words[f.page])
            failed += bool(f.failed or problems)
            checked = [f"box {box}" for attr, box in education.FLAG_BOXES.items() if f.flags.get(attr)]
            print(f"{name} p{f.page}: {f.year or '?'} Form 1098-T from {masked(f.filer_tin) or 'no filer TIN found'}"
                  f", amounts in boxes {', '.join(f.amounts) or 'none'}; checked: {', '.join(checked) or 'none'}; "
                  f"{len(f.checks) - len(f.failed)} of {len(f.checks)} checks pass, {len(f.questions)} questions"
                  + ("; corrected" if f.corrected else "")
                  + (f"; a second copy of p{f.copy_of}'s, counted once" if f.copy_of else ""))
            for c in f.failed:
                print(f"  failed: {c.what}" + (f" ({masked(c.quote)})" if c.quote else ""))
            for p in problems:
                print(f"  failed: {masked(p)}")
            for q in f.questions:
                print(f"  question: {q.text}" + (f" ({masked(q.quote)})" if q.quote else ""))
            if args.layout:
                print(f"  school {masked(f.filer)}; student {masked(f.student)}, TIN ending "
                      f"{masked(f.student_tin) or '?'}; account {masked(f.account)}")
                for box, v in f.amounts.items():
                    print(f"  box {box}: {masked(v.quote)} at {v.top}, {v.x0}")
        if found:
            saved_forms.save(out, doc, [f.to_json() for f in found], {"1098-T"})
            written += 1
    print(f"wrote to {out}\n{education.NOTE}" if written else "no 1098-Ts found")
    return 1 if failed else 0


def cmd_fees(args: argparse.Namespace) -> int:
    """Total what a brokerage charged, from Globex Brokerage monthly statements (XXXX4321-12_2025-gbx-statement.pdf).

    With no paths, the workspace's EJ-history folder. Per account (its last four digits) and year: "Fees and Charges"
    from the December statement's This Year column, and, apart from it, every "Reinvestment Fee" on the statements
    given. A year without a December statement is named. Only amounts, years and last four digits are printed.
    """
    from . import fees

    if not args.paths:
        folder = fees.default_folder(workspace.home())
        if folder is None:
            print(f"no {fees.HOME_FOLDER} folder in the workspace; name the statements' folder")
            return 1
        args.paths = [str(folder)]
    found = []
    for doc in _documents(args):
        if fees.identify(doc.name) is None or doc.suffix.lower() not in text.PDF_SUFFIXES:
            continue
        try:
            pages = _unlocked(doc)[0]
        except text.UnsupportedDocument as err:
            print(f"a statement skipped, {err}")
            continue
        if statement := fees.read(doc.name, pages):
            found.append(statement)
    if not found:
        print("no Globex Brokerage statements found")
        return 1
    print("\n".join(fees.lines(fees.total(found))))
    return 0


def cmd_costs(args: argparse.Namespace) -> int:
    """Total a brokerage's "Summary of Your Costs Paid to <firm>" annual reports (cost-summary-2023.pdf,
    cost-summary-trailing-12-months.pdf).

    With no paths, the workspace's EJ-history folder. Per year, a row per account (its last four digits, a CLOSED flag
    and the five amounts), then a lifetime total across the calendar-year reports; the trailing-12-months report
    overlaps them and is shown apart. Each report's Total row is checked against its account rows, and years missing
    from 2020-2025 are named. Names and full account numbers are never printed.
    """
    from . import costs

    if not args.paths:
        folder = costs.default_folder(workspace.home())
        if folder is None:
            print(f"no {costs.HOME_FOLDER} folder in the workspace; name the reports' folder")
            return 1
        args.paths = [str(folder)]
    found = []
    for doc in _documents(args):
        if costs.NAME.search(doc.name) is None or doc.suffix.lower() not in text.PDF_SUFFIXES:
            continue
        try:
            pages = _unlocked(doc)[0]
        except text.UnsupportedDocument as err:
            print(f"a report skipped, {err}")
            continue
        if report := costs.read(doc.name, pages):
            found.append(report)
    if not found:
        print("no cost summaries found")
        return 1
    print("\n".join(costs.lines(costs.total(found))))
    return 0


def cmd_1099(args: argparse.Namespace) -> int:
    """Read the 1099-DIVs, 1099-INTs and 1099-Bs on brokers' consolidated 1099 statements into <workspace>/forms: each
    box, each sale, the payer and the year.

    The values go only to that folder. What's printed is masked: which boxes have amounts, how many sales of which
    kind, the checks that failed and the questions (foreign tax, return of capital, tax-exempt interest, wash sales),
    and with --layout each value's text and where it sits. Brokers' statements are seldom locked, so a locked document
    is skipped without asking the Keychain unless --unlock is given: a folder's other locked files never prompt.
    """
    from . import f1099, f1099b, k1

    home = workspace.outside_git(workspace.home())
    terms = workspace.redact_terms()

    def masked(line: str) -> str:
        return redact.redact(line, terms).text.strip()

    out, written, failed = home / workspace.FORMS, 0, 0
    for doc in _documents(args):
        name = redact.redact(doc.name, terms, bare_years=True).text
        try:
            pages, password = _unlocked(doc, keychain=args.unlock)
        except text.Locked as err:
            print(f"{name}: skipped, {err}" if args.unlock else
                  f"{name}: locked, skipped without asking the Keychain (--unlock to ask)")
            continue
        except text.UnsupportedDocument as err:
            print(f"{name}: skipped, {err}")
            continue
        forms = [n for n, page in enumerate(pages, 1) if f1099.is_form(page)]
        sold = [n for n, page in enumerate(pages, 1) if f1099b.is_form(page)]
        if not (forms or sold) or doc.suffix.lower() not in text.PDF_SUFFIXES:
            continue
        words = {n: text.words(doc, n, password) for n in forms}
        found = f1099.read(doc.name, words)
        sold_words = {n: text.words(doc, n, password) for n in sold}
        sales_form = f1099b.read(doc.name, sold_words, words)
        if sold and not sales_form:
            print(f"{name}: a Form 1099-B is printed here, but no sale was read from it")
            for line in f1099b.survey(sold_words):
                print(f"  {line}")
        if sales_form:
            failed += bool(sales_form.failed)
            short = sum(s.term == "short" for s in sales_form.sales)
            boxes = ", ".join(sorted({s.box for s in sales_form.sales}))
            print(f"{name}: {sales_form.year or '?'} Form 1099-B: {len(sales_form.sales)} sales, {short} short-term "
                  f"and {len(sales_form.sales) - short} long-term; Boxes {boxes}; "
                  f"{len(sales_form.checks) - len(sales_form.failed)} of {len(sales_form.checks)} checks pass, "
                  f"{len(sales_form.questions)} questions")
            for c in sales_form.failed:
                print(f"  failed: {c.what}")
            for q in sales_form.questions:  # counts and the rule's own words, never an amount read
                print(f"  question: {q.text}")
            if args.layout:
                for s in sales_form.sales:
                    print(f"  p{s.page} {s.term}, sold {s.sold}, acquired {s.acquired or 'not printed'}: proceeds "
                          f"{masked(str(s.proceeds))}, basis {masked(str(s.basis))}, symbol "
                          f"{'read' if s.symbol else 'not read'}")
        for f in found:
            problems = k1.verify(f, words[f.page])
            failed += bool(f.failed or problems)
            print(f"{name} p{f.page}: {f.year or '?'} Form {f.form} from {masked(f.payer_tin) or 'no payer TIN found'}"
                  f", amounts in boxes {', '.join(f.amounts) or 'none'}; {len(f.checks) - len(f.failed)} of "
                  f"{len(f.checks)} checks pass, {len(f.questions)} questions"
                  + ("; corrected" if f.corrected else "")
                  + (f"; a second copy of p{f.copy_of}'s, counted once" if f.copy_of else ""))
            for c in f.failed:
                print(f"  failed: {c.what}" + (f" ({masked(c.quote)})" if c.quote else ""))
            for p in problems:
                print(f"  failed: {masked(p)}")
            for q in f.questions:
                print(f"  question: {q.text}" + (f" ({masked(q.quote)})" if q.quote else ""))
            if args.layout:
                print(f"  account {masked(f.account) or 'not found'}")
                for box, label in f.labels.items():
                    v = f.amounts.get(box)
                    print(f"  box {box} {masked(label)}: " + (f"{masked(v.quote)} at {v.top}, {v.x0}" if v else
                                                              masked(f.words.get(box, "")) or "blank"))
        if found or sales_form:
            saved = [f.to_json() for f in found] + ([sales_form.to_json()] if sales_form else [])
            saved_forms.save(out, doc, saved, {"1099-DIV", "1099-INT", "1099-B"})
            written += 1
    print(f"wrote to {out}" if written else "no 1099-DIVs, 1099-INTs or 1099-Bs found")
    return 1 if failed else 0


def cmd_paystub(args: argparse.Namespace) -> int:
    """Read pay stubs into <workspace>/forms: the pay period, the payment date, and the federal and state income tax
    withheld, this paycheck and the year to date, with what the year's paychecks will withhold in all
    (`estimates` takes it).

    The values go only to that folder. What's printed is masked: the payment date, how often you're paid, the
    paychecks left in the year, which taxes were read, the checks and the questions. A locked document is skipped
    without asking the Keychain unless --unlock is given.

    --rate PERCENT works out each paycheck left at that pre-tax 401(k) percentage of salary: what it defers and takes
    home, and the take-home as a share of this paycheck's. Its amounts go to the file, as `at_rate`; --show prints
    them too, only to a terminal (your own, not a session that reads the output). The withholding follows the filing
    status `foreign --confirm filing=` kept, married filing jointly when none was.
    """
    from . import paystub

    if args.show and not sys.stdout.isatty():
        print("--show prints the amounts only to a terminal: run it in your own")
        return 2
    home = workspace.outside_git(workspace.home())
    terms = workspace.redact_terms()
    def masked(line: str) -> str:
        return redact.redact(line, terms).text.strip()

    def money(value: Decimal) -> str:
        return f"{value:,.2f}" if args.show else masked(f"{value:,.2f}")

    filings = {"joint": "married filing jointly", "single": "single", "separate": "married filing separately",
               "head": "head of household"}

    often = {"weekly": "weekly", "biweekly": "every two weeks", "semimonthly": "twice a month", "monthly": "monthly"}
    out, written, failed = home / workspace.FORMS, 0, 0
    for doc in _documents(args):
        name = redact.redact(doc.name, terms, bare_years=True).text
        if doc.suffix.lower() not in text.PDF_SUFFIXES:
            continue
        try:
            pages, password = _unlocked(doc, keychain=args.unlock)
        except text.Locked as err:
            print(f"{name}: skipped, {err}" if args.unlock else
                  f"{name}: locked, skipped without asking the Keychain (--unlock to ask)")
            continue
        except text.UnsupportedDocument as err:
            print(f"{name}: skipped, {err}")
            continue
        words = text.words(doc, 1, password) if pages else []
        if not paystub.is_form(words):
            continue
        stub = paystub.read(doc.name, words)
        failed += bool(stub.failed)
        paid = f"paid {stub.paid:%b} {stub.paid.day}, {stub.paid.year}" if stub.paid else "no payment date found"
        print(f"{name}: {paid}, {often.get(stub.frequency, 'pay period not read')}, {stub.paychecks_left()} "
              f"paychecks left in {stub.paid.year if stub.paid else '?'}; "
              f"{' and '.join(stub.withheld) or 'no'} tax withheld; "
              f"{len(stub.checks) - len(stub.failed)} of {len(stub.checks)} checks pass")
        if (room := stub.deferral_room()) is not None:  # percentages of salary, the amounts masked
            rates = stub.deferral_rates()
            print(f"  401(k): {', '.join(stub.deferred)} deferrals; room left under the {stub.paid.year} limit "
                  f"{masked(f'{room:,.2f}')}" + (f"; pre-tax is {rates[0]}% of salary now, {rates[1]}% for the "
                                                  f"{stub.paychecks_left()} paychecks left fills it"
                                                  if rates and room else ""))
        kept = home / workspace.FOREIGN / f"{stub.paid.year if stub.paid else 0}-confirmed.json"
        filing = (json.loads(kept.read_text()).get("filing") or "joint") if kept.exists() else "joint"
        if args.rate is not None and (paychecks := stub.at_rate(args.rate, filing)) is None:
            print(f"  at {args.rate}%: not worked out; it takes the salary, the net pay, the federal taxable wages and "
                  f"a pre-tax 401(k) row, and the year's brackets for {filings.get(filing, filing)}")
        elif args.rate is not None:
            now, before = stub.net.current, stub.deferred["pretax"].current
            planned = (stub.salary.current * args.rate / 100).quantize(Decimal("0.01"), ROUND_HALF_UP)
            cost = next(((now - p.take_home) / (p.deferred - before) for p in paychecks if p.deferred != before), None)
            print(f"  at {args.rate}% pre-tax, withheld as {filings.get(filing, filing)}" +
                  (f": each dollar deferred is {cost * 100:.0f} cents of take-home" if cost else ""))
            for p in paychecks:
                print(f"    {p.paid:%b} {p.paid.day}: defers {money(p.deferred)}, takes home {money(p.take_home)} "
                      f"({p.take_home / now:.0%} of this paycheck's)" +
                      (f"; the {stub.paid.year} limit is reached" if p.deferred < planned else ""))
            print("  question: the take-home is worked out the way the percentage method withholds: the plan's cap on "
                  "the percentage, a bonus or a W-4's extra amount changes it")
        for c in stub.failed:
            print(f"  failed: {c.what}")
        for q in stub.questions:
            print(f"  question: {q.text}")
        saved_forms.save_one(out, doc, stub.to_json(args.rate, filing))
        written += 1
    print(f"wrote to {out}" if written else "no pay stubs found")
    return 1 if failed else 0


def cmd_itr(args: argparse.Namespace) -> int:
    """Read India's income tax returns (ITR-2) into <workspace>/forms: a sale of property in India, the interest
    India saw, and the tax India kept after the refund, for Form 8949 and Form 1116.

    The values go only to that folder, as itr-<assessment year>.json. What's printed is masked: which rows were
    found, the checks that failed and the questions.
    """
    from . import itr

    home = workspace.outside_git(workspace.home())
    terms = workspace.redact_terms()

    def masked(line: str) -> str:
        return redact.redact(line, terms).text.strip()

    out, written, failed = home / workspace.FORMS, 0, 0
    for doc in _documents(args):
        name = redact.redact(doc.name, terms, bare_years=True).text
        try:
            pages, _ = _unlocked(doc)
        except text.UnsupportedDocument as err:
            print(f"{name}: skipped, {err}")
            continue
        if not itr.is_return(pages):
            continue
        found = itr.read(doc.name, pages)
        failed += bool(found.failed)
        fy = found.financial_year
        print(f"{name}: {found.version or 'ITR'} for assessment year {found.year or '?'}"
              + (f" (India's year {fy[0]:%m/%Y} to {fy[1]:%m/%Y})" if fy else "")
              + f", {found.status or 'residential status not found'}, filed {masked(found.filed) or '?'}; "
              f"{len(found.checks) - len(found.failed)} of {len(found.checks)} checks pass, "
              f"{len(found.questions)} questions")
        print(f"  tax rows: {', '.join(k.replace('_', ' ') for k in found.tax) or 'none'}")
        print(f"  interest rows: {', '.join(found.interest) or 'none'}")
        for sale in found.sales:
            print(f"  sale: {sale.term}-term, acquired {masked(sale.acquired)}, sold {masked(sale.sold)}; rows: "
                  f"{', '.join(k.replace('_', ' ') for k in sale.amounts)}; {len(sale.improvements)} improvements"
                  + ("; an exemption" if sale.exemption and sale.exemption.amount else "")
                  + ("; gain found" if sale.gain else "; no gain row"))
        for c in found.failed:
            print(f"  failed: {c.what}" + (f" ({masked(c.quote)})" if c.quote else ""))
        for q in found.questions:
            print(f"  question: {q.text}" + (f" ({masked(q.quote)})" if q.quote else ""))
        out.mkdir(parents=True, exist_ok=True)
        # a list, like every file in forms/, which `rental` reads all of and picks its forms from by "form"
        (out / f"itr-{found.year or doc.stem}.json").write_text(json.dumps([found.to_json()], indent=2,
                                                                           default=str) + "\n")
        written += 1
    print(f"wrote to {out}" if written else "no Indian returns found")
    return 1 if failed else 0


def cmd_bank(args: argparse.Namespace) -> int:
    """Read foreign banks' statements of account into <workspace>/forms: each transaction, which rows are interest,
    a tax refund or TDS, for Schedule B, Form 1116, Form 8938 and the FBAR.

    The values go only to that folder, as bank-<last four digits>-<period start>.json. What's printed is masked: the
    period, how many rows of each kind, the checks that failed and the questions.

    A statement only a blurred picture of has arrived can be typed into a .csv (`account,`, `currency,` and
    `period,` lines, then `date,withdrawal,deposit,balance,description` and a row per transaction): its balances
    are checked the same way, and a mistyped one isn't saved.

    A bank's interest certificate on its deposits goes there too, as certificate-<first account's last four
    digits>-<the financial year's end>.json: each account's interest and the tax kept on it, which a term deposit's
    statements don't show. So does India's quarterly TDS certificate (Form 16A, or 131 from April 2026), as
    tds-<file name>.json: the quarter's payments, the tax deducted and the challans that paid it.
    """
    from . import certificate, statement, tds

    home = workspace.outside_git(workspace.home())
    terms = workspace.redact_terms()

    def masked(line: str) -> str:
        return redact.redact(line, terms).text.strip()

    out, written, failed = home / workspace.FORMS, 0, 0
    for doc in _documents(args):
        name = redact.redact(doc.name, terms, bare_years=True).text
        if doc.suffix.lower() == ".csv":  # a statement typed from a picture of it
            typed = doc.read_text(errors="replace")
            if statement.is_typed(typed):
                saved, wrong = _statements([statement.read_typed(doc.name, typed)], doc, name, out, masked,
                                           args.rows, typed=True)
                written, failed = written + saved, failed + wrong
            continue
        if doc.suffix.lower() not in text.PDF_SUFFIXES | text.IMAGE_SUFFIXES:  # a statement's picture, too
            continue
        try:
            pages, password = _unlocked(doc)
        except text.UnsupportedDocument as err:
            print(f"{name}: skipped, {err}")
            continue
        src = text.layer(doc, workspace.ocr_cache())
        every = {n: text.words(src, n, password) for n in range(1, len(pages) + 1)}
        if any(tds.is_certificate(page) for page in pages):  # India's quarterly TDS certificate
            quarter = tds.read(doc.name, pages, every)
            failed += bool(quarter.failed)
            print(f"{name}: TDS certificate (Form {quarter.number or '?'}), {quarter.quarter or '?'} of India's year, "
                  f"{quarter.start or '?'} to {quarter.end or '?'}; {len(quarter.payments)} payments, "
                  f"{len(quarter.challans)} challans; " + ("tax deducted" if quarter.deducted else "no tax deducted")
                  + f"; {len(quarter.checks) - len(quarter.failed)} of {len(quarter.checks)} checks pass")
            for c in quarter.failed:
                print(f"  failed: {c.what}" + (f" ({masked(c.quote)})" if c.quote else ""))
            for q in quarter.questions:
                print(f"  question: {q.text}")
            out.mkdir(parents=True, exist_ok=True)
            (out / f"tds-{doc.stem}.json").write_text(json.dumps(quarter.to_json(), indent=2, default=str) + "\n")
            written += 1
            continue
        if any(certificate.is_certificate(page) for page in pages):
            found = certificate.read(doc.name, pages, every)
            failed += bool(found.failed)
            print(f"{name}: interest certificate for the financial year ended {found.year_ended or '?'}; "
                  f"{len(found.deposits)} accounts; {len(found.checks) - len(found.failed)} of {len(found.checks)} "
                  "checks pass")
            for d in found.deposits:
                print(f"  account ending {masked(d.account)} ({masked(d.type) or '?'}): "
                      + ("tax deducted" if d.tax else "no tax deducted")
                      + (f", some under {masked(found.second_tax_label) or 'the second tax column'}"
                         if d.second_tax else ""))
            for c in found.failed:
                print(f"  failed: {c.what}" + (f" ({masked(c.quote)})" if c.quote else ""))
            for q in found.questions:
                print(f"  question: {q.text}")
            out.mkdir(parents=True, exist_ok=True)
            ended = "".join(reversed(found.year_ended.split("-"))) if found.year_ended else doc.stem
            first = found.deposits[0].account if found.deposits else "x"
            (out / f"certificate-{first}-{ended}.json").write_text(
                json.dumps(found.to_json(), indent=2, default=str) + "\n")
            written += 1
            continue
        if any(statement.is_consolidated(page) for page in pages):  # every account the customer holds there
            statements = statement.read_consolidated(doc.name, pages, every)
        elif tables := [n for n, page in enumerate(pages, 1) if statement.is_statement(page)]:
            statements = [statement.read(doc.name, pages, {n: every[n] for n in tables})]
        else:
            continue
        saved, wrong = _statements(statements, doc, name, out, masked, args.rows)
        written, failed = written + saved, failed + wrong
    print(f"wrote to {out}" if written else "no statements of account saved")
    return 1 if failed else 0


def _statements(statements: list, doc: Path, name: str, out: Path, masked, rows: bool,
                typed: bool = False) -> tuple[int, int]:
    """Print each statement of account read from `doc`, masked, and save it to `out`: how many were saved, and how
    many failed a check. A typed one that fails isn't saved: the mistyped line is fixed first."""
    written = failed = 0
    for found in statements:
        failed += bool(found.failed)
        kinds = {k: sum(r.kind == k for r in found.rows) for k in ("interest", "tax refund", "tds", "tds refund")}
        held = f", {found.operation.lower()}" if found.operation else ""
        term = f", opened {found.term['opened']}, matures {found.term['matures']}" if found.term else ""
        label = {"savings": "savings account"}.get(found.kind, found.kind or "account")
        print(f"{name}: {label} ending {masked(found.account) or '?'} in "
              f"{found.currency or '?'}{held}{term}, {found.start or '?'} to {found.end or '?'}; "
              f"{len(found.rows)} rows (" + ", ".join(f"{v} {k}" for k, v in kinds.items())
              + f"); {len(found.checks) - len(found.failed)} of {len(found.checks)} checks pass")
        if rows:
            for r in found.rows:
                print(f"  {r.on} {'deposit' if r.deposit else 'withdrawal'} {r.kind or '-'}: "
                      f"{masked(r.description)}")
        for c in found.failed:
            print(f"  failed: {c.what}" + (f" ({masked(c.quote)})" if c.quote else ""))
        for q in found.questions:
            print(f"  question: {q.text}")
        if not found.rows and found.failed:
            print("  not saved: an account with nothing read would count as one with no interest")
            continue
        if typed and found.failed:
            print("  not saved: fix the typed line the check names, then run this again")
            continue
        out.mkdir(parents=True, exist_ok=True)
        start = "".join(reversed(found.start.split("-"))) if found.start else doc.stem
        (out / f"bank-{found.account or 'x'}-{start}.json").write_text(
            json.dumps([found.to_json()], indent=2, default=str) + "\n")
        written += 1
    return written, failed


def cmd_rental(args: argparse.Namespace) -> int:
    """Put the rental's Schedule E (Part I) for a year together into <workspace>/schedule-e/<year>.json.

    It reads the answers to the preparer's questions and the insurance declarations among the documents given
    (default: <workspace>/<year>), skipping locked ones without asking the Keychain, and takes what `1098`, `prior`
    and `prior --project` saved: the property's 1098, the latest filed Schedule E and the depreciation rolled
    forward. What's printed is masked: where each line comes from, the checks and the questions.
    """
    from . import answers, policy, prior, schedule_e

    home = workspace.outside_git(workspace.home())
    terms = workspace.redact_terms()

    def masked(line: str) -> str:
        return redact.redact(line, terms).text.strip()

    year = args.year
    docs = text.documents([Path(p) if Path(p).exists() else home / p for p in args.paths] or [home / str(year)])
    found_answers, policies = [], []
    for doc in docs:
        try:
            pages, _ = _unlocked(doc, keychain=False)
        except text.UnsupportedDocument:
            continue  # a locked K-1 or statement: neither answers nor declarations are kept locked
        found_answers += answers.read(doc.name, pages)
        if doc.suffix.lower() in text.PDF_SUFFIXES:
            policies += policy.read(doc.name, pages)
    filed, same, schedules = [], [], []
    for path in sorted((home / workspace.CARRYFORWARDS).glob("*.json")):
        row = json.loads(path.read_text())
        if not isinstance(row, dict) or "file" not in row:  # a projection
            continue
        if (row.get("year") or year) < year:
            filed += [schedule_e.load(r) for r in row.get("rentals", [])]
            if row.get("assets") and row.get("year"):
                schedules.append(row)
        elif row.get("year") == year:
            same += [schedule_e.load(r) for r in row.get("rentals", [])]
    last = max(filed, key=lambda r: r.year or 0, default=None)
    forms = [f for path in sorted((home / workspace.FORMS).glob("*.json"))
             for rows in [json.loads(path.read_text())] for f in (rows if isinstance(rows, list) else [rows])]
    # the latest filed depreciation schedule, rolled forward from what `prior` saved: no return is opened again
    projected_path = home / workspace.CARRYFORWARDS / f"projected-{year}.json"
    projected = json.loads(projected_path.read_text()) if projected_path.exists() else None
    if schedules:
        latest = prior.saved_schedule(max(schedules, key=lambda r: r["year"]))
        if not (projected or {}).get("assets") or projected["assets"][0]["from"]["year"] < latest.year:
            projected = {"through": year, "projected": True, "assets": prior.project(latest, year)}
    out = home / workspace.SCHEDULE_E
    kept = out / f"{year}-confirmed.json"  # what was confirmed on earlier runs stays confirmed
    confirmed = json.loads(kept.read_text()) if kept.exists() else {}
    try:
        confirmed |= dict(map(schedule_e.confirmation, args.confirm))
    except ValueError as err:
        print(err, file=sys.stderr)
        return 2
    if args.confirm:
        out.mkdir(parents=True, exist_ok=True)
        kept.write_text(json.dumps(confirmed, indent=2) + "\n")
    rental = schedule_e.build(year, last=last, answers=found_answers, forms=forms, policies=policies,
                              projected=projected, confirmed=confirmed)
    print(f"{year} Schedule E for {masked(rental.address) or 'an unknown property'}"
          + (f", against {last.year}'s filed return" if last else "") + ":")
    for n, line in sorted(rental.lines.items()):
        print(f"  line {n} {schedule_e.LINES[n].lower()}: " + ("confirmed by you" if line.source == "confirmed" else
              f"{line.source}, {redact.redact(line.file, terms, bare_years=True).text} p{line.page}"))
    if confirmed:
        print("  confirmed: " + ", ".join(k.replace("_", " ") + (f" {'yes' if v else 'no'}" if isinstance(v, bool)
                                                                 else "") for k, v in confirmed.items()))
    if last:
        print(f"  {last.year}: lines {', '.join(map(str, sorted(last.lines)))}"
              + (f"; line 19: {', '.join(masked(o.what) for o in last.other)}" if last.other else ""))
    for c in rental.failed:
        print(f"  failed: {c.what}" + (f" ({masked(c.quote)})" if c.quote else ""))
    for q in rental.questions:
        print(f"  question: {q.text}" + (f" ({masked(q.quote)})" if q.quote else ""))
    rehearsal = [c for r in same if schedule_e.same_place(r.address, rental.address)
                 for c in schedule_e.against(rental, r)]
    if rehearsal:  # the year's own return is in hand: the build, rehearsed against it
        bad = [c for c in rehearsal if not c.ok]
        print(f"  against the filed {year} Schedule E: {len(rehearsal) - len(bad)} of {len(rehearsal)} lines match")
        for c in bad:
            print(f"  failed: {c.what}")
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{year}.json").write_text(json.dumps(rental.to_json(), indent=2) + "\n")
    print(f"wrote to {out / f'{year}.json'}")
    return 1 if rental.failed or any(not c.ok for c in rehearsal) else 0


def cmd_foreign(args: argparse.Namespace) -> int:
    """Put a year's foreign side together in dollars into <workspace>/foreign/<year>.json: a property sold abroad
    (Form 8949) and the tax kept there (Form 1116), from India's returns that `itr` saved; and each foreign account's
    interest (Schedule B), highest and December 31 balances (the FBAR and Form 8938), from the statements `bank`
    saved.

    Each amount is converted at its own day's rate (FRED's noon buying rate), fetched once into <workspace>/fx: the
    price at the sale's, the cost at the purchase's. What's printed is masked: what each amount is and the rate's
    source, the questions, and whether the dollar result is a gain or a loss.
    """
    from . import foreign, fx

    home = workspace.outside_git(workspace.home())
    terms = workspace.redact_terms()

    def masked(line: str) -> str:
        return redact.redact(line, terms).text.strip()

    year = args.year

    def saved(pattern: str) -> list[dict]:
        return [f for path in sorted((home / workspace.FORMS).glob(pattern))
                for rows in [json.loads(path.read_text())] for f in (rows if isinstance(rows, list) else [rows])]

    itrs, statements = saved("itr-*.json"), saved("bank-*.json")
    out = home / workspace.FOREIGN
    kept = out / f"{year}-confirmed.json"  # what was confirmed on earlier runs stays confirmed
    confirmed = json.loads(kept.read_text()) if kept.exists() else {}
    try:
        confirmed |= dict(map(foreign.confirmation, args.confirm))
    except ValueError as err:
        print(err, file=sys.stderr)
        return 2
    if args.confirm:
        out.mkdir(parents=True, exist_ok=True)
        kept.write_text(json.dumps(confirmed, indent=2) + "\n")
    carried = home / workspace.CARRYFORWARDS
    carryforwards = [json.loads(p.read_text()) for p in sorted(carried.glob("*.json"))
                     if not p.name.startswith("projected-")]
    found = foreign.build(year, itrs=itrs, rates=fx.Rates("INR", home / workspace.FX), confirmed=confirmed,
                          statements=statements, certificates=saved("certificate-*.json"),
                          quarters=saved("tds-*.json"), carryforwards=carryforwards)
    print(f"{year} foreign side: {len(found.sales)} sale(s), {len(found.taxes)} foreign tax(es), "
          f"{len(found.accounts)} account(s)"
          + ("" if itrs else "; no Indian return read yet (`taxtrace itr`)")
          + ("" if statements else "; no bank statement read yet (`taxtrace bank`)"))
    for sale in found.sales:
        source = redact.redact(sale.file, terms, bare_years=True).text
        print(f"  Form 8949: {sale.description}, {sale.term}-term, from {source}; a "
              f"{'gain' if sale.gain >= 0 else 'loss'} in dollars")
        for c in [sale.proceeds, sale.cost, *sale.improvements, *([sale.expenses] if sale.expenses else [])]:
            print(f"    {masked(c.what)}: p{c.page}, at {c.rate.source} of {masked(c.rate.day)}")
    for t in found.taxes:
        print(f"  Form 1116: {t.country}, {t.category} category, {t.kept.what} at {t.kept.rate.source} of "
              f"{masked(t.kept.rate.day)}")
    for n, a in enumerate(found.accounts, 1):
        parts = [f"{c.what} at {c.rate.source}" for c in (a.interest, a.highest, a.december_31) if c]
        holder = {"self": "yours", "spouse": "your spouse's", "joint": "both of yours"}.get(a.holder, "whose?")
        kind = {"savings": "a savings account ", "term deposit": "a term deposit "}.get(a.kind, "")
        print(f"  account {n}: {a.country}, {kind}ending {masked(a.account) or '?'} in {a.currency or '?'}, {holder}, "
              "covers "
              + (", ".join(c.replace("..", " to ") for c in a.covered) or "none of the year")
              + (f"; {'; '.join(parts)}" if parts else ""))
    for c in found.carryovers:  # the years it arose in, never the amount
        source = redact.redact(c.file, terms, bare_years=True).text
        print(f"  Form 1116 line 10{' (AMT)' if c.amt else ''}: {c.category} category's carryover from "
              f"{', '.join(map(str, sorted(c.years)))}, from {source}'s Schedule B")
    if found.tds:
        print(f"  TDS withheld in the year: {len(found.tds)} deduction(s), kept apart: with taxes accrued, Form 1116 "
              "takes India's return's tax for its year, which credits them")
    for c in found.withheld:
        print(f"  Schedule B: {c.what}, at {c.rate.source}")
    for line in found.reconciled:
        print(f"  {masked(line)}")
    for r in found.refunds:
        print(f"  {r.country}'s refund: " + (f"arrived {r.arrived}" if r.arrived else "not on a statement read")
              + (f", with interest on it (Schedule B) at {r.interest.rate.source}" if r.interest else ""))
    names = {"fbar": "your FBAR", "fbar_spouse": "your spouse's FBAR", "form_8938": "Form 8938"}
    for key, due in found.reporting.items():
        print(f"  {names[key]}: " + {True: "due", False: "not due", None: "not settled yet"}[due]
              + (" (an estimate at the latest day's rate: the year's rates come out after December 31)"
                 if found.estimated and due is not None else ""))
    if confirmed:
        print("  confirmed: " + ", ".join(masked(k.replace("_", " ")) for k in confirmed))
    for q in found.questions:
        print(f"  question: {q.text}")
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{year}.json").write_text(json.dumps(found.to_json(), indent=2, default=str) + "\n")
    print(f"wrote to {out / f'{year}.json'}")
    return 0


def cmd_qbi(args: argparse.Namespace) -> int:
    """A year's Form 8995 (the qualified business income deduction) into <workspace>/qbi/<year>.json, from the K-1s
    `k1` saved, the year's Schedule E (`rental`) and last year's filed Form 8995 (`prior`).

    What's printed is masked: each business and whether it's income or a loss, the lines worked out, how a year
    whose own return was filed compares with it, and the questions. The filing status for the threshold is the one
    `foreign --confirm filing=` kept.
    """
    from . import k1, qbi

    home = workspace.outside_git(workspace.home())
    terms = workspace.redact_terms()

    def masked(line: str) -> str:
        return redact.redact(line, terms).text.strip()

    def saved(folder: str) -> list[dict]:
        return [json.loads(p.read_text()) for p in sorted((home / folder).glob("*.json"))
                if not p.name.startswith("projected-") and not p.name.endswith("-confirmed.json")] \
            if (home / folder).exists() else []

    year = args.year
    out = home / workspace.QBI
    kept = out / f"{year}-confirmed.json"
    confirmed = json.loads(kept.read_text()) if kept.exists() else {}
    try:
        confirmed |= dict(map(qbi.confirmation, args.confirm))
    except ValueError as err:
        print(err, file=sys.stderr)
        return 2
    if args.confirm:
        out.mkdir(parents=True, exist_ok=True)
        kept.write_text(json.dumps(confirmed, indent=2) + "\n")
    rental_path = home / workspace.SCHEDULE_E / f"{year}.json"
    foreign_kept = home / workspace.FOREIGN / f"{year}-confirmed.json"
    filing = json.loads(foreign_kept.read_text()).get("filing", "") if foreign_kept.exists() else ""
    k1s = [row for rows in saved(workspace.K1) for row in (rows if isinstance(rows, list) else [rows])]
    ledger_path = home / workspace.PASSIVE / f"{year}.json"
    form = qbi.build(year, k1s=k1s, rental=json.loads(rental_path.read_text()) if rental_path.exists() else None,
                     returns=saved(workspace.CARRYFORWARDS), confirmed=confirmed, filing=filing,
                     worked_out=json.loads(ledger_path.read_text()).get("form_8582") if ledger_path.exists() else None,
                     forms=[row for rows in saved(workspace.FORMS)
                            for row in (rows if isinstance(rows, list) else [rows])])
    print(f"{year} Form 8995: {len(form.businesses)} businesses; lines {', '.join(map(str, sorted(form.lines)))}"
          + (f"; the simplified form if taxable income before the deduction is at most {form.threshold:,}"
             if form.threshold else "; the threshold needs the filing status (`foreign --confirm filing=`)"))
    for b in form.businesses:
        print(f"  {masked(b.name)}: {'income' if b.income >= 0 else 'a loss'} ({b.source})")
    print("  " + ("a loss carried to next year (line 16)" if form.lines.get(16) else "no loss carried on")
          + ("; no deduction (line 15 is zero)" if form.lines.get(15) == 0 else ""))
    bad = [c for c in form.checks if not c.ok]
    if form.checks:
        print(f"  against the filed {year} Form 8995: {len(form.checks) - len(bad)} of {len(form.checks)} match")
    for c in bad:  # built from line numbers and an EIN's last four digits, never amounts
        print(f"  failed: {c.what}")
    for q in form.questions:
        print(f"  question: {masked(q.text)}")
    if args.layout:  # each K-1's Section 199A statement rows: what each is and its sign, never its amount
        for face in qbi.faces(k1s, year):
            print(f"  {masked(face.get('partnership', '') or face['file'])} (EIN ending "
                  f"{qbi.last_four(face.get('ein', '')) or '?'}):")
            for s in face.get("statement", []):
                if s.get("business") or s.get("aggregate") or "199A" in s.get("section", ""):
                    sign = "+" if Decimal(s["amount"]) > 0 else "-" if Decimal(s["amount"]) < 0 else "0"
                    print(f"    {sign} [{k1.qbi_kind(s['description']) or 'other'}"
                          + (", aggregate" if s.get("aggregate") else "") + f"] {masked(s['description'])}"
                          + (f" / {masked(s['business'])}" if s.get("business") else ""))
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{year}.json").write_text(json.dumps(form.to_json(), indent=2, default=str) + "\n")
    print(f"wrote to {out / f'{year}.json'}")
    return 1 if bad else 0


def cmd_estimates(args: argparse.Namespace) -> int:
    """A year's estimated tax against the safe harbor, quarter by quarter, into <workspace>/estimates/<year>.json,
    from last year's filed return (`prior`) and what's confirmed: the year's withholding and estimated payments.

    What's printed is masked: which quarters are met or short, and what makes up a shortfall (more withholding
    before the year ends, which counts toward every quarter, or a January payment, which counts toward the last
    only). The amounts are in the file. The filing status is the one `foreign --confirm filing=` kept.
    """
    from . import estimates

    home = workspace.outside_git(workspace.home())
    terms = workspace.redact_terms()

    def masked(line: str) -> str:
        return redact.redact(line, terms).text.strip()

    year = args.year
    out = home / workspace.ESTIMATES
    kept = out / f"{year}-confirmed.json"
    confirmed = json.loads(kept.read_text()) if kept.exists() else {}
    try:
        confirmed |= dict(map(estimates.confirmation, args.confirm))
    except ValueError as err:
        print(err, file=sys.stderr)
        return 2
    if args.confirm:
        out.mkdir(parents=True, exist_ok=True)
        kept.write_text(json.dumps(confirmed, indent=2) + "\n")
    folder = home / workspace.CARRYFORWARDS
    returns = [json.loads(p.read_text()) for p in sorted(folder.glob("*.json"))
               if not p.name.startswith("projected-")] if folder.exists() else []
    foreign_kept = home / workspace.FOREIGN / f"{year}-confirmed.json"
    filing = json.loads(foreign_kept.read_text()).get("filing", "") if foreign_kept.exists() else ""
    plan = estimates.build(year, returns=returns, confirmed=confirmed, filing=filing,
                           stub=estimates.latest_stub(_forms(home), year))
    print(f"{year} estimated tax: "
          + (f"the safe harbor is {plan.rate:.0%} of {year - 1}'s tax" if plan.rate else "no safe harbor yet")
          + (f"; {len(plan.payments)} estimated payments" if plan.rate else "")
          + (f"; an overpayment applied from {year - 1}" if plan.applied else ""))
    if plan.withholding_from:
        print(f"  withholding: {plan.withholding_from}")
    for k, q in enumerate(plan.quarters, 1):
        print(f"  quarter {k}, due {q.due:%b} {q.due.day}, {q.due.year}: "
              + (f"short {masked(f'{q.short:,.2f}')}" if q.short else "met"))
    if plan.short:
        print(f"  more withholding before December 31 of {masked(f'{plan.more_withholding:,.2f}')} meets every quarter"
              + (f"; a January payment of {masked(f'{plan.january:,.2f}')} meets quarter 4 only" if plan.january
                 else ""))
    elif plan.quarters:
        print(f"  the withholding could fall by {masked(f'{plan.margin:,.2f}')} and still meet every quarter")
    if plan.deferral_cut is not None and plan.quarters:
        fits = plan.deferral_cut <= plan.margin
        print(f"  filling the 401(k)'s room withholds about {masked(f'{plan.deferral_cut:,.2f}')} less: every "
              + ("quarter is still met" if fits else
                 f"quarter isn't met; {masked(f'{plan.deferral_cut - plan.margin:,.2f}')} more withheld (a W-4 "
                 "extra amount) makes it up"))
    bad = [c for c in plan.checks if not c.ok]
    for c in bad:
        print(f"  failed: {c.what}")
    for q in plan.questions:  # built from the year and the rule's own figures, never an amount read
        print(f"  question: {q.text}")
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{year}.json").write_text(json.dumps(estimates.to_json(plan), indent=2) + "\n")
    print(f"wrote to {out / f'{year}.json'}")
    return 1 if bad else 0


def _forms(home: Path) -> list[dict]:
    """Every form `1098`, `1099`, `paystub` and the rest saved, one row each."""
    folder = home / workspace.FORMS
    return [row for p in sorted(folder.glob("*.json")) for rows in [json.loads(p.read_text())]
            for row in (rows if isinstance(rows, list) else [rows])] if folder.exists() else []


def cmd_ira(args: argparse.Namespace) -> int:
    """How much of a year's traditional IRA contribution each of you can deduct, and what a Roth IRA takes, at the
    year's income: the latest pay stub's wages projected to December 31 (as they are, and with the 401(k)'s room
    filled) and last year's other income (`prior`). Written to <workspace>/ira/<year>.json.

    What's printed: each case's deduction for the spouse with the 401(k) and the one without, and the Roth IRA's
    limit (figures of the IRS's ranges, not of the documents), and where the income falls against each range, its
    amount masked.
    """
    from . import estimates, ira

    home = workspace.outside_git(workspace.home())
    terms = workspace.redact_terms()

    def masked(line: str) -> str:
        return redact.redact(line, terms).text.strip()

    year = args.year
    out = home / workspace.IRA
    kept = out / f"{year}-confirmed.json"
    confirmed = json.loads(kept.read_text()) if kept.exists() else {}
    try:
        confirmed |= dict(map(ira.confirmation, args.confirm))
    except ValueError as err:
        print(err, file=sys.stderr)
        return 2
    if args.confirm:
        out.mkdir(parents=True, exist_ok=True)
        kept.write_text(json.dumps(confirmed, indent=2) + "\n")
    folder = home / workspace.CARRYFORWARDS
    returns = [json.loads(p.read_text()) for p in sorted(folder.glob("*.json"))
               if not p.name.startswith("projected-")] if folder.exists() else []
    outlook = ira.build(year, stub=estimates.latest_stub(_forms(home), year), returns=returns, confirmed=confirmed)
    print(f"{year} IRAs: up to {outlook.limit:,} each" if outlook.limit else f"{year} IRAs: no limit known")
    if outlook.other_from:
        print(f"  income: the pay stub's wages to December 31, and {outlook.other_from}")
    for c in outlook.cases:
        where = ("under" if c.magi <= ira.SPOUSE_COVERED[year][0] else "over"
                 if c.magi >= ira.SPOUSE_COVERED[year][1] else "inside")
        print(f"  {c.name}: income {masked(f'{c.magi:,.0f}')}, {where} the "
              f"{ira.SPOUSE_COVERED[year][0]:,}-{ira.SPOUSE_COVERED[year][1]:,} range; deductible: "
              f"{c.other_spouse:,} for the spouse without a 401(k), {c.covered_spouse:,} for the one with it; "
              f"Roth IRA: {c.roth:,} each")
    for q in outlook.questions:  # built from the year and the rule's own figures, never an amount read
        print(f"  question: {q.text}")
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{year}.json").write_text(json.dumps(ira.to_json(outlook), indent=2) + "\n")
    print(f"wrote to {out / f'{year}.json'}")
    return 0


def _returns(home: Path) -> list[dict]:
    """The filed returns `prior` saved, its projections left out."""
    folder = home / workspace.CARRYFORWARDS
    return [json.loads(p.read_text()) for p in sorted(folder.glob("*.json"))
            if not p.name.startswith("projected-")] if folder.exists() else []


def _filing(home: Path, year: int) -> str:
    """The filing status `foreign --confirm filing=` kept; "" when none was."""
    kept = home / workspace.FOREIGN / f"{year}-confirmed.json"
    return json.loads(kept.read_text()).get("filing", "") if kept.exists() else ""


def cmd_jobchange(args: argparse.Namespace) -> int:
    """What a change of job does to a year's return: the year as the latest pay stub projects it, against leaving on
    one day and starting elsewhere on another. Written to <workspace>/jobchange/<year>.json.

    It follows the 401(k)'s one limit across both plans, Social Security withheld twice and credited back, a 401(k)
    loan coming due, and how the withholding stands against the tax and the safe harbor. Leaving after December 31
    changes nothing this year, and it says so.

    What's printed is masked, with which way each thing moves; --show prints the amounts, only to a terminal (your
    own, not a session that reads the output), and the page shows them too.
    """
    from . import estimates, jobchange

    if args.show and not sys.stdout.isatty():
        print("--show prints the amounts only to a terminal: run it in your own")
        return 2
    home = workspace.outside_git(workspace.home())
    terms = workspace.redact_terms()

    def money(value: Decimal) -> str:
        return f"{value:,.2f}" if args.show else redact.redact(f"{value:,.2f}", terms).text.strip()

    year, out = args.year, home / workspace.JOBCHANGE
    kept = out / f"{year}-confirmed.json"
    confirmed = json.loads(kept.read_text()) if kept.exists() else {}
    try:
        confirmed |= dict(map(jobchange.confirmation, args.confirm))
    except ValueError as err:
        print(err, file=sys.stderr)
        return 2
    if args.confirm:
        out.mkdir(parents=True, exist_ok=True)
        kept.write_text(json.dumps(confirmed, indent=2) + "\n")
    change = jobchange.build(year, stub=estimates.latest_stub(_forms(home), year), returns=_returns(home),
                             confirmed=confirmed, filing=_filing(home, year))
    print(f"{year} with a change of job:" if change.cases else f"{year} with a change of job: not worked out")
    for c in change.cases:
        print(f"  {c.name}: {c.paychecks} paychecks left at this job; wages {money(c.wages)}, withheld "
              f"{money(c.withheld)}; 401(k) room left {money(c.room)}"
              + (f"; Social Security back on the return {money(c.social_security_back)}" if c.social_security_back
                 else "")
              + (f"; a loan coming due costs {money(c.loan_cost)}" if c.loan_cost else ""))
        if c.balance is not None:
            print(f"    roughly {'owed with the return' if c.balance > 0 else 'refunded'}: {money(abs(c.balance))}; "
                  + (f"quarters short of the safe harbor: {', '.join(map(str, c.quarters_short))}"
                     if c.quarters_short else "no quarter is short of the safe harbor"))
        if c.over_limit:
            print("    the old plan's deferrals already fill the year's limit: stop the new plan's until January")
    if len(change.cases) == 2 and None not in (change.cases[0].balance, change.cases[1].balance):
        more = change.cases[1].balance - change.cases[0].balance
        print(f"  the change {'adds' if more > 0 else 'takes'} {money(abs(more))} "
              f"{'to' if more > 0 else 'from'} what's owed with the return")
    for q in change.questions:  # built from the year and the rule's own figures, never an amount read
        print(f"  question: {q.text}")
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{year}.json").write_text(json.dumps(jobchange.to_json(change), indent=2) + "\n")
    print(f"wrote to {out / f'{year}.json'}")
    return 0


def cmd_moves(args: argparse.Namespace) -> int:
    """A year's tax-saving moves, ranked by the dollars each saves, with its deadline, into
    <workspace>/moves/<year>.json: the 401(k)'s room, stock losses (`sales`), the IRAs (`ira`), the rental's property
    tax, cash gifts, and what `jobchange` found.

    What's printed is the order and the deadlines, the amounts masked; --show prints the amounts, only to a terminal
    (your own, not a session that reads the output), and the page shows them too.
    """
    from . import education, estimates, moves

    if args.show and not sys.stdout.isatty():
        print("--show prints the amounts only to a terminal: run it in your own")
        return 2
    home = workspace.outside_git(workspace.home())
    terms = workspace.redact_terms()

    def money(value: Decimal) -> str:
        return f"{value:,.2f}" if args.show else redact.redact(f"{value:,.2f}", terms).text.strip()

    def saved(folder: str) -> dict | None:
        path = home / folder / f"{args.year}.json"
        return json.loads(path.read_text()) if path.exists() else None

    year, out = args.year, home / workspace.MOVES
    kept = out / f"{year}-confirmed.json"
    confirmed = json.loads(kept.read_text()) if kept.exists() else {}
    try:
        confirmed |= dict(map(moves.confirmation, args.confirm))
    except ValueError as err:
        print(err, file=sys.stderr)
        return 2
    if args.confirm:
        out.mkdir(parents=True, exist_ok=True)
        kept.write_text(json.dumps(confirmed, indent=2) + "\n")
    plan = moves.build(year, stub=estimates.latest_stub(_forms(home), year), returns=_returns(home),
                       confirmed=confirmed, filing=_filing(home, year), sales=saved(workspace.SALES),
                       jobchange=saved(workspace.JOBCHANGE),
                       tuition=bool(education.year_forms(_forms(home), year)))
    print(f"{year} tax-saving moves, {money(plan.open_saving)} still open:")
    for n, m in enumerate(plan.moves, 1):
        print(f"  {n}. {m.name}{' (done)' if m.done else ''}: saves {money(m.saving)}, by {m.by:%b} {m.by.day}, "
              f"{m.by.year}: {m.action}")
    for item in plan.at_the_return:
        print(f"  at the return: {item}")
    for q in plan.questions:  # the rule's own words, never an amount read
        print(f"  question: {q.text}")
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{year}.json").write_text(json.dumps(moves.to_json(plan), indent=2) + "\n")
    print(f"wrote to {out / f'{year}.json'}")
    return 0


def cmd_cash(args: argparse.Namespace) -> int:
    """Cash on hand: the newest snapshot of the cash in each account, and the set-asides (a tax bill, a reserve)
    against it. Written to <workspace>/cash/.

    `--set LAST4=AMOUNT` records an account's cash (repeat it for each account; `--label`, `--kind` and `--date`
    apply to every `--set` in the run). Only the last 4 characters of an account number are kept: a longer one is
    refused. `--bucket NAME=TARGET[:SETASIDE]` records a set-aside and how much of it is already put by. Taxable cash
    less the targets is what's free; retirement cash is listed, not counted. What's printed is masked: the amounts
    are on the Budget tab of `taxtrace ui`.
    """
    from . import cash

    home = workspace.outside_git(workspace.home())
    terms = workspace.redact_terms()

    def masked(line: str) -> str:
        return redact.redact(line, terms).text.strip()

    def money(value: Decimal) -> str:
        return masked(f"{value:,.2f}")

    try:
        on = date.fromisoformat(args.date) if args.date else date.today()
        accounts = [cash.account(s, args.label, args.kind) for s in args.set]
        buckets = [cash.bucket(s) for s in args.bucket]
    except ValueError as err:
        print(err, file=sys.stderr)
        return 2
    if accounts:
        cash.save_accounts(home, on, accounts)
        print(f"kept {len(accounts)} account(s) for {on:%b} {on.day}, {on.year}: "
              + ", ".join(f"...{a.last4}" for a in accounts))
    if buckets:
        cash.save_buckets(home, buckets)
        print(f"kept {len(buckets)} set-aside(s): " + ", ".join(masked(b.name) for b in buckets))
    snap = cash.newest(cash.load_snapshots(home))
    if snap is None:
        print("no cash recorded yet: taxtrace cash --set LAST4=AMOUNT")
        return 0
    found = cash.summary(snap, cash.load_buckets(home), date.today())
    print(f"cash on hand as of {snap.on:%b} {snap.on.day}, {snap.on.year} ({found['age_days']} day(s) old)")
    for a in snap.accounts:
        print(f"  ...{a.last4} {a.kind}: {money(a.amount)}" + (f"  {masked(a.label)}" if a.label else ""))
    print(f"  taxable {money(Decimal(str(found['taxable'])))}, retirement (not spendable) "
          f"{money(Decimal(str(found['retirement'])))}")
    for b in cash.load_buckets(home):
        print(f"  set aside for {masked(b.name)}: {money(b.set_aside)} of {money(b.target)}")
    print(f"  free after the set-asides: {money(Decimal(str(found['free'])))}")
    return 0


def cmd_sales(args: argparse.Namespace) -> int:
    """A year's stock sales: Schedule D's totals from the 1099-Bs (`1099`) or what's confirmed until they come, each
    sale at a loss's wash sale window against the trade histories given, and how much more loss the year can use.
    Written to <workspace>/sales/<year>.json.

    Give each account's exported trade history (a CSV), IRAs and your spouse's too: a purchase in any of them can undo
    a loss. What's printed is masked: symbols and amounts are in the file. Dates and whether a window is running show.

    Give each account's broker-exported Realized Gain/Loss CSV too (one file per account and term, found by its
    header), or the one all-accounts file: their sums stand in for realized_short and realized_long, and each sale at
    a loss gets its window. The room for more loss counts only the accounts read, until `--confirm
    accounts_complete=yes` says there are no others.

    Nothing is written when a file given isn't understood, or when the saved year holds accounts' realized files this
    run didn't get (`--replace` writes it anyway).
    """
    from . import broker_realized, sales

    home = workspace.outside_git(workspace.home())
    terms = workspace.redact_terms()

    def money(value: Decimal) -> str:
        return redact.redact(f"{value:,.2f}", terms).text.strip()

    year, out = args.year, home / workspace.SALES
    kept = out / f"{year}-confirmed.json"
    confirmed = json.loads(kept.read_text()) if kept.exists() else {}
    try:
        confirmed |= dict(map(sales.confirmation, args.confirm))
    except ValueError as err:
        print(err, file=sys.stderr)
        return 2
    if args.confirm:
        out.mkdir(parents=True, exist_ok=True)
        kept.write_text(json.dumps(confirmed, indent=2) + "\n")
    trades, realized, unread = [], [], []
    for path in map(Path, args.paths):
        content = path.read_text(errors="replace")
        if found := broker_realized.read_all(path.name, content):
            realized += found
        elif found_trades := sales.read_trades(content):
            trades += found_trades
        else:
            unread.append(path)
    if unread:  # a file given but not understood: writing now would replace a fuller saved year with a thinner one
        for path in unread:
            print(f"{re.sub(r'[0-9]', '#', path.name)}: not a realized gain and loss export or a trade history; "
                  f"its first line: {broker_realized.first_line(path.read_text(errors='replace'))}", file=sys.stderr)
        print(f"nothing written: {out / f'{year}.json'} is left as it was", file=sys.stderr)
        return 2
    totals = sales.build(year, forms=_forms(home), returns=_returns(home), trades=trades, confirmed=confirmed,
                         filing=_filing(home, year), realized=realized)
    saved = out / f"{year}.json"
    before = {a["account"] for a in json.loads(saved.read_text()).get("accounts_read", [])} if saved.exists() else set()
    if (missing := before - totals.accounts.keys()) and not args.replace:
        print(f"the saved {year} has realized files read for " + ", ".join(f"...{a}" for a in sorted(missing))
              + " that this run didn't get: give them again (or --replace to drop them). "
              f"Nothing written: {saved} is left as it was", file=sys.stderr)
        return 2
    print(f"{year} stock sales, from " + ("the 1099-Bs" if totals.from_forms else
                                          "the realized gain and loss files" if realized else "what's confirmed")
          + f": {'a net loss' if totals.net < 0 else 'a net gain'} of {money(abs(totals.net))}")
    print(f"  {len(totals.accounts)} account(s) read" + (": " + ", ".join(f"...{a}" for a in sorted(totals.accounts))
                                                      if totals.accounts else ""))
    for a, v in sorted(totals.accounts.items()):
        print(f"    ...{a}: short-term {money(v['short'])}, long-term {money(v['long'])}")
    if totals.carries_on:
        print(f"  past the year's limit: {money(totals.carries_on)} carries to {year + 1}")
    if not totals.room:
        print("  no more loss helps this year")
    elif totals.accounts_complete:
        print(f"  room for {money(totals.room)} more net loss this year, against other income")
    else:
        print(f"  room for {money(totals.room)} more net loss, counting only the {len(totals.accounts)} account(s) "
              "read: not settled until every taxable account is")
    for w in totals.windows:
        state = "running" if w.open else "over"
        print(f"  a sale at a loss on {w.sold:%b} {w.sold.day}: window runs to {w.until:%b} {w.until.day}, "
              f"{w.until.year}, {state}"
              + ("; bought inside it in a retirement account, so the loss is gone for good" if w.lost_for_good else
                 "; bought inside it, so the loss moves to the new shares" if w.bought else ""))
    for q in totals.questions:  # the rule's own words, never an amount read
        print(f"  question: {q.text}")
    out.mkdir(parents=True, exist_ok=True)
    saved.write_text(json.dumps(sales.to_json(totals), indent=2) + "\n")
    print(f"wrote to {saved}")
    return 0


def cmd_vul(args: argparse.Namespace) -> int:
    """What a variable universal life policy costs you, from its annual statement: the surrender charge as a share
    of the contract fund, the cash value against the payments made, the premium against the insurance amount, what
    the no-lapse guarantees need, and the fund's return. From an in-force illustration: today's cash value against
    the premiums paid, the surrender charge year by year, and under each illustrated return when the policy lapses,
    how long the no-lapse guarantee holds and how fast the cash value grows.

    What's printed is shares and multiples of the statement's own figures, never the figures: the decision (keep it,
    pay only the minimum, exchange it, surrender it) turns on how they compare. Dates show as they are.
    """
    from . import vul

    terms = workspace.redact_terms()
    status = 0
    for doc in map(Path, args.paths):
        name = redact.redact(doc.name, terms, bare_years=True).text
        try:
            pages = _open(doc)
        except text.Locked as err:
            print(f"{name}: {err}", file=sys.stderr)
            status = 1
            continue
        if statement := vul.read(doc.name, pages):
            lines = vul.shares(statement)
        elif illustration := vul.read_illustration(doc.name, pages):
            lines = vul.illustration_shares(illustration)
        else:
            print(f"{name}: no variable universal life statement or in-force illustration found", file=sys.stderr)
            status = 1
            continue
        print(f"{name}:")
        for line in lines:
            print(f"  {line}")
    return status


def cmd_todo(args: argparse.Namespace) -> int:
    """The open items in <workspace>/todo.md by due date, undated last, each with its section. With `--due`, only the
    overdue ones and those due in the next DAYS days (7 if none is given). The page shows the same list.

    The file is `## Section` headings over `- [ ] text` items, a leading bold date (**Wed 10/28**) as the due date,
    indented `  - text` notes and indented `  - [ ] text` sub-tasks.
    """
    from . import todo

    workspace.outside_git(workspace.home())
    on = todo.today()
    items = todo.load(on)
    if items is None:
        print(f"no {workspace.TODO} in {workspace.home()}; create one with `## Section` headings and "
              "`- [ ] text` items", file=sys.stderr)
        return 1
    shown = todo.ordered(items) if args.due is None else todo.due_within(items, on, args.due)
    for item in shown:
        print(todo.row(item))
    if not shown:
        print("nothing open" if args.due is None else f"nothing due in the next {args.due} days")
    return 0


def cmd_budget(args: argparse.Namespace) -> int:
    """The household budget against what was spent, in <workspace>/budget/ (never read as documents): `init` writes
    a made-up sample to try, `import` reads a month's bank or card export (CSV) or pipe-separated transactions,
    `rules` lists payee rules, adds one or lists the payees no rule matches, `basis` shows or sets how a line's budget
    was set (the method and the past payments it came from), `check` lists where a spreadsheet's copy of the budget
    (CSV exports, mapped in sheet-map.toml) disagrees with the budget file, and `status` shows each line's budget,
    spent, remaining, % used and pace, for a month or the year to date. Raw exports are copied to a folder on this
    computer only (TAXTRACE_BUDGET_PRIVATE), never the workspace. The page's Budget tab shows the same.
    """
    from . import budget, budget_demo, budget_import

    home = workspace.outside_git(workspace.home())
    folder = workspace.outside_git(Path(args.dir).expanduser() if args.dir else home / workspace.BUDGET)
    try:
        if args.action == "init":
            sample = folder / "sample" if not args.dir else folder
            written = budget_demo.write_sample(sample, args.year or date.today().year, force=args.force)
            for path in written:
                print(f"wrote {path}")
            print(f"A made-up household to try: taxtrace budget status --dir '{sample}'. Copy its budget-*.toml "
                  f"and rules.toml to {home / workspace.BUDGET} and make them yours.")
            return 0
        plan = budget.load_plan(folder)
        if plan is None:
            print(f"no budget-<year>.toml in {folder}: `taxtrace budget init` writes a made-up one to copy",
                  file=sys.stderr)
            return 2 if args.action == "check" else 1
        if args.action == "check":
            return _budget_check(args, folder, plan)
        rules = budget.load_rules(folder, plan)
        if args.action == "import":
            private = budget_import.check_private(budget_import.private_home(), home)
            report = budget_import.import_file(Path(args.file).expanduser(), args.month, folder, plan, rules,
                                               source=args.source, trial=args.trial, sign=args.sign,
                                               keep_to=None if args.no_keep else private)
            print("\n".join(report.lines()))
            print(f"wrote {report.path}" + (f"; the file is kept in {report.kept.parent}" if report.kept else ""))
            return 0
        if args.action == "rules":
            return _budget_rules(args, folder, plan, rules)
        if args.action == "basis":
            return _budget_basis(args, folder, plan)
        return _budget_status(args, folder, plan, rules, budget.load_actuals(folder))
    except budget.BudgetError as err:
        print(f"taxtrace budget: {err}", file=sys.stderr)
        return 2


def _budget_check(args: argparse.Namespace, folder: Path, plan) -> int:
    """`budget check`: the budget file against CSV exports of the spreadsheet's tabs, as sheet-map.toml maps them.
    Reads only; 0 when they agree, 1 when they differ (2 when the map or an export can't be read)."""
    from . import budget, budget_sheet

    try:
        tolerance = budget.amount(args.tolerance, "--tolerance") if args.tolerance is not None else None
    except budget.BudgetError:
        raise budget.BudgetError(f"--tolerance is an amount, such as 0.50, not {args.tolerance!r}") from None
    result = budget_sheet.run(folder, plan, Path(args.map).expanduser() if args.map else None,
                              tuple(Path(s).expanduser() for s in args.sheet or ()), tolerance)
    print("\n".join(budget_sheet.lines(result)))
    return 0 if result.in_sync else 1


def _budget_basis(args: argparse.Namespace, folder: Path, plan) -> int:
    """`budget basis`: which lines have a recorded basis; one line's basis; or set it (what's given replaces what
    was there). The Budget tab's info icon shows it."""
    from . import budget, budget_basis

    if not args.line:
        for item in plan.basis_targets():
            name = item.name
            print(f"  {name[:40]:<42}" + (f"{len(item.basis.items)} past payments, {item.basis.method or 'no method'}"
                                          if item.basis else "no basis recorded yet"))
        return 0
    found = plan.find(args.line) or plan.property(args.line)
    if found is None:
        raise budget.BudgetError(f"{args.line!r} isn't a line, sub-line, property or fund in the budget")
    given = [args.method, args.period, args.note, args.amount_per_month, args.items_from]
    if args.clear or any(v is not None for v in given):
        items = budget_basis.items_from(Path(args.items_from).expanduser()) if args.items_from else None
        budget_basis.set_basis(folder, found.name, method=args.method, period=args.period, note=args.note,
                               amount_per_month=args.amount_per_month, items=items, clear=args.clear)
        plan = budget.load_plan(folder)
        found = plan.find(found.name) or plan.property(found.name)
        print(f"wrote {budget.plan_path(folder)}")
    print("\n".join(budget_basis.describe(found.name, found.basis, getattr(found, "monthly", None))))
    return 0


def _budget_rules(args: argparse.Namespace, folder: Path, plan, rules) -> int:
    from . import budget, budget_import

    if args.add:
        rule = budget.parse_rule_text(args.add)
        if rule.line is not None:
            found = plan.find(rule.line)
            if found is None:
                raise budget.BudgetError(f"{rule.line!r} isn't a line or fund in the budget")
            rule = budget.Rule(rule.words, found.name, rule.exclude, rule.one_off)
        with (folder / budget.RULES_FILE).open("a", encoding="utf-8") as f:
            f.write(budget.rule_toml(rule))
        months = budget_import.refresh(folder, plan, budget.load_rules(folder, plan))
        print(f"added: {rule.describe()}\n{months} months re-sorted with it")
        return 0
    if args.unmatched:
        found = budget_import.unmatched_payees(folder, plan, rules, args.month)
        for payee, n in found:
            print(f"  {payee} ({n} row{'s' if n > 1 else ''})")
        print(f"{len(found)} payees match no rule" if found else "every payee matches a rule")
        return 0
    for n, rule in enumerate(rules, 1):
        print(f"  {n}. {rule.describe()}")
    print(f"{len(rules)} rules in {folder / budget.RULES_FILE}" if rules else
          "no rules yet: add one with taxtrace budget rules --add \"payee words -> line\"")
    return 0


def _budget_status(args: argparse.Namespace, folder: Path, plan, rules, actuals) -> int:
    from . import budget, budget_sheet

    if args.month and args.month != "ytd":
        budget.month_key(args.month)
    s = budget.status(plan, rules, actuals, args.month or None)
    ytd = s["view"] == "ytd"

    def num(v) -> str:
        return "—" if v is None else f"{v:,.2f}"

    def pct(v) -> str:
        return "—" if v is None else f"{v:.0f}%"
    print(f"Budget {s['label']}" + (f" ({s['elapsed']:g} months)" if ytd else ""))
    if not s["rows"]:
        print("  nothing imported for it yet: taxtrace budget import <file> --month YYYY-MM")
    print(f"  {'line':<34}{'budget':>12}{'spent':>12}{'remaining':>12}{'used':>7}{'pace':>7}"
          + (f"{'avg/month':>12}" if ytd else ""))
    for x in sorted(s["lines"], key=lambda x: not x["over"]):
        print(f"  {x['name'][:33]:<34}{num(x['budget']):>12}{num(x['spent']):>12}{num(x['remaining']):>12}"
              f"{pct(x['pct']):>7}{pct(x['pace']):>7}" + (f"{num(x['avg']):>12}" if ytd else "")
              + (" CAP" if x["cap"] else "") + (" OVER" if x["over"] else " near" if x["near"] else ""))
    t = s["totals"]
    print(f"  {'Total':<34}{num(t['budget']):>12}{num(t['spent']):>12}{num(t['remaining']):>12}{pct(t['pct']):>7}"
          f"{pct(t['pace']):>7}" + (f"{num(t['avg']):>12}" if ytd else ""))
    if s["funds"]:
        print(f"  {'sinking fund':<34}{'transfers':>12}{'spent':>12}{'balance':>12}{'target':>12}")
        for f in s["funds"]:
            print(f"  {f['name'][:33]:<34}{num(f['transfers']):>12}{num(f['spent']):>12}{num(f['balance']):>12}"
                  f"{num(f['target']):>12}")
    for p in s["properties"]:  # a rental property: apart from the household's lines and totals above
        pt = p["totals"]
        print(f"  {p['name'][:33] + ' (rental)':<34}{'budget':>12}{'actual':>12}")
        for x in (*p["income"], *p["costs"]):
            print(f"    {('in: ' if x['kind'] == 'income' else 'cost: ') + x['name'][:27]:<32}{num(x['budget']):>12}"
                  f"{num(x['spent']):>12}" + (f"  funded by {x['funded_by']}" if x["funded_by"] else ""))
        print(f"    {'net':<32}{num(pt['net_budget']):>12}{num(pt['net']):>12}"
              f"   {num(pt['monthly_net'])} a month, {num(pt['yearly_net'])} a year")
    o = s["other"]
    print(f"{t['over']} lines over budget, {t['near']} near ({s['near']}% used or more)")
    print(f"{o['pending']['count']} pending rows counted, {o['refunds']['count']} refunds "
          f"({'netted' if s['refunds'] == 'net' else 'left out'}), {o['one_off']['count']} one-off, "
          f"{o['excluded']['count']} left out as transfers or income, {o['unmatched']['count']} rows from "
          f"{o['unmatched']['payees']} payees match no rule")
    if (folder / budget_sheet.MAP_FILE).is_file():  # a spreadsheet copy is mapped: say whether it still agrees
        s = budget_sheet.summary(folder, plan)
        print({"in_sync": "Sheet check: in sync",
               "differs": f"Sheet check: {budget_sheet.count_text(s.get('count', 0))}, run taxtrace budget check"}.get(
            s["state"], "Sheet check: unavailable, run taxtrace budget check"))
    return 0


def cmd_fbar(args: argparse.Namespace) -> int:
    """Each spouse's FBAR (FinCEN Form 114) for a year, item by item, into <workspace>/foreign/fbar-<year>.txt (a
    checklist to type into the BSA e-filing form) and fbar-<year>.json, from what `foreign` saved for the year.

    The bank's name and address and whether an account is held jointly come from the statements and from
    `foreign --confirm`. What's printed is masked: each filer's parts and accounts, whether each value is known or
    an estimate, and what's still to settle.
    """
    from . import fbar

    home = workspace.outside_git(workspace.home())
    terms = workspace.redact_terms()

    def masked(line: str) -> str:
        return redact.redact(line, terms).text.strip()

    out = home / workspace.FOREIGN
    saved = out / f"{args.year}.json"
    if not saved.exists():
        print(f"no foreign side for {args.year} yet: run `taxtrace foreign --year {args.year}` first", file=sys.stderr)
        return 1
    kept = out / f"{args.year}-confirmed.json"
    confirmed = json.loads(kept.read_text()) if kept.exists() else {}
    statements = [s for path in sorted((home / workspace.FORMS).glob("bank-*.json"))
                  for s in json.loads(path.read_text())]
    found = fbar.build(args.year, json.loads(saved.read_text()), statements, confirmed)
    print(f"{args.year} FBAR:")
    for whose, items in found.filers.items():
        due = {True: "due", False: "not due", None: "not settled yet"}[found.due.get(whose)]
        print(f"  {'your' if whose == 'self' else 'your spouse’s'} FBAR, {due}: {len(items)} account(s)")
        for item in items:
            print(f"    Part {item.part or '?'}, account ending {masked(item.account)}: "
                  + ("maximum value " + ("an estimate" if item.estimate else "known") if item.maximum is not None
                     else "no maximum value yet")
                  + ("; bank named" if item.bank else "; bank to name"))
    for q in found.questions:  # they name an account by its place, never its number
        print(f"  question: {q.text}")
    (out / f"fbar-{args.year}.json").write_text(json.dumps(found.to_json(), indent=2, default=str) + "\n")
    (out / f"fbar-{args.year}.txt").write_text(fbar.checklist(found))
    print(f"wrote to {out / f'fbar-{args.year}.txt'}")
    return 0


def _k1s(home: Path) -> list[dict]:
    """Every K-1 `k1` saved, each year's, the state's and K-3s too."""
    folder = home / workspace.K1
    return [row for p in sorted(folder.glob("*.json")) for rows in [json.loads(p.read_text())]
            for row in (rows if isinstance(rows, list) else [rows])] if folder.exists() else []


def _federal_agi(home: Path, year: int):
    """The year's federal adjusted gross income, from what the other commands saved."""
    from . import agi

    def saved(folder: str) -> dict | None:
        path = home / folder / f"{year}.json"
        return json.loads(path.read_text()) if path.exists() else None

    kept = home / workspace.AGI / f"{year}-confirmed.json"
    return agi.build(year, forms=_forms(home), k1s=_k1s(home), returns=_returns(home), filing=_filing(home, year),
                     confirmed=json.loads(kept.read_text()) if kept.exists() else {},
                     rental=saved(workspace.SCHEDULE_E), found=saved(workspace.FOREIGN), sales=saved(workspace.SALES),
                     passive=saved(workspace.PASSIVE), moves=saved(workspace.MOVES),
                     year_over=date.today().year > year)


def cmd_agi(args: argparse.Namespace) -> int:
    """A year's federal adjusted gross income, Form 1040's income lines, into <workspace>/agi/<year>.json, from what
    the other commands saved. A year whose own return was filed and read is compared with it line by line.

    What's printed is masked: each line's status, and how a filed year compares: which way and roughly how far, never
    an amount. Exits 1 when a line differs from the filed return's.
    """
    from . import agi

    terms = workspace.redact_terms()
    home = workspace.outside_git(workspace.home())
    kept = home / workspace.AGI / f"{args.year}-confirmed.json"
    confirmed = json.loads(kept.read_text()) if kept.exists() else {}
    if args.confirm:
        try:
            confirmed |= dict(map(agi.confirmation, args.confirm))
        except ValueError as err:
            print(err, file=sys.stderr)
            return 2
        kept.parent.mkdir(parents=True, exist_ok=True)
        kept.write_text(json.dumps(confirmed, indent=2) + "\n")
    found = _federal_agi(home, args.year)
    print(f"{args.year} federal adjusted gross income: "
          + (found.status if found.total is not None else "not complete yet"))
    for part in found.parts:
        print(f"  line {part.line}, {part.what.lower()}: {part.status}")
        if agi.YEAR_TO_DATE in part.sources:
            print(f"    {agi.YEAR_TO_DATE}")
    if confirmed:
        print("  confirmed: " + ", ".join(k.replace("_", " ") for k in confirmed))
    bad = [c for c in found.checks if not c.ok]
    if found.checks:
        print(f"  against the filed {args.year} Form 1040: {len(found.checks) - len(bad)} of {len(found.checks)} match")
    for c in bad:  # built from line numbers and a size's words, never an amount
        print(f"  differs: {c.what}")
    for line in found.untested:  # line numbers and the rule's own words
        print(f"  not tested: {line}")
    for line in found.explained:  # names of parts, masked
        print(f"  {redact.redact(line, terms).text.strip()}")
    for line in found.details:  # line numbers and a size's words, never an amount
        print(f"  {line}")
    if found.checks:
        print("  this stops at adjusted gross income: total tax and the foreign tax credit aren't compared")
    for q in found.questions:
        print(f"  question: {redact.redact(q, terms).text.strip()}")
    out = home / workspace.AGI
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{args.year}.json").write_text(json.dumps(found.to_json(), indent=2, default=str) + "\n")
    print(f"wrote to {out / f'{args.year}.json'}")
    return 1 if bad else 0


def cmd_d400(args: argparse.Namespace) -> int:
    """North Carolina's Form D-400 for a year, with Schedules S and A, into <workspace>/d400/<year>.txt, for a
    full-year resident: from federal adjusted gross income (`agi`), the NC K-1s, the home's 1098, and what's confirmed.

    What's printed is masked: each line's status and which deduction line 11 uses, and what's still to settle. A year
    whose D-400 was filed and read is compared with it line by line, which way and roughly how far, and exits 1 when a
    line differs.
    """
    from . import agi, d400

    home = workspace.outside_git(workspace.home())
    terms = workspace.redact_terms()
    out = home / workspace.D400
    kept = out / f"{args.year}-confirmed.json"
    confirmed = json.loads(kept.read_text()) if kept.exists() else {}
    try:
        confirmed |= dict(map(d400.confirmation, args.confirm))
    except ValueError as err:
        print(err, file=sys.stderr)
        return 2
    out.mkdir(parents=True, exist_ok=True)
    if args.confirm:
        kept.write_text(json.dumps(confirmed, indent=2) + "\n")
    rental_path = home / workspace.SCHEDULE_E / f"{args.year}.json"
    federal = _federal_agi(home, args.year)
    form = d400.build(args.year, agi=federal, forms=_forms(home), k1s=_k1s(home),
                      filing=_filing(home, args.year), confirmed=confirmed,
                      rental=json.loads(rental_path.read_text()) if rental_path.exists() else None)
    print(f"{args.year} Form D-400: {sum(n.amount is not None for n in form.lines)} lines"
          + (f", the {form.deduction} deduction on line 11" if form.deduction else ""))
    for line in form.lines:
        if line.status != d400.READY:
            print(f"  line {line.line}: {line.status}")
    filed = agi.filed_lines(_returns(home), args.year, "d400")
    stands_in = any(agi.FILED_STANDS_IN in p.sources for p in federal.parts)
    checks, untested = d400.compare(form, filed, confirmed=confirmed, has_w2=not stands_in) if filed else ([], [])
    bad = [c for c in checks if not c.ok]
    if filed:
        print(f"  against the filed {args.year} Form D-400: {len(checks) - len(bad)} of {len(checks)} match")
    for c in bad:  # built from line numbers and a size's words, never an amount
        print(f"  differs: {c.what}")
    for line in untested:
        print(f"  not tested: {line}")
    if filed and stands_in:
        print("  line 6 uses the filed return's wages, since no W-2 has been read, so it isn't a full test")
    for q in form.questions:
        print(f"  question: {redact.redact(q, terms).text.strip()}")
    (out / f"{args.year}.json").write_text(json.dumps(form.to_json(), indent=2, default=str) + "\n")
    (out / f"{args.year}.txt").write_text(d400.to_text(form))
    print(f"wrote to {out / f'{args.year}.txt'}")
    return 1 if bad else 0


def _year_file(home: Path, folder: str, year: int) -> dict | None:
    path = home / folder / f"{year}.json"
    return json.loads(path.read_text()) if path.exists() else None


def _tax_form(home: Path, year: int):
    """The year's Form 1040 lines 12e to 24, from what the other commands saved."""
    from . import tax

    kept = home / workspace.D400 / f"{year}-confirmed.json"
    return tax.build(year, agi=_federal_agi(home, year), forms=_forms(home), k1s=_k1s(home), filing=_filing(home, year),
                     found=_year_file(home,workspace.FOREIGN, year), sales=_year_file(home,workspace.SALES, year),
                     rental=_year_file(home,workspace.SCHEDULE_E, year), qbi=_year_file(home,workspace.QBI, year),
                     confirmed=json.loads(kept.read_text()) if kept.exists() else {})


def cmd_yoy(args: argparse.Namespace) -> int:
    """A year against the one before, into <workspace>/yoy/<year>.txt: last year's W-2s, 1098s, 1099s, K-1s and foreign
    accounts that haven't come this year, and how far Form 1040's lines moved from last year's filed return.

    What's printed is masked: each document's status, and each line's move in words, never an amount. Exits 1 while a
    document is missing.
    """
    from . import agi, yoy

    home = workspace.outside_git(workspace.home())
    terms = workspace.redact_terms()
    income, form = _federal_agi(home, args.year), _tax_form(home, args.year)
    built = [(p.line, p.what, p.amount) for p in income.parts]
    built += [(n.line, n.what, n.amount) for n in form.lines]
    if not any(line == "11" for line, _, _ in built):
        built.append(("11", "Adjusted gross income", income.total))
    filed = agi.filed_lines(_returns(home), args.year - 1, "f1040")
    check = yoy.build(args.year, forms=_forms(home), k1s=_k1s(home), built=built, filed=filed,
                      found_now=_year_file(home,workspace.FOREIGN, args.year),
                      found_then=_year_file(home,workspace.FOREIGN, args.year - 1))
    print(f"{args.year} against {args.year - 1}")
    for d in check.documents:
        print(f"  {d.status}: {d.form}, {redact.redact(d.name, terms).text.strip()}")
    if filed:
        for m in check.lines:  # a line's number, its label and words, never an amount
            print(f"  line {m.line}, {m.what}: {m.words}")
    else:
        print(f"  no filed {args.year - 1} return, so no lines to compare (`taxtrace prior`)")
    out = home / workspace.YOY
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{args.year}.json").write_text(json.dumps(check.to_json(), indent=2, default=str) + "\n")
    (out / f"{args.year}.txt").write_text(yoy.to_text(check))
    print(f"wrote to {out / f'{args.year}.txt'}")
    return 1 if check.missing else 0


def cmd_tax(args: argparse.Namespace) -> int:
    """Form 1040's lines 12e to 24 for a year, with Form 1116's credit, into <workspace>/tax/<year>.txt: from `agi`,
    `qbi`, `foreign`, `sales`, and what `d400 --confirm` keeps (children, property tax, charity, medical).

    What's printed is masked: each line's status, and how a filed year compares: which way and roughly how far, never
    an amount. Exits 1 when a line differs from the filed return's.
    """
    from . import agi, tax

    home = workspace.outside_git(workspace.home())
    terms = workspace.redact_terms()
    kept = home / workspace.D400 / f"{args.year}-confirmed.json"
    confirmed = json.loads(kept.read_text()) if kept.exists() else {}
    filing = _filing(home, args.year)

    def saved(folder: str) -> dict | None:
        return _year_file(home,folder, args.year)

    form = _tax_form(home, args.year)
    print(f"{args.year} Form 1040, lines 11 to 24: the {form.deduction or '?'} deduction on line 12e")
    if form.deduction:
        print(f"  {tax.schedule_a_words(form.room)}")
    for line in form.lines:
        if line.status != "ready":
            print(f"  line {line.line}: {line.status}")
    returns = _returns(home)
    filed = agi.filed_lines(returns, args.year, "f1040")
    bad: list = []
    if filed:
        children = int(confirmed["children"]) if "children" in confirmed else None
        checks, untested = tax.compare(form, filed, agi.filed_lines(returns, args.year, "form_1116"),
                                       agi.filed_lines(returns, args.year, "schedule_d"), filing, children,
                                       _forms(home), agi.filed_lines(returns, args.year, "form_4797"))
        bad = [c for c in checks if not c.ok]
        print(f"  against the filed {args.year} return: {len(checks) - len(bad)} of {len(checks)} match")
        for c in checks:  # built from line numbers and a size's words, never an amount
            print(f"  {'matches' if c.ok else 'differs'}: {c.what}")
        for line in untested:
            print(f"  not tested: {line}")
        if note := tax.tax_abroad_note(saved(workspace.FOREIGN), agi.filed_lines(returns, args.year, "form_1116")):
            print(f"  {note}")
    for q in form.questions:
        print(f"  question: {redact.redact(q, terms).text.strip()}")
    out = home / workspace.TAX
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{args.year}.json").write_text(json.dumps(form.to_json(), indent=2, default=str) + "\n")
    (out / f"{args.year}.txt").write_text(tax.to_text(form))
    print(f"wrote to {out / f'{args.year}.txt'}")
    return 1 if bad else 0


def entry_sheet(home: Path, year: int, expected: list[str] | None = None):
    """The year's entry sheet from what the other commands saved in the workspace (`taxtrace entry` and the page)."""
    from . import entry

    def saved(folder: str) -> dict | None:
        path = home / folder / f"{year}.json"
        return json.loads(path.read_text()) if path.exists() else None

    return entry.build(year, forms=_forms(home), k1s=_k1s(home), returns=_returns(home), expected=expected,
                       nc=saved(workspace.D400), federal=saved(workspace.AGI), filing=_filing(home, year),
                       rental=saved(workspace.SCHEDULE_E), found=saved(workspace.FOREIGN),
                       sales=saved(workspace.SALES), passive=saved(workspace.PASSIVE),
                       form_8995=saved(workspace.QBI), plan=saved(workspace.ESTIMATES),
                       moves=saved(workspace.MOVES))


def cmd_insights(args: argparse.Namespace) -> int:
    """What the page's Insights screen can draw, year by year: which years have a whole return (filed, or built and
    projected), what each chart has, and why a year or a part is missing. Nothing is written.

    What's printed has no amounts: years, line numbers and plain words. The charts themselves, with the amounts, are
    on the page (`taxtrace ui`, the Insights tab), on this computer only.
    """
    from . import insights

    home = workspace.outside_git(workspace.home())
    terms = workspace.redact_terms()
    screen = insights.build(home)
    if not screen["coverage"]:
        print("Nothing to chart yet: no filed return read (`taxtrace prior`) and no year built (`taxtrace agi`, `tax`)")
        return 0
    for row in screen["coverage"]:
        file = f" ({redact.redact(row['file'], terms, bare_years=True).text.strip()})" if row.get("file") else ""
        print(f"{row['year']}  {row['status']:<9} {row['words']}{file}")
    for y in screen["years"]:
        drawn = [name for name in ("sankey", "waterfall", "brackets") if "missing" not in y[name]]
        print(f"{y['year']}: {', '.join(drawn) or 'no single-year chart'}"
              + "".join(f"\n  {name}: {y[name]['missing']}" for name in ("sankey", "waterfall", "brackets")
                        if "missing" in y[name])
              + "".join(f"\n  derived: {k}, {how}" for k, how in y["derived"].items())
              + "".join(f"\n  missing: {m}" for m in y["missing"]))
    for name in ("race", "rental", "moves"):
        part = screen[name]
        print(f"{name}: {part['missing']}" if "missing" in part else f"{name}: ready"
              + "".join(f"\n  {n}" for n in part.get("notes", [])))
    return 0


def cmd_entry(args: argparse.Namespace) -> int:
    """A year's entry sheet into <workspace>/entry/<year>.txt: everything the return asks for, section by section,
    each value with its source and whether it's ready, an estimate or missing, from what the other commands saved.
    Run it again as documents come in, after the commands that read them.

    What's printed is masked: each section's counts, what's still to come and the questions still open. The amounts
    are in the file, for you to read beside the filing site.
    """
    from . import entry

    home = workspace.outside_git(workspace.home())
    terms = workspace.redact_terms()

    def masked(line: str) -> str:
        return redact.redact(line, terms).text.strip()

    out = home / workspace.ENTRY
    kept = out / f"{args.year}-expected.json"  # the forms said to wait for stay on the list until they're read
    expected = json.loads(kept.read_text()) if kept.exists() else []
    try:
        expected += [e for e in map(entry.expectation, args.expect) if e not in expected]
    except ValueError as err:
        print(err, file=sys.stderr)
        return 2
    out.mkdir(parents=True, exist_ok=True)
    if args.expect:
        kept.write_text(json.dumps(expected, indent=2) + "\n")
    sheet = entry_sheet(home, args.year, expected)
    print(f"{args.year} entry sheet: {sheet.count(entry.READY)} ready, {sheet.count(entry.ESTIMATE)} estimates, "
          f"{sheet.count(entry.MISSING)} missing")
    for section in sheet.sections:
        counts = [f"{n} {label}" for n, label in ((section.count(entry.READY), "ready"),
                                                  (section.count(entry.ESTIMATE), "estimates"),
                                                  (section.count(entry.MISSING), "missing")) if n]
        print(f"  {masked(section.title)}: {', '.join(counts) or 'nothing yet'}")
    for item in sheet.coming:
        print(f"  still to come: {masked(item)}")
    print(f"  {entry.COMING_NOTE}")
    for question in sheet.questions:
        print(f"  question: {masked(question)}")
    (out / f"{args.year}.json").write_text(json.dumps(sheet.to_json(), indent=2) + "\n")
    (out / f"{args.year}.txt").write_text(entry.to_text(sheet))
    print(f"wrote to {out / f'{args.year}.txt'}")
    return 0


def cmd_passive(args: argparse.Namespace) -> int:
    """Each passive activity's year into <workspace>/passive/<year>.json, from what `prior` and `k1` saved.

    Each activity on the latest return's Form 8582 worksheets is matched to this year's K-1 from its partnership:
    this year's passive income or loss, and the loss it carries in. No document is opened. What's printed is masked:
    each activity's name, where its year comes from, whether it's income or a loss, and the questions.
    """
    from . import f8582, passive

    home = workspace.outside_git(workspace.home())
    terms = workspace.redact_terms()

    def masked(line: str) -> str:
        return redact.redact(line, terms).text.strip()

    def saved(folder: str) -> list:
        return [json.loads(p.read_text()) for p in sorted((home / folder).glob("*.json"))] \
            if (home / folder).is_dir() else []

    returns = [r for r in saved(workspace.CARRYFORWARDS) if "file" in r]  # not a projection
    k1s = [row for rows in saved(workspace.K1) for row in rows]
    year = args.year or max((f["year"] for f in k1s if "form" not in f and f.get("year")), default=None)
    if year is None:
        print("no K-1 has been read yet: run `taxtrace k1` first", file=sys.stderr)
        return 1
    out = home / workspace.PASSIVE
    kept = out / f"{year}-confirmed.json"
    confirmed = json.loads(kept.read_text()) if kept.exists() else {}
    try:
        confirmed |= dict(map(passive.confirmation, args.confirm))
    except ValueError as err:
        print(err, file=sys.stderr)
        return 2
    out.mkdir(parents=True, exist_ok=True)
    if args.confirm:
        kept.write_text(json.dumps(confirmed, indent=2) + "\n")
    rental_path = home / workspace.SCHEDULE_E / f"{year}.json"
    rental = Decimal(json.loads(rental_path.read_text())["income_or_loss"]) if rental_path.exists() else None
    foreign_kept = home / workspace.FOREIGN / f"{year}-confirmed.json"
    filing = json.loads(foreign_kept.read_text()).get("filing", "") if foreign_kept.exists() else ""
    last = out / f"{year - 1}.json"
    ledger = passive.build(year, returns, k1s, json.loads(last.read_text()) if last.exists() else None)
    activities, missing = passive.for_8582(ledger, rental)
    form = f8582.compute(year, activities, filing=filing,
                         magi=Decimal(confirmed["magi"]) if "magi" in confirmed else None,
                         lived_apart=confirmed.get("lived_apart")) if activities else None
    saved_ledger = ledger.to_json() | {"form_8582": form.to_json() if form else None, "waiting_on": missing}
    (out / f"{year}.json").write_text(json.dumps(saved_ledger, indent=2, default=str) + "\n")
    print(f"{year}: {len(ledger.lines)} passive activities"
          + (f", starting from the {ledger.latest} return's Form 8582" if ledger.latest else "")
          + f"; {len(ledger.questions)} questions")
    for line in ledger.lines:
        source = {"k1": f"its K-1 ({masked(line.k1_file)} p{line.k1_page})",
                  "schedule e": "Schedule E" if line.current is not None else "Schedule E (`rental` not run yet)",
                  "merged": "merged in an earlier year"}.get(line.source, "no source this year")
        current = (f"counted with {masked(line.merged_into)}" if line.merged_into else
                   "not known yet" if line.current is None else "income" if line.current > 0 else
                   "a loss" if line.current < 0 else "nothing")
        carried = (f"what it carries in comes from the {year - 1} return" if line.carried is None else
                   "a loss carried in" if line.carried else "no loss carried in")
        print(f"  {masked(line.activity) or 'an unnamed activity'}"
              + (f" (Worksheet {line.worksheet})" if line.worksheet else " (new)")
              + f": {source}, this year {current}, {carried}"
              + ("; a final K-1: a full disposition frees what it carries" if line.final else ""))
    for q in ledger.questions:
        print(f"  question: {q.text}" + (f" ({masked(q.quote)})" if q.quote else ""))
    if form is None:
        print(f"  Form 8582 waits on {len(missing)} activities' year or carried loss")
    else:  # what each activity's loss does, never how much
        n = form.lines
        print("  Form 8582: " + ("line 3 is zero or more: every loss is allowed" if n["3"] >= 0 else
                                 "line 3 is a loss" + ("; a special allowance on line 9" if n["9"] else "")
                                 + ": the rest carries to next year"))
        for a in form.activities:
            fate = ("a full disposition at an overall loss: allowed in full, off the form" if a.outside else
                    "part of its loss carries to next year" if a.unallowed else
                    "income" if a.overall >= 0 else "its loss is allowed")
            print(f"    {masked(a.name)} (Part {a.part}): {fate}")
        for q in form.questions:
            print(f"  question: {q.text}")
    bad = 0
    for filed in sorted((r for r in returns if r.get("activities") and r.get("year")), key=lambda r: r["year"]):
        _, checks = f8582.rehearse(filed)
        bad += sum(not c.ok for c in checks)
        print(f"  Form 8582 worked out again from the filed {filed['year']} return's Worksheets 1 and 3: "
              f"{sum(c.ok for c in checks)} of {len(checks)} activities' unallowed loss match its Worksheet 5")
        for c in checks:
            if not c.ok:
                print(f"    failed: {c.what} ({masked(c.quote)})")
    print(f"wrote to {out / f'{year}.json'}")
    return 1 if bad else 0


def _chat_order(models: str) -> tuple[str, ...] | None:
    """The chat's models from a --models value, or None (and why, on stderr) when it names one there isn't."""
    from . import chat

    order = tuple(b.strip() for b in models.split(",") if b.strip())
    if unknown := [b for b in order if b not in chat.KNOWN]:
        print(f"unknown model {', '.join(unknown)}: choose from {', '.join(chat.KNOWN)}", file=sys.stderr)
        return None
    return order


def cmd_models(args: argparse.Namespace) -> int:
    """Which of the chat's models are ready, in the order they're tried, and why one isn't. Opens no document, reads
    no key and asks no model anything. Run it with the Python the page runs on. Exit 0 if all are ready, else 1."""
    from . import chat

    if (order := _chat_order(args.models)) is None:
        return 2
    found = chat.status(chat.Settings(order=order, keychain=args.keychain, privacy=args.privacy))
    for number, m in enumerate(found, 1):
        state = "ready" if m["ready"] else f"not ready: {m['why']}"
        print(f"{number} {m['label']} ({m['sees']}, {m['model']}): {state}")
    return 0 if all(m["ready"] for m in found) else 1


def cmd_ui(args: argparse.Namespace) -> int:
    """Open the workspace and a chat in the browser, at http://taxtrace.localhost:8766/."""
    from . import chat, share, web

    if (order := _chat_order(args.models)) is None:
        return 2
    try:
        views = share.parse(args.view) if args.view else ()
    except ValueError as err:
        print(f"taxtrace: {err}", file=sys.stderr)
        return 2
    server = web.serve(args.port, open_browser=not args.no_open, settings=chat.Settings(
        order=order, keychain=args.keychain, privacy=args.privacy), views=views)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


def cmd_mcp(args: argparse.Namespace) -> int:
    """Run the MCP server (the same as `taxtrace-mcp`): the workspace, its documents and to-dos, masked, for Claude
    or another assistant over stdio. Needs the mcp extra."""
    try:
        from . import mcp_server
    except ImportError as err:
        if err.name != "mcp" and not str(err.name).startswith("mcp."):
            raise
        print("taxtrace: the MCP server needs the mcp package: pip install 'taxtrace[mcp]'", file=sys.stderr)
        return 1
    mcp_server.main()
    return 0


def cmd_service(args: argparse.Namespace) -> int:
    """Keep `taxtrace ui` running: start it at login, restart it if it stops (macOS)."""
    from . import service, share

    try:
        views = share.parse(args.view) if args.view else ()
        label = service.label_for(views)
        undo = "taxtrace service uninstall" + (f" --view {','.join(views)}" if views else "")
        if args.action == "install":
            url = service.install(args.port, args.models, args.keychain, args.privacy, views)
            print(f"taxtrace ui now starts when you log in and restarts if it stops: {url}\n"
                  + (f"View only: {', '.join(views)}. " if views else "")
                  + f"Workspace: {workspace.home()}. Log: {service.log_path(label)}. Cloud models see: "
                  f"{'amounts, identifiers masked' if args.privacy == 'amounts' else 'masked text'}. "
                  f"Undo with `{undo}`.")
            from . import chat

            if "claude" in args.models and chat.importlib_missing("anthropic"):
                print(f"Claude won't answer until the chat extra is in {sys.executable}'s environment: "
                      "pip install 'taxtrace[chat]' (`taxtrace models` shows what's ready).", file=sys.stderr)
        elif args.action == "uninstall":
            print("Removed: taxtrace ui no longer starts at login." if service.uninstall(label) else "Not installed.")
        else:
            s = service.status(label)
            if not s["installed"]:
                print("Not installed. `taxtrace service install` starts taxtrace ui at login.")
            else:
                state = f"running (pid {s['pid']})" if s["running"] else "installed, not running: see the log"
                print(f"{state}\n{s['url'] or ''}\nCloud models see: {s['privacy']}\nLog: {s['log']}")
    except (service.ServiceError, workspace.InsideGitRepo, ValueError) as err:
        print(f"taxtrace: {err}", file=sys.stderr)
        return 1
    return 0


def cmd_keychain(args: argparse.Namespace) -> int:
    """Approve Keychain reads with Apple Watch or Touch ID instead of typing the login password (macOS).

    `read ITEM --for TOOL` lets another tool read an entry that setup moved over, such as an API key: the person
    approves with Apple Watch or Touch ID (the prompt names the item and the tool), and the secret goes to stdout for
    the calling process, never to a terminal. The entry still trusts only the helper.

    `release ITEM` moves such an entry back for good: one approval, then it reads without any prompt. For a key a
    tool reads unattended and that guards little (a spend-limited API key); never the document passwords.
    """
    from . import chat, gate

    if args.action == "store":
        if not args.item:
            print("taxtrace: keychain store takes the entry's name: a file name, its issuer (the name before the "
                  "first -), or default", file=sys.stderr)
            return 2
        try:
            stored = gate.store(workspace.KEYCHAIN_SERVICE, args.item)
        except gate.GateError as err:
            print(f"taxtrace: {err}", file=sys.stderr)
            return 1
        print(f"{workspace.KEYCHAIN_SERVICE}/{args.item}: " + (
            "stored; its reads ask for Apple Watch or Touch ID" if stored else "not stored"))
        return 0 if stored else 1
    if args.action == "check":
        try:
            print(gate.check(args.attempt), end="")
        except gate.GateError as err:
            print(f"taxtrace: {err}", file=sys.stderr)
            return 1
        return 0
    if args.action == "read":
        if not args.item or not args.caller:
            print("taxtrace: keychain read takes the item and --for, the tool reading it", file=sys.stderr)
            return 2
        if sys.stdout.isatty():
            print("taxtrace: keychain read gives the secret to the program that runs it, not to a terminal",
                  file=sys.stderr)
            return 2
        account = args.account[0] if args.account else ""
        if not gate.adopted(args.item, account):
            print(f"taxtrace: {args.item} isn't read with Apple Watch or Touch ID: run taxtrace keychain setup "
                  f"--keychain {args.item}", file=sys.stderr)
            return 1
        try:
            secret = gate.read(args.item, account, f"read the Keychain item {args.item} for {args.caller}")
        except gate.GateError as err:
            print(f"taxtrace: {err}", file=sys.stderr)
            return 1
        if secret is None:
            print(f"taxtrace: the read of {args.item} wasn't approved", file=sys.stderr)
            return 1
        sys.stdout.write(secret)
        return 0
    if args.action == "release":
        if not args.item:
            print("taxtrace: keychain release takes the item, such as anthropic", file=sys.stderr)
            return 2
        if args.item == workspace.KEYCHAIN_SERVICE:  # what opens tax documents stays behind an approval
            print(f"taxtrace: {args.item} entries hold document passwords and stay gated", file=sys.stderr)
            return 2
        account = args.account[0] if args.account else ""
        try:
            released = gate.release(args.item, account, f"move the Keychain item {args.item} back to reading "
                                                        "without a prompt")
        except gate.GateError as err:
            print(f"taxtrace: {err}", file=sys.stderr)
            return 1
        print(f"{args.item}: " + ("released; it reads without a prompt (security), and taxtrace's chat reads it "
                                  "that way too" if released else "the read wasn't approved; nothing changed"))
        return 0 if released else 1
    if args.action == "status":  # asks the Keychain for attributes only: no prompt, no secret
        built = "built, current" if gate.current() else "built, out of date: run setup" if gate.ready() else "not built"
        print(f"helper: {built}")
        accounts = [workspace.KEYCHAIN_DEFAULT, *args.account, *gate.adopted_accounts(workspace.KEYCHAIN_SERVICE)]
        entries = [(workspace.KEYCHAIN_SERVICE, account) for account in dict.fromkeys(accounts)]
        entries.append((args.keychain, ""))
        for service, account in entries:
            # a file's own entry is named for the file, so masked like any file name
            name = account if account == workspace.KEYCHAIN_DEFAULT else redact.redact(
                account, workspace.redact_terms(), bare_years=True).text
            shown = f"{service}/{name}" if account else service
            if not chat.keychain_has(service):
                state = "no such entry"
            elif gate.adopted(service, account):
                state = "Apple Watch or Touch ID"
            else:
                state = "the classic prompt (password, then Allow): run setup to move it"
            leftover = "; a backup copy is left over, setup clears it" if chat.keychain_has(
                f"{service}.taxtrace-backup") else ""
            print(f"  {shown}: {state}{leftover}")
        return 0
    try:
        rebuilt = gate.build()
    except gate.GateError as err:
        print(f"taxtrace: {err}", file=sys.stderr)
        return 1
    print(f"Built {gate.helper_path()}" if rebuilt else f"Already built: {gate.helper_path()}")
    entries = [(workspace.KEYCHAIN_SERVICE, account) for account in [workspace.KEYCHAIN_DEFAULT, *args.account]]
    if chat.keychain_has(args.keychain):
        entries.append((args.keychain, ""))  # the chat's key, whatever account it was stored under
    print("Moving each entry over to the helper: macOS asks for it the old way one last time (password, then Allow).")
    failed = 0
    for service, account in entries:
        shown = f"{service}/{account}" if account else service
        try:
            moved = gate.adopt(service, account)
        except gate.GateError as err:
            failed += 1
            print(f"  {shown}: {err}")
            continue
        print(f"  {shown}: {'now asks for Apple Watch or Touch ID' if moved else 'no such entry, skipped'}")
    print("Restart the service so the chat reads its key the new way: taxtrace service install")
    return 1 if failed else 0


PATHS_HELP ="documents or folders (default: the whole workspace)"


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="taxtrace", description=__doc__)
    ap.add_argument("--version", action="version", version=f"taxtrace {__version__}")
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("redact", help="mask documents down to their layout", description=cmd_redact.__doc__)
    p.add_argument("paths", nargs="*", help=PATHS_HELP)
    p.add_argument("--out", help="folder for the masked text (default: <workspace>/redacted)")
    p.add_argument("--terms", help=f"extra words to mask, one per line (default: <workspace>/{workspace.TERMS_FILE})")
    p.set_defaults(func=cmd_redact)
    p = sub.add_parser("import", help="copy documents into the workspace, sorted by tax year",
                       description=cmd_import.__doc__)
    p.add_argument("sources", nargs="+", metavar="source",
                   help="a folder, a zip such as a tax preparer's portal export, or a single file")
    p.add_argument("--year", type=int, help="the tax year of every file that isn't a filed return "
                                            "(default: read from its folder's name, else its own)")
    p.add_argument("--dry-run", action="store_true", help="show where each file would go, copy nothing")
    p.set_defaults(func=cmd_import)
    p = sub.add_parser("unlock", help="check which stored password opens each locked PDF",
                       description=cmd_unlock.__doc__)
    p.add_argument("paths", nargs="*", help=PATHS_HELP)
    p.set_defaults(func=cmd_unlock)
    p = sub.add_parser("list", help="the documents' names, masked, without opening them", description=cmd_list.__doc__)
    p.add_argument("paths", nargs="*", help=PATHS_HELP)
    p.add_argument("--match", type=_pattern, metavar="REGEX",
                   help="only the documents whose masked folder and name match, ignoring case (e.g. '1099|K-1')")
    p.add_argument("--offset", type=_count, default=0, metavar="N", help="skip the first N of them")
    p.add_argument("--limit", type=_count, metavar="N", help="list at most N")
    p.set_defaults(func=cmd_list)
    p = sub.add_parser("outline", help="list each page's masked heading", description=cmd_outline.__doc__)
    p.add_argument("paths", nargs="*", help=PATHS_HELP)
    p.add_argument("--lines", type=int, default=2, help="lines per page (default: 2)")
    p.add_argument("--match", type=_pattern, metavar="REGEX",
                   help="only the pages whose masked heading matches, ignoring case (e.g. '1116|8582|4562')")
    p.set_defaults(func=cmd_outline)
    p = sub.add_parser("dates", help="list each page's dates beside their masked lines", description=cmd_dates.__doc__)
    p.add_argument("paths", nargs="*", help=PATHS_HELP)
    p.set_defaults(func=cmd_dates)
    p = sub.add_parser("pairs", help="check one copy of a packet against another, page by page",
                       description=cmd_pairs.__doc__)
    p.add_argument("reference", help="the copy that is complete, such as the emailed PDF")
    p.add_argument("copy", help="the copy to check, such as a scan of the mailed paper")
    p.add_argument("--least", type=float, default=0.5,
                   help="how much two pages must share to be counterparts, 0 to 1 (default: 0.5)")
    p.set_defaults(func=cmd_pairs)
    p = sub.add_parser("show", help="open a document in Chrome at a page, for you to read",
                       description=cmd_show.__doc__)
    p.add_argument("path", help="a path, or a pattern in the workspace that matches one file")
    p.add_argument("--page", type=int, default=1, help="the page to open at (default: 1)")
    p.set_defaults(func=cmd_show)
    p = sub.add_parser("words", help="a page's masked words with their positions", description=cmd_words.__doc__)
    p.add_argument("paths", nargs="+", help="PDFs")
    p.add_argument("--page", type=_page, default="1", help="a page, pages and ranges (19-20,69), or all (default: 1)")
    p.add_argument("--x", type=_range, metavar="MIN:MAX", help="only words starting in this range of points")
    p.add_argument("--top", type=_range, metavar="MIN:MAX", help="only words this far down the page, in points")
    p.add_argument("--rows", action="store_true", help="one line per row: each word as x:text")
    p.add_argument("--marks", action="store_true",
                   help="also the drawn shapes (boxes, lines, curves) in the region: which checkbox is ticked")
    p.set_defaults(func=cmd_words)
    p = sub.add_parser("prior", help="read filed returns' carryforwards: depreciation, unallowed passive losses",
                       description=cmd_prior.__doc__)
    p.add_argument("paths", nargs="*", help="returns or folders (default: <workspace>/prior-returns)")
    p.add_argument("--layout", action="store_true", help="also print each line a value came from, masked")
    p.add_argument("--words", type=_page, metavar="PAGES",
                   help="also each return's masked words on these pages (19-20,71), as `words --rows` prints them, "
                        "in the same run so a locked return asks the Keychain once")
    p.add_argument("--project", type=int, metavar="YEAR",
                   help="roll the latest return's depreciation forward through YEAR, for returns not in hand yet")
    p.set_defaults(func=cmd_prior)
    p = sub.add_parser("k1", help="read Schedule K-1 (Form 1065) faces: every box and code, Parts I and II",
                       description=cmd_k1.__doc__)
    p.add_argument("paths", nargs="*", help=PATHS_HELP)
    p.add_argument("--layout", action="store_true", help="also print each value's text and place, masked")
    p.set_defaults(func=cmd_k1)
    p = sub.add_parser("w2", help="read Form W-2s: wages, the tax withheld, box 12's codes and the state's lines",
                       description=cmd_w2.__doc__)
    p.add_argument("paths", nargs="*", help=PATHS_HELP)
    p.add_argument("--layout", action="store_true", help="also print each value's text and place, masked")
    p.set_defaults(func=cmd_w2)
    p = sub.add_parser("1098", help="read Form 1098 mortgage interest statements: each box, the lender and the year",
                       description=cmd_1098.__doc__)
    p.add_argument("paths", nargs="*", help=PATHS_HELP)
    p.add_argument("--layout", action="store_true", help="also print each value's text and place, masked")
    p.set_defaults(func=cmd_1098)
    p = sub.add_parser("1098t", help="read Form 1098-T tuition statements: payments, scholarships, the checked boxes",
                       description=cmd_1098t.__doc__)
    p.add_argument("paths", nargs="*", help=PATHS_HELP)
    p.add_argument("--layout", action="store_true", help="also print each value's text and place, masked")
    p.set_defaults(func=cmd_1098t)
    p = sub.add_parser("fees", help="total the fees a brokerage charged, from Globex Brokerage monthly statements",
                       description=cmd_fees.__doc__)
    p.add_argument("paths", nargs="*", help="statements or folders (default: the workspace's EJ-history folder)")
    p.set_defaults(func=cmd_fees)
    p = sub.add_parser("costs", help="total a brokerage's annual 'Summary of Your Costs' reports",
                       description=cmd_costs.__doc__)
    p.add_argument("paths", nargs="*", help="reports or folders (default: the workspace's EJ-history folder)")
    p.set_defaults(func=cmd_costs)
    p = sub.add_parser("1099", description=cmd_1099.__doc__,
                       help="read the 1099-DIVs, 1099-INTs and 1099-Bs on brokers' consolidated 1099 statements")
    p.add_argument("paths", nargs="*", help=PATHS_HELP)
    p.add_argument("--layout", action="store_true", help="also print each value's text and place, masked")
    p.add_argument("--unlock", action="store_true",
                   help="ask the Keychain for a locked document's password (default: skip locked ones)")
    p.set_defaults(func=cmd_1099)
    p = sub.add_parser("paystub", help="read pay stubs: the income tax withheld, and what the year's will withhold",
                       description=cmd_paystub.__doc__)
    p.add_argument("paths", nargs="*", help=PATHS_HELP)
    p.add_argument("--unlock", action="store_true",
                   help="ask the Keychain for a locked document's password (default: skip locked ones)")
    p.add_argument("--rate", type=Decimal, metavar="PERCENT",
                   help="each paycheck left's take-home at this pre-tax 401(k) percentage of salary")
    p.add_argument("--show", action="store_true", help="print --rate's amounts, only to a terminal")
    p.set_defaults(func=cmd_paystub)
    p = sub.add_parser("itr", help="read India's income tax returns: a property sale, interest, the tax India kept",
                       description=cmd_itr.__doc__)
    p.add_argument("paths", nargs="*", help=PATHS_HELP)
    p.set_defaults(func=cmd_itr)
    p = sub.add_parser("bank", help="read foreign banks' statements of account: interest, refunds, balances",
                       description=cmd_bank.__doc__)
    p.add_argument("paths", nargs="*", help=PATHS_HELP)
    p.add_argument("--rows", action="store_true", help="also print each row's date, kind and description, masked")
    p.set_defaults(func=cmd_bank)
    p = sub.add_parser("rental", help="put a year's Schedule E for the rental together, line by line",
                       description=cmd_rental.__doc__)
    p.add_argument("paths", nargs="*", help="documents or folders with the answers and policies "
                                            "(default: <workspace>/<year>)")
    p.add_argument("--year", type=int, required=True, help="the tax year")
    p.add_argument("--confirm", action="append", default=[], metavar="KEY=VALUE",
                   help="settle a question only you can answer, kept for later runs: fair_rental_days=365, "
                        "personal_use_days=0, rent_all_year=yes, rent=AMOUNT, earlier_policy=AMOUNT (0: none), "
                        "dues=AMOUNT, cleaning=AMOUNT, repairs=AMOUNT")
    p.set_defaults(func=cmd_rental)
    p = sub.add_parser("qbi", help="a year's Form 8995, the qualified business income deduction",
                       description=cmd_qbi.__doc__)
    p.add_argument("--year", type=int, required=True, help="the tax year")
    p.add_argument("--confirm", action="append", default=[], metavar="KEY=VALUE",
                   help="whether a business counts, kept for later runs: rental=business|not, "
                        "k1_<the EIN's last four digits>=business|not")
    p.add_argument("--layout", action="store_true",
                   help="also each K-1's Section 199A statement rows: what each is and its sign, masked")
    p.set_defaults(func=cmd_qbi)
    p = sub.add_parser("estimates", help="a year's estimated tax against the safe harbor, quarter by quarter",
                       description=cmd_estimates.__doc__)
    p.add_argument("--year", type=int, required=True, help="the tax year")
    p.add_argument("--confirm", action="append", default=[], metavar="KEY=VALUE",
                   help="kept for later runs: withheld=AMOUNT (the year's federal withholding, the last paychecks "
                        "included), paid_YYYY-MM-DD=AMOUNT (an estimated payment), tax=AMOUNT (the year's own tax)")
    p.set_defaults(func=cmd_estimates)
    p = sub.add_parser("ira", help="a year's IRA deductions and Roth IRA limit at the year's projected income",
                       description=cmd_ira.__doc__)
    p.add_argument("--year", type=int, required=True, help="the tax year")
    p.add_argument("--confirm", action="append", default=[], metavar="KEY=VALUE",
                   help="kept for later runs: other=AMOUNT (the year's income besides the wages)")
    p.set_defaults(func=cmd_ira)
    p = sub.add_parser("moves", help="a year's tax-saving moves, ranked by dollars and deadline",
                       description=cmd_moves.__doc__)
    p.add_argument("--year", type=int, required=True, help="the tax year")
    p.add_argument("--confirm", action="append", default=[], metavar="KEY=VALUE",
                   help="kept for later runs: plan_cap=N, rental_tax=AMOUNT, charity=AMOUNT, other=AMOUNT, "
                        "done_MOVE=yes (401k, losses, rental_tax, spouse_ira, own_ira, charity)")
    p.add_argument("--show", action="store_true", help="print the amounts, only to a terminal")
    p.set_defaults(func=cmd_moves)
    p = sub.add_parser("cash", help="cash on hand by account and what's set aside against it (the Budget tab)",
                       description=cmd_cash.__doc__)
    p.add_argument("--set", action="append", default=[], metavar="LAST4=AMOUNT",
                   help="an account's cash: its last 4 characters only (repeatable)")
    p.add_argument("--label", default="", help="a short name for the accounts given with --set")
    p.add_argument("--kind", choices=["taxable", "retirement"], default="taxable",
                   help="whether the accounts given with --set are taxable or retirement (default: taxable)")
    p.add_argument("--date", metavar="YYYY-MM-DD", help="the day the cash was counted (default: today)")
    p.add_argument("--bucket", action="append", default=[], metavar="NAME=TARGET[:SETASIDE]",
                   help="a set-aside: its target, and how much is already put by (repeatable)")
    p.set_defaults(func=cmd_cash)
    p = sub.add_parser("sales", help="a year's stock sales: Schedule D, wash sale windows, the room left for losses",
                       description=cmd_sales.__doc__)
    p.add_argument("paths", nargs="*", help="each account's exported trade history, and its Realized Gain/Loss "
                                            "files (CSVs)")
    p.add_argument("--year", type=int, required=True, help="the tax year")
    p.add_argument("--confirm", action="append", default=[], metavar="KEY=VALUE",
                   help="kept for later runs: realized_short=AMOUNT, realized_long=AMOUNT, distributions=AMOUNT, "
                        "carry_short=AMOUNT, carry_long=AMOUNT, accounts_complete=yes, loss_SYMBOL_YYYY-MM-DD=yes "
                        "(ordinary dividends go to `taxtrace agi --confirm ordinary_dividends=AMOUNT`)")
    p.add_argument("--replace", action="store_true",
                   help="write the year even when it reads fewer accounts' realized files than the saved one has")
    p.set_defaults(func=cmd_sales)
    p = sub.add_parser("jobchange", help="a year's return with a change of job against the year without one",
                       description=cmd_jobchange.__doc__)
    p.add_argument("--year", type=int, required=True, help="the tax year")
    p.add_argument("--confirm", action="append", default=[], metavar="KEY=VALUE",
                   help="kept for later runs: leave=YYYY-MM-DD, start=YYYY-MM-DD, new_salary=AMOUNT, sign_on=AMOUNT, "
                        "payout=AMOUNT, percent=N, new_percent=N, loan=AMOUNT, loan_repaid=yes|no, other=AMOUNT")
    p.add_argument("--show", action="store_true", help="print the amounts, only to a terminal")
    p.set_defaults(func=cmd_jobchange)
    p = sub.add_parser("vul", help="what a variable universal life policy costs, as shares of its statement's figures",
                       description=cmd_vul.__doc__)
    p.add_argument("paths", nargs="+", help="the policy's annual statements or in-force illustrations (PDFs)")
    p.set_defaults(func=cmd_vul)
    p = sub.add_parser("todo", help="the money and tax to-dos in todo.md, by due date", description=cmd_todo.__doc__)
    p.add_argument("--due", type=int, nargs="?", const=7, default=None, metavar="DAYS",
                   help="only the overdue items and those due in the next DAYS days (default: 7)")
    p.set_defaults(func=cmd_todo)
    p = sub.add_parser("budget", help="the household budget against what was spent, from bank and card exports",
                       description=cmd_budget.__doc__)
    where = argparse.ArgumentParser(add_help=False)
    where.add_argument("--dir", help="the budget folder (default: <workspace>/budget)")
    acts = p.add_subparsers(dest="action", required=True)
    a = acts.add_parser("init", parents=[where], help="write a made-up sample budget, rules and month to try")
    a.add_argument("--year", type=int, help="the sample's year (default: this one)")
    a.add_argument("--force", action="store_true", help="write over a sample already there")
    a = acts.add_parser("import", parents=[where],
                        help="read a month's CSV export or pipe-separated transactions into the budget")
    a.add_argument("file", help="the export (CSV) or a pipe-separated list: date | account | payee | category | "
                                "amount | flags")
    a.add_argument("--month", required=True,
                   help="the month the rows belong to, YYYY-MM (rows outside it are left out)")
    a.add_argument("--source", help="a name for this export (default: the file's name); importing it again "
                                    "replaces what it gave before")
    a.add_argument("--trial", action="store_true", help="a try-out month before the plan's year: shown on its own, "
                                                        "never in the year's totals")
    a.add_argument("--sign", choices=["spend-negative", "spend-positive"],
                   help="how the CSV's amount column writes spending (default: read off the rows)")
    a.add_argument("--no-keep", action="store_true", help="don't copy the file to the private statements folder")
    a = acts.add_parser("rules", parents=[where], help="list the payee rules, add one, or list unmatched payees")
    a.add_argument("--add", metavar="RULE", help='a rule: "payee words -> line", "words -> EXCLUDE", '
                                                '"words -> EXCLUDE ONE-OFF"')
    a.add_argument("--unmatched", action="store_true", help="the payees no rule matches, with their row counts")
    a.add_argument("--month", help="--unmatched: only this month, YYYY-MM")
    a = acts.add_parser("basis", parents=[where],
                        help="how a line's budget was set: the method, the period, a note and the past payments it "
                             "came from (the Budget tab's info icon)")
    a.add_argument("line", nargs="?", help="a line, sub-line or fund (without it: which ones have a basis)")
    a.add_argument("--method", help="how the budget was set, in words: an average of the last months, a quote, "
                                    "a decision")
    a.add_argument("--period", help="the period it covers, such as 2030-08 to 2030-10")
    a.add_argument("--note", help="anything else worth knowing")
    a.add_argument("--amount-per-month", help="the monthly figure the past payments came to")
    a.add_argument("--items-from", metavar="FILE", help="the past payments, from a pipe-separated or CSV transactions "
                                                         "file (replaces the ones recorded)")
    a.add_argument("--clear", action="store_true", help="remove the basis")
    a = acts.add_parser("check", parents=[where],
                        help="the budget file against CSV exports of a spreadsheet's copy of it: every figure on "
                             "which they disagree (reads only; exit 0 agree, 1 differ, 2 unreadable)")
    a.add_argument("--sheet", action="append", metavar="PATH",
                   help="an export to use in place of the map's file of the same name (repeat for several)")
    a.add_argument("--map", metavar="PATH", help="the map (default: sheet-map.toml in the budget folder)")
    a.add_argument("--tolerance", metavar="AMOUNT", help="differences up to this are the same figure (default: the "
                                                         "map's, else 0.50)")
    a = acts.add_parser("status", parents=[where],
                        help="each line's budget, spent, remaining, share used and pace, for a month or the year")
    a.add_argument("--month", help="YYYY-MM, or ytd for the year to date (default: the year to date once it has a "
                                   "month imported, else the latest month)")
    p.set_defaults(func=cmd_budget)
    p = sub.add_parser("foreign", help="a year's foreign side in dollars: a property sold abroad, the tax kept there, "
                                       "the accounts' interest and balances", description=cmd_foreign.__doc__)
    p.add_argument("--year", type=int, required=True, help="the tax year")
    p.add_argument("--confirm", action="append", default=[], metavar="KEY=VALUE",
                   help="settle a question only you can answer, kept for later runs: owner=self|spouse|joint|other, "
                        "improvement_dates=YYYY-MM-DD,..., use=investment|personal|rental, "
                        "filing=joint|single|separate|head, joint_<last four>=yes|no (for the FBAR), "
                        "bank_<statements' file name's first word>=<name>; <mailing address> (for the FBAR), "
                        "tds_<a quarter's last day, YYYYMMDD>=taken|not (TDS beyond the statements', per Form 26AS), "
                        "method=paid|accrued (Form 1116's box; accrued binds later years), "
                        "carryover=none (no earlier return carries foreign tax in)")
    p.set_defaults(func=cmd_foreign)
    p = sub.add_parser("fbar", help="each spouse's FBAR for a year, item by item, from the foreign side",
                       description=cmd_fbar.__doc__)
    p.add_argument("--year", type=int, required=True, help="the tax year")
    p.set_defaults(func=cmd_fbar)
    p = sub.add_parser("agi", help="a year's federal adjusted gross income, against the filed return when there is one",
                       description=cmd_agi.__doc__)
    p.add_argument("--year", type=int, required=True, help="the tax year")
    p.add_argument("--confirm", action="append", default=[], metavar="KEY=AMOUNT",
                   help="for box 10's dependent care benefits: care_expenses=AMOUNT, spouse_earned=AMOUNT; until the "
                        "year's 1099-DIV is read, the broker's year-to-date ordinary_dividends=AMOUNT (line 3b) and "
                        "qualified_dividends=AMOUNT (otherwise taxed at ordinary rates); a 1099-DIV read wins")
    p.set_defaults(func=cmd_agi)
    p = sub.add_parser("yoy", help="a year against the one before: documents that haven't come, lines that moved",
                       description=cmd_yoy.__doc__)
    p.add_argument("--year", type=int, required=True, help="the tax year")
    p.set_defaults(func=cmd_yoy)
    p = sub.add_parser("tax", help="a year's Form 1040 lines 12e to 24 and Form 1116's credit, against a filed return",
                       description=cmd_tax.__doc__)
    p.add_argument("--year", type=int, required=True, help="the tax year")
    p.set_defaults(func=cmd_tax)
    p = sub.add_parser("d400", help="North Carolina's Form D-400 for a year, with Schedules S and A",
                       description=cmd_d400.__doc__)
    p.add_argument("--year", type=int, required=True, help="the tax year")
    p.add_argument("--confirm", action="append", default=[], metavar="KEY=VALUE",
                   help="children=N, or an amount: additions, deductions, us_interest, property_tax, charity, medical, "
                        "credits, use_tax, estimated, extension. Kept for later runs")
    p.set_defaults(func=cmd_d400)
    p = sub.add_parser("entry", help="a year's entry sheet: what the return asks for, to type into a filing site",
                       description=cmd_entry.__doc__)
    p.add_argument("--year", type=int, required=True, help="the tax year")
    p.add_argument("--expect", action="append", default=[], metavar="KIND=WORDS",
                   help="a form to wait for that last year's forms don't show: 1098=Acme Mortgage, 1099=5678 (words of "
                        "its payer, lender, partnership, account or file name; K-1 and W-2 too). Kept until it's read")
    p.set_defaults(func=cmd_entry)
    from . import nonres_cli

    nonres_cli.register(sub)
    p = sub.add_parser("passive", help="each passive activity's year, from the saved returns and K-1s",
                       description=cmd_passive.__doc__)
    p.add_argument("--year", type=int, help="the tax year (default: the latest year of the K-1s read)")
    p.add_argument("--confirm", action="append", default=[], metavar="KEY=VALUE",
                   help="settle what Form 8582's special allowance needs, kept for later runs: magi=AMOUNT "
                        "(modified adjusted gross income), lived_apart=yes|no (married filing separately)")
    p.set_defaults(func=cmd_passive)
    p = sub.add_parser("insights", help="what the Insights screen can chart, year by year (no amounts)",
                       description=cmd_insights.__doc__)
    p.set_defaults(func=cmd_insights)
    p = sub.add_parser("keychain", help="approve Keychain reads with Apple Watch or Touch ID (macOS)",
                       description=cmd_keychain.__doc__)
    p.add_argument("action", choices=["setup", "status", "read", "check", "store", "release"],
                   help="setup: build the helper and move entries over; status: how each entry is read now; "
                        "read: give another tool an entry setup moved, once approved; check: which ways of "
                        "approving (Touch ID, Apple Watch, password) macOS offers now; store: save a document "
                        "password (asked for unechoed) as an entry read with Apple Watch or Touch ID; release: "
                        "move an API key back to reading without a prompt (one approval)")
    p.add_argument("--try", dest="attempt", action="store_true",
                   help="check: also show one Touch ID / Apple Watch prompt and print what came back")
    p.add_argument("item", nargs="?", help="read, release: the Keychain item (e.g. anthropic); store: the entry's name "
                                           "(a file name, its issuer, or default)")
    p.add_argument("--for", dest="caller", metavar="TOOL", help="read: the tool asking, named in the prompt")
    p.add_argument("--keychain", default="anthropic", help="the chat's API key item to include (default: anthropic)")
    p.add_argument("--account", action="append", default=[], metavar="FILE NAME",
                   help="also move a file's own entry (repeatable); the default entry is always moved")
    p.set_defaults(func=cmd_keychain)
    p = sub.add_parser("ui", help="open the workspace and a chat in the browser", description=cmd_ui.__doc__)
    p.add_argument("--port", type=int, default=8766, help="port on 127.0.0.1 (default: 8766)")
    p.add_argument("--no-open", action="store_true", help="don't open the browser")
    p.add_argument("--models", default="local",
                   help="the chat's models, tried in this order (default: local, this Mac only; also claude, agy and "
                        "gemini: agy with a Gemini model)")
    p.add_argument("--keychain", default="anthropic",
                   help="Keychain item with the Anthropic API key, if ANTHROPIC_API_KEY isn't set (default: anthropic)")
    p.add_argument("--privacy", choices=PRIVACY_CHOICES, default="masked",
                   help="what Claude and agy see: masked (default: every digit and name masked) or amounts (money, "
                        "rates and ordinary dates kept, with taxtrace's saved figures; SSNs, EINs, account numbers, "
                        "birth dates and names still masked)")
    p.add_argument("--view", metavar="TABS",
                   help="a view-only page of just these tabs (budget, insights; comma-separated, the first opens): "
                        "the server answers only what they read and refuses every change, e.g. --view "
                        "budget,insights --port 8767")
    p.set_defaults(func=cmd_ui)
    p = sub.add_parser("models", help="which of the chat's models are ready, and why one isn't",
                       description=cmd_models.__doc__)
    p.add_argument("--models", default="local", help="the models to look at, as for `ui`")
    p.add_argument("--keychain", default="anthropic", help="Keychain item with the Anthropic API key, as for `ui`")
    p.add_argument("--privacy", choices=PRIVACY_CHOICES, default="masked", help="as for `ui`")
    p.set_defaults(func=cmd_models)
    f8843_cli.register(sub)
    from . import residency_cli  # its own module, like 8843's

    residency_cli.register(sub)
    p = sub.add_parser("mcp", help="run the MCP server (the same as `taxtrace-mcp`): masked workspace views for "
                                   "Claude or another assistant", description=cmd_mcp.__doc__)
    p.set_defaults(func=cmd_mcp)
    p = sub.add_parser("service", help="keep `taxtrace ui` running: start it at login, restart it if it stops "
                                       "(macOS)", description=cmd_service.__doc__)
    p.add_argument("action", choices=["install", "uninstall", "status"])
    p.add_argument("--port", type=int, default=8766, help="install: port on 127.0.0.1 (default: 8766)")
    p.add_argument("--models", default="local", help="install: the chat's models, as for `ui`")
    p.add_argument("--keychain", default="anthropic", help="install: Keychain item with the Anthropic API key")
    p.add_argument("--privacy", choices=PRIVACY_CHOICES, default="masked",
                   help="install: what Claude and agy see, as for `ui`")
    p.add_argument("--view", metavar="TABS",
                   help="a view-only page, as for `ui`: its own login item beside the full page's, so install, "
                        "uninstall and status each name the same tabs")
    p.set_defaults(func=cmd_service)
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except workspace.InsideGitRepo as err:
        print(err, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
