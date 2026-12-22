"""A Short's PDF moment: press the page's button that makes a PDF, take the file the page really made, and lay its first
page over the page the way a viewer would open it (headless Chromium has no PDF viewer, and a download shows nothing).
The picture is pdftoppm's render of the page's own output; the overlay is only a dimmed backdrop and a sheet, with no
words of its own."""

from __future__ import annotations

import base64
import subprocess
import tempfile
from pathlib import Path

import stories

DPI = 130
OVERLAY = """(src) => {
  const back = document.createElement('div');
  back.id = 'short-pdf';
  back.style.cssText = 'position:fixed;inset:0;z-index:99999;background:rgba(15,40,50,.55);display:flex;'
    + 'align-items:center;justify-content:center;animation:short-pdf-in .45s ease-out';
  const sheet = document.createElement('img');
  sheet.src = src;
  sheet.style.cssText = 'height:94%;max-width:96%;object-fit:contain;border-radius:3px;background:#fff;'
    + 'box-shadow:0 18px 60px rgba(0,0,0,.5)';
  back.append(sheet);
  const style = document.createElement('style');
  style.textContent = '@keyframes short-pdf-in{from{opacity:0;transform:translateY(24px)}to{opacity:1;transform:none}}';
  document.head.append(style);
  document.body.append(back);
}"""


def first_page(pdf: Path) -> bytes:
    """The PDF's first page as PNG bytes."""
    out = pdf.with_suffix("")
    subprocess.run(["pdftoppm", "-png", "-r", str(DPI), "-f", "1", "-l", "1", "-singlefile", str(pdf), str(out)],
                   check=True, timeout=60)
    return out.with_suffix(".png").read_bytes()


def open_download(rec, button: str) -> None:
    """Press `button`, wait for the PDF it makes, and show its first page over the page."""
    with rec.page.expect_download(timeout=30000) as download:
        stories.press(rec, button, after=0.3, hold=0.6)
    with tempfile.TemporaryDirectory(prefix="taxtrace-short-pdf-") as tmp:
        pdf = Path(tmp) / "form.pdf"
        download.value.save_as(pdf)
        png = first_page(pdf)
    rec.page.evaluate(OVERLAY, "data:image/png;base64," + base64.b64encode(png).decode())
    rec.hold(0.8)
