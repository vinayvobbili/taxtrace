# MCP server and agent skill

## MCP server and agent skill

`taxtrace-mcp` lets Claude Code, Claude Desktop or any MCP client (MCP, the Model Context Protocol, is the standard way an AI assistant calls tools) look at your workspace: what's in it, what
each document is, which forms read cleanly, and what's on your to-do list. It returns **masked text only**.

```bash
pipx install 'taxtrace[mcp]'      # or: pip install 'taxtrace[mcp]'
claude mcp add taxtrace -s user -e TAXTRACE_HOME=~/TaxData -- taxtrace-mcp
```

Without installing first, [uv](https://docs.astral.sh/uv/) can fetch and run it: `claude mcp add taxtrace -s user -e
TAXTRACE_HOME=~/TaxData -- uvx --with 'mcp>=2.2' taxtrace mcp`. `taxtrace mcp` runs the same server as
`taxtrace-mcp`. For Claude Desktop, add this to `claude_desktop_config.json` (use the full path of `taxtrace-mcp`
if `which taxtrace-mcp` isn't on the app's `PATH`, such as `~/.local/bin/taxtrace-mcp` for pipx):

```json
{
  "mcpServers": {
    "taxtrace": {
      "command": "taxtrace-mcp",
      "env": { "TAXTRACE_HOME": "/Users/you/TaxData" }
    }
  }
}
```

### The skill from Claude's plugin directory

In the Claude app's Code tab and Cowork, you can add the taxtrace skill in one click from
[Claude's plugin directory](https://claude.ai/customize/plugins/id/259c314f-00d0-43d8-9545-66733d658cc2%40anthropic-plugin-directory)
(needs a Claude sign-in). It is the skill only, with no server: for the tools, set up `taxtrace-mcp` on your computer as
above. A chat whose plugins run in the cloud can't reach your computer, so the tools aren't there.

### Codex, Gemini CLI, GitHub Copilot CLI and Antigravity

Each installs the skill and the server together, from this repository. The server is run by
[uv](https://docs.astral.sh/uv/), so install uv first; it reads `~/TaxData`.

```bash
# OpenAI Codex
codex plugin marketplace add vinayvobbili/taxtrace
codex plugin add taxtrace@taxtrace

# Gemini CLI
gemini extensions install https://github.com/vinayvobbili/taxtrace --ref main

# GitHub Copilot CLI
copilot plugin marketplace add vinayvobbili/taxtrace
copilot plugin install taxtrace@taxtrace

# Google Antigravity CLI
agy plugin install https://github.com/vinayvobbili/taxtrace
```

In Amazon Kiro, open the Powers panel, choose "Add Custom Power", then "Import power from a repository URL", and paste
`https://github.com/vinayvobbili/taxtrace/tree/main/kiro-power`.

For a workspace elsewhere, set `TAXTRACE_HOME` in a server named `taxtrace` in that tool's own MCP settings.
[Privacy](https://github.com/vinayvobbili/taxtrace/blob/main/docs/privacy.md) says what the assistant receives.

| Tool | What it gives |
| --- | --- |
| `get_status` | Counts: tax years, folders, documents, how many were read, what was saved from them, whether a to-do list exists |
| `list_documents` | Each document's id, folder and name (masked), kind, and whether it was read; filter to read or unread |
| `get_document_outline` | A document's pages by masked heading: which forms it holds, in order (a locked PDF is reported, not opened) |
| `get_form_checks` | Per Form 1042-S, 1098, 1098-T, 1099-DIV or 1099-INT, or K-1: checks passed of total, the ones that failed, the questions left |
| `get_handoff` | For a nonresident student: each W-2, 1042-S and 1099-INT item's Form 1040-NR line or Schedule OI entry, its form, box, document and page, treaty articles as pointers, and the mistakes to watch for; values masked. Prepares no return |
| `get_todo` | `todo.md` by due date: section, date, days left, group, and masked text, notes and sub-tasks |
| `get_moves` | The year's tax-saving moves in rank order: name, action, deadline, done flag; amounts and savings masked |
| `get_jobchange` | The year with a change of job against staying: leave and start dates, rollover deadline, paychecks left, quarters short; wages, withholding, 401(k), loan, tax and balance masked |
| `get_sales` | The year's stock sales: Schedule D and Form 8949 totals masked; wash-sale windows with real dates, open or lost for good, symbols and accounts masked |

Every tool is read-only. The masking is the one the chat uses for a cloud model and `taxtrace redact` writes:
digits become `#`, words outside the IRS's own vocabulary become `*`s, and names in `redact-terms.txt` go first.
No tool returns an amount, name, ID, account number or the workspace's path; dates, counts and pass/fail results
stay. A locked document is never opened and the Keychain is never asked, so a client can't cause a prompt or reach
a password. taxtrace reads your documents on your machine, as it always does; the client only gets what is left
after masking. A test builds a workspace full of made-up amounts and names and checks that none of them appear in
any tool's output.

[skills/taxtrace/SKILL.md](https://github.com/vinayvobbili/taxtrace/blob/main/skills/taxtrace/SKILL.md) is an agent skill that tells an assistant when and how to use
these tools, and that it only ever sees masked text. Copy the folder into `~/.claude/skills/`, or zip it to upload
to Claude Desktop (Settings, Capabilities, Skills): `cd skills && python -m zipfile -c taxtrace-skill.zip taxtrace`.
It's listed in the [MCP Registry](https://registry.modelcontextprotocol.io) as `io.github.vinayvobbili/taxtrace`
once released.
