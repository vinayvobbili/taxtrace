# ruff: noqa: E501
"""Original drawn pictures for the videos' warm opening: small SVG illustrations on made-up data (Initech, Globex,
Boulder, round figures), in taxtrace's teal look. No real site's logo, colours or page is imitated.

    art("pdf_folder")   # the SVG markup of one picture (viewBox 560 x 420)

The opening shows at most three, each with a label of at most two words; the narration carries the rest.
"""

from __future__ import annotations

INK, PAPER, TEAL, SKY, INDIGO, AMBER, PINK, GREEN, MIST, RED = (
    "#10302a", "#f3fbf8", "#14b8a6", "#0ea5e9", "#6366f1", "#f59e0b", "#ec4899", "#10b981", "#cfe6df", "#e5484d")
FONT = 'font-family="-apple-system, Helvetica, Arial, sans-serif"'


def svg(body: str) -> str:
    return (f'<svg viewBox="0 0 560 420" xmlns="http://www.w3.org/2000/svg" role="img" {FONT}>'
            f'<ellipse cx="280" cy="392" rx="210" ry="16" fill="rgba(0,0,0,.28)"/>{body}</svg>')


def paper(x, y, w, h, fill="#ffffff", stroke=TEAL, r=16, extra="") -> str:
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" '
            f'stroke-width="4" {extra}/>')


def bar(x, y, w, color=MIST, h=12) -> str:
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h / 2}" fill="{color}"/>'


def text(x, y, s, size=26, fill=INK, weight=700, anchor="start", extra="") -> str:
    return (f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
            f'text-anchor="{anchor}" {extra}>{s}</text>')


def sheet(x, y, title, tilt=0, w=200, h=250, tag="PDF", tag_color=RED) -> str:
    """A document page: a coloured corner tag, a title and lines of text."""
    return (f'<g transform="rotate({tilt} {x + w / 2} {y + h / 2})">' + paper(x, y, w, h) +
            f'<rect x="{x + 14}" y="{y + 14}" width="62" height="30" rx="8" fill="{tag_color}"/>' +
            text(x + 45, y + 36, tag, 18, "#fff", 800, "middle") + text(x + 16, y + 76, title, 22) +
            "".join(bar(x + 16, y + 96 + i * 26, w - 40 - (i % 3) * 30) for i in range(5)) + "</g>")


def pdf_folder() -> str:
    """A bulging folder, papers sticking out of it at all angles."""
    body = [f'<path d="M70 120 h140 l24 30 h256 v220 h-420 Z" fill="#d97706" stroke="{INK}" stroke-width="4" stroke-linejoin="round"/>',
            sheet(110, 60, "W-2", -12, 170, 220), sheet(250, 40, "1099-DIV", 6, 180, 230, tag_color=INDIGO),
            sheet(330, 80, "1098", 16, 160, 210, tag_color=SKY),
            f'<path d="M50 180 h460 l-26 190 h-410 Z" fill="#fbbf24" stroke="{INK}" stroke-width="4" stroke-linejoin="round"/>',
            text(280, 300, "Taxes 2026", 40, "#78350f", 800, "middle")]
    return svg("".join(body))


def page_hunt() -> str:
    """A page dense with figures and a magnifying glass over one of them."""
    body = [paper(60, 30, 380, 340)]
    for i in range(8):
        y = 70 + i * 36
        body += [bar(84, y, 150 + (i * 37) % 90), text(400, y + 12, f"{(i * 1373) % 9000 + 1000:,}", 22, "#4b6b63", 600, "end")]
    body += [f'<circle cx="360" cy="190" r="74" fill="#e6f7f3" stroke="{TEAL}" stroke-width="12"/>',
             f'<path d="M414 244 L500 330" stroke="{INK}" stroke-width="26" stroke-linecap="round"/>',
             text(360, 214, "?", 84, PINK, 900, "middle")]
    return svg("".join(body))


def cloud_chat() -> str:
    """Pages floating up into a cloud with a chat bubble on it."""
    body = [f'<path d="M120 200 a70 70 0 0 1 90 -90 a90 90 0 0 1 170 10 a70 70 0 0 1 40 140 h-280 a60 60 0 0 1 -20 -60 Z" '
            f'fill="#e0f2fe" stroke="{SKY}" stroke-width="6"/>',
            f'<rect x="210" y="130" width="160" height="80" rx="24" fill="{SKY}"/><path d="M240 208 l-8 30 30 -28 Z" fill="{SKY}"/>',
            '<circle cx="250" cy="170" r="9" fill="#fff"/><circle cx="290" cy="170" r="9" fill="#fff"/><circle cx="330" cy="170" r="9" fill="#fff"/>']
    for x, y, tilt in ((90, 290, -14), (250, 300, 6), (400, 285, 15)):
        body.append(f'<g transform="rotate({tilt} {x + 40} {y + 40})">' + paper(x, y, 80, 92, r=10) +
                    bar(x + 12, y + 18, 50, h=9) + bar(x + 12, y + 38, 40, h=9) + bar(x + 12, y + 58, 54, h=9) + "</g>")
        body.append(f'<path d="M{x + 40} {y - 10} v-26 m-12 12 l12 -12 12 12" stroke="{INDIGO}" stroke-width="6" fill="none" stroke-linecap="round" stroke-linejoin="round"/>')
    return svg("".join(body))


