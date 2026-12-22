"""The Shorts' two chimes, the same bytes every time, made of slidecast's own bells, kick and reverb (the sound of its
stings), in the music bed's key (C major), the way jobwatch's videos open and close.

To open, ONE strike: a Cmaj9 bell chord with a kick and a low boom, ringing out on its own; the voice starts at
INTRO_SECONDS. To close, slidecast's falling bells (G5 E5 C5 G4) onto a wide Cmaj7 that rings out to silence over
OUTRO_SECONDS. Nothing is cut while it rings: each fades only over its last second, where it is already quiet.

    python scripts/videos/chimes.py OUT_DIR     # write chime_open.wav and chime_close.wav, to listen to
"""

from __future__ import annotations

import argparse
from pathlib import Path

RATE = 44100  # slidecast.sound's
OPEN_CHORD = (72, 76, 79, 83, 86)  # C5 E5 G5 B5 D6 (Cmaj9), as MIDI notes
STRIKE = 0.01  # where a chord strikes in its file
CLOSE_HIT = 0.75  # where the closing bells' last chord strikes
INTRO_SECONDS = 1.75  # the voice starts here, the chord rung down by about 30 dB
OPEN_LENGTH, OPEN_FADE = 3.0, 0.5
OUTRO_SECONDS, OUTRO_FADE = 3.0, 0.9


def hz(midi: int) -> float:
    return 440.0 * 2 ** ((midi - 69) / 12)


def fade_out(x, seconds: float):
    """`x` with its last `seconds` faded to nothing."""
    import numpy as np

    ramp = np.clip((len(x) - np.arange(len(x))) / (seconds * RATE), 0.0, 1.0)
    return x * (ramp[:, None] if x.ndim == 2 else ramp)


def opening():
    """The opening chord struck once, with its kick and low boom, ringing out through its reverb: stereo floats."""
    import numpy as np
    from slidecast import sound

    out = np.zeros(int(OPEN_LENGTH * RATE))
    for m in OPEN_CHORD:
        sound._place(out, 0.22 * sound._bell(hz(m), 3.0), STRIKE)
    sound._place(out, 0.6 * sound._kick(0.8), STRIKE)
    t = np.arange(int(1.5 * RATE)) / RATE
    sound._place(out, 0.3 * np.sin(2 * np.pi * hz(36) * t) * np.exp(-t * 3), STRIKE)
    return fade_out(sound._reverb(out, 2.0, 0.4, seed=2)[:len(out)], OPEN_FADE)


def closing():
    """slidecast's calm closing bells, rung out to near silence over OUTRO_SECONDS: stereo floats."""
    from slidecast import sound

    return fade_out(sound.outro_sting(style="calm")[:int(OUTRO_SECONDS * RATE)].copy(), OUTRO_FADE)


def write(folder: Path) -> tuple[Path, Path]:
    """(the opening chime, the closing one) as WAV files in `folder`."""
    from slidecast import write_wav

    folder.mkdir(parents=True, exist_ok=True)
    up, down = folder / "chime_open.wav", folder / "chime_close.wav"
    write_wav(up, opening())
    write_wav(down, closing())
    return up, down


def stings(folder: Path, volume: tuple[float, float] = (0.45, 0.45)):
    """The pair as slidecast Stings (opening, closing), written to `folder`: a little under jobwatch's 0.75 and 0.7,
    so with the bed they stay under taxtrace's voice."""
    from slidecast import Sting

    up, down = write(folder)
    return Sting(str(up), volume=volume[0]), Sting(str(down), volume=volume[1])


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Write the Shorts' opening and closing chimes, to listen to.")
    ap.add_argument("out", type=Path)
    print(*write(ap.parse_args(argv).out), sep="\n")


if __name__ == "__main__":
    main()
