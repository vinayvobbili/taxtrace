"""Record and render taxtrace's videos: the two-minute tour and the four tutorials.

    python scripts/videos/build.py --dry                  # screenshots of every scene: check framing, cheaply
    python scripts/videos/build.py [NAME ...] [--out DIR] # record and render (default: every video)
    python scripts/videos/build.py --clips-only           # record the clips, render nothing

Each scene is a screen recording of the real `taxtrace ui` on a made-up household: a cursor glides to each target,
clicks ripple, and nothing may be cut off at the frame's edges (slidecast's framing check fails the scene). The story:
the title card under the opening chime, the warm opening with its drawn pictures, the turn ("Meet taxtrace"), the
walkthrough inside a drawn browser window, and a closing card with the next step; an upbeat music bed runs under it
all, ducked under the voice. Writes OUT/NAME/ (clips, the video, its poster, its captions NAME.vtt and its narration
NAME.txt) and OUT/review-with-subtitles/NAME.mp4 (the same with the captions on). See scripts/videos/README.md.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path

import backdrops
import captions
import cards
import frame
import narration_check
from common import VIEW, Demo, Scene, Video, cue_times, demo_running, problem_seconds, seconds_to_say
from music import check_opening, music_dir, trim_sting
from playwright.sync_api import sync_playwright
from slidecast import MLXKokoroTTS, Music, Reel, Sting
from slidecast.recorder import Recorder

OUT = Path(__file__).resolve().parent / "out"
# How the voice should say a word; "A P I" came out as "AP, I", so the narration avoids that one instead.
PHONETIC = {r"\btaxtrace\b": "tax trace", r"\bW-2s?\b": "W two", r"\b1098s?\b": "ten ninety-eight",
            r"\b1099s?\b": "ten ninety-nine", r"\bK-1s?\b": "K one", r"\b401\(k\)": "four oh one K",
            r"\bPDFs\b": "P D Fs", r"\bPDF\b": "P D F", r"\bIRS\b": "I R S"}
TITLE_SECONDS = 3.0
PROBLEM_SECONDS = 7.0


def record_scene(d: Demo, scene: Scene, clip: Path | None, shots: Path | None) -> None:
    """Record one scene to `clip` (or, with `shots`, only screenshot it). The clip lasts as long as its narration."""
    size = VIEW["viewport"]
    with Recorder.open(d.browser, d.url, clip, shots=shots, pace=1.0, width=size["width"], height=size["height"],
                       scale=VIEW["device_scale_factor"]) as rec:
        if scene.run:
            scene.run(rec, d)
        rec.hold_until(max(scene.min_seconds, seconds_to_say(scene.say)))


def record(video: Video, work: Path, dry: bool) -> list[Path | None]:
    """Record every scene of the video; returns the clips (None for a dry run, which writes screenshots)."""
    clips: list[Path | None] = [None] * len(video.scenes)
    with demo_running() as d:
        for i, scene in enumerate(video.scenes, 1):
            name = f"{i:02d}-{scene.name or 'scene'}"
            print(f"  {video.name}: scene {name}", flush=True)
            if dry:
                record_scene(d, scene, None, work / "dry" / video.name / name)
            else:
                clips[i - 1] = work / video.name / "clips" / f"{name}.mp4"
                record_scene(d, scene, clips[i - 1], None)
    return clips


def in_browser(video: Video, clips: list[Path], where: Path) -> list[Path]:
    """The recorded clips inside a drawn browser window; the first one, right after the turn, fades in from it."""
    with sync_playwright() as p:
        turn = frame.still(p, cards.turn_card(video.tagline), where / "framed" / "turn.png", wait=3.0)
        window = frame.still(p, frame.window_html(), where / "framed" / "window.png")
    return [frame.framed(clip, window, where / "framed" / clip.name, fade_from=turn if i == 0 else None)
            for i, clip in enumerate(clips)]


def assemble(video: Video, clips: list[Path], work: Path, music: Path | None) -> Path:
    """The reel: title card, the warm opening, the turn, the clips with their narration, and the closing card."""
    where = work / video.name
    # Nothing is carried over from the last render: its sNNN files are what the narration check and captions read.
    shutil.rmtree(where / "work", ignore_errors=True)
    clips = in_browser(video, clips, where)
    tts = MLXKokoroTTS(voice="af_heart", phonetic=PHONETIC)
    options = {}
    if music:
        options = {"music": Music(str(music / "music_bed.wav"), volume=0.3, fade_in=1.0, fade_out=3.0, duck=True,
                                  duck_db=16),
                   "intro": Sting(str(music / "intro_sting.wav"), volume=0.75),
                   "outro": Sting(str(trim_sting(music / "outro_sting.wav", where / "work" / "outro_short.wav")),
                                  volume=0.7)}
    reel = Reel(width=1920, height=1080, fps=25, tts=tts, lead_in=0, loudness=-16, theme=cards.THEME,
                close_on_title=False, **options)  # the video ends on its own closing card, with the next step
    reel.title_card(cards.title_card(video.subtitle), seconds=TITLE_SECONDS)
    seconds = problem_seconds(video.problem_say, PROBLEM_SECONDS)
    delays = cue_times(video.problem_say, video.problem_cues)
    reel.problem(cards.opener_scene(video.problem_art, delays, video.subtitle), video.problem_say, seconds=seconds)
    reel.add_animated(cards.turn_card(video.tagline), video.turn, seconds=3.5, tail_pad=0.4)
    for scene, clip in zip(video.scenes, clips, strict=True):
        reel.add_clip(clip, scene.say, tail_pad=0.3)
    reel.add_animated(cards.closing_card(*video.closing), video.closing_say, seconds=6.0, tail_pad=1.0)
    out = where / f"{video.name}.mp4"
    reel.render(out, make_poster=True, workdir=where / "work", youtube=False, cache=False)
    vtt = captions.write_for(video, where)
    captions.embed(out, vtt, work / "review-with-subtitles" / out.name)
    if wrong := narration_check.check(video, where):
        sys.exit(f"{video.name}: the narration does not match its script:\n  " + "\n  ".join(wrong))
    return out


def main(argv: list[str] | None = None) -> None:
    from stories import TOUR
    from tutorials import TUTORIALS

    videos = {**TOUR, **TUTORIALS}
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*", help=f"which videos (default all): {', '.join(videos)}")
    ap.add_argument("--out", type=Path, default=OUT, help="where to write (git ignores the default)")
    ap.add_argument("--dry", action="store_true", help="screenshot each scene instead of recording and rendering")
    ap.add_argument("--clips-only", action="store_true", help="record the clips but don't render the videos")
    ap.add_argument("--music", type=Path, default=None, metavar="DIR",
                    help="the folder with music_bed.wav, intro_sting.wav, outro_sting.wav (default: out/music, else "
                         "~/.cache/taxtrace-videos/music, composed there with `slidecast compose` if missing)")
    ap.add_argument("--no-music", action="store_true", help="render silent, with no bed or stings")
    ap.add_argument("--backdrop", choices=list(backdrops.BACKDROPS),
                    help=f"the backdrop behind every card (default: {backdrops.DEFAULT}; see backdrop_sheet.py)")
    args = ap.parse_args(argv)
    if args.backdrop:
        os.environ[backdrops.ENV] = args.backdrop
    names = args.names or list(videos)
    if unknown := [n for n in names if n not in videos]:
        sys.exit(f"no such video: {', '.join(unknown)}")
    work = args.out.expanduser().resolve()
    music = None if args.no_music or args.dry or args.clips_only else music_dir(args.music)
    for name in names:
        video = videos[name]
        if not args.dry:
            shutil.rmtree(work / name / "clips", ignore_errors=True)
        clips = record(video, work, args.dry)
        if args.dry or args.clips_only:
            continue
        out = assemble(video, clips, work, music)
        print(f"Wrote {out}" + (f" (opening {check_opening(out):g} dB)" if music else " (no music)"))


if __name__ == "__main__":
    main()
