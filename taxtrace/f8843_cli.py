"""`taxtrace 8843`: the IRS's Form 8843 (for F-1 and J-1 students), filled on this computer."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import f8843_form

# lines that name or place the person: `check` says they are filled, never what they say
PERSONAL = {"first", "last", "abroad", "us_address", "2", "3a", "9", "10", "14"}
SECRET = {"tin", "3b"}  # the taxpayer ID and the passport number


def lines(values: dict[str, str | bool]) -> list[tuple[str, str]]:
    """The filled form's values by the line they sit on, in the form's order, personal ones as "(filled)"."""
    from . import f8843

    out = []
    for key, name in f8843.LINE.items():
        value = values.get(f8843.P1 + name)
        if value is not None:
            out.append((key, "(filled, not shown)" if key in SECRET else "(filled)" if key in PERSONAL else str(value)))
    out += [(f"11 ({y})", str(values[f8843.P1 + name])) for y, name in f8843.LINE11.items()
            if f8843.P1 + name in values]
    for line, (yes, no) in f8843.YES_NO.items():
        out.append((str(line), "Yes" if values.get(f8843.P1 + yes) else "No" if values.get(f8843.P1 + no) else ""))
    return out


def _check(answers) -> int:
    """What `fill` would put on the form, and its reasoning, printed: no PDF, no ID or name."""
    from . import f8843

    try:
        r = f8843.build(answers)
    except f8843.Invalid as e:
        print(f"refused: {e}")
        return 2
    print(f"Form 8843 for {answers.year}: line 4b {r.excluded}; total {f8843.show(r.total)} of 183; "
          + ("see a professional (the answer turns on what wasn't given)" if r.unsure else
             "a resident under the test" if r.resident else "not a resident under the test"))
    for y, n in sorted(r.counted.items(), reverse=True):
        print(f"  {y}: {f8843.show(n)} counted")
    for key, value in lines(r.values):
        print(f"  line {key}: {value}")
    for n in r.notes:
        print(f"  ! {n}")
    return 0


def cmd_8843(args: argparse.Namespace) -> int:
    """`fields` lists the form's fillable fields; `fill ANSWERS.json OUT.pdf` fills the form from a file of answers
    (the questionnaire's own names, see f8843.py) and writes a PDF to print, sign and mail yourself; `check
    ANSWERS.json` prints what `fill` would put on each line and why (line 4b, the day count, the notes), without a PDF
    and without the names, addresses, passport number or taxpayer ID. taxtrace files nothing."""
    if args.action == "fields":
        for f in f8843_form.fields():
            print(f"p{f['page']} {f['type']:8} {f['name']}  {f['rect']}  {f['on'] or ''}  max={f['max']}")
        return 0
    if not args.answers or (args.action == "fill" and not args.out):
        print("taxtrace 8843 fill ANSWERS.json OUT.pdf, or taxtrace 8843 check ANSWERS.json", file=sys.stderr)
        return 2
    from . import f8843

    try:
        answers = f8843.Answers.from_json(json.loads(Path(args.answers).read_text()))
    except f8843.Invalid as e:
        print(f"taxtrace 8843: {e}", file=sys.stderr)
        return 2
    if args.action == "check":
        return _check(answers)
    try:
        pdf = f8843.make_pdf(answers)
    except f8843.Invalid as e:
        print(f"taxtrace 8843: {e}", file=sys.stderr)
        return 2
    out = Path(args.out)
    out.write_bytes(pdf)
    print(f"wrote {out}: Form 8843 for {answers.year}. Print it, sign it and mail it yourself; taxtrace files nothing.",
          file=sys.stderr)
    return 0


def register(sub) -> None:
    p = sub.add_parser("8843", help="fill Form 8843 (F-1/J-1 students) into a PDF to print, sign and mail, or check "
                                    "what it would say", description=cmd_8843.__doc__)
    p.add_argument("action", choices=["fields", "fill", "check"])
    p.add_argument("answers", nargs="?", help="fill, check: a JSON file of answers")
    p.add_argument("out", nargs="?", help="fill: where to write the PDF")
    p.set_defaults(func=cmd_8843)
