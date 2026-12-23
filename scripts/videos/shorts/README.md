# taxtrace Shorts: one spec per feature

A YouTube Short is one TOML file here. The code in `scripts/videos/short_*.py` records the real page on a made-up
workspace, voices it, writes its captions as a .vtt, scores it and draws its thumbnail from a capture of the feature's
own page. A new Short needs a new spec, not new code.

```
scripts/videos/make-short list                     # the specs there are
scripts/videos/make-short dry NAME                 # a still of the page after each beat: check the framing (cheap)
scripts/videos/make-short thumbnail NAME           # only the thumbnail (captures the page, then draws it)
scripts/videos/make-short captions NAME            # only the .vtt, again, from the last build (no render)
serial heavy -- scripts/videos/make-short build NAME   # the Short, checked (a few minutes)
scripts/videos/make-short build NAME --reuse-recording # redo the look and sound, keep the recording
```

Output: `~/work/taxtrace-shorts/NAME/` (outside every repo): `NAME.mp4` (1080 x 1920, 30 to 40 s), `NAME.vtt` (the
caption track to upload), `NAME_thumbnail.png` (and `NAME_thumbnail_page.png`, the capture it crops),
`NAME_poster.jpg`, `title.txt` and `description.md` (to paste into YouTube Studio; nothing is uploaded from here),
`notes.md` (the upload steps) and `work/` (the recording, the layers, the voice).

Captions are never burned into the video: upload `NAME.vtt` in Studio, Subtitles tab, so the viewer turns CC on or off.

## The shape of every Short

- Three beats, then the end card. Each beat is the real page in a browser card, a headline above it, Tuck in the
  top right corner and pills under it (no burned-in captions). The first beat opens on the opening chime;
  its line starts with the pain in a few words, then names taxtrace.
- The end card: Tuck cheering, the name, the tagline big (spoken, ending "with taxtrace!"), a headline, the chips
  (Free, Open source, On your computer) and the GitHub address, then the closing chime rings out to silence.
- An upbeat bed under it all, 9 dB down under the voice, a different one per Short (the spec's `music`: `upbeat`,
  slidecast's own 124 BPM bed, or beds.py's `arp`, `groove`, `rally`, `lift`, `drive`, `swing`, 120 to 126 BPM, each
  with its own key, chords, drum kit and seed, all on the white keys with a build every 8 bars, so the chimes (C), the
  same over every bed, fit them all). A test fails when two beds share
  one. The build fails on a clipped peak, a chime louder than the voice, an end cut mid-ring, sound and picture
  ending apart, a length outside 30 to 40 s, a first frame that is not the thumbnail, a file without its cover
  picture, or a bad .vtt (a cue over 2 lines or 42 letters a line, two cues up
  at once, or voice no cue covers).

- The thumbnail is also frame 0: it fills the picture for the first half second (the opening chime is already
  sounding; the voice still starts after it) and fades into the page (short_cover.py), and it is the mp4's attached
  cover picture, so QuickTime, Finder and any feed that previews frame 0 show the topic, never the page's first
  screen. The build checks frame 0 against the thumbnail and that the file carries one cover picture.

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
  - `{ open = "SELECTOR" }`: click it at once, no ring or cursor; `{ jump = "SELECTOR" }`: scroll it under the header
    at once. Together they open a card and move it out of the picture before the first frame shows it
  - `{ point = "SELECTOR" }`, `{ scroll = "SELECTOR" }`: glide the cursor onto it, scroll it under the header
  - `{ ring = "SELECTOR" }`: ring it in teal until the beat ends
  - `{ hold = 1.2 }`: rest; `{ wait = "JS expression" }`: wait until it is true
  - `{ choose = "folder" }` or `"files"`: the Import picker, given the household's incoming documents
  - `{ ask = "QUESTION" }`: the chat (Tuck's button is ringed and clicked if it is closed), types the question,
    sends it, waits for the canned reply (common.ASKED; add an entry there for a new question)
  Selectors are Playwright's: CSS plus `:has-text('...')`.
- `[ending]`: `tagline` (ends "... with taxtrace!"), `headline` (under it), `say` (an optional line before it).
- `[poster]`: `beat` and `at` (seconds into it) for the still beside the video.
- `music`: the bed (see above); give each Short its own.
- `[thumbnail]`: built from a capture of THE page the Short is about, never a generic one, in jobwatch's layout
  (the name small at the top left, a two-line left-aligned title, the page at its real size in a browser window
  showing `taxtrace.localhost:8766`, Tuck bottom left with a green promise pill and an accent pill) on taxtrace's
  teal; the bottom fifth stays empty. `page` (the tab to open: import, entry, home...) and `crop` (`[top, height]`
  of the page the window shows, height up to 800; end it between two rows, never mid-row) are required; `actions`
  are the same as a beat's (ring, scroll, choose, ask...) and set the page up first; `lines` (two short lines, the
  second in the gradient), `under` (the words of the green pill) and `pose`. The capture is kept as
  `NAME_thumbnail_page.png`: look at it to choose `crop`. Only the thumbnail again: `make-short thumbnail NAME`.
- `[youtube]`: `title` (at most 100 letters) and `description` (Markdown; the link on its own line).

Everything on screen is made up: invented people, employers (Initech, Globex, Umbrella), towns (Boulder, CO) and round
amounts. Never a real person, company or figure, and never anything from a real workspace.

## Checking one

After a build, look at stills at each beat (`ffmpeg -ss T -i NAME.mp4 -frames:v 1 OUT.png`) at phone size: the page's
text legible, nothing clipped, no burned-in text, and the end card's tagline on one or two clean lines. Look at the
thumbnail at phone size and at the small feed size too: the headline readable, the right page, Tuck clear of it.
`python scripts/videos/short_checks.py NAME.mp4` measures the length and sound again.

| File | What it holds |
|---|---|
| `short_spec.py` | Loads and checks a spec |
| `short_page.py` | Serves the made-up workspace on a free port and records the spec's actions |
| `short_art.py`, `short_art.css` | The background, overlay (headline, browser bar, Tuck, pills) and end card |
| `short_layers.py`, `short_layout.py` | Frames from the HTML, layered with the recording by ffmpeg; where everything sits |
| `short_sound.py`, `beds.py`, `chimes.py` | The spec's bed fitted to the Short, ducked under the voice, and the two chimes |
| `short_checks.py` | Length, .vtt and sound rules (tests/test_shorts.py) |
| `short_cover.py` | The thumbnail as the first half second and the attached cover picture of the mp4 |
| `short_capture.py`, `short_thumb.py` | The still of the feature's page, and the designed thumbnail drawn from it |
| `short_build.py`, `make-short` | The command |
