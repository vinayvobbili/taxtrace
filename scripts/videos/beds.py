"""The Shorts' energetic beds besides slidecast's own upbeat one: original music written here, note by note, from
slidecast's instruments (its kick, clap, hats, bass, plucks, keys, bells and pads; no samples from anywhere else).

Each is a 4-bar loop between 120 and 126 BPM, built so that no two Shorts sound alike: its own key or mode, its own
four chords, its own drum kit (kick, clap and hat sound), its own bass and lead pattern, and its own seed. Every
chord is made of the white keys, so the chimes (C) fit every bed as a note of its scale; the upbeat reference bed
and `swing` are C major, the rest D Dorian, G Mixolydian, A minor, F Lydian and E Phrygian. Like slidecast's upbeat
bed each has a first bar without drums, a build every 8 bars and a landing on the next first-chord bar with a crash:
short_sound.fitted lands one of those under the closing chord. Halfway through a build the chords, lead, pad and bass
drop out, leaving the bells' range to the closing chime's run, and on its last beat the kick gives way to a clap roll
over the riser. The 1-4 kHz speech band is carved out of the finished mix, so the voice stays clear on top.

    STYLES["drive"]          # a Style; bed(style, seconds) is its stereo samples at slidecast's rate
    TRAITS                   # every bed's description, upbeat included, for the test that they differ
"""

from __future__ import annotations

from dataclasses import dataclass

C, Dm, Em, F, G, Am = (60, 64, 67), (62, 65, 69), (59, 64, 67), (60, 65, 69), (59, 62, 67), (60, 64, 69)
Dm7 = (62, 65, 69, 72)
ROOT = {C: 36, Dm: 38, Dm7: 38, Em: 40, F: 41, G: 43, Am: 45}


@dataclass(frozen=True)
class Style:
    """One bed: its key, tempo, chords (4 bars) and drum kit, and where in a bar of 16 sixteenths each part plays."""

    name: str
    bpm: float
    about: str  # one line, for a person choosing by ear
    chords: tuple
    key: str = "C major"
    pattern: str = ""  # the id of its rhythm and bass pattern
    kicks: tuple = (0, 4, 8, 12)
    claps: tuple = (4, 12)
    hats: tuple = tuple((s, 0.3) for s in range(16))  # (step, level)
    open_hats: tuple = (2, 6, 10, 14)
    bass: tuple = (2, 6, 10, 14)  # steps; an octave up on the ones in bass_up
    bass_up: tuple = ()
    bass_walk: tuple = ()  # semitones over the chord's root for each bass step (a walking line); empty = the root
    stabs: tuple = ()  # steps the chord is struck on
    stab_voice: str = "pluck"
    lead: tuple = ()  # (step, chord tone), an octave over the chord; the odd bars answer it, falling
    lead_voice: str = "pluck"
    pad: float = 0.0  # a held pad under it all, at this level
    pump: float = 0.0  # how deep the pad and chords dip on each beat (a side-chained feel)
    pump_bass: bool = False  # the bass dips with them
    swing: float = 0.0  # how far the odd 16ths are delayed, in 16ths (0.33 is a shuffle)
    kick_hz: float = 45.0  # the kick's low note; its length and fall
    kick_decay: float = 9.0
    kick_len: float = 0.3
    clap_len: float = 0.2
    shaker: bool = False  # a soft shaker in place of the closed hat's tick
    seed: int = 11


