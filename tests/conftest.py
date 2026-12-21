"""Made-up documents only. Every person, place and amount here is invented."""

from __future__ import annotations

import re
from pathlib import Path

# Loaded now, before any test fakes `sys.platform`: it imports ctypes.util, which on Python 3.14 looks up macOS-only
# symbols if its first import happens while the platform reads "darwin" on Linux.
import pypdfium2.raw  # noqa: F401
import pytest

# The tests `scripts/check` runs before every push (`pytest -m smoke`); CI runs everything. A test earns a place only
# when a mistake in what it guards costs money or data (a masked value that prints, a form read that passes unchecked,
# a private file that leaves the workspace) or breaks a contract with the outside (the MCP tools, the page's API, the
# import), and it is quick. Wording and layout are CI's job. Keep the whole subset under two minutes.
SMOKE = {
    "tests/test_mcp_smoke.py": "the MCP server's stdio handshake",
    "tests/test_mcp_tools.py": "every MCP tool's schema and output: no value, name or ID leaves in any of them",
    "tests/test_broker_realized.py::test_room_is_withheld_until_every_account_is_confirmed_read":
        "`sales` never states the room for loss as settled while accounts may be missing",
    "tests/test_redact.py": "document redaction masks names, numbers and addresses and keeps tax words",
    "tests/test_chat_amounts.py": "what an online model may see: amounts and dates stay masked unless the mode is on",
    "tests/test_chat.py::test_claude_gets_only_masked_text_and_no_tools": "the cloud chat is sent masked text only",
    "tests/test_chat.py::test_the_canary_check_fails_when_the_code_word_gets_out": "the leak canary works",
    "tests/test_budget_guards.py": "no budget file reaches a source list, the chat, the page, the review or MCP",
    "tests/test_cash.py::test_taxtrace_cash_runs_end_to_end_masked": "`cash` prints its amounts masked",
    "tests/test_check_budget_guards.py": "the push check refuses a tracked budget file or a workspace in the repo",
    "tests/test_check_script.py": "scripts/check itself: the privacy audit and budget guards run in every mode",
    "tests/test_import.py": "importing sorts into the workspace, twice changes nothing, identity papers are skipped",
    "tests/test_locked.py": "a locked PDF opens through the keychain and the password is never kept or printed",
    "tests/test_gate.py::test_tax_document_passwords_come_through_the_helper": "passwords go through the helper only",
    "tests/test_w2.py": "the W-2 reading: every value traced to its page and checked",
    "tests/test_f1099.py": "the 1099 readings pass their checks or fail loudly",
    "tests/test_f1098.py": "the 1098 reading passes its checks or fails loudly",
    "tests/test_f1098t.py": "the 1098-T reading passes its checks or fails loudly",
    "tests/test_k1.py": "the K-1 reading passes its checks or fails loudly",
    "tests/test_web_import.py": "the page's import endpoint wants its token and refuses unsafe names and git folders",
    "tests/test_web_entry.py": "the entry sheet's API: token, year check, and the sheet it returns",
    "tests/test_site.py::test_page_is_self_contained": "the landing page ships what it links",
    "tests/test_insights.py::test_a_filed_year_flows_to_the_dollar_and_lands_on_its_lines":
        "the Insights money flow adds up to the dollar from a filed year",
    "tests/test_insights.py::test_the_page_gets_the_screen_with_its_token_only": "the Insights API wants its token",
    "tests/test_ui_settings.py::test_a_saved_choice_is_merged_applied_and_survives_a_restart":
        "a saved chat order and privacy mode are kept and applied: a lost one changes what a cloud model sees",
    "tests/test_ui_settings.py::test_an_unknown_setting_or_value_is_refused_and_nothing_is_written":
        "the settings API refuses an unknown value, so a bad request can't widen what a cloud model sees",
    "tests/test_ui_settings.py::test_the_settings_endpoint_shows_and_saves_over_http":
        "the settings API wants its token and saves only a known choice",
    "tests/test_page_parts.py::test_the_page_script_parses_with_every_part_in_one_scope": "the page script parses",
    "tests/test_directory_plugin.py::test_the_built_copy_is_accepted_and_is_the_skill_without_its_setup":
        "a skill edit the Claude plugin directory would refuse stops the listing's updates",
    "tests/test_agent_manifests.py::test_the_committed_manifests_match_the_package_version":
        "the Codex, Gemini CLI and Copilot CLI installs run the server at this version",
}


