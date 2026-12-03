from __future__ import annotations

from pathlib import Path

import pytest

from taxtrace import cli


@pytest.fixture
def documents(workspace_home: Path) -> Path:
    for name in ("2025/Form 1099 Initech.pdf", "2025/interest statement.pdf", "2024/Form 1098.pdf",
                 "2024/Form 1099 Globex.pdf"):
        path = workspace_home / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"%PDF")  # list never opens a document
    return workspace_home


def listed(capsys: pytest.CaptureFixture, *argv: str) -> tuple[list[str], str]:
    assert cli.main(["list", *argv]) == 0
    out, err = capsys.readouterr()
    return out.splitlines(), err.strip()


def test_list_alone_counts_nothing(documents: Path, capsys):
    lines, err = listed(capsys)
    assert len(lines) == 4 and err == ""
    assert not any("Initech" in line or "Globex" in line for line in lines)


def test_match_filters_the_masked_lines_only(documents: Path, capsys):
    lines, err = listed(capsys, "--match", "^2025/.*FORM")
    assert len(lines) == 1 and lines[0].startswith("2025/Form ")
    assert err == "listed 1 of 1 matching, of 4 documents"
    assert listed(capsys, "--match", "initech") == ([], "listed 0 of 0 matching, of 4 documents")


def test_offset_and_limit_take_a_stretch(documents: Path, capsys):
    everything, _ = listed(capsys)
    assert listed(capsys, "--limit", "2") == (everything[:2], "listed 2 of 4 documents")
    lines, err = listed(capsys, "--offset", "1", "--limit", "2")
    assert (lines, err) == (everything[1:3], "listed 2 of 4 documents, from number 2")
    assert listed(capsys, "--offset", "3") == (everything[3:], "listed 1 of 4 documents, from number 4")
    assert listed(capsys, "--offset", "9") == ([], "listed 0 of 4 documents")
    assert listed(capsys, "--limit", "0") == ([], "listed 0 of 4 documents")


@pytest.mark.parametrize("argv", [["--limit", "-1"], ["--offset", "two"], ["--match", "("]])
def test_bad_values_are_refused(argv: list[str]):
    with pytest.raises(SystemExit):
        cli.main(["list", *argv])
