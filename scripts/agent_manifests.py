"""Write the files that let Codex, Gemini CLI, GitHub Copilot CLI and Antigravity install taxtrace from this repository.

Each one installs the skill in skills/ (the one source of its text) and declares taxtrace's MCP server, run by uv at
the version in pyproject.toml. These files are generated: change them here, or the version in pyproject.toml, then run

    python3 scripts/agent_manifests.py           # write them
    python3 scripts/agent_manifests.py --check   # name the ones that are out of date

The skills-only ZIP for the ChatGPT and Codex directory is built by scripts/chatgpt_zip.py, from the same facts.
"""

import json
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "taxtrace"
REPO = "https://github.com/vinayvobbili/taxtrace"
AUTHOR = {"name": "Vinay Vobbilichetty", "url": "https://github.com/vinayvobbili"}
DESCRIPTION = ("Look over your US tax return preparation: what's in your tax folder, which forms read cleanly, what's "
               "due soon, the year's tax-saving moves, a job change and stock sales. Everything comes back masked. "
               "Read-only; files nothing.")
KEYWORDS = ["taxes", "tax-return", "tax-preparation", "form-1099", "schedule-k1", "wash-sale", "privacy"]
ICON = "taxtrace/static/icon-512.png"
PROMPTS = [
    "What's left to do on my taxes, and what's due soon?",
    "Did my 1099 and K-1 forms read cleanly?",
    "Which wash-sale windows are still open?",
]


def version(root: Path = ROOT) -> str:
    return tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]


def server(ver: str) -> dict:
    """The MCP server, fetched and run by uv at this release. It reads TAXTRACE_HOME, by default ~/TaxData."""
    return {"command": "uvx", "args": ["--with", "mcp>=2.2", "--from", f"taxtrace=={ver}", "taxtrace", "mcp"]}


def interface(icon: str) -> dict:
    """How OpenAI's listings show the plugin."""
    return {
        "displayName": NAME,
        "shortDescription": "Masked view of your tax prep",
        "longDescription": DESCRIPTION,
        "developerName": AUTHOR["name"],
        "category": "Productivity",
        "capabilities": ["Read-only, masked view of a tax folder on your computer"],
        "websiteURL": REPO,
        "supportURL": f"{REPO}/issues",
        "privacyPolicyURL": f"{REPO}/blob/main/docs/privacy.md",
        "termsOfServiceURL": f"{REPO}/blob/main/LICENSE",
        "defaultPrompt": PROMPTS,
        "composerIcon": icon,
        "logo": icon,
    }


def manifests(root: Path = ROOT) -> dict[str, dict]:
    """Each generated file's path in the repository and what it holds."""
    ver = version(root)
    about = {"name": NAME, "version": ver, "description": DESCRIPTION}
    credit = {"author": AUTHOR, "homepage": REPO, "repository": REPO, "license": "MIT", "keywords": KEYWORDS}
    servers = {NAME: server(ver)}
    return {
        "gemini-extension.json": {**about, "mcpServers": servers},
        ".codex-plugin/plugin.json": {**about, **credit, "skills": "./skills/", "mcpServers": servers,
                                      "interface": interface(f"./{ICON}")},
        ".agents/plugins/marketplace.json": {
            "name": NAME,
            "interface": {"displayName": NAME},
            "plugins": [{"name": NAME, "source": {"source": "local", "path": "./"},
                         "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
                         "category": "Productivity"}],
        },
        ".github/plugin/plugin.json": {**about, **credit, "skills": "skills/", "mcpServers": servers},
        ".github/plugin/marketplace.json": {
            "name": NAME,
            "owner": {"name": AUTHOR["name"]},
            "plugins": [{**about, "source": "./"}],
        },
        # Antigravity: its Marketplace wants displayName and a square logo; the server goes in mcp_config.json.
        ".antigravity-plugin/plugin.json": {**about, **credit, "displayName": NAME, "logo": ICON,
                                            "suggestedPrompts": PROMPTS},
        "mcp_config.json": {"mcpServers": servers},
    }


def rendered(data: dict) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def stale(root: Path = ROOT) -> list[str]:
    """The files that are missing or differ from what would be written."""
    return [name for name, data in manifests(root).items()
            if not (root / name).is_file() or (root / name).read_text(encoding="utf-8") != rendered(data)]


def write(root: Path = ROOT) -> None:
    for name, data in manifests(root).items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(rendered(data), encoding="utf-8")


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        out_of_date = stale()
        print("\n".join(out_of_date) or "the manifests are up to date")
        sys.exit(1 if out_of_date else 0)
    if sys.argv[1:]:
        raise SystemExit("usage: agent_manifests.py [--check]")
    write()