def odd_names() -> str:
    """Files named whatever the scanner chose."""
    names = [("scan0001.pdf", -4, RED), ("IMG_2231.pdf", 3, INDIGO), ("Document (3).pdf", -2, SKY), ("download.pdf", 4, AMBER)]
    body = []
    for i, (name, tilt, color) in enumerate(names):
        y = 30 + i * 84
        body.append(f'<g transform="rotate({tilt} 280 {y + 34})">' + paper(70, y, 420, 68, r=14) +
                    f'<rect x="88" y="{y + 14}" width="40" height="40" rx="8" fill="{color}"/>' +
                    text(146, y + 44, name, 30, INK, 650) + "</g>")
    body.append(text(530, 150, "?", 80, PINK, 900, "middle"))
    return svg("".join(body))


def passport() -> str:
    """A passport lying on a pile of tax forms."""
    body = [sheet(60, 70, "1099-INT", -10, 190, 240, tag_color=INDIGO), sheet(300, 60, "W-2", 9, 190, 240),
            '<g transform="rotate(-6 280 220)">',
            f'<rect x="190" y="100" width="190" height="250" rx="18" fill="#1e3a8a" stroke="{INK}" stroke-width="4"/>',
            '<circle cx="285" cy="210" r="46" fill="none" stroke="#fbbf24" stroke-width="5"/>',
            '<path d="M239 210 h92 M285 164 v92 M250 180 q35 14 70 0 M250 240 q35 -14 70 0" stroke="#fbbf24" stroke-width="4" fill="none"/>',
            text(285, 300, "PASSPORT", 28, "#fbbf24", 800, "middle"), "</g>"]
    return svg("".join(body))


def twice() -> str:
    """The same form, twice, with an equals sign between."""
    body = [sheet(50, 60, "W-2 Initech", -5, 200, 260), sheet(310, 60, "W-2 Initech", 5, 200, 260),
            f'<circle cx="280" cy="190" r="40" fill="{PINK}"/>',
            '<path d="M260 178 h40 M260 202 h40" stroke="#fff" stroke-width="9" stroke-linecap="round"/>']
    return svg("".join(body))


def interview() -> str:
    """Tax software's question screen: one question of many, and a Next button."""
    body = [paper(40, 30, 480, 330, fill="#ffffff", stroke=INDIGO),
            f'<rect x="42" y="32" width="476" height="50" rx="14" fill="{INDIGO}"/>',
            text(70, 66, "Question 14 of 80", 24, "#fff"), bar(70, 110, 420, MIST, 14),
            f'<rect x="70" y="110" width="74" height="14" rx="7" fill="{TEAL}"/>',
            text(70, 175, "Enter box 1 of your W-2", 30),
            paper(70, 200, 300, 56, fill=PAPER, stroke=MIST, r=10), text(90, 238, "$", 28, "#4b6b63"),
            f'<rect x="108" y="212" width="3" height="32" fill="{INK}"/>',
            f'<rect x="370" y="290" width="120" height="50" rx="25" fill="{TEAL}"/>', text(430, 324, "Next", 24, "#fff", 800, "middle")]
    return svg("".join(body))


def paper_hunt() -> str:
    """Papers scattered over a desk, a hand-drawn question mark over them."""
    body = []
    for x, y, title, tilt, color in ((40, 120, "1098", -18, SKY), (170, 90, "W-2", 8, RED), (300, 130, "1099", -6, INDIGO),
                                     (120, 170, "K-1", 14, AMBER), (330, 60, "Stub", 20, GREEN)):
        body.append(sheet(x, y, title, tilt, 160, 200, tag_color=color))
    body.append(text(280, 90, "?", 120, PINK, 900, "middle"))
    return svg("".join(body))