STYLES = {s.name: s for s in (
    Style("arp", 126, "dance arpeggio: a 16th saw arpeggio over a half-time kick on Dm7 G Am Dm7",
          (Dm7, G, Am, Dm7), key="D Dorian", pattern="halftime-arp", kicks=(0, 10), claps=(8,),
          hats=tuple((s, 0.28) for s in range(16)), open_hats=(14,), bass=(0, 3, 8, 11), bass_up=(11,),
          lead=tuple((s, s % 4) for s in range(16)), lead_voice="saw_short", pad=0.1,
          kick_hz=40, kick_decay=7.5, kick_len=0.4, clap_len=0.28, seed=21),
    Style("groove", 124, "funk groove: offbeat organ stabs, a syncopated kick and a bell hook on G F C G",
          (G, F, C, G), key="G Mixolydian", pattern="funk-syncopated", kicks=(0, 6, 8, 11), bass=(0, 3, 7, 8, 10, 14),
          bass_up=(3, 10), hats=tuple((s, 0.4 if s % 2 == 0 else 0.1) for s in range(16)), open_hats=(6, 14),
          stabs=(2, 6, 10, 14), stab_voice="organ", lead=((2, 0), (5, 2), (8, 1), (12, 2)), lead_voice="bell",
          pad=0.08, kick_hz=48, kick_decay=11, kick_len=0.24, clap_len=0.16, seed=22),
    Style("rally", 122, "driving pop: a rolling eighth-note bass pumping under the kick and a plucked lead on Am F C G",
          (Am, F, C, G), key="A minor", pattern="rolling-pump", kicks=(0, 4, 8, 12),
          hats=tuple((s, 0.22) for s in range(0, 16, 2)), open_hats=(), bass=tuple(range(0, 16, 2)), bass_up=(6, 14),
          lead=((0, 0), (3, 2), (6, 1), (8, 2), (11, 1), (14, 0)), lead_voice="pluck", pad=0.12, pump=0.5,
          pump_bass=True, shaker=True, kick_hz=42, kick_decay=7, kick_len=0.4, clap_len=0.22, seed=23),
    Style("lift", 120, "open and bright: a wide pad and a long saw lead over a broken-beat kick on F G Em Am",
          (F, G, Em, Am), key="F Lydian", pattern="broken-beat", kicks=(0, 7, 10), claps=(4, 12),
          hats=tuple((s, 0.3) for s in range(0, 16, 2)), open_hats=(14,), bass=(0, 6, 10, 12),
          lead=((0, 2), (6, 0), (8, 1), (14, 2)), lead_voice="saw", pad=0.22, pump=0.2,
          kick_hz=46, kick_decay=8, kick_len=0.3, clap_len=0.24, seed=24),
    Style("drive", 124, "hard drive: a 16th bass and short stabs, no bells, on Em F G Em",
          (Em, F, G, Em), key="E Phrygian", pattern="driving-16th", kicks=(0, 4, 8, 12, 14),
          hats=tuple((s, 0.18 + 0.1 * (s % 4 == 2)) for s in range(16)), open_hats=(2, 10), bass=tuple(range(16)),
          bass_up=(6, 14), stabs=(0, 3, 6, 10), stab_voice="pluck", lead=((0, 0), (6, 1), (10, 2)),
          lead_voice="saw_short", kick_hz=52, kick_decay=12, kick_len=0.22, clap_len=0.14, seed=25),
    Style("swing", 124, "swung piano riff over a walking bass on C Em F G",
          (C, Em, F, G), key="C major", pattern="shuffle-walk", kicks=(0, 4, 8, 11),
          hats=tuple((s, 0.34 if s % 2 else 0.12) for s in range(16)), open_hats=(10,), bass=(0, 4, 8, 12),
          bass_walk=(0, 4, 7, 9), lead=((0, 2), (3, 1), (5, 0), (8, 2), (11, 1), (13, 0)), lead_voice="keys",
          swing=0.33, pad=0.06, shaker=True, kick_hz=44, kick_decay=9, kick_len=0.3, clap_len=0.2, seed=26),
)}

# slidecast's own bed, described for the test that every bed differs from every other
UPBEAT = Style("upbeat", 124, "slidecast's dance bed: keys stabs, four on the floor on C Am F G", (C, Am, F, G),
               pattern="four-floor-stabs", lead_voice="keys", seed=7)
TRAITS = {s.name: s for s in (UPBEAT, *STYLES.values())}


def voice(kind: str, freq: float, beat: float):
    """One note of an instrument, as mono samples."""
    import numpy as np
    from slidecast import sound

    if kind == "keys":
        return sound._keys(freq, 0.6)
    if kind == "bell":
        return 0.7 * sound._bell(freq, 1.2)
    if kind == "saw":
        return 0.8 * sound._tone_stack(freq, 2 * beat, 1.2, bright=6000)
    if kind == "saw_short":
        return 0.7 * sound._tone_stack(freq, 0.2, 10, bright=5500)
    if kind == "organ":
        t = sound._t(0.22)
        return sum(a * np.sin(2 * np.pi * freq * k * t) for k, a in ((1, 1), (2, .5), (3, .3), (4, .15))) * \
            sound._env(len(t), 0.005, 0.06) * 0.6
    return sound._tone_stack(freq, 0.26, 9)


def kick_hit(style: Style):
    """The style's kick: a sine falling from a punch to its low note, its own length and decay."""
    import numpy as np
    from slidecast import sound

    t = sound._t(style.kick_len)
    f = style.kick_hz + 70 * np.exp(-t * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / sound.SAMPLE_RATE) * np.exp(-t * style.kick_decay)


