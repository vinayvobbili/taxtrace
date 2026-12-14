# Development

## Development

```bash
git config core.hooksPath .githooks   # once: every push first runs scripts/check
scripts/check                         # budget guards, ruff, the smoke tests on Python 3.13, the privacy audit
serial heavy -- scripts/check --full  # the whole suite, as CI runs it (3.11, 3.13 and 3.14 there)
python scripts/build_vocab.py         # rebuild the redaction vocabulary from IRS publications
```

Tests: a push runs the smoke subset only, and CI runs everything. While you work, run the test files for the area
you changed plus `pytest -m smoke`. `tests/conftest.py` has the `SMOKE` dict (a file or node id and the reason it is
there): a test belongs in it only when a mistake in what it guards costs money or data (a masked value that prints, a
form read that passes unchecked, a private file that leaves the workspace) or breaks a contract with the outside (the
MCP tools, the page's API, the import), and it is quick. The subset stays under two minutes. A whole-suite run goes
through `serial heavy --` (toolbelt's lock, so parallel runs take turns); the `pre-push` lock name is for the hook
alone.

Write a test for a bug that reached you, logic where a mistake costs money or data, a contract with the outside
world, and to check your own work while building. Skip tests for wording, CSS, colours, pixel positions, item counts,
source layout, a fake's own behaviour and timing thresholds. A test that flakes twice is fixed within a day or deleted.

Set `PRE_PUSH_AUDIT` to a command that scans a repository for personal data and exits non-zero on a
finding, and `scripts/check` runs it too, with the repository's path appended, in every mode.

Every fixture is invented: no real person, place or amount appears in this repository. The workspace's
`budget/` folder is never read as documents, and git and the package builds exclude budget, rules, ledger and
CSV files (a CSV is allowed in `tests/data/` alone); `scripts/check_budget_guards.py` fails when one is tracked
or when `TAXTRACE_HOME` points inside the repository.

The budget's code (`budget.py`, `budget_import.py`, `budget_demo.py`) names no bank, card or aggregator: exports
are read by their column names. Its tests use invented companies only (Initech, Globex, Umbrella, Vandelay and the
like); `tests/test_budget.py` fails when a fixture's payee isn't one of them, and the made-up household in
`budget_demo.py` is what `taxtrace budget init` writes and what the page's Demo data shows. Raw exports are copied
to `$TAXTRACE_BUDGET_PRIVATE` (default `~/Library/Application Support/budget-private` on macOS), which taxtrace
refuses inside the workspace or a git repository; the tests point it at a temporary folder.

Codex, Gemini CLI, GitHub Copilot CLI and Antigravity install from this repository: `gemini-extension.json`,
`.codex-plugin/`, `.agents/plugins/`, `.github/plugin/`, `.antigravity-plugin/`, `mcp_config.json` and `kiro-power/`
(Amazon Kiro) are written by `python3 scripts/agent_manifests.py`. Run it after a version
bump (a smoke test fails until you do). `python3 scripts/chatgpt_zip.py DEST.zip` builds the skills-only ZIP for
OpenAI's directory.

The Claude plugin directory lists the skill alone, from the `directory` branch. `scripts/directory-branch` builds it
(`plugin/`, made from `skills/taxtrace/` and `plugin-skill/`), checks it for what the directory refuses and pushes
the branch; run it after a release or a change to the skill.
