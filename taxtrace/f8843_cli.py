"""`taxtrace 8843`: the IRS's Form 8843 (for F-1 and J-1 students), filled on this computer."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import f8843_form


def cmd_8843(args: argparse.Namespace) -> int:
    """`fields` lists the form's fillable fields; `fill ANSWERS.json OUT.pdf` fills the form from a file of answers
    (the questionnaire's own names, see f8843.py) and writes a PDF to print, sign and mail yourself. taxtrace files
    nothing."""
    if args.action == "fields":
        for f in f8843_form.fields():
            print(f"p{f['page']} {f['type']:8} {f['name']}  {f['rect']}  {f['on'] or ''}  max={f['max']}")
        return 0
    if not args.answers or not args.out:
        print("taxtrace 8843 fill ANSWERS.json OUT.pdf", file=sys.stderr)
        return 2
    from . import f8843

    answers = f8843.Answers.from_json(json.loads(Path(args.answers).read_text()))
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
    p = sub.add_parser("8843", help="fill Form 8843 (F-1/J-1 students) into a PDF to print, sign and mail",
                       description=cmd_8843.__doc__)
    p.add_argument("action", choices=["fields", "fill"])
    p.add_argument("answers", nargs="?", help="fill: a JSON file of answers")
    p.add_argument("out", nargs="?", help="fill: where to write the PDF")
    p.set_defaults(func=cmd_8843)
