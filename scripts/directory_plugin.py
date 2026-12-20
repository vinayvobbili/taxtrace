"""Build the plugin the Claude plugin directory lists, and check it for what the directory refuses.

The directory takes a local MCP server only from Verified organizations, and no file other than Markdown, text, JSON,
YAML or an image. So its copy is the skill alone: skills/taxtrace/ (the one source of the skill text) with its
"## Setup" section replaced by plugin-skill/tools.md and the passages in directory_rewrites.py reworded,
plugin-skill/README.md and plugin.json (the version taken from
pyproject.toml), the license and the icon. It also refuses, in any file, a command that downloads and runs a package,
a step that adds a server the plugin doesn't declare, and commands or web addresses (directory_text.py).
scripts/directory-branch writes this copy to plugin/ on the `directory` branch.

    python3 scripts/directory_plugin.py DEST            # write the copy of this checkout to DEST (replacing it)
    python3 scripts/directory_plugin.py --check FOLDER  # what the directory would refuse in a built copy
"""

import json
import re
import shutil
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests load this file by its path

from directory_rewrites import rewrite
from directory_text import findings

ROOT = Path(__file__).resolve().parents[1]
IMAGES = {".png", ".jpg", ".jpeg", ".gif", ".webp"}
ALLOWED = {".md", ".txt", ".json", ".yaml", ".yml"} | IMAGES
NAMED = {"LICENSE"}  # no extension, but plain text the directory lets through
LIMIT = 262144  # the directory reads no file over 256 KiB
ICON = "taxtrace/static/icon-512.png"
# Commands that download a package and run it, wherever they are written
LAUNCHERS = re.compile(r"\b(?:npx|bunx|uvx)\b|\b(?:pnpm|yarn)\s+dlx\b|\bnpm\s+exec\b|\bpipx\s+run\b"
                       r"|\buv\s+(?:tool\s+)?run\b")
# Steps that add a server of the person's own, which the directory can't review
SERVER_STEPS = re.compile(r"\bmcp\s+add(?:-json)?\b|\b(?:uv\s+tool|pipx|pip3?)\s+(?:install|upgrade)\b"
                          r"|/plugin\s+(?:marketplace\s+add|install)\b|\.(?:mcpb|dxt)\b|\b[a-z0-9]+-mcp\b"
                          r"|\badd(?:s|ing)?\s+(?:the|its|a|taxtrace's)\s+(?:installed\s+)?(?:MCP\s+)?server\b",
                          re.IGNORECASE)
COMMENTED = re.compile(r"^[\w-]+:\s+(?![\"'>|]).*\s#", re.MULTILINE)  # YAML reads the rest as a comment
SETUP = re.compile(r"^## Setup\b.*?(?=^## )", re.MULTILINE | re.DOTALL)


def build(dest: Path, root: Path = ROOT) -> Path:
    """Write DEST (replacing it) from the checkout at `root`; exits saying what the directory would refuse."""
    sources = root / "plugin-skill"
    shutil.rmtree(dest, ignore_errors=True)
    (dest / ".claude-plugin").mkdir(parents=True)
    shutil.copytree(root / "skills", dest / "skills")
    skill = dest / "skills" / "taxtrace" / "SKILL.md"
    tools = (sources / "tools.md").read_text(encoding="utf-8")
    body, replaced = SETUP.subn(lambda _: tools, skill.read_text(encoding="utf-8"))
    if replaced != 1:
        raise SystemExit("skills/taxtrace/SKILL.md needs one '## Setup' section, to be replaced by tools.md")
    skill.write_text(rewrite(body), encoding="utf-8")
    shutil.copy2(sources / "README.md", dest / "README.md")
    shutil.copy2(root / "LICENSE", dest / "LICENSE")
    shutil.copy2(root / ICON, dest / ".claude-plugin" / "icon.png")
    manifest = json.loads((sources / "plugin.json").read_text(encoding="utf-8"))
    version = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    manifest = {"name": manifest.pop("name"), "displayName": manifest.pop("displayName"), "version": version,
                **manifest}
    (dest / ".claude-plugin" / "plugin.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
                                                         encoding="utf-8")
    if bad := refused(dest):
        raise SystemExit(f"the directory would refuse: {', '.join(bad)}")
    return dest


def refused(folder: Path) -> list[str]:
    """What the directory refuses from an organization that isn't Verified: a file type outside the allowed ones, a
    script (#!), text that isn't UTF-8 or has a NUL byte, a file over its size limit, a package launcher, a step that
    adds a server, a command or web address, and an MCP server."""
    bad = []
    for p in sorted(x for x in folder.rglob("*") if x.is_file()):
        name = p.relative_to(folder).as_posix()
        if p.suffix.lower() not in ALLOWED and p.name not in NAMED:
            bad.append(f"{name} (file type)")
            continue
        if p.stat().st_size > LIMIT:
            bad.append(f"{name} (over 256 KiB)")
        if p.suffix.lower() in IMAGES:
            continue
        data = p.read_bytes()
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            bad.append(f"{name} (not UTF-8)")
            continue
        if data.startswith(b"#!") or b"\0" in data:
            bad.append(f"{name} (script or NUL byte)")
        for pattern, what in ((LAUNCHERS, "runs a package"), (SERVER_STEPS, "adds an undeclared server")):
            if found := pattern.search(text):
                line = text.count("\n", 0, found.start()) + 1
                bad.append(f"{name} ({what}: {' '.join(found.group().split())!r} on line {line})")
        bad += findings(name, text)
        if p.name == "SKILL.md" and COMMENTED.search(text.split("---")[1] if text.startswith("---") else ""):
            bad.append(f"{name} (a # in the frontmatter cuts the value short unless it is quoted)")
    manifest = folder / ".claude-plugin" / "plugin.json"
    if (folder / ".mcp.json").exists() or (manifest.is_file() and "mcpServers" in manifest.read_text()):
        bad.append("an MCP server")
    return bad


if __name__ == "__main__":
    if sys.argv[1] == "--check":
        found = refused(Path(sys.argv[2]))
        print("\n".join(found) or "nothing the directory would refuse")
        sys.exit(1 if found else 0)
    print(build(Path(sys.argv[1])))
