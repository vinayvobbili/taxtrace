"""The Claude plugin directory's copy of the plugin: it builds from the one skill, and holds nothing the directory
refuses."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import directory_plugin  # noqa: E402


def test_the_built_copy_is_accepted_and_is_the_skill_without_its_setup(tmp_path: Path):
    built = directory_plugin.build(tmp_path / "plugin")
    assert directory_plugin.refused(built) == []
    skill = (built / "skills" / "taxtrace" / "SKILL.md").read_text()
    assert "## The tools" in skill and "## Setup" not in skill and "## The workflow" in skill
    manifest = json.loads((built / ".claude-plugin" / "plugin.json").read_text())
    assert manifest["version"] == tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    assert (built / manifest["icon"]).is_file() and (built / "LICENSE").is_file()


@pytest.mark.parametrize("line", [
    "Run `taxtrace moves` first.", "See http://example.com/ for more.", "uvx taxtrace",
    "claude mcp add taxtrace", "Install it first.", "It uses a password from the Keychain.",
])
def test_what_the_directory_refuses_is_found(tmp_path: Path, line: str):
    built = directory_plugin.build(tmp_path / "plugin")
    with (built / "skills" / "taxtrace" / "SKILL.md").open("a") as skill:
        skill.write(line + "\n")
    assert directory_plugin.refused(built)


def test_a_description_yaml_would_cut_short_is_found(tmp_path: Path):
    built = directory_plugin.build(tmp_path / "plugin")
    skill = built / "skills" / "taxtrace" / "SKILL.md"
    skill.write_text(skill.read_text().replace("description: ", "description: masked as # and ", 1))
    assert directory_plugin.refused(built)


def test_the_branch_command_prepares_plugin_without_the_videos(tmp_path: Path):
    repo = tmp_path / "repo"
    for name in ("scripts", "plugin-skill", "skills"):
        shutil.copytree(ROOT / name, repo / name, ignore=shutil.ignore_patterns("__pycache__", "videos"))
    for name in ("LICENSE", "pyproject.toml", directory_plugin.ICON):
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, repo / name)
    (repo / "demo.mp4").write_bytes(b"not really a video")

    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                               "-c", "core.hooksPath=/dev/null", *args], check=True, capture_output=True,
                              text=True).stdout

    git("init", "-q")
    git("add", "-A")
    git("commit", "-qm", "start")
    identity = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t",
                "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    subprocess.run([str(repo / "scripts" / "directory-branch"), "--no-push"], check=True, capture_output=True,
                   env={**os.environ, **identity})
    files = git("ls-tree", "-r", "--name-only", "directory-next").split()
    assert "plugin/.claude-plugin/plugin.json" in files and "plugin/skills/taxtrace/SKILL.md" in files
    assert "demo.mp4" not in files
