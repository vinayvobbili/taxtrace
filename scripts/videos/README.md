# Rebuild the videos

The three-minute tour (`site/taxtrace-demo.mp4`) and the four tutorials (`site/tutorials/taxtrace-0N-*.mp4`) are screen
recordings of the real `taxtrace ui` on a made-up household (an invented Initech employee in Boulder, CO, with round
figures; Globex Bank, Umbrella Brokerage): nothing reads your own `~/TaxData`, reaches the internet or calls a model.
Every scene is filmed in the page, with a visible cursor, a ripple on every click and nothing cut off at the frame's
edges. Never in a terminal: a step the page has no screen for is dropped, not faked.

## What the videos show

| Video | Screen it films |
|---|---|
| `taxtrace-demo` (3 min) | Overview (status, to-do list, moves), Import (files chosen with the file picker, then filed), Entry sheet (values and their sources, then estimates and missing), the chat answering on this computer, the Settings tab's cloud order, the "what was sent" panel, an amount staying on the computer, the Budget on its demo data, Insights; then the two ways to install |
| `taxtrace-01-import` | Import: choose files, what the page recognises (form, year, owner), what it skips, filing them, the folders on the Overview |
| `taxtrace-02-entry-sheet` | Entry sheet: the counts, each value with its document and page, estimates and missing, what is still to come |
| `taxtrace-03-todo-and-moves` | Overview: the status tiles, the to-do list (one item ticked off), the year's moves |
| `taxtrace-04-ask-the-chat` | The chat answering on this computer (the default), the Settings tab's cloud order, what Claude is then sent (names and towns as stars), an amount staying on the computer and the offer to ask Claude with it masked |

