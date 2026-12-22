"""Words a Short's picture must never show (a paid product's name, say): the video is sampled every STEP seconds, each
still is read with tesseract, and every second a word shows is listed.

    python scripts/videos/short_words.py NAME.mp4 Sprintax GLACIER TaxAct     # exit 1 when one is on screen
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

STEP = 0.25


def found(text: str, words: list[str]) -> list[str]:
    """The `words` that `text` holds, whatever the case."""
    low = text.lower()
    return [w for w in words if w.lower() in low]


def scan(video: Path, words: list[str], step: float = STEP) -> dict[float, list[str]]:
    """{second: the words read on screen then} for every sampled still that shows one."""
    hits: dict[float, list[str]] = {}
    with tempfile.TemporaryDirectory(prefix="short-words-") as tmp:
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vf", f"fps={1 / step}", "-an",
                        f"{tmp}/f%05d.png"], check=True, timeout=900)
        for i, still in enumerate(sorted(Path(tmp).glob("f*.png"))):
            text = subprocess.run(["tesseract", str(still), "-", "--psm", "11"], capture_output=True, text=True,
                                  timeout=60).stdout
            if seen := found(text, words):
                hits[round(i * step, 2)] = seen
    return hits


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) < 2:
        print(__doc__)
        return 2
    hits = scan(Path(args[0]), args[1:])
    for at, seen in hits.items():
        print(f"{at:6.2f} s: {', '.join(seen)}")
    print(f"{len(hits)} samples show one of: {', '.join(args[1:])}" if hits else "no sample shows any of them")
    return 1 if hits else 0


if __name__ == "__main__":
    raise SystemExit(main())
