"""The IRS's own Form 8843 PDF (taxtrace/forms/f8843.pdf, a copy of https://www.irs.gov/pub/irs-pdf/f8843.pdf) and its
fillable fields: what they are called, where they sit, and the filling itself. Nothing here knows what a student is;
`f8843.py` decides which field gets which answer."""

from __future__ import annotations

import io
from importlib import resources

from pypdf import PdfReader, PdfWriter


def template() -> bytes:
    return resources.files("taxtrace").joinpath("forms/f8843.pdf").read_bytes()


def fields(data: bytes | None = None) -> list[dict]:
    """Every fillable field in page order: its full name, type ("text", "checkbox"), page and box position, and for a
    checkbox the value that ticks it."""
    reader = PdfReader(io.BytesIO(data or template()))
    out = []
    for number, page in enumerate(reader.pages, start=1):
        for annot in page.get("/Annots") or []:
            a = annot.get_object()
            if a.get("/Subtype") != "/Widget":
                continue
            name, parent = a.get("/T"), a.get("/Parent")
            while parent is not None:  # a field's full name runs through its parents
                p = parent.get_object()
                name = f"{p.get('/T')}.{name}" if p.get("/T") else name
                parent = p.get("/Parent")
            kind = a.get("/FT") or (a.get("/Parent").get_object().get("/FT") if a.get("/Parent") else None)
            on = [k for k in (a.get("/AP", {}).get("/N") or {}) if k != "/Off"] if kind == "/Btn" else []
            out.append({"name": str(name), "type": "checkbox" if kind == "/Btn" else "text", "page": number,
                        "rect": [round(float(v)) for v in a["/Rect"]], "on": str(on[0]) if on else "",
                        "tip": str(a.get("/TU") or ""), "max": int(a.get("/MaxLen") or 0)})
    return out


def fill(values: dict[str, str | bool], data: bytes | None = None) -> bytes:
    """The form with `values` typed in: text for a text field, True to tick a checkbox. A name the form doesn't have is
    an error, so a changed form can't silently lose an answer."""
    known = {f["name"]: f for f in fields(data)}
    unknown = sorted(set(values) - set(known))
    if unknown:
        raise KeyError(f"Form 8843 has no field named {', '.join(unknown)}")
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(data or template())))
    for number, page in enumerate(writer.pages, start=1):
        here = {n: v for n, v in values.items() if known[n]["page"] == number}
        marks = {n: str(v) for n, v in here.items() if known[n]["type"] == "text" and v not in ("", None)}
        marks.update({n: known[n]["on"] for n, v in here.items() if known[n]["type"] == "checkbox" and v})
        if marks:
            writer.update_page_form_field_values(page, marks, auto_regenerate=False)
    writer.set_need_appearances_writer(True)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()
