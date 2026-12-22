"""A Short's cover: the designed thumbnail is the opening frames of the video (so a previewer, QuickTime, Finder or a
Shorts feed that shows frame 0 shows the topic, never the page's generic first screen) and the file's attached cover
picture. The thumbnail covers the first COVER_SECONDS and fades out into the page; the picture and the sound keep
their lengths, so the voice still starts after the opening chime.

    short_cover.apply(video, thumbnail_png)     # rewrites `video`: picture re-encoded, sound copied

short_checks.first_frame_fault / cover_fault hold the finished file to it.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

COVER_SECONDS = 0.5  # the thumbnail is the whole picture this long
FADE = 0.2  # then it fades into the page over this long


def apply(video: Path, thumbnail: Path) -> Path:
    """`video` with `thumbnail` over its first COVER_SECONDS (fading out over the last FADE of them) and attached as
    the file's cover picture. The sound is copied as it is."""
    tmp = video.with_name(video.stem + ".cover.mp4")
    hold = COVER_SECONDS + FADE
    graph = (f"[1:v]scale=1080:1920,format=yuva420p,fade=t=out:st={COVER_SECONDS}:d={FADE}:alpha=1[t];"
             "[0:v][t]overlay=0:0:eof_action=pass:format=auto,format=yuv420p[v];"
             "[2:v]scale=1080:1920,format=yuvj420p[c]")
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(video), "-loop", "1", "-framerate", "30", "-t",
                    f"{hold}", "-i", str(thumbnail), "-i", str(thumbnail), "-filter_complex", graph, "-map", "[v]",
                    "-map", "0:a", "-map", "[c]", "-c:v:0", "libx264", "-crf", "16", "-preset", "medium",
                    "-c:a", "copy", "-c:v:1", "mjpeg", "-disposition:v:1", "attached_pic", "-movflags", "+faststart",
                    str(tmp)],
                   check=True, timeout=900)
    tmp.replace(video)
    return video
