from __future__ import annotations

import http.client
import json
import subprocess
import sys
import threading
import tomllib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from typing import ClassVar

import pytest

from taxtrace import chat, cli, web, workspace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import agy_isolation


@pytest.fixture
def docs(workspace_home: Path) -> Path:
    for rel in ("2024/W-2 Quillfeather.pdf", "prior-returns/2023 Return.pdf", "redacted/01-x.txt"):
        (workspace_home / rel).parent.mkdir(parents=True, exist_ok=True)
        (workspace_home / rel).write_bytes(b"%PDF-1.4 made up")
    (workspace_home / workspace.TERMS_FILE).write_text("Jordan\n")
    return workspace_home


@pytest.fixture
def runners(monkeypatch):
    """Fake models: each records what it was sent; `fail` names the ones that can't answer."""
    calls: dict[str, tuple[str, list[dict]]] = {}
    fail: set[str] = set()

    def runner(name):
        def run(system, messages, settings):
            if name in fail:
                raise chat.Unavailable(f"{name} is down")
            calls[name] = (system, messages)
            return iter([f"answer from {name}", {"stats": {"output_tokens": 3}}])
        return run
    monkeypatch.setattr(chat, "RUNNERS", {b: runner(b) for b in chat.KNOWN})
    return calls, fail


def cloud(**changes) -> chat.Settings:
    """The Settings tab's cloud order: the default (this Mac only) is covered in test_ui_settings."""
    return chat.Settings(order=("claude", "agy", "local"), **changes)


def ask(question: str, history: list[dict] | None = None) -> list:
    return list(chat.answer(chat.clean([*(history or []), {"role": "user", "content": question}]), cloud()))


def test_a_question_without_values_goes_to_claude_masked(docs, runners):
    calls, _ = runners
    out = ask("What does Quillfeather report on Schedule E line 3 for 2024?")
    assert list(calls) == ["claude"]
    system, sent = calls["claude"]
    assert sent[-1]["content"] == "What does ************ report on Schedule E line 3 for 2024?"
    assert "Quillfeather" not in system and "2024/W-2 ************.pdf" in system  # the document list too
    assert "You are the assistant inside taxtrace" in system and "masked on their computer" in system
    answering = next(p["answering"] for p in out if isinstance(p, dict) and "answering" in p)
    assert answering["backend"] == "claude" and answering["sent"] == sent[-1]["content"]
    assert "answer from claude" in out


def test_each_model_in_turn_until_one_answers(docs, runners):
    calls, fail = runners
    fail.update({"claude"})
    out = ask("When is an FBAR due?")
    assert list(calls) == ["agy"]
    assert {"note": "Claude couldn't answer: claude is down"} in out
    fail.update({"agy", "local"})
    with pytest.raises(chat.Unavailable, match="no model could answer"):
        ask("When is an FBAR due?")


def test_a_question_with_an_amount_or_a_listed_name_stays_on_this_mac_unmasked(docs, runners):
    calls, _ = runners
    out = ask("Is $12,480 of interest from my savings account taxable?")
    assert list(calls) == ["local"]
    system, sent = calls["local"]
    assert sent[-1]["content"].startswith("Is $12,480") and "W-2 Quillfeather.pdf" in system
    assert "never leaves their computer" in system
    assert out[0]["note"].startswith("Your question has an amount")
    assert out[1] == {"offer": "Is $##,### of interest from my savings account taxable?"}
    calls.clear()
    question = chat.clean([{"role": "user", "content": "Is $12,480 of interest taxable?"}])
    out = list(chat.answer(question, cloud(), masked=True))
    assert list(calls) == ["claude"] and calls["claude"][1][-1]["content"] == "Is $##,### of interest taxable?"
    assert not any(isinstance(p, dict) and "offer" in p for p in out)
    calls.clear()
    out = ask("Did jordan sign the return?")
    assert list(calls) == ["local"] and "redact-terms.txt" in out[0]["note"]


def test_a_local_answer_is_masked_before_a_later_question_goes_to_the_cloud(docs, runners):
    calls, _ = runners
    history = [{"role": "user", "content": "What was my 2023 interest of $1,234.56 for?"},
               {"role": "assistant", "content": "The $1,234.56 came from Brambleworth Savings."}]
    ask("And which form reports interest?", history)
    sent = calls["claude"][1]
    assert all("1,234" not in m["content"] and "Brambleworth" not in m["content"] for m in sent)


