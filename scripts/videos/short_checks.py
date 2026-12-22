"""What a finished Short must be, checked: its length, its captions inside the phone's safe area, and its sound (no
clipping, the chimes no louder than the voice, the closing rung out to silence, sound and picture ending together).

    python scripts/videos/short_checks.py VIDEO.mp4 [--voice START:END ...]   # every check on a rendered Short

`short_build.py` runs them all after a render and exits on the first that fails. The logic (length, captions, the
levels' rules) is plain functions on numbers, tested in tests/test_shorts.py; only `measure` reads a file.
"""

from __future__ import annotations

import argparse
import itertools
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import captions
import short_layout as layout

SHORTEST, LONGEST = 30.0, 40.0  # seconds
PEAK_MOST = -0.5  # dBFS: a louder peak is clipping, or as good as
# dB: a chime's loudest WINDOW may not be louder than the voice's loudest (like against like: an 80th percentile of
# the voice counted its gaps between words and read 3 dB low, 12/21), give or take 1 dB, about the least change a
# listener hears. The window holds the bed too, which lands on its closing chord under the chime.
CHIME_OVER_VOICE = 1.0
ENDING_DB = -45.0  # the last 0.3 s: quieter than this, or the end cut a sound short
APART_MOST = 0.1  # seconds the sound and the picture may end apart
RATE = 8000  # samples a second, for the levels
WINDOW = 0.4  # seconds a loudness reading spans


def cue_lines(text: str) -> list[str]:
    """A cue's text as the frame shows it: wrapped at CAPTION_CHARS letters."""
    return captions.wrap(text, layout.CAPTION_CHARS)


def cues(text: str, spoken: float, lead: float = 0.0) -> list[tuple[float, float, str]]:
    """Caption cues (start, end, text) for a line spoken from `lead` seconds into its beat for `spoken` seconds: at
    most CAPTION_LINES lines each, the time shared by letters."""
    parts = captions.split_text(text, layout.CAPTION_CHARS * layout.CAPTION_LINES)
    parts = [p for part in parts for p in _fit(part)]
    total = sum(len(p) for p in parts) or 1
    out, at = [], lead
    for part in parts:
        end = at + spoken * len(part) / total
        out.append((round(at, 3), round(end, 3), part))
        at = end
    return out


def _fit(part: str) -> list[str]:
    """A cue split again until it wraps to CAPTION_LINES lines or fewer (split_text counts letters, not lines)."""
    lines = cue_lines(part)
    if len(lines) <= layout.CAPTION_LINES:
        return [part]
    return [" ".join(lines[i:i + layout.CAPTION_LINES]) for i in range(0, len(lines), layout.CAPTION_LINES)]


def length_fault(seconds: float) -> str:
    if not SHORTEST <= seconds <= LONGEST:
        return f"it runs {seconds:.1f} s; a Short runs {SHORTEST:g} to {LONGEST:g} s"
    return ""


def caption_faults(all_cues: list[tuple[float, float, str]]) -> list[str]:
    """Captions that would leave the safe area: too many lines (the block runs past SAFE's bottom), or overlapping
    in time (two on screen at once)."""
    left, _, right, bottom = layout.SAFE
    wrong = []
    if layout.CAPTION_X < left or layout.CAPTION_X + layout.CAPTION_W > right:
        wrong.append(f"the caption block ({layout.CAPTION_X} to {layout.CAPTION_X + layout.CAPTION_W} px) leaves the "
                     f"safe area ({left} to {right} px)")
    for a, b, text in all_cues:
        lines = cue_lines(text)
        if layout.caption_bottom(len(lines)) > bottom:
            wrong.append(f"{text!r} wraps to {len(lines)} lines and runs past the safe area's bottom")
        if b <= a:
            wrong.append(f"{text!r} ends before it starts")
    for (_, b, text), (c, _, _) in itertools.pairwise(all_cues):
        if c < b - 0.01:
            wrong.append(f"{text!r} is still up when the next caption starts")
    return wrong


