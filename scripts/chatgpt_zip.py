"""Build the skills-only ZIP to upload to OpenAI's plugin directory (ChatGPT and Codex).

OpenAI takes a local MCP server from approved partners only, so the ZIP holds the skill alone: the same copy of
skills/taxtrace/ that the Claude directory gets (directory_plugin.py: its "## Setup" section replaced, checked to hold
no install commands), in the Agent Plugins layout with plugin.json at the root.

    python3 scripts/chatgpt_zip.py DEST.zip
"""

import argparse
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests load this file by its path

import agent_manifests
import directory_plugin

ROOT = Path(__file__).resolve().parents[1]
ICON = "assets/icon.png"


def manifest(root: Path = ROOT) -> dict:
    return {
        "$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
        "name": agent_manifests.NAME,
        "version": agent_manifests.version(root),
        "description": agent_manifests.DESCRIPTION,
        "author": agent_manifests.AUTHOR,
        "homepage": agent_manifests.REPO,
        "repository": agent_manifests.REPO,
        "license": "MIT",
        "keywords": agent_manifests.KEYWORDS,
        "extensions": {"com.openai": {
            "interface": agent_manifests.interface(f"./{ICON}"),
            "publication": {"countries": ["US"], "release_notes": "The taxtrace skill."},
        }},
    }


def build(dest: Path, root: Path = ROOT) -> Path:
    """Write the ZIP at DEST from the checkout at `root`."""
    with tempfile.TemporaryDirectory() as work:
        plugin = directory_plugin.build(Path(work) / "plugin", root)
        out = Path(work) / "zip"
        shutil.copytree(plugin / "skills", out / "skills")
        shutil.copy2(root / "LICENSE", out / "LICENSE")
        (out / "assets").mkdir()
        shutil.copy2(root / agent_manifests.ICON, out / ICON)
        (out / "plugin.json").write_text(agent_manifests.rendered(manifest(root)), encoding="utf-8")
        dest.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(p for p in out.rglob("*") if p.is_file()):
                archive.write(path, path.relative_to(out).as_posix())
    return dest


def zip_destination(text: str) -> Path:
    if not text.endswith(".zip"):
        raise argparse.ArgumentTypeError(f"the destination must end in .zip, not {text!r}")
    return Path(text)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build the skills-only ZIP for OpenAI's plugin directory.")
    parser.add_argument("dest", type=zip_destination, metavar="DEST.zip", help="where to write the ZIP")
    print(build(parser.parse_args().dest))
