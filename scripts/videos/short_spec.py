"""A YouTube Short's spec: one small TOML file under scripts/videos/shorts/ says everything a Short says and shows, so a
new Short is a new file, not new code (shorts/README.md says how to write one).

    import short_spec
    spec = short_spec.load("import")      # scripts/videos/shorts/import.toml, checked

A spec has three beats (each: a headline, the line Tuck's voice says, Tuck's pose, the pills under the card, and the
actions done on the page while the line is said), then the ending (an optional line and the tagline, which ends
"with taxtrace!"), the thumbnail's words and picture, and the YouTube title and description. `load` refuses a spec that
breaks a rule (a missing field, an unknown action, a tagline without "with taxtrace!", "tt" for the name), naming
the file and the field, before anything is recorded.
"""

from __future__ import annotations

import re
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import short_layout as layout
import short_sound

SHORTS = Path(__file__).resolve().parent / "shorts"
BEATS = 3
WORKSPACES = ("household", "student")  # demo.py's made-up household, or scripts/make-student-demo's student
ACTIONS = {  # what an action may be, and the kind of value it takes
    "go": str,  # a tab (import, entry, home...): ringed, then clicked
    "press": str,  # a selector: ringed, then clicked
    "open": str,  # a selector: clicked at once, with no ring or cursor (a card opened before the picture shows it)
    "jump": str,  # a selector: scrolled under the header at once, not eased
    "point": str,  # a selector: the cursor glides onto it
    "scroll": str,  # a selector: scrolled into view
    "ring": str,  # a selector: ringed in teal until the beat ends
    "hold": (int, float),  # seconds of rest
    "wait": str,  # a JavaScript expression: wait until it is true
    "fill": str,  # "SELECTOR << text": a box clicked and typed into
    "pick": str,  # "SELECTOR << option": a drop-down's option chosen
    "quickfill": str,  # "SELECTOR << text": like fill without the cursor's glide (a date or drop-down gets its value)
    "pdf": str,  # a selector: the PDF button is pressed, and the file's first page is laid over the page
    "choose": str,  # "folder" or "files": the Import screen's picker, given the demo's incoming documents
    "ask": str,  # a question for the chat: opens it (ringing Tuck's button) if closed, types it, sends it, waits
}
COLOURS = ("teal", "green", "amber", "pink", "violet", "sky")
POSES = ("hello", "reading", "cheer", "rest", "oops", "folder", "coin", "clipboard", "chart", "magnifier",
         "calculator")
SHORT_NAME = re.compile(r"\btt\b", re.I)  # in public, always the full name


class SpecError(ValueError):
    """A spec that breaks a rule: the message names the file and the field."""


@dataclass
class Sticker:
    text: str
    colour: str = "teal"
    at: float = 0.6  # seconds into its beat


@dataclass
class Beat:
    key: str
    headline: str  # HTML: <b> marks the phrase in the accent gradient
    say: str
    pose: str
    seconds: float  # the least the beat lasts; the line and a breath can make it longer
    stickers: list[Sticker] = field(default_factory=list)
    actions: list[tuple[str, object]] = field(default_factory=list)


