"""The chat's "where does it come from" answers (cite.py): a question resolved to the entry sheet's field, document and
page by taxtrace itself, and what a model may see of it. Made-up readings for an invented household: Initech pays the
wages, Globex Bank holds the mortgage and pays interest, a student's school is Umbrella College in Boulder, CO."""

from __future__ import annotations

import http.client
import json
import threading
from pathlib import Path

import pytest

from taxtrace import chat, cite, web, workspace

W2 = {"form": "W-2", "file": "2026 W-2 Initech.pdf", "page": 1, "year": 2026, "employer": "Initech",
      "ein": "88-7654321",
      "amounts": {"1": {"amount": "120000.00", "label": "Wages, tips, other compensation", "page": 1},
                  "2": {"amount": "20000.00", "label": "Federal income tax withheld", "page": 1}}}
F1098 = {"form": "1098", "file": "2026 1098 Globex Bank.pdf", "page": 1, "year": 2026, "lender": "Globex Bank",
         "lender_tin": "77-7654321", "account": "000123456",
         "amounts": {"1": {"amount": "9000.00", "label": "Mortgage interest received from payer(s)/borrower(s)",
                           "page": 1}}}
INT = {"form": "1099-INT", "file": "2026 Globex Bank 1099.pdf", "page": 2, "year": 2026, "payer_tin": "12-3456789",
       "account": "A77", "amounts": {"1": {"amount": "400.00", "label": "Interest income", "page": 2}}}
TUITION = {"form": "1098-T", "file": "2026 1098-T Umbrella College.pdf", "page": 1, "year": 2026,
           "filer": "Umbrella College", "amounts": {"1": {"amount": "30000.00", "page": 1},
                                                    "5": {"amount": "8000.00", "page": 1}}}
F1042S = {"form": "1042-S", "file": "2026 1042-S.pdf", "page": 1, "year": 2026,
          "codes": {"1": {"quote": "16"}, "3a": {"quote": "04"}},
          "amounts": {"2": {"amount": "9000.00", "page": 1}, "10": {"amount": "1260.00", "page": 1}}}
VALUES = ("120000", "120,000", "20,000", "9,000", "9000", "400.00", "30,000", "8,000", "1,260", "88-7654321",
          "77-7654321", "000123456", "12-3456789", "A77")


@pytest.fixture
def household(workspace_home: Path) -> Path:
    forms = workspace_home / workspace.FORMS
    forms.mkdir(parents=True)
    for i, row in enumerate((W2, F1098, INT, TUITION, F1042S)):
        (forms / f"{i}.json").write_text(json.dumps([row]))
        (workspace_home / "2026").mkdir(exist_ok=True)
        (workspace_home / "2026" / row["file"]).write_bytes(b"%PDF-1.4 made up")
    (workspace_home / workspace.TERMS_FILE).write_text("Globex\nInitech\n")
    return workspace_home


def cited(question: str) -> list[tuple[str, str, str, int | None]]:
    found = cite.resolve(question)
    assert found is not None
    return [(f.form, f.box, f.path, f.page) for f in found.fields]


@pytest.mark.parametrize("question, asks", [
    ("Where does my mortgage interest come from?", True),
    ("Which page has my box 1 wages?", True),
    ("Which document shows my interest income?", True),
    ("Where can I find my tuition?", True),
    ("And where does it go on my return?", False),
    ("Where do I report foreign income?", False),
    ("When is an FBAR due?", False),
])
def test_a_where_question_is_told_from_a_rule_question(question, asks):
    assert cite.asks_where(question) is asks


def test_each_question_resolves_to_its_field_document_and_page(household):
    assert cited("Where does my mortgage interest come from?") == [
        ("Form 1098", "box 1", "2026/2026 1098 Globex Bank.pdf", 1)]
    assert cited("Which page has my box 1 wages?") == [("Form W-2", "box 1", "2026/2026 W-2 Initech.pdf", 1)]
    assert cited("Which document shows my interest income?") == [
        ("Form 1099-INT", "box 1", "2026/2026 Globex Bank 1099.pdf", 2)]
    assert cited("Where does the federal withholding on my W-2 come from?") == [
        ("Form W-2", "box 2", "2026/2026 W-2 Initech.pdf", 1)]


def test_the_student_forms_are_traced_too(household):
    assert cited("Which page shows my tuition?") == [
        ("Form 1098-T", "box 1", "2026/2026 1098-T Umbrella College.pdf", 1)]
    assert cited("Which page of my 1042-S has the tax withheld?") == [
        ("Form 1042-S", "box 10", "2026/2026 1042-S.pdf", 1)]
    assert set(cited("Where does my scholarship come from?")) == {
        ("Form 1098-T", "box 5", "2026/2026 1098-T Umbrella College.pdf", 1),
        ("Form 1042-S", "box 2", "2026/2026 1042-S.pdf", 1)}


def test_a_question_nothing_matches_names_no_page(household):
    found = cite.resolve("Where does my lottery prize come from?")
    assert found is not None and not found.fields and "can't point to a document page" in found.why
    assert cite.resolve("What is the standard deduction?") is None


