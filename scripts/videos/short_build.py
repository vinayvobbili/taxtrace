"""Render a YouTube Short from its spec (scripts/videos/shorts/NAME.toml): about 35 seconds, 1080 x 1920, three beats
of the real page on a made-up workspace and an end card, a Kokoro voice, a .vtt (the captions are never burned in:
the viewer turns them on in YouTube), the opening and closing chimes over an upbeat bed, and a designed thumbnail
built from a capture of the feature's own page, which is also the video's first half second and its cover picture.

    scripts/videos/make-short build NAME [--reuse-recording] [--voice kokoro|silent]   # the Short, checked
    scripts/videos/make-short dry NAME          # a still of the page after each beat, to check the framing (cheap)
    scripts/videos/make-short thumbnail NAME    # only the thumbnail
    scripts/videos/make-short captions NAME     # only the .vtt, again, from the last build's work folder
    scripts/videos/make-short list              # the specs there are

Writes ~/work/taxtrace-shorts/NAME/ (outside every repo): NAME.mp4, NAME.vtt, NAME_thumbnail.png, NAME_poster.jpg,
title.txt and description.md (to paste into YouTube Studio; nothing is uploaded here), and work/ (the recording and
the layers). A render that breaks a rule exits: under 30 s or over 40, a bad .vtt (a cue over two lines,
overlapping, or the voice uncovered), a clipped peak, a chime louder than the
voice, an end cut while the closing still rings, or sound and picture ending apart.
Run renders through `serial heavy -- scripts/videos/make-short build NAME`.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import captions  # noqa: E402
import chimes  # noqa: E402
import short_art as art  # noqa: E402
import short_checks as checks  # noqa: E402
import short_cover  # noqa: E402
import short_layers as layers  # noqa: E402
import short_layout as layout  # noqa: E402
import short_page  # noqa: E402
import short_sound  # noqa: E402
import short_spec  # noqa: E402
import short_thumb  # noqa: E402

OUT = Path.home() / "work" / "taxtrace-shorts"
BACKGROUND_FPS = 10
BREATH = 0.4  # after a beat's line, before the next


def frames_of(seconds: float) -> float:
    return round(seconds * layout.FPS) / layout.FPS


def plan(spec: short_spec.Spec, marks: dict, spoken: dict) -> tuple[list[art.Beat], float]:
    """The beats on the Short's clock, and the seconds they add up to (the end card comes after). The first beat
    starts with the opening chime, its line and captions after it."""
    beats, clock = [], 0.0
    by_key = {b.key: b for b in spec.beats}
    for mark in marks["beats"]:
        beat = by_key[mark["key"]]
        lead = 0.0 if beats else chimes.INTRO_SECONDS
        seconds = frames_of(max(mark["end"] - mark["start"], lead + spoken[beat.key] + BREATH))
        beats.append(art.Beat(beat.key, clock, seconds, beat.headline, beat.pose,
                              checks.cues(beat.say, spoken[beat.key], lead), beat.stickers))
        clock += seconds
    return beats, clock


def voice_ends(wav: Path, seconds: float) -> float:
    """Where a spoken line's voice stops: the file's length less the quiet the voice model leaves after it."""
    import numpy as np

    x = checks.samples(wav)
    loud = np.flatnonzero(np.abs(x) > 10 ** (-40 / 20))
    return min(seconds, (loud[-1] + 1) / checks.RATE) if len(loud) else seconds


def youtube_text(spec: short_spec.Spec, where: Path) -> None:
    (where / "title.txt").write_text(spec.youtube_title.strip() + "\n", encoding="utf-8")
    (where / "description.md").write_text(spec.youtube_description.strip() + "\n", encoding="utf-8")
    (where / "notes.md").write_text(
        f"# {spec.slug}: upload notes\n\n"
        f"- Captions: upload `{spec.slug}.vtt` in Studio, Subtitles tab (English). They are not burned into the video, "
        "so the viewer chooses CC on or off.\n"
        f"- Thumbnail: `{spec.slug}_thumbnail.png`. Title: `title.txt`. Description: `description.md`.\n"
        f"- Music bed: {spec.music}.\n", encoding="utf-8")


def thumbnail(spec: short_spec.Spec, where: Path) -> Path:
    return short_thumb.render(spec, where / f"{spec.slug}_thumbnail.png")


def write_vtt(spec: short_spec.Spec, where: Path) -> Path:
    """Only the .vtt, again, from the last build's work folder (its marks and the measured voice files): the cues of
    a finished Short rewritten without rendering it."""
    work = where / "work"
    marks = json.loads((work / "marks.json").read_text())
    spoken = {key: captions.seconds_of(work / f"measure-{key}.wav") for key in spec.narration}
    beats, total = plan(spec, marks, spoken)
    cues = [(b.start + a, b.start + e, t) for b in beats for a, e, t in b.cues]
    cues += [(total + a, total + e, t) for a, e, t in checks.cues(spec.narration["end"], spoken["end"])]
    faults = checks.vtt_faults(cues, voice_spans(beats, spoken, total))
    if faults:
        sys.exit(f"{spec.slug}: " + "; ".join(faults))
    path = where / f"{spec.slug}.vtt"
    path.write_text(captions.vtt(cues), encoding="utf-8")
    return path


def make_tts(voice: str):
    import slidecast
    from build import PHONETIC

    if voice == "silent":
        return slidecast.SilentTTS()
    return slidecast.MLXKokoroTTS(voice="af_heart", phonetic=PHONETIC)


def voice_spans(beats: list[art.Beat], spoken: dict, end_start: float) -> list[tuple[float, float]]:
    """When the voice speaks on the Short's clock: each beat's line (the first after the opening chime), then the end
    card's."""
    spans = [(b.start + (0.0 if i else chimes.INTRO_SECONDS), b.start + (0.0 if i else chimes.INTRO_SECONDS)
              + spoken[b.key]) for i, b in enumerate(beats)]
    return [*spans, (end_start, end_start + spoken["end"])]


