"""A first-time viewer's review of a video before it is rendered: each segment's pictures beside its narration.

    python scripts/videos/build.py --dry NAME                         # first: the screenshots of every scene
    python scripts/videos/review_before.py NAME [--out DIR]           # then: the sheet, OUT/review-before/NAME/

The title, opening, turn and closing cards are pictured once their animations are done (cards.preview); each scene
shows the screenshots its dry run took, in order. Writes review.md (each segment's narration and its pictures) and
review.html (the same as a page to read by eye), and prints review.md. Read it as someone who has never seen taxtrace:
is every word on screen explained, does each picture act out its line, is the next step clear? render, then check the
finished video the same way with review.py.
"""

from __future__ import annotations

import argparse
import html
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
OUT = HERE / "out"


def segments(video, cards_dir: Path, dry_dir: Path) -> list[tuple[str, str, list[Path]]]:
    """(segment, narration, pictures) in the order the video plays them."""
    def card(key: str) -> list[Path]:
        return sorted(cards_dir.glob(f"{video.name}-{key}.png"))

    rows = [("title", "", card("title")), ("opening", video.problem_say, card("opener")),
            ("turn", video.turn, card("turn"))]
    for i, scene in enumerate(video.scenes, 1):
        name = f"{i:02d}-{scene.name or 'scene'}"
        rows.append((name, scene.say, sorted((dry_dir / name).glob("*.png"))))
    rows.append(("closing", video.closing_say, card("closing")))
    return rows


def markdown(name: str, rows) -> str:
    lines = [f"# {name}: before rendering, a first-time viewer's sheet", ""]
    for segment, say, pictures in rows:
        lines += [f"## {segment}", f"Said: {say or '(nothing: the opening chime)'}",
                  f"Pictures: {', '.join(p.name for p in pictures) or 'NONE (run build.py --dry first)'}", ""]
    return "\n".join(lines)


def page(name: str, rows) -> str:
    parts = []
    for segment, say, pictures in rows:
        shots = "".join(f'<img src="{p.as_uri()}" loading="lazy">' for p in pictures)
        parts.append(f"<section><h2>{html.escape(segment)}</h2><p>{html.escape(say) or '<i>the opening chime</i>'}"
                     f"</p><div>{shots}</div></section>")
    return (f'<!doctype html><meta charset="utf-8"><title>{html.escape(name)} before rendering</title><style>'
            "body{font:16px -apple-system,sans-serif;margin:24px;background:#f4f6f8}section{background:#fff;"
            "border-radius:12px;padding:14px 18px;margin-bottom:18px;box-shadow:0 4px 16px #0002}"
            "section div{display:grid;grid-template-columns:repeat(auto-fill,minmax(420px,1fr));gap:10px}"
            "img{width:100%;border-radius:8px;border:1px solid #ddd}</style>"
            f"<h1>{html.escape(name)}</h1>{''.join(parts)}")


def main(argv: list[str] | None = None) -> None:
    import cards
    from stories import TOUR
    from tutorials import TUTORIALS

    videos = {**TOUR, **TUTORIALS}
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("name", choices=list(videos))
    ap.add_argument("--out", type=Path, default=OUT, help="where build.py --dry wrote (default: scripts/videos/out)")
    args = ap.parse_args(argv)
    out = args.out.expanduser().resolve()
    target = out / "review-before" / args.name
    cards.preview(target / "cards", args.name)
    rows = segments(videos[args.name], target / "cards", out / "dry" / args.name)
    (target / "review.html").write_text(page(args.name, rows), encoding="utf-8")
    text = markdown(args.name, rows)
    (target / "review.md").write_text(text, encoding="utf-8")
    print(text, end="")
    print(f"\nWrote {target / 'review.html'}")


if __name__ == "__main__":
    main()