def due_dates() -> str:
    """A calendar page with dates circled."""
    body = [paper(70, 30, 420, 340, fill="#ffffff"), f'<rect x="72" y="32" width="416" height="66" rx="14" fill="{TEAL}"/>',
            text(280, 78, "April", 36, "#fff", 800, "middle")]
    for i in range(30):
        cx, cy = 110 + (i % 7) * 57, 134 + (i // 7) * 52
        body.append(text(cx, cy + 9, str(i + 1), 22, "#4b6b63", 600, "middle"))
        if i + 1 in (15,):
            body.append(f'<circle cx="{cx}" cy="{cy}" r="24" fill="none" stroke="{PINK}" stroke-width="5"/>')
        if i + 1 in (1, 30):
            body.append(f'<circle cx="{cx}" cy="{cy}" r="24" fill="none" stroke="{AMBER}" stroke-width="5"/>')
    return svg("".join(body))


def loose_notes() -> str:
    """Sticky notes all over, each a different job."""
    notes = [("Call the", "preparer", "#fde68a", -8, 50, 50), ("HSA", "receipts?", "#fbcfe8", 6, 300, 40),
             ("Pay Q2", "estimate", "#bae6fd", 4, 70, 210), ("Rental", "repairs", "#bbf7d0", -6, 310, 200)]
    body = []
    for one, two, color, tilt, x, y in notes:
        body.append(f'<g transform="rotate({tilt} {x + 95} {y + 75})"><rect x="{x}" y="{y}" width="190" height="150" fill="{color}" '
                    f'stroke="rgba(0,0,0,.15)" stroke-width="2"/>' + text(x + 18, y + 62, one, 28) + text(x + 18, y + 100, two, 28) + "</g>")
    return svg("".join(body))


def missed_saving() -> str:
    """A coin rolling off the edge of a table, away from a jar."""
    body = ['<rect x="20" y="290" width="380" height="22" rx="6" fill="#a16207"/>',
            f'<path d="M110 180 h110 v100 a14 14 0 0 1 -14 14 h-82 a14 14 0 0 1 -14 -14 Z" fill="#e0f2fe" stroke="{SKY}" stroke-width="5"/>',
            f'<rect x="100" y="166" width="130" height="20" rx="6" fill="{SKY}"/>']
    for cx, cy in ((140, 270), (170, 262), (198, 272), (156, 244), (186, 238)):
        body.append(f'<circle cx="{cx}" cy="{cy}" r="16" fill="#fbbf24" stroke="#b45309" stroke-width="3"/>')
    body += ['<circle cx="450" cy="340" r="34" fill="#fbbf24" stroke="#b45309" stroke-width="4"/>',
             text(450, 354, "$", 40, "#92400e", 900, "middle"),
             f'<path d="M330 260 q60 -10 90 50" fill="none" stroke="{PINK}" stroke-width="6" stroke-dasharray="4 14" stroke-linecap="round"/>']
    return svg("".join(body))


def tax_question() -> str:
    """A speech bubble with a question about a form, beside the form."""
    body = [sheet(350, 110, "Form 1040", 6, 180, 240, tag="IRS", tag_color=INDIGO),
            f'<path d="M40 60 h260 a30 30 0 0 1 30 30 v100 a30 30 0 0 1 -30 30 h-170 l-50 40 v-40 h-40 a30 30 0 0 1 -30 -30 v-100 a30 30 0 0 1 30 -30 Z" fill="{TEAL}"/>',
            text(175, 130, "Which line", 34, "#fff", 800, "middle"), text(175, 176, "does it go on?", 34, "#fff", 800, "middle")]
    return svg("".join(body))


def private_doc() -> str:
    """A tax form with a name, an address and an account number on it, and a padlock."""
    body = [paper(90, 30, 360, 330), text(116, 80, "Globex Bank", 28, INDIGO, 800), text(116, 124, "Name", 18, "#4b6b63", 600),
            bar(190, 110, 200, "#fecaca", 18), text(116, 166, "Address", 18, "#4b6b63", 600), bar(200, 152, 190, "#fecaca", 18),
            text(116, 208, "Account", 18, "#4b6b63", 600), bar(210, 194, 150, "#fecaca", 18), bar(116, 246, 280), bar(116, 274, 220),
            f'<rect x="380" y="230" width="110" height="96" rx="16" fill="{AMBER}" stroke="{INK}" stroke-width="4"/>',
            f'<path d="M400 230 v-26 a35 35 0 0 1 70 0 v26" fill="none" stroke="{INK}" stroke-width="10"/>',
            f'<circle cx="435" cy="272" r="11" fill="{INK}"/><rect x="430" y="276" width="10" height="26" rx="4" fill="{INK}"/>']
    return svg("".join(body))


PICTURES = {f.__name__: f for f in (pdf_folder, page_hunt, cloud_chat, odd_names, passport, twice, interview, paper_hunt,
                                    due_dates, loose_notes, missed_saving, tax_question, private_doc)}


def art(name: str) -> str:
    return PICTURES[name]()
