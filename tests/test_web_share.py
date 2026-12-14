"""The view-only page (`taxtrace ui --view budget,insights`): it answers only what those tabs read, refuses every
change and every other route, and leaves folder paths and file names out. Made-up workspaces only (Initech)."""

from __future__ import annotations

import http.client
import json
import plistlib
import threading

import pytest
from test_insights import home  # noqa: F401 (a fixture: a filed Initech return)
from test_service import launchd  # noqa: F401 (a fixture: launchctl faked)
from test_web_budget import imported  # noqa: F401 (a fixture: a made-up budget with a month imported)

from taxtrace import cli, service, share, web


@pytest.fixture
def server():
    srv = web.serve(0, open_browser=False, token="t0ken", views=("budget", "insights"))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv
    srv.shutdown()
    srv.server_close()


def call(srv, method, path, body=None, token="t0ken"):
    port = srv.server_address[1]
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    data = json.dumps(body).encode() if body is not None else None
    conn.request(method, path, body=data, headers={"Host": f"{web.APP_HOST}:{port}", "X-Taxtrace-Token": token,
                                                   "Content-Type": "application/json"})
    r = conn.getresponse()
    return r.status, r.read()


@pytest.mark.parametrize("path", ["/api/budget", "/api/budget/payments?line=unmatched", "/api/budget/sheet",
                                  "/api/insights", "/", "/icon.svg", "/manifest.webmanifest"])
def test_the_two_tabs_and_the_page_answer(server, imported, home, path):  # noqa: F811
    status, body = call(server, "GET", path)
    assert status == 200, body
    assert str(home) not in body.decode()  # no folder path on this computer


@pytest.mark.parametrize("method,path", [
    ("GET", "/api/status"), ("GET", "/api/todo"), ("GET", "/api/moves"), ("GET", "/api/entry"),
    ("GET", "/api/settings"), ("GET", "/api/a-route-added-later"), ("GET", "/static/page/core.js"),
    ("POST", "/api/todo/done"), ("POST", "/api/todo/undo"), ("POST", "/api/settings"), ("POST", "/api/chat"),
    ("POST", "/api/import?name=a.pdf"), ("POST", "/api/budget"), ("POST", "/"),
])
def test_writes_chat_documents_and_other_tabs_are_refused(server, imported, method, path):  # noqa: F811
    status, body = call(server, method, path, {"line": 1, "text": "x", "messages": [{"role": "user", "content": "hi"}]}
                        if method == "POST" else None)
    assert status == 403 and json.loads(body) == {"error": "this page is view only"}


def test_the_token_and_host_checks_still_hold(server, imported):  # noqa: F811
    assert call(server, "GET", "/api/budget", token="wrong")[0] == 403
    port = server.server_address[1]
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    conn.request("GET", "/api/budget", headers={"Host": f"evil.example:{port}", "X-Taxtrace-Token": "t0ken"})
    assert conn.getresponse().status == 403


def test_no_other_site_can_frame_the_page(server):
    # A framed page carries its token: another site could steer clicks on it (clickjacking)
    port = server.server_address[1]
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    conn.request("GET", "/", headers={"Host": f"{web.APP_HOST}:{port}"})
    r = conn.getresponse()
    assert r.getheader("X-Frame-Options") == "DENY"
    assert "frame-ancestors 'none'" in (r.getheader("Content-Security-Policy") or "")


def test_the_page_is_told_its_tabs_and_the_full_page_is_not(server):
    assert b'const VIEW_ONLY = ["budget", "insights"];' in call(server, "GET", "/")[1]
    assert b"const VIEW_ONLY = null;" in web.page("t0ken")


def test_insights_and_the_sheet_check_lose_their_file_names(server, home):  # noqa: F811
    body = call(server, "GET", "/api/insights")[1].decode()
    assert "Return Initech" not in body and share.FILED in body
    sheet = share.scrub("/api/budget/sheet", {"state": "unavailable", "reason": "can't read /made/up/budget/a.csv",
                                              "files": ["sheet-exports/tracker.csv"], "diffs": [{"file": "x/y.csv"}]})
    assert sheet["files"] == ["tracker.csv"] and sheet["diffs"][0]["file"] == "y.csv" and "/" not in sheet["reason"]


def test_view_names_are_checked():
    assert share.parse("Insights, budget") == ("insights", "budget")
    for bad in ("", "budget,todo", "settings"):
        with pytest.raises(ValueError):
            share.parse(bad)


def test_the_view_only_service_is_a_second_login_item(launchd, capsys):  # noqa: F811
    assert cli.main(["service", "install"]) == 0
    assert cli.main(["service", "install", "--view", "budget,insights", "--port", "8800"]) == 0
    label = service.label_for(("budget", "insights"))
    assert "#budget" in capsys.readouterr().out
    job = plistlib.loads(service.plist_path(label).read_bytes())
    assert job["Label"] == label != service.LABEL
    assert job["ProgramArguments"][-2:] == ["--view", "budget,insights"]
    assert job["StandardOutPath"] != str(service.log_path())
    assert service.plist_path().exists()  # the full page's is still there
    assert cli.main(["service", "uninstall", "--view", "budget,insights"]) == 0
    assert service.plist_path().exists() and not service.plist_path(label).exists()
