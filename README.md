# taxtrace

<!-- mcp-name: io.github.vinayvobbili/taxtrace -->

**Prepare a US federal and state return from your own documents, on your own machine, with every number traced to the page it came from.**

[![Watch the demo](https://raw.githubusercontent.com/vinayvobbili/taxtrace/main/site/taxtrace-demo.jpg)](https://vinayvobbili.github.io/taxtrace/)

[▶ Watch the 3-minute demo](https://vinayvobbili.github.io/taxtrace/)

taxtrace does not file anything. You point it at a folder of your documents (W-2s, 1099s, 1098 mortgage statements, partnership K-1s, property manager statements, foreign bank statements, last year's return). It reads them and writes an entry sheet to type into consumer tax software, an FBAR (foreign bank account report) account list, and a list of questions for you: anything it could not settle from the documents alone.

Three rules hold everywhere:

1. **Nothing is guessed.** Every value carries the file, the page and the exact text it was read from, and a check rejects a value whose text is not on that page.
2. **Your documents never leave your machine.** Reading them is plain code and text recognition, not an AI model; the only model that sees your real values is a local one on your Mac (Apple's MLX, for example). The optional chat answers on your Mac only until you turn a cloud order on in the Settings tab; a cloud model then only ever sees masked text: digits become `#`, and words outside the IRS's own vocabulary become `*`. An opt-in amounts mode (`--privacy amounts`) lets amounts through for better answers while SSNs, account numbers, birth dates and names stay masked.
3. **Nothing is decided silently.** A receipt that could be a repair or an improvement, a missing 1099, a rate choice: each is a question with the evidence next to it.

## What the demo shows

The three-minute demo uses made-up documents only: it opens taxtrace in the browser on a household's workspace (the to-do list, the tax-saving moves), imports a second batch of documents on the Import screen, shows the Entry sheet screen with each value's document and page, then the chat answering on the Mac, the Settings tab where a cloud order can be turned on, what a cloud model is then sent, a question with an amount in it staying on the Mac, the Budget and the Insights charts. Every video is filmed in the page, never in a terminal. Every value arrives with its source and a status: ready, estimate or missing. Illustrative output for an invented Initech employee in Boulder, CO, with round figures:

| Entry sheet line | Value | Status | Read from |
|---|---|---|---|
| Wages (W-2 box 1) | 120,000 | ready | `2026 W-2 Initech.pdf`, p1 |
| Federal tax withheld (box 2) | 20,000 | ready | `2026 W-2 Initech.pdf`, p1 |
| Mortgage interest (1098 box 1) | 9,000 | ready | `2026 1098 Globex Bank.pdf`, p1 |
| Dividends (1099-DIV box 1a) | 1,500 | estimate | `2026 Umbrella Brokerage 1099.pdf`, p3, year not over |
| Estimated tax payments | | missing | run `taxtrace estimates` |

The real sheet is a plain text file, `entry/<year>.txt`, with one such row per line. The terminal shows counts and pass/fail results, never amounts.

## How well does it work

More than 1,000 tests (`pytest`), all run by CI on Python 3.11, 3.13 and 3.14; the push check runs a smoke subset (`pytest -m smoke`), and `serial heavy -- scripts/check --full` runs everything locally. Every fixture is invented, and a test builds a workspace full of made-up amounts and names and checks that none of them appear in any MCP tool's output. This is not a measured accuracy rate against real returns. A filed return, when you have one, is the cross-check: `agi`, `tax` and `d400` compare each line with it and say which way and roughly how far it differs.

## Install

taxtrace needs Python 3.11 or newer. [uv](https://docs.astral.sh/uv/getting-started/installation/) brings its own Python, so install uv first, then taxtrace:

```
curl -LsSf https://astral.sh/uv/install.sh | sh      # installs uv (or: brew install uv)
uv tool install taxtrace
```

Already have Python? `pipx install taxtrace` works too. Extras: `taxtrace[chat]` (cloud chat), `taxtrace[mcp]` (MCP server).

To use it from an AI assistant (Claude, Codex, Gemini CLI or GitHub Copilot CLI), see [MCP server and agent skill](https://github.com/vinayvobbili/taxtrace/blob/main/docs/mcp.md).

**One click** (the Claude app's Code tab and Cowork): the taxtrace skill is listed in [Claude's plugin directory](https://claude.ai/customize/plugins/id/259c314f-00d0-43d8-9545-66733d658cc2%40anthropic-plugin-directory). Sign in to Claude and add it from there. It is the skill only and runs nothing by itself: for Claude to look at your folder, also install `taxtrace[mcp]` on your computer and [add its MCP server to Claude](https://github.com/vinayvobbili/taxtrace/blob/main/docs/mcp.md).

## Use

```
taxtrace import ~/Downloads/portal-export.zip   # sort a preparer's export into ~/TaxData by tax year
taxtrace prior                                  # carryforwards from last year's filed return
taxtrace k1 2026                                # every K-1 in the 2026 folder
taxtrace w2 "2026 W-2 Initech.pdf"              # a W-2, every box
taxtrace entry --year 2026                      # the entry sheet, plus what is still to come
taxtrace 1098t 2026                             # every Form 1098-T tuition statement in the 2026 folder
taxtrace 1042s                                  # read a nonresident student's Forms 1042-S
taxtrace residency --year 2026 --days 300,280,120   # which return fits an international student (also a tab)
taxtrace 8843 fields                            # Form 8843 for international students (the tab fills it in)
taxtrace handoff 2026                           # where a nonresident's W-2, 1042-S and 1099-INT amounts go on the 1040-NR
taxtrace agi --year 2026                        # adjusted gross income, against the filed return if any
taxtrace ui                                     # the workspace and a chat in the browser
taxtrace budget status                          # the household budget against what was spent (Budget tab too)
taxtrace budget basis Groceries                 # how a line's budget was set, and the past payments behind it
taxtrace budget check                           # where a spreadsheet's copy of the budget disagrees with the budget file
taxtrace --help                                 # every command
```

Start by putting your documents in a workspace folder, one subfolder per tax year (`~/TaxData/2026`, or under `$TAXTRACE_HOME`): `import` does that for a preparer's export, or copy the files in yourself. taxtrace refuses to place the workspace inside a git repository.

The page has a guide, Tuck: a squirrel in an accountant's green eyeshade. A small Tuck sits beside each screen's headline, in a pose for that screen (reading on the Overview, carrying a folder on Import, ticking a clipboard on the Entry sheet, holding a coin on Budget), in his own space so he never covers a figure or a table. He turns up in empty states and when a to-do is ticked off, and while a screen loads: skeleton cards show its layout at once, and past a second a panel floats over them with Tuck perched on its top edge, a rotating tax tip, money tip or joke (a new one every 10 seconds), a progress bar and the seconds against the last load's time. Click him for a trick and a line in a speech bubble: he plays with his prop (a magnifier, a calculator, a long receipt, a notepad), hops, spins or tosses acorns, and quick clicks make him giggle, then dizzy, then grumpy. He reacts to the page too: a hop when an import is filed, coins for a refund on Insights, a think over a bill, a shiver at an error. Left alone he glances about, takes up another prop now and then and, after a few quiet minutes, dozes off until the mouse moves. His bubble goes where it covers no figure. Setting `taxtrace-tuck-motion` to `calm` in the browser's storage keeps him still (faces and lines only). The squirrel button in the header hides him, and the browser remembers it; he stays still with reduced motion, and never prints.

A first run opens a **Welcome tour**: seven skippable steps (what taxtrace does, who it is for, your folder, import, what it found, the entry sheet, privacy) that resume where you left them and reopen from Settings.

## For international students

On a student visa (F-1, J-1, M-1 or Q-1)? The page has a **Residency check** tab (which federal return fits, counted line by line), a **Form 8843** tab (fills the IRS's own form to print, sign and mail; international students only, not for US citizens or green card holders), a **Form 1098-T** reader, a **Form 1042-S** reader and a **nonresident hand-off sheet** on the Entry sheet tab that maps your W-2, 1042-S and 1099-INT amounts to Form 1040-NR lines and flags the common mistakes, to take into Sprintax, GLACIER Tax Prep, a campus VITA site or TaxAct. taxtrace does not prepare a nonresident return (Form 1040-NR) or a nonresident state return, picks no treaty benefit and files nothing. The 1042-S reader is tested on a synthetic layout drawn from the IRS form. See [Forms](https://github.com/vinayvobbili/taxtrace/blob/main/docs/forms.md#for-international-students).

## Insights

The Insights tab of `taxtrace ui` draws charts across your filed years: where the money went (a Sankey), a year-by-year race, a waterfall from income to tax, the bracket stack, a rental scorecard and the year's tax-saving moves. They are built from what taxtrace already saved, drawn on the page and kept on your computer. `taxtrace insights` lists which years have a whole return (filed, or built and projected) and why a year or a chart is missing; it prints years and plain words, never amounts. The demo household (invented figures) has five filed years, so the tab is full from the first run.

## Limits

- Not tax advice, and not a filing tool: you type the entry sheet into your own tax software, and a preparer should review the result.
- Federal tax tables are built in for 2025 and 2026, for single and joint returns. The alternative minimum tax and Form 8995-A (the long form of the business-income deduction) are not worked out, and the output says so.
- The only state return is North Carolina's Form D-400, for full-year residents only. Nonresident returns (Form 1040-NR and state) are not prepared.
- Readers are written for the layouts seen so far: printouts from Drake (a tax preparer's software), common broker and lender forms, and some Indian bank statements. An unfamiliar layout becomes a question, not a guess.
- The budget reads CSV exports and pipe-separated lists you download yourself: no bank login, no aggregator.
- macOS is the best-supported system: the Keychain password handling (for locked PDFs), the always-on service and local MLX models are macOS only.
- Local-only: nothing is sent anywhere unless you turn on the chat's cloud models, and those see masked text (or, in the opt-in amounts mode, amounts with every identifier masked: see [Chat](https://github.com/vinayvobbili/taxtrace/blob/main/docs/chat.md#amounts-mode-opt-in)). The only other outside lookup is public exchange rates for foreign amounts (a currency and a date, nothing about you). The MCP server (the way an AI assistant such as Claude calls taxtrace's tools) returns masked text only and is read-only.

## Documentation

Everything else is in [docs](https://github.com/vinayvobbili/taxtrace/blob/main/docs/README.md), one page per topic:

- [Commands](https://github.com/vinayvobbili/taxtrace/blob/main/docs/commands.md): every command in one line each
- [Install, workspace and documents](https://github.com/vinayvobbili/taxtrace/blob/main/docs/workspace.md): import, OCR, locked PDFs, the Keychain
- [Forms](https://github.com/vinayvobbili/taxtrace/blob/main/docs/forms.md), [K-1s](https://github.com/vinayvobbili/taxtrace/blob/main/docs/k1.md), [carryforwards](https://github.com/vinayvobbili/taxtrace/blob/main/docs/carryforwards.md) and [passive activities](https://github.com/vinayvobbili/taxtrace/blob/main/docs/passive.md)
- [Planning](https://github.com/vinayvobbili/taxtrace/blob/main/docs/planning.md): estimated tax, IRAs, a job change, stock sales
- [The return](https://github.com/vinayvobbili/taxtrace/blob/main/docs/return.md): entry sheet, AGI, total tax, North Carolina
- [Foreign side](https://github.com/vinayvobbili/taxtrace/blob/main/docs/foreign.md): India's return, bank statements, FBAR, Form 1116
- [Budget](https://github.com/vinayvobbili/taxtrace/blob/main/docs/budget.md): a household budget against your bank and card exports, and the Budget tab
- [Chat](https://github.com/vinayvobbili/taxtrace/blob/main/docs/chat.md) and the [MCP server and agent skill](https://github.com/vinayvobbili/taxtrace/blob/main/docs/mcp.md): masked, read-only views of your workspace for Claude or another AI assistant (MCP is the protocol they use to call tools)
- [Development](https://github.com/vinayvobbili/taxtrace/blob/main/docs/development.md)

Also: [PyPI](https://pypi.org/project/taxtrace/), [issues](https://github.com/vinayvobbili/taxtrace/issues).

## Support and listings

If taxtrace helps with your return, a ⭐ on GitHub is how I know: taxtrace has no usage tracking, so stars are the only count of who uses it. If it saved you a preparer's fee, a [$1 coffee](https://ko-fi.com/vinayvobbili) says so too.

[![vinayvobbili/taxtrace MCP server](https://glama.ai/mcp/servers/vinayvobbili/taxtrace/badges/score.svg)](https://glama.ai/mcp/servers/vinayvobbili/taxtrace)
[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-vinayvobbili-taxtrace-4cc4bf8b/badge.svg)](https://tensorblock.co/mcp/servers/github-vinayvobbili-taxtrace-4cc4bf8b)
[![Listed on mcpservers.org](https://mcpservers.org/badge.svg)](https://mcpservers.org/servers/vinayvobbili/taxtrace)

MIT licensed.
