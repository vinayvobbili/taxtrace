"""A first-time viewer's review sheet for a rendered video: a still at every scene change (and every few seconds), each
beside the narration said while it is on screen.

    python scripts/videos/review.py VIDEO.mp4 OUTDIR [--vtt NAME.vtt] [--every 6] [--threshold 0.3]

Writes OUTDIR/<mm>m<ss.s>s-<cut|tick>.jpg (960 wide, cheap to look at), OUTDIR/review.md (each still's time, file and
the words said from it until the next still) and OUTDIR/review.html (the same as a page of pictures, to read by eye),
and prints review.md. The captions are NAME.vtt beside the video unless --vtt names another. OUTDIR must be new or
empty. Read it as someone who has never seen the product: is every word on screen explained, does each picture act out
its line, does every change of place have a bridge, is the next step clear? Needs ffmpeg and ffprobe on the PATH.
"""

from __future__ import annotations

import argparse
import html
import re
import subprocess
import sys
from pathlib import Path

CUT = re.compile(r"pts_time:([0-9.]+)")
CUE = re.compile(r"(\d+):(\d+):(\d+(?:\.\d+)?)\s*-->\s*(\d+):(\d+):(\d+(?:\.\d+)?)")


def cut_times(video: Path, threshold: float) -> list[float]:
    """Seconds at which the picture changes by more than `threshold` (0 to 1)."""
    run = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(video), "-vf", f"select='gt(scene,{threshold})',showinfo",
                          "-an", "-f", "null", "-"], capture_output=True, text=True, check=True)
    return [float(m.group(1)) for m in CUT.finditer(run.stderr)]


def duration(video: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def plan(cuts: list[float], total: float, every: float) -> list[tuple[float, str]]:
    """(second, kind) for each still, in time order: the first frame, every cut, and a tick every `every` seconds
    that isn't within a second of a cut."""
    marks = {0.0: "tick"}
    for c in cuts:
        marks[round(c, 1)] = "cut"
    t = every
    while t < total - 0.3:
        if all(abs(t - c) > 1.0 for c in cuts):
            marks.setdefault(round(t, 1), "tick")
        t += every
    return sorted((s, k) for s, k in marks.items() if s < total)


def still_name(second: float, kind: str) -> str:
    whole = int(second)
    return f"{whole // 60:02d}m{whole % 60:02d}.{round((second - whole) * 10) % 10}s-{kind}.jpg"


def read_cues(text: str) -> list[tuple[float, float, str]]:
    """(start, end, words) for each cue of a WebVTT file."""
    cues = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = block.strip().splitlines()
        for i, line in enumerate(lines):
            if m := CUE.search(line):
                h1, m1, s1, h2, m2, s2 = m.groups()
                start = int(h1) * 3600 + int(m1) * 60 + float(s1)
                end = int(h2) * 3600 + int(m2) * 60 + float(s2)
                cues.append((start, end, " ".join(lines[i + 1:]).strip()))
                break
    return cues


def said_between(cues: list[tuple[float, float, str]], start: float, end: float) -> str:
    """The words of every cue heard while a still is on screen, from `start` until the next still at `end`."""
    return " ".join(words for a, b, words in cues if a < end and b > start)


def sheet(stills: list[tuple[float, str, Path]], cues, total: float) -> list[tuple[float, Path, str]]:
    """(second, still, what is said until the next still) for each still."""
    ends = [s for s, _, _ in stills[1:]] + [total]
    return [(s, path, said_between(cues, s, end)) for (s, _, path), end in zip(stills, ends, strict=True)]


def markdown(rows, video: Path) -> str:
    lines = [f"# {video.name}: first-time viewer review", ""]
    for second, path, said in rows:
        lines.append(f"- {int(second) // 60}:{second % 60:04.1f} {path.name}: {said or '(no narration)'}")
    return "\n".join(lines) + "\n"


def page(rows, video: Path) -> str:
    cells = "".join(f'<figure><img src="{html.escape(p.name)}" loading="lazy"><figcaption><b>{int(s) // 60}:'
                    f'{s % 60:04.1f}</b> {html.escape(said) or "<i>no narration</i>"}</figcaption></figure>'
                    for s, p, said in rows)
    return (f'<!doctype html><meta charset="utf-8"><title>{html.escape(video.name)} review</title><style>'
            "body{font:15px -apple-system,sans-serif;margin:24px;background:#f4f6f8}"
            "main{display:grid;grid-template-columns:repeat(auto-fill,minmax(480px,1fr));gap:18px}"
            "figure{margin:0;background:#fff;border-radius:12px;overflow:hidden;box-shadow:0 4px 16px #0002}"
            "img{width:100%;display:block}figcaption{padding:10px 14px;line-height:1.45}</style>"
            f"<h1>{html.escape(video.name)}</h1><main>{cells}</main>")


def review(video: Path, out: Path, vtt: Path | None = None, every: float = 6.0, threshold: float = 0.3) -> Path:
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out} is not empty")
    out.mkdir(parents=True, exist_ok=True)
    total = duration(video)
    stills = []
    for second, kind in plan(cut_times(video, threshold), total, every):
        target = out / still_name(second, kind)
        subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{second + 0.15}",
                        "-i", str(video), "-frames:v", "1", "-vf", "scale=960:-1", "-q:v", "4", str(target)],
                       check=True)
        stills.append((second, kind, target))
    vtt = vtt or video.with_suffix(".vtt")
    cues = read_cues(vtt.read_text(encoding="utf-8")) if vtt.is_file() else []
    rows = sheet(stills, cues, total)
    (out / "review.html").write_text(page(rows, video), encoding="utf-8")
    (out / "review.md").write_text(markdown(rows, video), encoding="utf-8")
    return out / "review.md"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("video", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--vtt", type=Path, help="the captions (default: NAME.vtt beside the video)")
    ap.add_argument("--every", type=float, default=6.0, help="a still every this many seconds too (default 6)")
    ap.add_argument("--threshold", type=float, default=0.3, help="how big a change is a cut, 0 to 1 (default 0.3)")
    args = ap.parse_args(argv)
    print(review(args.video, args.out, args.vtt, args.every, args.threshold).read_text(encoding="utf-8"), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
