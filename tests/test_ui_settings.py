"""The Settings tab's saved choices (ui_settings.py): what is kept in the workspace, and that a save changes the running
chat. Made-up workspace only; no model is asked and no Keychain item is read."""

from __future__ import annotations

import http.client
import json
import threading
from pathlib import Path

import pytest

from taxtrace import chat, ui_settings, web, workspace


def test_a_saved_choice_is_merged_applied_and_survives_a_restart(workspace_home: Path):
    assert ui_settings.load() == {}
    assert ui_settings.view(chat.Settings())["chat_order"] == "local"  # nothing saved: this Mac only
    ui_settings.save({"chat_order": "cloud"})
    cloud = chat.Settings()
    ui_settings.apply(cloud, ui_settings.load())
    assert cloud.order == ("claude", "agy", "local")
    ui_settings.save({"chat_order": "local"})
    ui_settings.save({"privacy": "amounts"})
    assert ui_settings.load() == {"chat_order": "local", "privacy": "amounts"}
    running = chat.Settings()
    ui_settings.apply(running, ui_settings.load())
    assert running.order == ("local",) and running.privacy == "amounts"
    assert ui_settings.view(running)["chat_order"] == "local"


@pytest.mark.parametrize("change", [{"chat_order": "everything"}, {"privacy": "all"}, {"api_key": "x"}])
def test_an_unknown_setting_or_value_is_refused_and_nothing_is_written(workspace_home: Path, change: dict):
    with pytest.raises(ValueError):
        ui_settings.save(change)
    assert not ui_settings.path().exists()


def test_a_damaged_file_reads_as_nothing_saved_and_is_not_a_document(workspace_home: Path):
    workspace_home.mkdir()
    ui_settings.path().write_text("{not json", encoding="utf-8")
    assert ui_settings.load() == {}
    assert workspace.SETTINGS in workspace.DERIVED


def test_the_settings_endpoint_shows_and_saves_over_http(workspace_home: Path):
    srv = web.serve(0, open_browser=False, token="t0ken")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]

    def call(method: str, body: dict | None = None):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        conn.request(method, "/api/settings", body=json.dumps(body) if body is not None else None,
                     headers={"Host": f"{web.APP_HOST}:{port}", "X-Taxtrace-Token": "t0ken",
                              "Content-Type": "application/json"})
        r = conn.getresponse()
        return r.status, json.loads(r.read())

    try:
        status, shown = call("GET")
        assert status == 200 and shown["chat_order"] == "local" and shown["workspace"] == str(workspace_home)
        status, shown = call("POST", {"chat_order": "local"})
        assert status == 200 and shown["chat_order"] == "local" and shown["saved"] == ["chat_order"]
        assert call("POST", {"chat_order": "nope"})[0] == 400
    finally:
        srv.shutdown()
        srv.server_close()
