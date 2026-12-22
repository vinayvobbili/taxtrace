"""A Short's sound under its voice: an upbeat bed (the spec's `music`: slidecast's 124 BPM dance bed, or one of
beds.py's 118 to 132 BPM, all in C with a build every 8 bars, a different one per Short) heard as a beat,
9 dB down under the voice and back up in every pause, with chimes.py's opening and closing (the same over every bed).

The bed is fitted to the Short (`fitted`): entered at the bar that makes the one under the closing chime's last chord a
build's landing on C, so the beat builds into the closing and resolves with it, then fades out while the chime rings
on alone. The end card's length is moved onto a bar line for that (`on_bar`). The same recipe as jobwatch's Shorts.
"""

from __future__ import annotations

import math
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import beds
import chimes
import music

UPBEAT = "upbeat"  # slidecast's own bed, 124 BPM; the others are beds.py's, 118 to 132
BPM = {UPBEAT: 124.0, **{name: style.bpm for name, style in beds.STYLES.items()}}
BEDS = tuple(BPM)  # what a spec's `music` may name
CACHE = Path.home() / ".cache" / "taxtrace-videos" / "beds"
PHRASE = 8  # bars from one build's landing to the next
# the bed in the pauses, and how far it dips under the voice. jobwatch's 0.5 put the bed alone 3 dB over taxtrace's
# voice once the mix was normalised (12/21), so the chimes measured louder than the voice; 0.3 keeps the beat heard
LIMIT = 0.89  # the finished sound's peaks held under -1 dBFS
VOLUME, DUCK_DB = 0.3, 9.0
TRIM = {"sunrise": 1.3, "ember": 1.3}  # a bed too soft under the voice (sparse), so the voice window measured low
FADE_IN = 0.5
RING = 1.5  # seconds the fitted bed takes to fade out after it lands on the closing chord


def bar(bed: str = UPBEAT) -> float:
    """Seconds in one bar of `bed`."""
    return 4 * 60 / BPM[bed]


def on_bar(seconds: float, bed: str = UPBEAT) -> float:
    """The first bar line of `bed` at or after `seconds` (the bed's first downbeat is at 0)."""
    return math.ceil(round(seconds / bar(bed), 6)) * bar(bed)


def entry_bar(length: float, before_end: float, bed: str = UPBEAT) -> int:
    """The bar of the long bed a mix `length` seconds long enters at, so the bar under its closing chord (struck
    `before_end` s before the end, on a bar line) is a build's landing."""
    return -round((length - before_end) / bar(bed)) % PHRASE


def bed_file(bed: str) -> Path:
    """The long WAV of `bed`: slidecast's upbeat from music.py's set, any other composed once into the cache."""
    if bed not in BPM:
        sys.exit(f"no music bed named {bed!r}; there are {', '.join(BEDS)}")
    if bed == UPBEAT:
        return music.music_dir() / "music_bed.wav"
    path = CACHE / bed / "music_bed.wav"
    if not path.is_file():
        print(f"music: composing the {bed} bed into {path}", flush=True)
        path.parent.mkdir(parents=True, exist_ok=True)
        beds.write(path, bed, music.BED_SECONDS)
    return path


def before_end() -> float:
    """Seconds from the closing chord's strike to the end."""
    return chimes.OUTRO_SECONDS - chimes.CLOSE_HIT


def fitted(source: Path, out: Path, length: float, bed: str = UPBEAT) -> Path:
    """The long bed `source` (16-bit WAV, `bed`'s) cut to `length` seconds, entered at entry_bar, and faded out over
    the RING seconds after the closing chord lands, so the closing chime rings out alone."""
    import numpy as np

    with wave.open(str(source), "rb") as src:
        rate, channels = src.getframerate(), src.getnchannels()
        src.setpos(round(entry_bar(length, before_end(), bed) * bar(bed) * rate))
        x = np.frombuffer(src.readframes(int((length + 1.0) * rate)), dtype="<i2").reshape(-1, channels)
    if len(x) < length * rate:
        sys.exit(f"{source} is too short for a {length:.0f} s Short: compose a longer bed")
    t = np.arange(len(x)) / rate
    g = np.clip(1 - (t - (length - before_end())) / RING, 0.0, 1.0)
    out.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out), "wb") as dst:
        dst.setnchannels(channels)
        dst.setsampwidth(2)
        dst.setframerate(rate)
        dst.writeframes((x * (g * g)[:, None]).astype("<i2").tobytes())
    return out


def end_seconds(spoken_end: float, start: float, gap: float = 0.1, floor: float = 4.0,
                bed: str = UPBEAT) -> float:
    """How long the end card stays: its line, a breath, then the closing chime until it has rung out, the breath grown
    (by under a bar) until the closing chord strikes on a bar line of the bed."""
    seconds = max(spoken_end + gap + chimes.OUTRO_SECONDS, floor)
    return on_bar(start + seconds - before_end(), bed) - start + before_end()


def limit(video: Path) -> Path:
    """The finished Short with its sound's peaks held under LIMIT (a kick on the opening strike can reach 0 dBFS after
    loudness normalisation); the picture is copied untouched."""
    import subprocess

    tmp = video.with_name(video.stem + ".limited.mp4")
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(video), "-map", "0", "-c:v", "copy", "-af",
                    f"alimiter=limit={LIMIT}:level=disabled", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
                    str(tmp)], check=True, timeout=600)
    tmp.replace(video)
    return video


def mix(work: Path, length: float, bed: str = UPBEAT) -> dict:
    """The Short's sound, as keywords for slidecast's Reel: the fitted `bed`, ducked under the voice, and the chimes
    (the same over every bed)."""
    from slidecast import Music

    intro, outro = chimes.stings(work)
    fit = fitted(bed_file(bed), work / "music_bed_fitted.wav", length, bed)
    return {"music": Music(str(fit), volume=VOLUME * TRIM.get(bed, 1.0), fade_in=FADE_IN, fade_out=0.0, duck=True,
                         duck_db=DUCK_DB),
            "intro": intro, "outro": outro}