def pytest_collection_modifyitems(items):
    for item in items:
        if any(item.nodeid == key or item.nodeid.startswith((key + "::", key + "[")) for key in SMOKE):
            item.add_marker(pytest.mark.smoke)


def printed(capsys: pytest.CaptureFixture) -> str:
    """What a command printed, its temporary folders left out: pytest numbers them (pytest-350), and a check that
    a made-up amount isn't printed would otherwise find it in a path."""
    return re.sub(r"\S*/pytest-\d+/\S*", "<tmp>", capsys.readouterr().out)

# A CPA-software-style depreciation report and passive-loss worksheet for a fictional taxpayer.
TAXPAYER = "Jordan Q. Quillfeather"
ADDRESS = "4417 Brambleworth Ct, Zentonville, NC 27999"
PRIOR_RETURN = [
    [
        f"{TAXPAYER}                                         ###-##-6021",
        "Form 4562 Depreciation and Amortization Report          2025",
        f"Activity: Rental - {ADDRESS}",
        "Asset  Description        Date in service   Cost/Basis   Land      Method  Life  Prior      Current",
        "1      Residential bldg   06/15/2019        318,400.00   61,250.00 SL      27.5  57,322.00  9,350.91",
        "2      Roof replacement   04/02/2023         14,880.00             SL      27.5     946.09    541.09",
        "Line 22 Total depreciation                                                            9,892.00",
    ],
    [
        "Form 8582 Worksheet 5 - Allocation of Unallowed Losses",
        "Name of activity       Form or schedule   Loss        Ratio     Unallowed loss",
        "Rental - Brambleworth  Schedule E          -6,418.00   1.000000   -23,906.00",
        "Prior year unallowed losses carried forward                       -17,488.00",
        "Prepared by Halvorsen & Pettigrew CPAs, PTIN P04417783",
    ],
]
AMOUNTS = ["318,400.00", "61,250.00", "57,322.00", "9,350.91", "14,880.00", "946.09", "541.09", "9,892.00",
           "6,418.00", "23,906.00", "17,488.00", "6021", "27999", "4417", "04417783"]
NAMES = ["Jordan", "Quillfeather", "Brambleworth", "Zentonville", "Halvorsen", "Pettigrew"]


def make_pdf(path: Path, pages: list[list[str]], password: str | None = None) -> Path:
    from reportlab.lib.pagesizes import landscape, letter
    from reportlab.lib.pdfencrypt import StandardEncryption
    from reportlab.pdfgen import canvas

    path.parent.mkdir(parents=True, exist_ok=True)
    encrypt = StandardEncryption(password, canPrint=1) if password else None
    c = canvas.Canvas(str(path), pagesize=landscape(letter), encrypt=encrypt)
    for page in pages:
        c.setFont("Courier", 8)
        for i, line in enumerate(page):
            c.drawString(36, 560 - 14 * i, line)
        c.showPage()
    c.save()
    return path


@pytest.fixture
def prior_return(tmp_path: Path) -> Path:
    return make_pdf(tmp_path / "docs" / f"{TAXPAYER.replace(' ', '_')}_2025_Return.pdf", PRIOR_RETURN)


@pytest.fixture(autouse=True)
def workspace_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Never the real ~/TaxData."""
    home = tmp_path / "TaxData"
    monkeypatch.setenv("TAXTRACE_HOME", str(home))
    return home


@pytest.fixture(autouse=True)
def no_real_gate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Never the real Keychain approval helper: a test reaching it would ask the person for their Apple Watch."""
    from taxtrace import gate

    helper = tmp_path / "gate" / "keychain-gate"
    monkeypatch.setattr(gate, "helper_path", lambda: helper)
    return helper


@pytest.fixture(autouse=True)
def no_real_model_server(monkeypatch: pytest.MonkeyPatch) -> None:
    """Never a local model server running on this computer: a test that wants one starts its own."""
    monkeypatch.setenv("LOCAL_LLM_URL", "http://127.0.0.1:9/v1")