@dataclass
class Spec:
    slug: str  # the output folder's name under ~/work/taxtrace-shorts/
    title: str  # what the Short is about, for people reading the specs
    beats: list[Beat]
    tagline: str
    end_headline: str
    thumb_lines: tuple[str, str]
    thumb_page: str  # the tab the thumbnail's still is of: the page this Short is about
    thumb_crop: tuple[int, int]  # the still's top and height, in its pixels (short_layout.PAGE_PX)
    youtube_title: str
    youtube_description: str
    music: str  # the bed under it (short_sound.BEDS); each Short has its own
    thumb_under: tuple[str, ...] = ()  # two or three short words beside Tuck, the last in the accent
    thumb_actions: list[tuple[str, object]] = field(default_factory=list)  # done on that page before the still
    end_say: str = ""
    workspace: str = "household"
    start: str = "home"  # the tab the page opens on
    end_chips: tuple[str, ...] = ("Free", "Open source", "On your computer")
    end_link: str = "github.com/vinayvobbili/taxtrace"
    thumb_pose: str = "hello"
    poster: tuple[str, float] = ("", 2.0)  # beat key and seconds into it, for the still beside the video

    @property
    def uses_chat(self) -> bool:
        """Some beat asks the chat, so its button stays on the page."""
        return any(name == "ask" for beat in self.beats for name, _ in beat.actions)

    @property
    def narration(self) -> dict[str, str]:
        return {**{b.key: b.say for b in self.beats}, "end": self.ending}

    @property
    def ending(self) -> str:
        """What the end card's voice says: its own line, if any, then the tagline."""
        return " ".join(line for line in (self.end_say.strip(), self.tagline.strip()) if line)


def _need(table: dict, key: str, kind, where: str):
    if key not in table:
        raise SpecError(f"{where}: `{key}` is missing")
    value = table[key]
    if not isinstance(value, kind) or (isinstance(value, str) and not value.strip()):
        raise SpecError(f"{where}: `{key}` must be a non-empty {getattr(kind, '__name__', 'value')}")
    return value


def _actions(items: list, where: str) -> list[tuple[str, object]]:
    out = []
    for i, item in enumerate(items):
        if not isinstance(item, dict) or len(item) != 1:
            raise SpecError(f"{where} action {i + 1}: one `name = value` per action, e.g. {{ press = \"#import-go\" }}")
        (name, value), = item.items()
        if name not in ACTIONS:
            raise SpecError(f"{where} action {i + 1}: no action `{name}`; there are {', '.join(ACTIONS)}")
        if not isinstance(value, ACTIONS[name]) or isinstance(value, bool):
            raise SpecError(f"{where} action {i + 1}: `{name}` takes a {'number' if name == 'hold' else 'string'}")
        if name == "choose" and value not in ("folder", "files"):
            raise SpecError(f"{where} action {i + 1}: `choose` is \"folder\" or \"files\"")
        if name in ("fill", "pick", "quickfill") and " << " not in value:
            raise SpecError(f"{where} action {i + 1}: `{name}` is \"SELECTOR << value\"")
        out.append((name, value))
    return out


def _beat(table: dict, where: str) -> Beat:
    key = _need(table, "key", str, where)
    where = f"{where} ({key})"
    pose = table.get("pose", "hello")
    if pose not in POSES:
        raise SpecError(f"{where}: no pose `{pose}`; there are {', '.join(POSES)}")
    stickers = []
    for s in table.get("stickers", []):
        sticker = Sticker(_need(s, "text", str, where), s.get("colour", "teal"), float(s.get("at", 0.6)))
        if sticker.colour not in COLOURS:
            raise SpecError(f"{where}: no sticker colour `{sticker.colour}`; there are {', '.join(COLOURS)}")
        stickers.append(sticker)
    seconds = float(_need(table, "seconds", (int, float), where))
    return Beat(key, _need(table, "headline", str, where), _need(table, "say", str, where), pose, seconds, stickers,
                _actions(table.get("actions", []), where))