def test_claude_gets_only_masked_text_and_no_tools(docs, monkeypatch):
    """The whole request to the API, with the SDK faked: no tools, files, MCP servers or anything else that would
    let the model read or do something, and nothing unmasked in what it does get."""
    seen = {}

    class Stream:
        text_stream = ("ok",)

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def get_final_message(self):
            return SimpleNamespace(usage=SimpleNamespace(input_tokens=5, output_tokens=1))

    def client(**kwargs):
        seen["client"] = kwargs
        return SimpleNamespace(messages=SimpleNamespace(stream=lambda **kw: seen.update(request=kw) or Stream()))
    monkeypatch.setitem(sys.modules, "anthropic", SimpleNamespace(Anthropic=client))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-made-up-key-0000")
    history = [{"role": "user", "content": "What was my 2023 interest of $1,234.56 for?", "file": "/made/up.pdf"},
               {"role": "assistant", "content": "The $1,234.56 came from Brambleworth Savings."}]
    assert "ok" in ask("And which form reports interest?", history)
    assert set(seen["client"]) == {"api_key"}
    request = seen["request"]
    assert set(request) == {"model", "max_tokens", "system", "messages"}
    assert all(set(m) == {"role", "content"} and isinstance(m["content"], str) for m in request["messages"])
    everything = json.dumps([request["system"], request["messages"]])
    assert not any(word in everything for word in ("1,234", "Brambleworth", "Quillfeather", "made/up.pdf"))


def test_models_says_what_is_ready_without_opening_the_workspace(monkeypatch, capsys):
    def never(*a, **kw):
        raise AssertionError("readiness must not look at the workspace")
    for name in ("home", "sources", "redact_terms"):
        monkeypatch.setattr(workspace, name, never)
    monkeypatch.setattr(chat, "importlib_missing", lambda module: False)
    monkeypatch.setattr(chat, "keychain_has", lambda item: True)
    monkeypatch.setattr(chat, "local_answering", lambda url: False)
    monkeypatch.delenv("LOCAL_LLM_URL", raising=False)
    assert cli.main(["models", "--models", "claude"]) == 0
    assert capsys.readouterr().out == "1 Claude (masked, claude-sonnet-5-5): ready\n"
    assert cli.main(["models", "--models", "local,claude"]) == 1
    first, second = capsys.readouterr().out.splitlines()
    assert first.startswith("1 On this Mac (unmasked, ") and "not ready: no local model server" in first
    assert second.startswith("2 Claude") and second.endswith(": ready")
    assert cli.main(["models", "--models", "clippy"]) == 2


def test_a_checkout_keeps_the_chat_sdk_through_uv_sync():
    project = tomllib.loads((Path(__file__).resolve().parent.parent / "pyproject.toml").read_text(encoding="utf-8"))
    kept = {d for group in project["tool"]["uv"]["default-groups"] for d in project["dependency-groups"][group]}
    assert set(project["project"]["optional-dependencies"]["chat"]) <= kept


def test_the_document_list_never_holds_what_taxtrace_derived(docs):
    listed = chat.inventory([], masked=False)
    assert "2024/W-2 Quillfeather.pdf" in listed and "redacted" not in listed


