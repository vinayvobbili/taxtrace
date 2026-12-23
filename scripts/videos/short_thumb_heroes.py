"""The picture on each Short's thumbnail: one zoomed, simplified card of the ONE key piece of the feature's page (a few
big figures and one row), in taxtrace's own look (white cards, teal and green, the green "Recognised" and amber "Next"
tags), readable at phone-grid size. No browser frame, no address bar, no paragraphs. Made-up data only (Initech,
Globex Bank, round amounts). short_thumb.py calls `hero(name)`; the styles are short_thumb_heroes.css.
"""

from __future__ import annotations

import html


def tag(text: str, colour: str = "teal") -> str:
    return f'<em class="tag {colour}">{html.escape(text)}</em>'


def tiles(items: tuple[tuple[str, str, str], ...]) -> str:
    """A row of stat tiles: (figure, label, colour) each."""
    return '<div class="tiles">' + "".join(f'<div class="tile {c}"><b>{html.escape(n)}</b><small>{html.escape(t)}'
                                           f'</small></div>' for n, t, c in items) + "</div>"


def row(title: str, sub: str, right: str, cls: str = "") -> str:
    return (f'<div class="row {cls}"><span><b>{html.escape(title)}</b><small>{html.escape(sub)}</small></span>'
            f'{right}</div>')


def sheet(inner: str, cls: str = "") -> str:
    return f'<div class="hero"><div class="sheet {cls}">{inner}</div></div>'


def import_files() -> str:
    stats = tiles((("4", "files", "ink"), ("2", "recognised", "green"), ("0", "to check", "amber"),
                   ("2", "skipped", "grey")))
    return sheet(stats + row("1099-INT", "Globex Bank \u2192 2026", tag("Recognised", "green")))


def todo_moves() -> str:
    todo = row("Pay Q4 estimated tax", "Due Jan 15", tag("Next", "amber"), "first")
    move = row("Max out your IRA", "By Apr 15", tag("Saves $1,300", "green"))
    return sheet(f'<div class="head">\u2611 To do</div>{todo}<div class="head">\u2605 Best move</div>{move}')


def entry_line() -> str:
    line = ('<div class="line"><small>Form 1040 \u00b7 line 1a</small><div class="val"><b>Wages</b>'
            '<b class="num">$85,000</b></div></div>')
    source = '<div class="src">From W-2 Initech \u00b7 box 1 \u00b7 page 1</div>'
    return sheet(line + source, "entry")


def chat() -> str:
    ask = '<div class="ask">Where\u2019s my interest income?</div>'
    answer = ('<div class="answer"><p>Your <b>1099-INT</b> from</p><p>Globex Bank: <b>$1,200</b></p>'
              '<div class="src">Open page 1 \u00b7 box 1</div></div>')
    return f'<div class="hero chat">{ask}{answer}</div>'


def form_8843() -> str:
    head = '<div class="formhead"><b>Form 8843</b>' + tag("2026", "teal") + "</div>"
    fields = "".join(f'<div class="field"><small>{a}</small><b>{b}</b></div>'
                     for a, b in (("Visa", "F-1 student"), ("Days excluded", "210")))
    tick = '<div class="tick"><i>\u2713</i>No green card applied for</div>'
    return sheet(head + f'<div class="fields">{fields}</div>' + tick)


def residency() -> str:
    stats = tiles((("210", "days here", "ink"), ("0", "counted", "green"), ("183", "needed", "grey")))
    verdict = row("183-day test", "Not met: likely a nonresident", tag("1040-NR", "teal"))
    return sheet(stats + verdict)


def handoff() -> str:
    rows = "".join(f'<div class="ho"><span><b>{a}</b><small>{b}</small></span><i>\u2192 line {c}</i>'
                   f'<b class="num">{d}</b></div>'
                   for a, b, c, d in (("Wages", "W-2 box 1", "1a", "$18,000"),
                                      ("Tax withheld", "W-2 box 2", "25a", "$1,500")))
    return sheet(f'<div class="head">Hand-off sheet \u00b7 1040-NR</div>{rows}'
                 f'<div class="stamp">Ready to hand off</div>')


HEROES = {"import": import_files, "todo_moves": todo_moves, "entry_sheet": entry_line, "chat": chat,
          "form_8843": form_8843, "residency": residency, "handoff": handoff}


def hero(name: str) -> str:
    """The picture (HTML) a spec's `hero` names."""
    return HEROES[name]()
