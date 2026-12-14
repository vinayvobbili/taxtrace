"""The Codex, Gemini CLI and Copilot CLI installs and the OpenAI ZIP stay in step with the package and the skill."""

from __future__ import annotations

import json
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import agent_manifests  # noqa: E402
import chatgpt_zip  # noqa: E402


def test_the_committed_manifests_match_the_package_version():
    assert agent_manifests.stale() == [], "run: python3 scripts/agent_manifests.py"
    ver = agent_manifests.version()
    assert json.loads((ROOT / "server.json").read_text())["version"] == ver
    for name in ("gemini-extension.json", ".codex-plugin/plugin.json", ".github/plugin/plugin.json"):
        manifest = json.loads((ROOT / name).read_text())
        assert manifest["version"] == ver
        assert f"taxtrace=={ver}" in manifest["mcpServers"]["taxtrace"]["args"]
    antigravity = json.loads((ROOT / ".antigravity-plugin/plugin.json").read_text())
    assert antigravity["version"] == ver and (ROOT / antigravity["logo"]).is_file()
    servers = json.loads((ROOT / "mcp_config.json").read_text())["mcpServers"]
    assert f"taxtrace=={ver}" in servers["taxtrace"]["args"]
    power = json.loads((ROOT / "kiro-power/mcp.json").read_text())["mcpServers"]["taxtrace"]
    assert power["type"] == "stdio" and f"taxtrace=={ver}" in power["args"]


def test_the_zip_script_takes_a_zip_destination_and_never_writes_a_stray_file(tmp_path: Path):
    script = str(ROOT / "scripts" / "chatgpt_zip.py")
    for args in (["--help"], ["plugin.txt"]):
        result = subprocess.run([sys.executable, script, *args], cwd=tmp_path, capture_output=True, text=True)
        assert "usage:" in result.stdout + result.stderr
        assert list(tmp_path.iterdir()) == []


def test_the_zip_is_the_skill_alone(tmp_path: Path):
    with zipfile.ZipFile(chatgpt_zip.build(tmp_path / "plugin.zip")) as archive:
        names = set(archive.namelist())
        manifest = json.loads(archive.read("plugin.json"))
        skill = archive.read("skills/taxtrace/SKILL.md").decode()
    assert names == {"plugin.json", "LICENSE", "assets/icon.png", "skills/taxtrace/SKILL.md",
                     "skills/taxtrace/LICENSE"}
    assert "## Setup" not in skill and "## The tools" in skill
    assert "mcpServers" not in manifest and manifest["version"] == agent_manifests.version()
    assert len(manifest["extensions"]["com.openai"]["interface"]["shortDescription"]) <= 30
