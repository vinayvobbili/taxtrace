# taxtrace Shorts: one spec per feature

A YouTube Short is one TOML file here. The code in `scripts/videos/short_*.py` records the real page on a made-up
workspace, voices it, captions it, scores it and draws its thumbnail. A new Short needs a new spec, not new code.

```
scripts/videos/make-short list                     # the specs there are
scripts/videos/make-short dry NAME                 # a still of the page after each beat: check the framing (cheap)
scripts/videos/make-short thumbnail NAME           # only the thumbnail
serial heavy -- scripts/videos/make-short build NAME   # the Short, checked (a few minutes)
scripts/videos/make-short build NAME --reuse-recording # redo the look and sound, keep the recording
```

Output: `~/work/taxtrace-shorts/NAME/` (outside every repo): `NAME.mp4` (1080 x 1920, 30 to 40 s), `NAME.vtt` (the
caption track to upload), `NAME_thumbnail.png`, `NAME_poster.jpg`, `title.txt` and `description.md` (to paste into
YouTube Studio; nothing is uploaded from here), and `work/` (the recording, the layers, the voice).

## The shape of every Short

- Three beats, then the end card. Each beat is the real page in a browser card, a headline above it, Tuck in the
  top right corner, pills under it and burned-in captions under those. The first beat opens on the opening chime;
  its line starts with the pain in a few words, then names taxtrace.
- The end card: Tuck cheering, the name, the tagline big (spoken, ending "with taxtrace!"), a headline, the chips
  (Free, Open source, On your computer) and the GitHub address, then the closing chime rings out to silence.
- An upbeat bed under it all, 9 dB down under the voice; the build fails on a clipped peak, a chime louder than the
  voice, an end cut mid-ring, sound and picture ending apart, a length outside 30 to 40 s or a caption outside the
  phone's safe area.

## Writing a spec

Copy `import.toml` to `NAME.toml` and change it. `make-short dry NAME` refuses a spec that breaks a rule and names the
field. The fields:

- `slug`: the output folder's name. `title`: what the Short is about (for people reading the specs).
- `workspace`: `household` (demo.py's made-up Initech household, with incoming documents for the Import picker) or
  `student` (scripts/make-student-demo's student at Initech University: W-2, 1042-S, 1098-Ts). `start`: the tab the
  page opens on (`home`, `import`, `entry`, `residency`, `form8843`...).
- `[[beats]]`, exactly three, each with `key`, `headline` (HTML; `<b>` marks the phrase in the gradient; two short
  lines with `<br>`), `say` (the voice's line: short, spoken words, "taxtrace" in full, never "tt"), `pose` (Tuck's:
  hello, reading, cheer, rest, oops, folder, coin, clipboard, chart, magnifier, calculator), `seconds` (the least the
  beat lasts; its line and a breath can make it longer), `stickers` (`{ text, colour, at }`: colour teal, green,
  amber, pink, violet or sky; `at` seconds into the beat) and `actions`, done in order while the line is said:
  - `{ go = "import" }`: ring the tab, then click it
  - `{ press = "#import-go" }`: ring a control, then click it
  - `{ point = "SELECTOR" }`, `{ scroll = "SELECTOR" }`: glide the cursor onto it, scroll it under the header
  - `{ ring = "SELECTOR" }`: ring it in teal until the beat ends
  - `{ hold = 1.2 }`: rest; `{ wait = "JS expression" }`: wait until it is true
  - `{ choose = "folder" }` or `"files"`: the Import picker, given the household's incoming documents
  - `{ ask = "QUESTION" }`: the chat (Tuck's button is ringed and clicked if it is closed), types the question,
    sends it, waits for the canned reply (common.ASKED; add an entry there for a new question)
  Selectors are Playwright's: CSS plus `:has-text('...')`.
- `[ending]`: `tagline` (ends "... with taxtrace!"), `headline` (under it), `say` (an optional line before it).
- `[poster]`: `beat` and `at` (seconds into it) for the still beside the video.
- `[thumbnail]`: `lines` (two short lines, the second in the gradient), `art` (import, entry, moves, chat, folder:
  short_thumb.ART) and `pose`.
- `[youtube]`: `title` (at most 100 letters) and `description` (Markdown; the link on its own line).

Everything on screen is made up: invented people, employers (Initech, Globex, Umbrella), towns (Boulder, CO) and round
amounts. Never a real person, company or figure, and never anything from a real workspace.

## Checking one

After a build, look at stills at each beat (`ffmpeg -ss T -i NAME.mp4 -frames:v 1 OUT.png`) at phone size: the page's
text legible, nothing clipped, captions inside the safe area, and the end card's tagline on one or two clean lines.
`python scripts/videos/short_checks.py NAME.mp4` measures the length and sound again.

| File | What it holds |
|---|---|
| `short_spec.py` | Loads and checks a spec |
| `short_page.py` | Serves the made-up workspace on a free port and records the spec's actions |
| `short_art.py`, `short_art.css` | The background, overlay (headline, browser bar, Tuck, pills, captions) and end card |
| `short_layers.py`, `short_layout.py` | Frames from the HTML, layered with the recording by ffmpeg; where everything sits |
| `short_sound.py`, `chimes.py` | The bed fitted to the Short, ducked under the voice, and the two chimes |
| `short_checks.py` | Length, captions and sound rules (tests/test_shorts.py) |
| `short_thumb.py` | The designed thumbnail |
| `short_build.py`, `make-short` | The command |
