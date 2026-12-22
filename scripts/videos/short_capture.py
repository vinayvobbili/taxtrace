"""A still of the page a Short is about, for its thumbnail: the real `taxtrace ui` on the made-up workspace, opened on
the spec's [thumbnail] `page`, its `actions` done (ring, scroll, choose, ask...), then a screenshot at the size the
Short's card shows (short_layout.PAGE_PX, the page zoomed the same). The cursor is hidden. The thumbnail crops it
(`crop`: top and height in those pixels).

    python scripts/videos/short_build.py thumbnail NAME     # captures, then draws the thumbnail
"""

from __future__ import annotations

from pathlib import Path

import short_layout as layout
import short_page
import stories

HIDE_CURSOR = "#sl-cursor, #sl-trail, .sl-ripple { display: none !important; }"


def capture(spec, out: Path, height: int | None = None) -> Path:
    """The page `spec`'s thumbnail is about, as a PNG at `out` (`height` tall; the card's by default)."""
    from slidecast.recorder import Recorder

    out.parent.mkdir(parents=True, exist_ok=True)
    size = {"width": layout.PAGE_PX[0], "height": height or layout.PAGE_PX[1]}
    with short_page.serving(spec.workspace) as served:
        context = served.browser.new_context(viewport=size, color_scheme="light")
        try:
            page = context.new_page()
            page.add_init_script(short_page.ZOOM_SCRIPT)
            rec = Recorder(page, check=False)
            page.goto(served.url + ("" if spec.thumb_page == "home" else f"#{spec.thumb_page}"))
            page.wait_for_load_state("networkidle")
            if not any(name == "ask" for name, _ in spec.thumb_actions):
                stories.hide_fab(rec)
            page.wait_for_timeout(int(short_page.SETTLE * 1000))
            rec.begin()
            for name, value in spec.thumb_actions:
                short_page.act(rec, served, name, value, [])
            rec.hold(0.6)
            page.add_style_tag(content=HIDE_CURSOR)
            page.screenshot(path=str(out))
        finally:
            context.close()
    return out