def parse(data: dict, where: str = "spec") -> Spec:
    """A Spec from a spec file's tables, checked; SpecError names the first rule it breaks."""
    beats = [_beat(b, f"{where} beat {i + 1}") for i, b in enumerate(data.get("beats", []))]
    if len(beats) != BEATS:
        raise SpecError(f"{where}: a Short has {BEATS} beats ([[beats]] tables), this one {len(beats)}")
    keys = [b.key for b in beats]
    if len(set(keys)) != len(keys) or "end" in keys:
        raise SpecError(f"{where}: beat keys must differ and not be `end`: {', '.join(keys)}")
    ending, thumb, youtube = data.get("ending", {}), data.get("thumbnail", {}), data.get("youtube", {})
    tagline = _need(ending, "tagline", str, f"{where} [ending]")
    if not tagline.rstrip().endswith("with taxtrace!"):
        raise SpecError(f"{where} [ending]: the tagline ends \"... with taxtrace!\", not {tagline!r}")
    lines = _need(thumb, "lines", list, f"{where} [thumbnail]")
    if len(lines) != 2 or not all(isinstance(x, str) and x.strip() for x in lines):
        raise SpecError(f"{where} [thumbnail]: `lines` is two short lines of words")
    page = _need(thumb, "page", str, f"{where} [thumbnail]")  # the page the Short is about, never a generic one
    crop = _need(thumb, "crop", list, f"{where} [thumbnail]")
    if len(crop) != 2 or not all(isinstance(x, int) and not isinstance(x, bool) and x >= 0 for x in crop) \
            or not 0 < crop[1] <= layout.THUMB_PAGE_MAX_H:
        raise SpecError(f"{where} [thumbnail]: `crop` is [top, height] of the page, the height up to "
                        f"{layout.THUMB_PAGE_MAX_H} px")
    under = thumb.get("under", [])
    if not isinstance(under, list) or len(under) > 3 or not all(isinstance(x, str) and x.strip() for x in under):
        raise SpecError(f"{where} [thumbnail]: `under` is up to three short lines of words")
    music = _need(data, "music", str, where)
    if music not in short_sound.BEDS:
        raise SpecError(f"{where}: no music `{music}`; there are {', '.join(short_sound.BEDS)}")
    workspace = data.get("workspace", "household")
    if workspace not in WORKSPACES:
        raise SpecError(f"{where}: no workspace `{workspace}`; there are {', '.join(WORKSPACES)}")
    poster = data.get("poster", {})
    spec = Spec(
        slug=_need(data, "slug", str, where), title=_need(data, "title", str, where), beats=beats, tagline=tagline,
        end_headline=_need(ending, "headline", str, f"{where} [ending]"), end_say=ending.get("say", ""),
        thumb_lines=(lines[0], lines[1]), thumb_page=page, thumb_crop=(crop[0], crop[1]), music=music,
        thumb_under=tuple(under), thumb_actions=_actions(thumb.get("actions", []), f"{where} [thumbnail]"),
        thumb_pose=thumb.get("pose", "hello"),
        youtube_title=_need(youtube, "title", str, f"{where} [youtube]"),
        youtube_description=_need(youtube, "description", str, f"{where} [youtube]"),
        workspace=workspace, start=data.get("start", "home"),
        poster=(poster.get("beat", keys[1]), float(poster.get("at", 2.0))))
    if spec.poster[0] not in keys:
        raise SpecError(f"{where} [poster]: no beat `{spec.poster[0]}`")
    if len(spec.youtube_title) > 100:
        raise SpecError(f"{where} [youtube]: the title is {len(spec.youtube_title)} letters; YouTube allows 100")
    public = [spec.tagline, spec.end_say, spec.end_headline, spec.youtube_title, spec.youtube_description,
              *spec.thumb_lines, *spec.thumb_under, *(b.say for b in beats), *(b.headline for b in beats)]
    if any(SHORT_NAME.search(text) for text in public):
        raise SpecError(f"{where}: say \"taxtrace\" in full, never \"tt\"")
    return spec


def path_of(name: str) -> Path:
    return SHORTS / f"{name}.toml"


def names() -> list[str]:
    """Every spec under shorts/, by file name."""
    return sorted(p.stem for p in SHORTS.glob("*.toml"))


def load(name: str) -> Spec:
    """The spec shorts/NAME.toml, checked."""
    path = path_of(name)
    if not path.is_file():
        raise SpecError(f"no Short named {name!r}; there are {', '.join(names()) or 'none'}")
    with path.open("rb") as f:
        try:
            data = tomllib.load(f)
        except tomllib.TOMLDecodeError as e:
            raise SpecError(f"{path.name}: {e}") from e
    return parse(data, path.name)
