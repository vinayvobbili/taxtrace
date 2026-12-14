---
name: taxtrace
description: Look over a person's US tax return preparation from your agent with the taxtrace MCP server. It shows what is in their tax workspace (documents by tax year), which Form 1098, 1099-DIV, 1099-INT and K-1 readings passed their checks, what is still a question, their money and tax to-do list by due date, the year's tax-saving moves in rank order with deadlines, the year with a job change against the year without one, and their stock sales with wash-sale windows. Everything comes back masked (digits and words that could identify someone are hidden), so amounts and account numbers don't reach you. Use when the user asks what is left to do on their taxes, which documents are in or read, whether their forms read cleanly, what is due soon, which tax-saving moves to make, how a job change affects their taxes, or which wash-sale windows are still open.
---

# taxtrace

taxtrace is an open-source tool (MIT) that prepares a US federal and state return from the user's own
documents, on their own computer, with every number traced to the page it came from. It files nothing. Its MCP
server lets you see the state of the user's workspace without seeing their data.

## What you can and can't see

The tools return **masked text only**. A `#` is a digit and a run of `*` a word that could identify someone (a
name, a street, a town); words from the IRS's own publications stay readable, and so do dates, years, counts and
pass/fail results. Amounts, IDs and account numbers are masked, and no tool returns the workspace's path. A name
that is also one of the IRS's words can stay readable: don't repeat it as a finding.

taxtrace's own reading of the documents (PDFs, OCR, passwords from the Keychain) runs on the user's computer, and
the server only returns what is left after masking. It opens no locked document and never asks the Keychain, so
you can't trigger a password prompt. Don't guess what was masked. If a question needs the real values, say so:
the user can open taxtrace's own page or ask the model that runs on their Mac.

## Setup (once)

The Codex, Gemini CLI and GitHub Copilot CLI installs declare the server themselves and only need uv on the
computer. Otherwise, if the `taxtrace` tools aren't available, set it up:

```
pipx install 'taxtrace[mcp]'      # or: pip install 'taxtrace[mcp]'
claude mcp add taxtrace -s user -e TAXTRACE_HOME=~/TaxData -- taxtrace-mcp
```

`TAXTRACE_HOME` is the workspace folder (default `~/TaxData`), outside any git repository. Without installing
first: `claude mcp add taxtrace -s user -e TAXTRACE_HOME=~/TaxData -- uvx --with 'mcp>=2.2' taxtrace mcp`.

Claude Desktop: add the server to `claude_desktop_config.json` (use the full path of `taxtrace-mcp`, such as
`~/.local/bin/taxtrace-mcp` for pipx, if the app can't find it), then restart the app:

```
{
  "mcpServers": {
    "taxtrace": {
      "command": "taxtrace-mcp",
      "env": { "TAXTRACE_HOME": "/Users/you/TaxData" }
    }
  }
}
```

To use this as a skill in Claude Desktop, zip the folder (`cd skills && python -m zipfile -c taxtrace-skill.zip
taxtrace`) and upload it under Settings, Capabilities, Skills. The MCP server above is what gives it its tools.

Commands the user can run for what the tools mask: `taxtrace ui` (the page, at http://taxtrace.localhost:8766/),
`taxtrace import`, `taxtrace moves --show`, `taxtrace jobchange` and `taxtrace sales`.

## The workflow

1. **Start with `get_status`.** It counts the tax years, folders and documents, how many were read, and whether a
   to-do list exists. A workspace that doesn't exist yet means the user hasn't imported anything.
2. **See the documents.** `list_documents` gives each one an id, with its folder and name masked, and whether
   taxtrace has read it; `only: "unread"` lists what is still to read. Ids change when documents are added, so
   list again after an import.
3. **See what a document holds.** `get_document_outline` lists a document's pages by masked heading, so you can
   tell which forms and worksheets it has. A locked PDF is reported as locked: the user reads it with
   `taxtrace`, which uses a password from their Keychain.
4. **Check the forms.** `get_form_checks` with `1098`, `1099` or `k1` says per form how many checks passed, which
   failed and what questions it leaves (box names and masked quotes). A failed check means a value to look at by
   hand, not that the return is wrong. Pass `id` to read one document; without it every PDF is read, which can
   take a while.
5. **See what is due.** `get_todo` lists the open items soonest first with real due dates and masked wording;
   `days` limits it to the overdue and the next N days. Summarize by group (overdue, today, week, later,
   undated) and say plainly that item wording is masked.
6. **See the tax-saving moves.** `get_moves` gives the year's moves in the order taxtrace's moves command ranked
   them, with real deadlines; the dollar amounts are masked, so say the order and dates, and that the person's own
   page or moves command has the figures.
7. **Compare a job change.** `get_jobchange` gives what taxtrace's job change command saved: the leave and start
   dates, the rollover deadline, paychecks left and the quarters short are real; every amount is masked. Say which
   dates matter and that the person's own run of that command has the figures.
8. **See the stock sales.** `get_sales` gives what taxtrace's sales command saved: the wash-sale windows with real
   dates (which are open, which lost for good), the amounts, symbols and accounts masked. Say what to avoid buying
   until when, by date only, and that the figures are in the person's own sales command.

## Rules

- **Read-only.** Every tool only reads. You can't tick a to-do, import a document or file anything; the user does
  that in taxtrace. taxtrace never files a return.
- **Never try to unmask.** Don't ask the user to paste amounts or names to "fill in" the masked text, and don't
  guess a masked word from its length. Tell them what you need to know and where to look.
- **A judgment call is theirs.** An election, a repair or an improvement, which year something belongs to: lay out
  the options and what each needs, and leave the choice to them.
- **Name the rule.** For a tax rule, name the form, line, schedule or IRS publication and the tax year, and say
  what facts it turns on.
