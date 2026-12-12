"""scripts/check: its option parsing and that the privacy audit and budget guards run in every mode. Every case here
stops before it installs or runs anything."""

import subprocess
from pathlib import Path

import pytest

CHECK = Path(__file__).parents[1] / "scripts" / "check"


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([str(CHECK), *args], capture_output=True, text=True, timeout=30)


def test_help_describes_the_serial_and_full_options():
    for flag in ("--help", "-h"):
        r = run(flag)
        assert r.returncode == 0 and "--serial" in r.stdout and "--full" in r.stdout and "smoke" in r.stdout


def test_the_guards_and_the_privacy_audit_are_part_of_every_mode():
    """--full only widens the tests: the guards run before the loop over Pythons and the audit after it."""
    text = CHECK.read_text()
    assert text.index("check_budget_guards.py") < text.index("\nfor v in ")
    assert text.rindex("\ndone\n") < text.index('$PRE_PUSH_AUDIT "$PWD"')
    assert "FULL" not in text[text.index("== Privacy audit"):]


@pytest.mark.parametrize("args, message", [
    (["--fast"], "unknown option '--fast'"),
    (["--full", "-x"], "unknown option '-x'"),
])
def test_bad_options_are_refused_before_anything_runs(args, message):
    r = run(*args)
    assert r.returncode == 2 and message in r.stderr and "== Python" not in r.stdout
