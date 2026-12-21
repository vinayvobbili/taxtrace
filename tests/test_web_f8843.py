"""The page's Form 8843 helper: its token, its answers and the PDF it returns (a made-up Initech University student)."""

from __future__ import annotations

import http.client
import io
import json
import threading

import pytest
from pypdf import PdfReader
from test_f8843 import STUDENT

from taxtrace import web


@pytest.fixture
def server():
    srv = web.serve(0, open_browser=False, token="t0ken")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv
    srv.shutdown()
    srv.server_close()


def call(srv, path, body=None, token="t0ken"):
    port = srv.server_address[1]
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    headers = {"Host": f"{web.APP_HOST}:{port}", "X-Taxtrace-Token": token, "Content-Type": "application/json"}
    conn.request("POST" if body is not None else "GET", path, json.dumps(body) if body is not None else None, headers)
    r = conn.getresponse()
    return r.status, r.getheader("Content-Type"), r.read()


def test_the_helper_wants_the_token_and_returns_a_filled_pdf(server):
    assert call(server, "/api/8843/pdf", STUDENT, token="wrong")[0] == 403
    status, kind, data = call(server, "/api/8843/pdf", {**STUDENT, "passport_number": "TESTPASS1"})
    assert (status, kind) == (200, "application/pdf")
    got = PdfReader(io.BytesIO(data)).get_fields()
    assert got["topmostSubform[0].Page1[0].f1_13[0]"]["/V"] == "TESTPASS1"


def test_the_reasoning_and_the_filing_dates(server):
    status, _, data = call(server, "/api/8843/check", STUDENT)
    reply = json.loads(data)
    assert status == 200 and reply["excluded"] == 300 and reply["resident"] is False and reply["total"] == "0"
    info = json.loads(call(server, "/api/8843/info")[2])
    assert (info["year"], info["due_no_wages"]) == (2026, "June 15, 2027")


def test_past_five_years_the_reply_says_so_and_the_no_intent_tick_changes_line_4b(server):
    old = {**STUDENT, "first_exempt_year": 2021}
    plain = json.loads(call(server, "/api/8843/check", old)[2])
    ticked = json.loads(call(server, "/api/8843/check", {**old, "no_intent": True})[2])
    assert (plain["over_five"], plain["excluded"]) == (True, 0)
    assert (ticked["excluded"], any("attach a statement" in n for n in ticked["notes"])) == (300, True)
    assert json.loads(call(server, "/api/8843/check", STUDENT)[2])["over_five"] is False


def test_a_wrong_answer_is_a_400_that_doesnt_echo_it(server):
    status, _, data = call(server, "/api/8843/check", {**STUDENT, "visa": "SECRETVISA"})
    assert status == 400 and b"SECRETVISA" not in data