@dataclass
class Levels:
    """A Short's sound, measured: its peak, the loudest opening and closing moments, the voice's loudest moment, the
    level of its last 0.3 s, and how far apart its sound and picture end."""

    peak: float
    opening: float
    closing: float
    voice: float
    ending: float
    apart: float


def level_faults(lv: Levels) -> list[str]:
    wrong = []
    if lv.peak > PEAK_MOST:
        wrong.append(f"its sound peaks at {lv.peak:g} dBFS (clipping; at most {PEAK_MOST:g})")
    for which, level in (("opening", lv.opening), ("closing", lv.closing)):
        if level > lv.voice + CHIME_OVER_VOICE:
            wrong.append(f"the {which} chime ({level:g} dB) is louder than the voice ({lv.voice:g} dB)")
    if lv.ending > ENDING_DB:
        wrong.append(f"it ends abruptly (its last 0.3 s at {lv.ending:g} dB, above {ENDING_DB:g})")
    if lv.apart > APART_MOST:
        wrong.append(f"its sound and picture end {lv.apart:g} s apart (at most {APART_MOST:g})")
    return wrong


def _db(x) -> float:
    import numpy as np

    rms = float(np.sqrt(np.mean(x * x))) if len(x) else 0.0
    return round(20 * float(np.log10(max(rms, 1e-9))), 1)


def loudest(x) -> float:
    """The loudest WINDOW of `x`, in dB."""
    step = int(WINDOW * RATE)
    return max((_db(x[i:i + step]) for i in range(0, max(len(x) - step, 0) + 1, step // 2)), default=-90.0)


def samples(video: Path):
    """A file's sound as mono floats at RATE."""
    import numpy as np

    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(video), "-vn", "-ac", "1", "-ar", str(RATE),
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype="<f4").astype("float64")


def _peak(video: Path) -> float:
    run = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(video), "-vn", "-af", "volumedetect", "-f",
                          "null", "-"], capture_output=True, text=True)
    found = re.search(r"max_volume:\s*(-?[\d.]+) dB", run.stderr)
    return float(found.group(1)) if found else 0.0


def stream_lengths(video: Path) -> dict[str, float]:
    run = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration", "-of", "csv=p=0",
                          str(video)], capture_output=True, text=True, check=True)
    out = {}
    for row in run.stdout.split():
        kind, _, seconds = row.partition(",")
        if seconds and seconds != "N/A":
            out[kind] = float(seconds)
    return out


def measure(video: Path, voice: list[tuple[float, float]], opening: float, closing: float) -> Levels:
    """The levels of a rendered Short: `voice` the (start, end) seconds the narration speaks, `opening` the seconds of
    the opening chime before the voice, `closing` the seconds of the closing chime at the end."""
    import numpy as np

    x = samples(video)
    spoken = np.concatenate([x[int(a * RATE):int(b * RATE)] for a, b in voice]) if voice else x[:0]
    lengths = stream_lengths(video)
    apart = round(abs(lengths.get("video", 0.0) - lengths.get("audio", 0.0)), 3)
    return Levels(peak=_peak(video), opening=loudest(x[:int(opening * RATE)]),
                  closing=loudest(x[-int(closing * RATE):]), voice=loudest(spoken),
                  ending=_db(x[-int(0.3 * RATE):]), apart=apart)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="A rendered Short's length and sound, against the rules.")
    ap.add_argument("video", type=Path)
    ap.add_argument("--voice", action="append", default=[], metavar="START:END", help="when the narration speaks")
    ap.add_argument("--opening", type=float, default=1.75)
    ap.add_argument("--closing", type=float, default=3.0)
    args = ap.parse_args(argv)
    spans = [tuple(float(v) for v in s.split(":")) for s in args.voice]
    lv = measure(args.video, spans, args.opening, args.closing)
    seconds = stream_lengths(args.video).get("video", 0.0)
    print(f"{seconds:.2f} s; {lv}")
    wrong = [w for w in [length_fault(seconds), *level_faults(lv)] if w]
    if wrong:
        sys.exit("; ".join(wrong))


if __name__ == "__main__":
    main()