def test_with_nothing_read_there_is_no_page_to_point_to(workspace_home):
    found = cite.resolve("Which page has my wages?")
    assert found is not None and found.year is None and not found.fields and "Nothing has been read" in found.why


def test_a_model_gets_labels_masked_names_and_pages_but_no_value(household, monkeypatch):
    """The privacy contract: what reaches a model is the field's label, its form and box, the document as the list
    masks it, and the page. The page alone gets the real document's place, to open it."""
    calls = {}

    def claude(system, messages, settings):
        calls["system"] = system
        return iter(["From your 1098, page 1."])
    monkeypatch.setattr(chat, "RUNNERS", {**chat.RUNNERS, "claude": claude})
    out = list(chat.answer(chat.clean([{"role": "user", "content": "Where does my mortgage interest come from?"}]),
                           chat.Settings(order=("claude",))))
    part = calls["system"].split("## Where it comes from", 1)[1]
    assert "Entry sheet: mortgage interest received from payer(s)/borrower(s) (Form 1098 box 1), from " in part
    assert ", page 1" in part and "Globex" not in part and "Bank.pdf" in part
    assert not any(v in calls["system"] for v in VALUES)
    (shown,) = [p["cite"] for p in out if isinstance(p, dict) and "cite" in p]
    assert shown["fields"][0]["path"] == "2026/2026 1098 Globex Bank.pdf" and shown["fields"][0]["opens"]


def test_with_no_model_taxtrace_answers_with_what_it_traced(household, monkeypatch):
    def down(system, messages, settings):
        raise chat.Unavailable("not running")
    monkeypatch.setattr(chat, "RUNNERS", {b: down for b in chat.KNOWN})
    out = list(chat.answer(chat.clean([{"role": "user", "content": "Which document shows my interest income?"}])))
    assert {"backend": "taxtrace", "label": chat.TRACED, "model": "the entry sheet", "local": True} in [
        p.get("answering") for p in out if isinstance(p, dict)]
    assert any(isinstance(p, str) and "2026 Globex Bank 1099.pdf, page 2" in p for p in out)
    with pytest.raises(chat.Unavailable):  # any other question still says no model could answer
        list(chat.answer(chat.clean([{"role": "user", "content": "When is an FBAR due?"}])))


MORTGAGE = "2026/2026 1098 Globex Bank.pdf"


@pytest.fixture(autouse=True)
def nothing_cited():
    """What the page may open is per server run: each test starts with nothing cited."""
    cite.CITED.clear()
    yield
    cite.CITED.clear()


def ask_where_mortgage() -> None:
    list(chat.answer(chat.clean([{"role": "user", "content": "Where does my mortgage interest come from?"}])))


@pytest.fixture
def server(household):
    srv = web.serve(0, open_browser=False, token="t0ken")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]

    def get(path: str, token: str = "t0ken") -> tuple[int, bytes, str]:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        conn.request("GET", path, headers={"Host": f"{web.APP_HOST}:{port}", "X-Taxtrace-Token": token})
        r = conn.getresponse()
        return r.status, r.read(), r.getheader("Content-Type") or ""
    yield get
    srv.shutdown()
    srv.server_close()


def test_the_page_opens_only_a_document_an_answer_cited_with_its_token(server, household):
    (household / "2026" / "notes.txt").write_text("made up")
    asked = "/api/document?path=2026/2026%201098%20Globex%20Bank.pdf"
    assert server(asked)[0] == 400  # listed, but no answer cited it yet
    ask_where_mortgage()
    assert server(asked) == (200, b"%PDF-1.4 made up", "application/pdf")
    assert server(asked, token="no")[0] == 403
    for path in ("2026/2026%20W-2%20Initech.pdf", "2026/notes.txt", "../outside.pdf", "forms/0.json", "/etc/hosts"):
        assert server(f"/api/document?path={path}")[0] == 400


def test_a_symlink_or_a_hidden_file_never_opens(household, tmp_path):
    outside = tmp_path / "outside.pdf"
    outside.write_bytes(b"%PDF-1.4 made up, outside")
    (household / "2026" / "link.pdf").symlink_to(outside)
    (household / "2026" / ".hidden.pdf").write_bytes(b"%PDF-1.4 made up")
    cite.CITED.update({"2026/link.pdf", "2026/.hidden.pdf"})  # as if an answer had named them
    with pytest.raises(ValueError, match="linked"):
        cite.document("2026/link.pdf")
    with pytest.raises(ValueError, match="no such document"):
        cite.document("2026/.hidden.pdf")


def test_an_unreadable_document_gives_a_plain_error_and_logs_no_name(server, household, capfd):
    ask_where_mortgage()
    locked = household / MORTGAGE
    locked.chmod(0)
    try:
        status, body, _ = server("/api/document?path=2026/2026%201098%20Globex%20Bank.pdf")
    finally:
        locked.chmod(0o644)
    assert status == 400 and json.loads(body) == {"error": "couldn't read that document"}
    logged = capfd.readouterr().err
    assert "Globex" not in logged and str(household) not in logged
