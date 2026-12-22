"""`taxtrace 1042s` and `taxtrace handoff`: read a nonresident student's Forms 1042-S, then lay out where each W-2,
1042-S and 1099-INT amount goes on Form 1040-NR, to take into the tool they file with."""

from __future__ import annotations

import argparse
import json

from . import nonres, redact, saved_forms, text, workspace

HANDOFF = "handoff"  # <workspace>/handoff/<year>.md


def cmd_1042s(args: argparse.Namespace) -> int:
    """Read every Form 1042-S (Foreign Person's U.S. Source Income Subject to Withholding) into <workspace>/forms:
    the income code, gross income, exemption code, tax rate, tax withheld, and the payer and country.

    The values go only to that folder. What's printed is masked: which boxes have values, the checks that failed and
    the questions, and with --layout each value's text and where it sits.
    """
    from . import cli, f1042s, k1

    home = workspace.outside_git(workspace.home())
    terms = workspace.redact_terms()

    def masked(line: str) -> str:
        return redact.redact(line, terms).text.strip()

    out, written, failed = home / workspace.FORMS, 0, 0
    for doc in cli._documents(args):
        name = redact.redact(doc.name, terms, bare_years=True).text
        try:
            pages, password = cli._unlocked(doc)
        except text.UnsupportedDocument as err:
            print(f"{name}: skipped, {err}")
            continue
        forms = [n for n, page in enumerate(pages, 1) if f1042s.is_form(page)]
        if not forms or doc.suffix.lower() not in text.PDF_SUFFIXES:
            continue
        words = {n: text.words(doc, n, password) for n in forms}
        found = f1042s.read(doc.name, words)
        for f in found:
            problems = k1.verify(f, words[f.page])
            failed += bool(f.failed or problems)
            print(f"{name} p{f.page}: {f.year or '?'} Form 1042-S, income code {masked(f.code('1')) or '?'}, values in "
                  f"boxes {', '.join([*f.codes, *f.amounts]) or 'none'}; {len(f.checks) - len(f.failed)} of "
                  f"{len(f.checks)} checks pass, {len(f.questions)} questions"
                  + (f"; a second copy of p{f.copy_of}'s, counted once" if f.copy_of else ""))
            for c in f.failed:
                print(f"  failed: {c.what}" + (f" ({masked(f.hide_country(c.quote))})" if c.quote else ""))
            for p in problems:
                print(f"  failed: {masked(f.hide_country(p))}")
            for q in f.questions:
                print(f"  question: {q.text}" + (f" ({masked(f.hide_country(q.quote))})" if q.quote else ""))
            if args.layout:
                for box, v in {**f.codes, **f.amounts}.items():
                    # a country code can be a word the masking keeps (IN), and it is the person's own
                    print(f"  box {box}: {'**' if box == '13b' else masked(v.quote)} at {v.top}, {v.x0}")
        if found:
            saved_forms.save(out, doc.stem, [f.to_json() for f in found], {"1042-S"})
            written += 1
    print(f"wrote to {out}" if written else "no 1042-Ss found")
    return 1 if failed else 0


def latest_year(home) -> int | None:
    """The newest year with a W-2 or 1042-S read."""
    rows = nonres.load_all(home)
    years = [r["year"] for r in rows if r.get("form") in ("W-2", "1042-S") and isinstance(r.get("year"), int)]
    return max(years, default=None)


def cmd_handoff(args: argparse.Namespace) -> int:
    """The nonresident hand-off sheet for a year, into <workspace>/handoff/<year>.md: each amount on the W-2s, 1042-Ss
    and 1099-INTs read, the Form 1040-NR line or Schedule OI item it belongs to, and the mistakes to avoid.

    Run `taxtrace w2` and `taxtrace 1042s` first. taxtrace works out no tax and files nothing. What's printed is
    masked: the lines and flags, never a value or a name; the real values are in the file and on the page's Entry
    sheet tab. With --masked it prints, as JSON, exactly what the MCP tool get_handoff gives an assistant, and writes
    nothing.
    """
    from . import review

    if args.masked:
        from . import nonres_web

        print(json.dumps(nonres_web.masked_view(args.year), indent=2))
        return 0
    home = workspace.outside_git(workspace.home())
    year = args.year or latest_year(home)
    if year is None:
        print("the W-2s and 1042-Ss read have no tax year: name it, such as `taxtrace handoff 2026`"
              if any(r["form"] in ("W-2", "1042-S") for r in nonres.load_all(home)) else
              "no W-2 or 1042-S read yet: run `taxtrace w2` and `taxtrace 1042s` first")
        return 1
    sheet = nonres.build(year, nonres.load(home, year))
    mask = review.masker()
    print(f"{year} hand-off sheet: " + ", ".join(f"{n} {kind}" for kind, n in sheet.documents.items() if n))
    for line in sheet.lines:
        what, value = nonres.masked_entry(line, mask)
        print(f"  {line.where}: {what} = {value or '-'} ({line.source}, page {line.page})")
    for flag in sheet.flags:
        print(f"  watch: {flag.title}")
    out = home / HANDOFF
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{year}.md").write_text(nonres.to_markdown(sheet))
    print(f"wrote to {out / f'{year}.md'}")
    return 0


def register(sub) -> None:
    p = sub.add_parser("1042s", help="read Forms 1042-S (scholarship or treaty pay of a nonresident student)",
                       description=cmd_1042s.__doc__)
    p.add_argument("paths", nargs="*", help="documents or folders (default: the workspace)")
    p.add_argument("--layout", action="store_true", help="also print each value's text and where it sits")
    p.set_defaults(func=cmd_1042s)
    p = sub.add_parser("handoff", help="where a nonresident student's W-2, 1042-S and 1099-INT amounts go on the "
                                       "1040-NR, for the tool they file with", description=cmd_handoff.__doc__)
    p.add_argument("year", nargs="?", type=int, help="tax year (default: the latest with a W-2 or 1042-S)")
    p.add_argument("--masked", action="store_true",
                   help="print the masked sheet the MCP tool get_handoff returns, as JSON, and write nothing")
    p.set_defaults(func=cmd_handoff)