def bed(style: Style, length: float):
    """`length` seconds of the bed, as a (samples, 2) float array at slidecast's sample rate."""
    import numpy as np
    from slidecast import sound

    rate, rng = sound.SAMPLE_RATE, np.random.default_rng(style.seed)
    beat = 60 / style.bpm
    bar, step = 4 * beat, beat / 4
    n = int((length + 3) * rate)
    chords, lead, pad, bass, drums = (np.zeros(n) for _ in range(5))
    held = np.ones(n)  # the tuned parts' gain: they drop out for each build's second half
    kick, clap, crash = kick_hit(style), sound._clap(rng, style.clap_len), sound._crash(rng)
    tick = sound._shaker(rng, 0.06) if style.shaker else sound._hat(rng)
    hats, open_hat = [tick, tick], sound._hat(rng, open_=True)

    def when(at, s):  # the odd 16ths come late in a swung bed
        return at + (s + (style.swing if s % 2 else 0)) * step

    for b in range(int(np.ceil(length / bar))):
        at, chord = b * bar, style.chords[b % 4]
        build, landing = b % 8 == 7, b % 8 == 0 and b > 0
        if build:  # its second half: drums, claps and the riser alone, the bells' range left to the closing's run
            first, last = int((at + 7 * step) * rate), int((at + bar) * rate)
            held[first:last] = np.clip(np.linspace(1, -7, last - first), 0, 1)  # out over one 16th
        for s in style.stabs:
            for note in chord:
                sound._place(chords, voice(style.stab_voice, sound._hz(note), beat), when(at, s))
        for i, s in enumerate(style.bass):
            up = 12 if s in style.bass_up else 0
            walk = style.bass_walk[i % len(style.bass_walk)] if style.bass_walk else 0
            sound._place(bass, sound._bass_note(sound._hz(ROOT[chord] + up + walk), 0.3), when(at, s))
        if style.pad:
            for note in chord:
                sound._place(pad, sound._pad_voice(rng, sound._hz(note - 12), bar + 0.6), at)
        if b == 0:  # the first bar: chords, bass and hats only; the beat drops in on the second
            for s in range(0, 16, 2):
                sound._place(drums, hats[(s // 2) % 2] * 0.3, at + s * step)
            continue
        top = len(chord) - 1
        motif = style.lead if b % 2 == 0 else tuple((s, top - tone) for s, tone in style.lead)
        for s, tone in motif:
            sound._place(lead, voice(style.lead_voice, sound._hz(chord[tone % len(chord)] + 12), beat), when(at, s))
        for s in style.kicks:
            if not (build and s >= 12):
                sound._place(drums, kick, when(at, s))
        for s in style.claps:
            if not (build and s >= 12):
                sound._place(drums, clap * 0.9, at + s * step)
        for s, level in style.hats:
            if not (build and s >= 12):
                sound._place(drums, hats[s % 2] * level, when(at, s))
        for s in style.open_hats:
            sound._place(drums, open_hat * 0.35, when(at, s))
        if build:  # a clap roll in 32nds over the last beat, and a riser under the bar
            for i in range(8):
                sound._place(drums, clap * (0.35 + 0.08 * i), at + (12 + i * 0.5) * step)
            sound._place(drums, 0.35 * sound._riser(rng, bar), at)
        if landing:
            sound._place(drums, 0.5 * crash, at)
    if style.pump:  # every beat the held parts duck and swell back, under the kick
        since = (np.arange(n) / rate) % beat
        pumped = 1 - style.pump * np.exp(-since * 14)
        chords, pad = chords * pumped, pad * pumped
        if style.pump_bass:
            bass = bass * pumped
    melodic = sound._reverb(held * (0.2 * chords + 0.2 * lead + style.pad * pad), 0.8, 0.22, seed=style.seed)[:n]
    low = 0.55 * held * bass + 0.95 * drums
    mix = sound._carve_speech_band((melodic + np.stack([low, low], axis=1))[:int(length * rate)])
    mix = np.tanh(1.6 * mix / max(float(np.max(np.abs(mix))), 1e-9))  # louder on average, without a hard ceiling
    return mix * sound._env(len(mix), 1.5, 3.0)[:, None]


def write(path, name: str, length: float):
    """Compose bed `name` `length` seconds long into the WAV `path` (16-bit stereo, as slidecast writes its own)."""
    from slidecast import write_wav

    return write_wav(path, bed(STYLES[name], length))
