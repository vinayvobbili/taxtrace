# Chat and the browser page

## Chat

```bash
pip install -e ".[chat]"         # Claude's SDK (in a checkout, `uv sync` installs it too)
taxtrace models                  # which models are ready, and why one isn't
taxtrace ui                      # opens http://taxtrace.localhost:8766/
```

The page lists your workspace by folder, brings documents in (see [Import](#import)) and has a chat for tax rules, forms and what a document is for.
It answers with the first model in `--models` (default `local`: this Mac only; `claude,agy,local` tries the cloud first, and the Settings tab can switch to it) that can, and moves on to the
next when one can't (no key, quota used up, not installed):

- `claude`: Anthropic's API, with `ANTHROPIC_API_KEY` or a Keychain item holding the key (`--keychain`,
  default `anthropic`).
- `agy`: Google's [Antigravity CLI](https://antigravity.google/docs/cli), on its subscription, run in an
  empty folder, sandboxed, with commands, files, the web and MCP denied for that call, whatever your own agy
  settings allow (they aren't changed). `python scripts/agy_isolation.py` checks this with a made-up code word.
- `gemini`: the same agy call, with the same lockdown, on a Gemini model: a fallback for when agy's Claude quota
  is used up (`--models claude,agy,gemini,local`). Not in the default order.
- `local`: an AI model running on your Mac (MLX is Apple's software for that), served on this computer only.

Claude and agy only ever see masked text. Every message, and the list of your documents, goes through the
same masking as `taxtrace redact` first: digits become `#`, and words outside the IRS's own vocabulary
become `*`s. A question with an amount in it, or a name from `redact-terms.txt`, isn't sent to them at all:
the model on your Mac answers it, and the page says why. Under each question a cloud model answered, the
page shows exactly what it was sent. The chat reads only the document list, what you type and, for the questions
below, the entry sheet's labels and pages: it can't open a document, change a file or file anything.

### Where a figure comes from

Ask where a number comes from, or which document or page shows it ("where does my mortgage interest come from?",
"which page has my box 1 wages?", "which document shows my interest income?"), and taxtrace answers it itself, from
what it already traced: each row of the year's entry sheet names the reading's document and page, and a student's 1042-S
lines on the hand-off sheet do too. The question is matched to those rows by the form and box it names and by the rows'
own words; no model reads a page. Under the answer, the page shows what it found, for example

    Entry sheet: mortgage interest received from payer(s)/borrower(s) (Form 1098 box 1), from 2026/2026 1098 Globex Bank.pdf, page 1

with a button that opens that document at that page in a new tab (a PDF at its page, a picture as it is; other files
open from their folder).

- It covers every entry-sheet row read off a document: the W-2s, 1099-INTs and 1099-DIVs, 1098s, 1098-Ts, K-1s and the
  rest, plus a 1042-S's lines. A row worked out by a command (the AGI check, estimated payments, the moves) has no
  document behind it, so it isn't cited; a row whose reading kept no page (a pay stub's projection) names the document
  and says the page isn't recorded.
- A question that matches no row gets no page: the answer says so plainly and never guesses one. So does a workspace
  where nothing has been read yet (`taxtrace w2`, `1098`, `1099` and the other readers trace each value to its page).
- The model only phrases the answer. It gets each matched field's label, its form and box, the document's name as the
  document list gives it to that model (masked for Claude and agy) and the page, never the amount. If no model can
  answer, taxtrace replies with the traced fields itself.
- The year is the latest with readings, or the one the question names. The document is opened from the workspace, on
  this computer, with the page's token. Only a document a chat answer cited while this `taxtrace ui` runs opens, and
  only a PDF or a picture that really is one, inside the workspace: a symlink, a hidden file or anything else is
  refused (after a restart, ask again to open it). An error names no file, on the page or in the log.
- A question with a box number in it ("which page has my box 1 wages?") counts as one with your values in it, like any
  question with a number the masking hides: it goes only to the model on this Mac, even with a cloud order on. That keeps the privacy default;
  ask without the number ("which page has my wages?") to let the cloud order answer it masked.

### Amounts mode (opt-in)

Masked text keeps your data safe but makes for vaguer answers. `--privacy amounts` (on `ui`, `models` and
`service install`) lets your **amounts** through to Claude and agy, and keeps every **identifier** masked:

- Sent as they are: money taxtrace positively recognises (`$12,480`, `$1,234.56`, `-$500`, `($2,000.00)`,
  `12,480.00`, `523.40`, `$85k`), rates (`22%`), tax years, and dates from recent years that aren't near a word
  like *born*, *birth*, *DOB* or *age* (`04/15/2026`, `2026-04-15`).
- Still masked: everything else with a digit. That's an allowlist, so an SSN or ITIN in any spacing
  (`123-45-6789`, `123 45 6789`, `123456789`), an EIN, account, routing, policy, claim or loan numbers, a card,
  a phone, a ZIP code, birth dates, and a figure glued to any of them (`4417$1,200`) or right after a word like
  *account*, *policy no.* or *loan* stays `#`. A 9-digit "amount" stays masked too. Names, streets, towns, emails,
  payers and the words in `redact-terms.txt` stay `*`, as do month names (April, May and June are names too).
- The document list stays fully masked: a file name can carry an account number.
- Added to each question: what taxtrace already worked out and saved, through the same masking: the open to-dos,
  the year's tax-saving moves, the job-change comparison and the stock-sales summary (the views the MCP server
  gives, with amounts kept). No document's text is sent, to any model: the local one doesn't get it either, and
  OCR'd text with names the vocabulary doesn't know can't be masked reliably enough to send.
- A question that still holds an identifier (a number that isn't money, or a listed name) goes only to the
  model on your Mac, as in the default mode.

The page says which mode is on, in the header and under "Who answers the chat". Without the option nothing
changes: the default is fully masked.

## Screens

The page has a tab for each screen, in the header (and at `#import` and so on in the address): **Overview** (the
workspace by folder, the to-do list, the year's moves and the chat), **Import** and **Entry sheet**. Standard, Wide
and Full set how much of a wide monitor the page uses, and the ◐ button picks light, dark or the computer's setting;
both are kept in the browser.

### Import

Pick files, pick a folder, or drop files, folders or a preparer's zip on the box. The page uploads each one to the
server on your computer (`/api/import`, with the page's token: nothing goes anywhere else) and shows what taxtrace
makes of it, a card per file:

- **Recognised**: the form (W-2, 1099-INT, K-1, 1098, a filed return...), the tax year and where it goes.
- **Check it**: it would be filed, but its name doesn't say which form it is, or has no year, so it waits in
  `unsorted/`. Choosing the tax year above the cards (the folder's name or the file's own gives it otherwise) moves
  everything that isn't a filed return into that year.
- **Skipped**: nothing copied, and the card says why: an identity document, a copy already imported (same bytes), a web
  page saved as .pdf.

Nothing is filed until you press **File them**. It files exactly as `taxtrace import` does, with the same folders, the
same skips and a line in `imports.jsonl` for each file. The form and the year come from the file's name and the folder
it sat in (nothing is opened); the owner is a name from `redact-terms.txt` found in the file's name. An upload is
staged in a temporary folder for the moment it takes, and the workspace stays outside any git repository.

### Entry sheet

The year's `taxtrace entry` sheet as tables, one card per section (the wages on a W-2, a 1099's boxes, a K-1, the
rental, deductions, payments and the checks the filing site should come to). Each row has its value, a status and the
document it came from:

- **Ready**: read off a final form, or worked out from them.
- **Estimate**: it can still change (the year isn't over, a statement is missing, or a pay stub stands in for the W-2).
- **Missing**: nothing has been read for it yet; the row names the command that fills it.

The numbers on top count each status and the forms still to come (what came last year and hasn't yet, and what
`--expect` added); the year picker covers every year with documents or saved results, and *Estimates and missing*
hides the rows that are ready. Under a section that isn't finished, and under each form still to come, the page
links the items of your `todo.md` that mention it (by its form or its names: Initech, 1099, wages), and opens the
to-do list at that item; with none, it links to the list. Questions the other commands left open and what you type
yourself (names, Social Security numbers, bank numbers) are never on it.

The screen only reads what the other commands saved: it opens no document and writes no file. Run
`taxtrace entry --year 2026` after documents are read to write the sheet to `<workspace>/entry/2026.txt`, and `--expect`
to add a form to wait for; the page shows the same sheet. It shows the amounts, on this computer only, as `moves` does.

### Always on (macOS)

An installed app (the page added to your Dock from the browser) only works while the server is running.
To start it at login and restart it if it stops:

```bash
taxtrace service install     # same --port, --models, --keychain and --privacy as `ui`
taxtrace service status      # running or not, the address, what cloud models see, the log
taxtrace service uninstall
```

Run `install` from the shell where `TAXTRACE_HOME` is set: a login item doesn't read your shell profile,
so install writes that workspace path, and a `PATH` that finds `agy` and Homebrew's `ocrmypdf`, into
`~/Library/LaunchAgents/io.github.taxtrace.ui.plist`. No key or password goes in it; Claude's key is still
read from the Keychain. The log is `~/Library/Logs/taxtrace-ui.log`.

To install the page as an app, open http://taxtrace.localhost:8766/ in Chrome and click the install icon at
the right of the address bar (or ⋮ → Cast, save and share → Install page as app). It gets its own window and
Dock icon. `python scripts/make_icons.py` rebuilds the app's PNG icons after an SVG changes.

### A view-only page

`--view` serves a second, read-only page of chosen tabs (`budget`, `insights`), for someone who should see them
and nothing else:

```bash
taxtrace ui --view budget,insights --port 8767
taxtrace service install --view budget,insights --port 8767   # its own login item, beside the full page's
taxtrace service status --view budget,insights
```

The server refuses everything but the page, its icons and the reads those tabs make: no to-dos, documents, entry
sheet, settings, import or chat, and no change of any kind. A route added later is refused until it is listed in
`taxtrace/share.py`. Its replies leave out folder paths and the names of the files read. It listens on 127.0.0.1
only, like the full page; anyone reaching it from another computer does so through a tunnel you set up. Its login
item is `io.github.taxtrace.ui.view-budget-insights`, with its own log, so the full page's stays as it is.