The first set had six tutorials. Three have no screen in the page and were dropped or merged: a document's layout
(`outline` and `redact`: the masking is shown in the chat's "what was sent" panel), the form readings box by box (each
value's document and page is on the Entry sheet), and the MCP tools (a Claude Code connection, not a screen).

```
source .venv/bin/activate            # taxtrace's environment: uv pip install -e ".[dev,mcp,video]" playwright
python -m playwright install chromium
scripts/videos/make-videos --dry     # a screenshot after each action, to check framing (cheap, no video)
python scripts/videos/review_before.py taxtrace-demo   # before rendering: each segment's pictures beside its words
scripts/videos/make-videos           # record and render every video (Kokoro narration; needs Apple Silicon)
python scripts/videos/review.py scripts/videos/out/taxtrace-demo/taxtrace-demo.mp4 /tmp/review   # after: stills at each cut
python scripts/videos/narration_check.py --heard   # what Whisper heard of each line (an acronym said wrongly)
python scripts/videos/cards.py /tmp/cards taxtrace-01-import   # one video's cards as pictures
scripts/videos/make-videos taxtrace-demo taxtrace-04-ask-the-chat    # just those
python scripts/videos/publish.py     # re-encode them into site/, with captions, narration, posters and og.jpg
python scripts/videos/demo.py        # just the household: print what the real commands say about it
python scripts/videos/mascot_shots.py OUT   # screenshots of Tuck: the loading panel (its load held) and each headline
```

`demo.held()` keeps the served page's loads (the Overview, Entry sheet and Budget) waiting until its event is set, so
a scene or a screenshot can show the loading panel; `taxtrace ui` itself never waits.

Output goes to `scripts/videos/out/NAME/` (git ignores it): `clips/`, `NAME.mp4`, its poster, `NAME.vtt` and `NAME.txt`;
`out/review-with-subtitles/NAME.mp4` is the same video with its captions on, to watch while reviewing. Music: an upbeat
bed ducked under the voice, an opening chime and a closing one. `music.py` finds them in `out/music` or
`~/.cache/taxtrace-videos/music` and composes them there (`slidecast compose --style upbeat`) when missing; a video
never renders silent unless `--no-music` says so, and the build fails when its first seconds are.

| File | What it holds |
|---|---|
| `demo.py` | The household: documents drawn with real print positions, imported, read and summed up by the real commands, and a second batch for the Import screen's file picker; `held()`, which keeps the page's loads waiting |
| `mascot_shots.py` | Screenshots of Tuck on the household: the loading panel in light, dark and narrow, and each screen's headline |
| `stories.py` | The tour, every scene's narration and mouse actions (`Scene`), and the page helpers |
| `tutorials.py` | The four tutorials |
| `cards.py` | The title card, the warm opening with its pictures, the turn ("Meet taxtrace") and the closing card (the next video; on the tour, the two ways to install), with Tuck drawn by the page's own code |
| `pictures.py` | The opening's drawn pictures: original SVGs on made-up data |
| `backdrops.py`, `backdrop_sheet.py` | The backdrop behind every card and the browser window (its colours, shapes and slow motion; `build.py --backdrop NAME` or `backdrops.DEFAULT`), and one picture comparing them on the same card |
| `frame.py` | Lays each clip into a drawn browser window showing `taxtrace.localhost:8766` |
| `music.py` | Finds or composes the music; checks a video's opening is not silent |
| `common.py` | `Scene` and `Video`, the narration timing, the served page, the pretend models |
| `build.py` | Records the scenes, assembles the reel, renders it, writes its captions and narration, checks the narration |
| `narration_check.py` | Fails a render whose audio is not its script (lengths, and local Whisper through `media-text`) |
| `review_before.py`, `review.py` | The first-time viewer's sheets: before rendering (cards and dry-run shots beside each line), and after (a still at every cut beside the captions) |
| `captions.py` | `NAME.vtt` from the narration and the rendered segments' lengths, and `NAME.txt`, the narration as paragraphs; run alone it captions videos already rendered, with no re-render |
| `publish.py` | Copies the finished files into `site/`: H.264 with the moov atom first, the posters and the link preview (made by `posters.py`) |
| `posters.py` | Designed thumbnails (`site/*.jpg`) and the link preview `og.jpg`; `python scripts/videos/posters.py` regenerates them alone (`--no-og`: the thumbnails only) |
| `short_*.py`, `chimes.py`, `make-short` | The YouTube Shorts (1080 x 1920, 30 to 40 s): one spec per feature in `shorts/`, rendered to `~/work/taxtrace-shorts/NAME/`; `shorts/README.md` says how to add one |
| `thumbs.py` | A thumbnail's layout and art: Tuck and the name on top, two large lines, a drawing, a centred play button and the length, clear of the browser's video controls |

The story: the title card with Tuck waving under the opening chime, a warm opening that draws the problem once (at most
three pictures, each landing as its words are said), the turn ("Meet taxtrace. Every number, traced to its page."), the
walkthrough inside a browser window, and a closing card with the next step. The story never goes back to the problem.
Each clip is held as long as its narration; a control is ringed in teal just before it is pressed. The page is filmed
at 1280 x 720 and scaled 1.5 times, so its text reads in the frame. slidecast's `Recorder` moves the cursor and fails a
scene when a sticky or fixed element is sliced by the frame's edge. Short words are said in full or explained the first
time ("an online model like Claude"); "API" is never said (the voice reads it "AP, I").

What is real and what is pretend: the workspace and its documents are built with the real `import`, `w2`, `1098`,
`moves` and `entry` commands (the setup, never filmed); the page is the real `taxtrace ui`, with the real import,
entry sheet, masking, routing and "what was sent" panel. The file dialog is the browser's, so the recording chooses the
files in it by script, the way a person would pick them (a drop can't be scripted, so it isn't filmed). A scene that
needs the page in a state (files already chosen) sets it up and calls `rec.begin()`: the clip starts there. The
models' answers are canned (nothing calls a model), and the page shows the workspace as `~/TaxData`. The 2025 and 2026
tax years, the to-do dates and the moves follow the day the videos are made.

The page's "Read the narration" and the README's lead-in repeat the tour's narration (`site/taxtrace-demo.txt`); a test
checks they match. Keep figures invented: never a real name, employer, town or amount.