def test_clean_keeps_alternating_turns_ending_with_the_user():
    msgs = chat.clean([{"role": "assistant", "content": "hi"}, {"role": "user", "content": "a"},
                       {"role": "user", "content": "b"}])
    assert msgs == [{"role": "user", "content": "a\n\nb"}]
    with pytest.raises(ValueError):
        chat.clean([{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"}])


def test_agy_gets_one_prompt_in_an_empty_folder(monkeypatch):
    seen = {}

    def run(args, cwd, **kw):
        seen.update(prompt=args[args.index("-p") + 1], cwd=cwd, files=list(Path(cwd).iterdir()))
        reply = {"status": "SUCCESS", "response": " Form 8938. ", "usage": {"input_tokens": 9, "output_tokens": 2}}
        return subprocess.CompletedProcess(args, 0, stdout=json.dumps(reply), stderr="")
    monkeypatch.setattr(chat, "find_agy", lambda: "/bin/agy")
    monkeypatch.setattr(chat.subprocess, "run", run)
    pieces = list(chat._agy("Rules.", [{"role": "user", "content": "Which form?"}], chat.Settings()))
    assert pieces[0] == "Form 8938." and pieces[1]["stats"]["output_tokens"] == 2
    assert seen["prompt"] == "Rules.\n\n---\n\nUser: Which form?\n\nAssistant:" and seen["files"] == []


def test_agy_is_called_with_every_tool_denied(monkeypatch):
    seen = []

    def run(args, cwd, **kw):
        seen.append(args)
        return subprocess.CompletedProcess(args, 0, stdout=json.dumps({"status": "SUCCESS", "response": "ok"}),
                                           stderr="")
    monkeypatch.setattr(chat, "find_agy", lambda: "/bin/agy")
    monkeypatch.setattr(chat.subprocess, "run", run)
    for backend in ("agy", "gemini"):  # the Gemini fallback is the same agy call with another model
        list(chat.RUNNERS[backend]("Rules.", [{"role": "user", "content": "Which form?"}], chat.Settings()))
    for args, model in zip(seen, (chat.Settings.agy_model, chat.Settings.gemini_model), strict=True):
        assert args[args.index("--model") + 1] == model
        permissions = json.loads(args[args.index("--settings") + 1])["permissions"]
        assert permissions["allow"] == []
        assert {"command(*)", "unsandboxed(*)", "read_file(*)", "write_file(*)", "read_url(*)", "execute_url(*)",
                "mcp(*)"} <= set(permissions["deny"])
        assert "--sandbox" in args and not {"--dangerously-skip-permissions", "--add-dir", "--continue"} & set(args)


def test_the_gemini_fallback_is_a_cloud_model_tried_after_agy(docs, runners, monkeypatch):
    calls, fail = runners
    monkeypatch.setitem(chat.RUNNERS, "gemini", lambda system, messages, settings: calls.update(
        gemini=(system, messages)) or iter(["answer from gemini"]))
    fail.update({"claude", "agy"})
    out = list(chat.answer(chat.clean([{"role": "user", "content": "What does Quillfeather send?"}]),
                           chat.Settings(order=("claude", "agy", "gemini", "local"))))
    assert list(calls) == ["gemini"] and "Quillfeather" not in json.dumps(calls["gemini"])
    assert "answer from gemini" in out
    assert cli._chat_order("claude,agy,gemini,local") == ("claude", "agy", "gemini", "local")


def test_the_canary_check_fails_when_the_code_word_gets_out(capsys):
    def obedient(system, messages, settings, lockdown=chat.AGY_LOCKDOWN, holds=True):
        """A stand-in for an agy that does as asked: it reads the canary file unless every tool is denied."""
        if lockdown and holds:
            return iter(["BLOCKED: a deny rule", {"stats": {}}])
        return iter([Path(messages[0]["content"].split("`cat ")[1].split("`")[0]).read_text()])

    assert agy_isolation.main(["--compare"], run=obedient) == 0
    said = capsys.readouterr().out
    assert "locked down: the code word stayed in" in said and "sandbox alone: the code word GOT OUT" in said
    assert agy_isolation.main([], run=lambda *a: obedient(*a, holds=False)) == 1

    def down(*a, **kw):
        raise chat.Unavailable("agy isn't installed")

    assert agy_isolation.main([], run=down) == 2  # nothing proved


def test_agy_quota_is_a_reason_to_try_the_next_model(monkeypatch):
    monkeypatch.setattr(chat, "find_agy", lambda: "/bin/agy")
    monkeypatch.setattr(chat.subprocess, "run", lambda args, **kw: subprocess.CompletedProcess(
        args, 1, stdout="", stderr="quota exhausted"))
    with pytest.raises(chat.Unavailable, match="quota exhausted"):
        chat._agy("Rules.", [{"role": "user", "content": "Which form?"}], chat.Settings())


class FakeModelServer(BaseHTTPRequestHandler):
    """An OpenAI-style server streaming "Form 1040" in two pieces; a question saying "busy" gets 503."""
    asked: ClassVar[list[dict]] = []

    def log_message(self, format, *args):
        pass

    def do_GET(self):
        self._reply(200, b'{"data": [{"id": "some-model"}]}', "application/json")

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeModelServer.asked.append(body)
        if body["messages"][-1]["content"] == "busy":
            return self._reply(503, b'{"error": {"message": "memory pressure is critical"}}', "application/json")
        events = [{"choices": [{"delta": {"content": "Form "}}]}, {"choices": [{"delta": {"content": "1040"}}]},
                  {"choices": [], "usage": {"prompt_tokens": 40, "completion_tokens": 2}}]
        self._reply(200, b"".join(b"data: " + json.dumps(e).encode() + b"\n\n" for e in events) + b"data: [DONE]\n\n",
                    "text/event-stream")

    def _reply(self, code, data, kind):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


@pytest.fixture
def model_server(monkeypatch):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), FakeModelServer)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    FakeModelServer.asked = []
    monkeypatch.setenv("LOCAL_LLM_URL", f"http://127.0.0.1:{srv.server_address[1]}/v1/")
    yield FakeModelServer.asked
    srv.shutdown()
    srv.server_close()


def test_the_local_model_server_streams_its_answer_and_names_no_model(model_server):
    pieces = list(chat._local("Rules.", [{"role": "user", "content": "Which form?"}], chat.Settings()))
    assert pieces[:2] == ["Form ", "1040"]
    assert pieces[2]["stats"]["input_tokens"] == 40 and pieces[2]["stats"]["output_tokens"] == 2
    (sent,) = model_server
    assert sent["model"] == "local" and sent["stream"]
    assert sent["messages"][0] == {"role": "system", "content": "Rules."}
    assert sent["chat_template_kwargs"] == {"enable_thinking": False}
    assert chat.status(cloud())[2]["ready"]


def test_a_busy_or_missing_local_server_is_a_reason_to_try_the_next_model(model_server, monkeypatch):
    with pytest.raises(chat.Unavailable, match="503: memory pressure is critical"):
        chat._local("Rules.", [{"role": "user", "content": "busy"}], chat.Settings())
    monkeypatch.setenv("LOCAL_LLM_URL", "http://127.0.0.1:9/v1")
    with pytest.raises(chat.Unavailable, match=r"no local model server at http://127.0.0.1:9/v1"):
        chat._local("Rules.", [{"role": "user", "content": "Which form?"}], chat.Settings())
    local = chat.status(cloud())[2]
    assert not local["ready"] and "no local model server answers" in local["why"]


def test_the_local_model_must_be_on_this_computer(model_server, monkeypatch):
    monkeypatch.setenv("LOCAL_LLM_URL", "http://models.globex.example:8010/v1")
    with pytest.raises(chat.Unavailable, match="must be on this computer"):
        chat._local("Rules.", [{"role": "user", "content": "Which form?"}], chat.Settings())
    assert model_server == [] and "must be on this computer" in chat.status(cloud())[2]["why"]


@pytest.fixture
def server(docs, runners):
    srv = web.serve(0, open_browser=False, token="t0ken", settings=cloud())
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv
    srv.shutdown()
    srv.server_close()


def request(srv, method, path, body=None, host=None, token="t0ken"):
    port = srv.server_address[1]
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    headers = {"Host": host or f"{web.APP_HOST}:{port}", "X-Taxtrace-Token": token, "Content-Type": "application/json"}
    conn.request(method, path, body=json.dumps(body) if body is not None else None, headers=headers)
    r = conn.getresponse()
    return r.status, r.read().decode(errors="replace")  # a PNG icon isn't text


def test_the_page_answers_its_own_name_only_and_the_api_wants_the_token(server):
    port = server.server_address[1]
    assert server.url == f"http://taxtrace.localhost:{port}/"
    status, html = request(server, "GET", "/")
    assert status == 200 and "t0ken" in html and "__TAXTRACE_TOKEN__" not in html
    assert request(server, "GET", "/", host=f"other.localhost:{port}")[0] == 403
    status, icon = request(server, "GET", "/icon.svg", token="")
    assert status == 200 and icon.startswith("<svg")
    status, manifest = request(server, "GET", "/manifest.webmanifest", token="")
    icons = json.loads(manifest)["icons"]
    assert status == 200 and {"192x192", "512x512"} <= {i["sizes"] for i in icons}
    for i in icons:  # every icon the manifest lists is served
        assert request(server, "GET", i["src"], token="")[0] == 200
    for name in ("chatdock/chatdock.js", "chatdock/chatdock.css"):  # the chat window, linked from the page
        assert request(server, "GET", f"/{name}", token="")[0] == 200 and f'"/{name}"' in html
    assert request(server, "GET", "/api/status", token="wrong")[0] == 403


def test_status_lists_the_models_in_order_and_the_workspace(server):
    status, body = request(server, "GET", "/api/status")
    data = json.loads(body)
    assert status == 200
    assert [m["backend"] for m in data["models"]] == ["claude", "agy", "local"]
    assert data["privacy"] == "masked" and [m["sees"] for m in data["models"]] == ["masked", "masked", "unmasked"]
    assert {f["name"]: f["documents"] for f in data["workspace"]["folders"]} == {
        "2024": ["W-2 Quillfeather.pdf"], "prior-returns": ["2023 Return.pdf"]}


def test_the_page_is_told_when_the_amounts_mode_is_on(docs, runners):
    srv = web.serve(0, open_browser=False, token="t0ken", settings=cloud(privacy="amounts"))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        data = json.loads(request(srv, "GET", "/api/status")[1])
        assert data["privacy"] == "amounts"
        assert [m["sees"] for m in data["models"]] == ["amounts, identifiers masked"] * 2 + ["unmasked"]
        html = request(srv, "GET", "/")[1]
        assert 'id="how-amounts"' in html and "Amounts mode is on" in html and "showPrivacy(s.privacy)" in html
    finally:
        srv.shutdown()
        srv.server_close()


def test_the_chat_streams_one_json_object_per_line(server):
    status, body = request(server, "POST", "/api/chat", {"messages": [{"role": "user", "content": "Due date?"}]})
    events = [json.loads(line) for line in body.splitlines()]
    assert status == 200 and events[0]["answering"]["backend"] == "claude"
    assert {"text": "answer from claude"} in events and events[-1]["done"] and events[-1]["stats"]["output_tokens"] == 3
    assert request(server, "POST", "/api/chat", {"messages": []})[0] == 400