def check(spec: short_spec.Spec, out: Path, beats: list[art.Beat], end_start: float, end_cues: list,
          spoken: dict, cover: Path) -> str:
    """Every rule a finished Short keeps; exits naming each one it breaks. Writes the .vtt (the captions are not
    burned in: the viewer turns them on). Returns what was measured."""
    all_cues = [(b.start + a, b.start + e, t) for b in beats for a, e, t in b.cues]
    all_cues += [(end_start + a, end_start + e, t) for a, e, t in end_cues]
    voice = voice_spans(beats, spoken, end_start)
    out.with_suffix(".vtt").write_text(captions.vtt(all_cues), encoding="utf-8")
    lv = checks.measure(out, voice, chimes.INTRO_SECONDS, chimes.OUTRO_SECONDS)
    seconds = checks.stream_lengths(out).get("video", 0.0)
    wrong = [w for w in [checks.length_fault(seconds), *checks.vtt_faults(all_cues, voice),
                         *checks.level_faults(lv), checks.cover_fault(checks.attached_pictures(out)),
                         checks.first_frame_fault(checks.first_frame_diff(out, cover))] if w]
    said = f"{seconds:.2f} s; {lv}"
    if wrong:
        sys.exit(f"{spec.slug}: " + "; ".join(wrong) + f" ({said})")
    return said


