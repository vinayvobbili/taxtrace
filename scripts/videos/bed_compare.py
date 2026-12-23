"""Show how far apart the Shorts' music beds sound: the tempo, a pitch-class profile, a spectrum profile and the
beat's shape of each bed, a checksum, and every pair's similarity (cosine of the profiles, 1.0 = the same).

    python scripts/videos/bed_compare.py [--root ~/work/taxtrace-shorts] [--limit 0.98]

Reads each Short's work/music_bed_fitted.wav (the bed as mixed under it). Exits 1 when two beds are near-identical
(any pair above --limit on the chroma, the spectrum and the beat shape together). Needs numpy and, for the tempo,
bpm-tools' `bpm` (brew install bpm-tools).
"""

from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
import wave
from itertools import pairwise
from pathlib import Path

ROOT = Path.home() / "work" / "taxtrace-shorts"
SECONDS = 30.0  # of each bed, from its start
FRAME, HOP = 4096, 2048


def read_mono(path: Path, seconds: float = SECONDS):
    """The first `seconds` of a 16-bit WAV as mono floats, and its sample rate."""
    import numpy as np

    with wave.open(str(path)) as w:
        rate, channels = w.getframerate(), w.getnchannels()
        data = np.frombuffer(w.readframes(int(rate * seconds)), dtype="<i2").astype(float) / 32768
    return data.reshape(-1, channels).mean(axis=1), rate


def spectrum(x, rate: int):
    """The average magnitude spectrum over frames, and its frequencies."""
    import numpy as np

    window = np.hanning(FRAME)
    frames = [np.abs(np.fft.rfft(x[i:i + FRAME] * window)) for i in range(0, len(x) - FRAME, HOP)]
    return np.mean(frames, axis=0), np.fft.rfftfreq(FRAME, 1 / rate)


def chroma(mag, freqs):
    """Energy in each of the 12 pitch classes (C first), 55 Hz to 2 kHz, as a unit vector."""
    import numpy as np

    keep = (freqs >= 55) & (freqs <= 2000)
    pitch = np.round(12 * np.log2(freqs[keep] / 261.6256)).astype(int) % 12
    out = np.bincount(pitch, weights=mag[keep] ** 2, minlength=12)
    return out / max(np.linalg.norm(out), 1e-12)


def bands(mag, freqs, count: int = 24):
    """The log energy in `count` bands from 40 Hz to 16 kHz, as a unit vector of its deviations from its mean."""
    import numpy as np

    edges = np.geomspace(40, 16000, count + 1)
    out = np.log10(np.array([np.sum(mag[(freqs >= lo) & (freqs < hi)] ** 2) + 1e-9
                             for lo, hi in pairwise(edges)]))
    out = out - out.mean()
    return out / max(np.linalg.norm(out), 1e-12)


def beat_shape(x, rate: int, bpm: float):
    """One bar of the onset envelope folded over the bed's bars, as 64 values (a unit vector): where its hits fall."""
    import numpy as np

    hop = rate // 200
    env = np.abs(x[:len(x) // hop * hop].reshape(-1, hop)).mean(axis=1)
    onset = np.maximum(np.diff(env, prepend=0), 0)
    bar = 4 * 60 / bpm * 200  # frames in a bar
    fold = np.zeros(64)
    for i, v in enumerate(onset):
        fold[int((i % bar) / bar * 64) % 64] += v
    fold = fold - fold.mean()
    return fold / max(np.linalg.norm(fold), 1e-12)


def tempo(path: Path) -> float:
    """The bed's BPM by bpm-tools, from its first SECONDS as raw 44.1 kHz 32-bit float stereo (all bpm reads)."""
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-t", str(SECONDS), "-ar", "44100",
                          "-ac", "2", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    out = subprocess.run(["bpm", "-m", "100", "-x", "150"], input=raw, capture_output=True, check=True)
    return float(out.stdout.decode().strip())


def profile(path: Path, bpm: float | None = None) -> dict:
    """One bed's tempo, checksum and the three profiles the pairs are compared on."""
    x, rate = read_mono(path)
    mag, freqs = spectrum(x, rate)
    bpm = tempo(path) if bpm is None else bpm
    centroid = float((mag * freqs).sum() / mag.sum())
    return {"bpm": bpm, "md5": hashlib.md5(path.read_bytes()).hexdigest()[:10], "centroid": centroid,
            "chroma": chroma(mag, freqs), "bands": bands(mag, freqs), "beat": beat_shape(x, rate, bpm)}


def similarity(a: dict, b: dict) -> dict:
    """The cosine of each profile of two beds."""
    return {k: float(a[k] @ b[k]) for k in ("chroma", "bands", "beat")}


def near_identical(sim: dict, limit: float) -> bool:
    return all(v > limit for v in sim.values())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", type=Path, default=ROOT)
    ap.add_argument("--limit", type=float, default=0.98)
    args = ap.parse_args(argv)
    beds = {p.parent.parent.name: p for p in sorted(args.root.glob("*/work/music_bed_fitted.wav"))}
    if len(beds) < 2:
        sys.exit(f"fewer than two beds under {args.root}")
    prof = {name: profile(p) for name, p in beds.items()}
    print("bed            bpm   centroid_hz  md5         top pitch classes")
    notes = "C C# D D# E F F# G G# A A# B".split()
    for name, p in prof.items():
        top = " ".join(notes[i] for i in p["chroma"].argsort()[::-1][:4])
        print(f"{name:14} {p['bpm']:5.1f} {p['centroid']:10.0f}   {p['md5']}  {top}")
    print("\npair                         chroma  spectrum  beat")
    worst, bad = 0.0, []
    names = list(prof)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            sim = similarity(prof[a], prof[b])
            worst = max(worst, min(sim.values()))
            if near_identical(sim, args.limit):
                bad.append((a, b))
            print(f"{a + ' / ' + b:28} {sim['chroma']:6.3f}  {sim['bands']:8.3f}  {sim['beat']:5.3f}")
    print(f"\nmost similar pair, lowest of its three: {worst:.3f}")
    for a, b in bad:
        print(f"NEAR-IDENTICAL: {a} and {b}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