def build(spec: short_spec.Spec, where: Path, voice: str, reuse: bool) -> Path:
    import slidecast
    from playwright.sync_api import sync_playwright

    work = where / "work"
    work.mkdir(parents=True, exist_ok=True)
    tts = make_tts(voice)
    narration = spec.narration
    spoken = {key: (tts.synthesize(text, work / f"measure-{key}.wav") or 0.0) for key, text in narration.items()}
    if not (reuse and (work / "marks.json").exists()):
        seconds = {b.key: max(b.seconds, spoken[b.key] + 0.6 + (chimes.INTRO_SECONDS if i == 0 else 0.0))
                   for i, b in enumerate(spec.beats)}
        short_page.record(spec, work, seconds)
    marks = json.loads((work / "marks.json").read_text())
    beats, total = plan(spec, marks, spoken)
    ending = frames_of(short_sound.end_seconds(voice_ends(work / "measure-end.wav", spoken["end"]), total,
                                               bed=spec.music))
    sound = short_sound.mix(work, total + ending, spec.music)
    ffmpeg = slidecast.find_ffmpeg()
    clips = work / "clips"
    shutil.rmtree(clips, ignore_errors=True)
    clips.mkdir()
    mask = layers.corner_mask(work / "mask.png", layout.PAGE_PX, layout.RADIUS)
    end_cues = checks.cues(narration["end"], spoken["end"])
    card = art.end_card(spec.end_headline, spec.end_chips, spec.end_link, spec.tagline)
    out = where / f"{spec.slug}.mp4"
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            bg, fg = work / "bg", work / "fg"
            for folder in (bg, fg):
                shutil.rmtree(folder, ignore_errors=True)
            print(f"rendering {total:.1f} s of background and overlay", flush=True)
            layers.animate(browser, art.background(), bg, seconds=total + 0.5, fps=BACKGROUND_FPS, transparent=False)
            layers.animate(browser, art.overlay(beats, total), fg, seconds=total, fps=layout.FPS, transparent=True)
            files = [layers.compose(clips / f"{beat.key}.mp4", seconds=beat.seconds, fps=layout.FPS, background=bg,
                                    background_fps=BACKGROUND_FPS, overlay=fg, start=beat.start,
                                    recording=work / "page.mp4", recording_start=mark["start"], mask=mask)
                     for beat, mark in zip(beats, marks["beats"], strict=True)]
            reel = slidecast.Reel(width=layout.W, height=layout.H, fps=layout.FPS, tts=tts,
                                  renderer=slidecast.PlaywrightRenderer(browser=browser), **sound,
                                  lead_in=0, loudness=-16, close_on_title=False)
            # the first beat in two: its opening silent under the chime, then its line over the rest
            opening, rest = layers.split(files[0], chimes.INTRO_SECONDS)
            reel.add_clip(opening, "", min_duration=chimes.INTRO_SECONDS)
            reel.add_clip(rest, narration[beats[0].key], min_duration=beats[0].seconds - chimes.INTRO_SECONDS)
            for beat, clip in zip(beats[1:], files[1:], strict=True):
                reel.add_clip(clip, narration[beat.key], min_duration=beat.seconds)
            reel.add_animated(card, narration["end"], seconds=ending, min_duration=ending)
            reel.render(out, ffmpeg=ffmpeg, cache=False, workdir=work / "reel")
        finally:
            browser.close()
    short_sound.limit(out)
    cover = thumbnail(spec, where)
    short_cover.apply(out, cover)
    print(f"checked: {check(spec, out, beats, total, end_cues, spoken, cover)}", flush=True)
    shot = next(b for b in beats if b.key == spec.poster[0])
    slidecast.video.poster(out, where / f"{spec.slug}_poster.jpg", at=shot.start + spec.poster[1], ffmpeg=ffmpeg)
    youtube_text(spec, where)
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["build", "dry", "thumbnail", "captions", "list"])
    ap.add_argument("name", nargs="?", help="a spec's name: shorts/NAME.toml")
    ap.add_argument("--out", type=Path, default=OUT, help=f"the parent folder (default {OUT})")
    ap.add_argument("--voice", default="kokoro", choices=["kokoro", "silent"])
    ap.add_argument("--reuse-recording", action="store_true", help="cut the recording already in the work folder")
    args = ap.parse_args(argv)
    if args.command == "list":
        print("\n".join(short_spec.names()))
        return
    if not args.name:
        ap.error("which Short? (make-short list)")
    try:
        spec = short_spec.load(args.name)
    except short_spec.SpecError as e:
        sys.exit(str(e))
    where = args.out.expanduser().resolve() / spec.slug
    if args.command == "thumbnail":
        print(f"Wrote {thumbnail(spec, where)}")
    elif args.command == "captions":
        print(f"Wrote {write_vtt(spec, where)}")
    elif args.command == "dry":
        seconds = {b.key: max(b.seconds, 3.0) for b in spec.beats}
        marks = short_page.record(spec, where / "work", seconds, dry=True)
        print(f"{len(marks['beats'])} beats; stills in {where / 'work' / 'stills'}")
    else:
        print(f"Wrote {build(spec, where, args.voice, args.reuse_recording)}")


if __name__ == "__main__":
    main()
