"""The chat window is chatdock's, copied in by `chatdock vendor taxtrace/static/chatdock`: a change to it is made in
chatdock and copied again, never by hand here. What the page sends through it is only the conversation's words."""

import hashlib
import json
import shutil
import subprocess
from importlib import resources

import pytest

from taxtrace import web

DOCK = resources.files("taxtrace").joinpath("static", "chatdock")
REQUEST = ("// -- the chat's request", "// -- end of the chat's request")


def test_the_chat_window_files_are_chatdocks_as_copied():
    manifest = json.loads(DOCK.joinpath("chatdock.json").read_text(encoding="utf-8"))
    assert manifest["name"] == "chatdock" and set(manifest["files"]) == {"chatdock.js", "chatdock.css"}
    for name, sha in manifest["files"].items():
        assert hashlib.sha256(DOCK.joinpath(name).read_bytes()).hexdigest() == sha, (
            f"{name} was edited by hand: change chatdock, then run chatdock vendor taxtrace/static/chatdock")


@pytest.mark.skipif(shutil.which("node") is None, reason="node isn't installed")
def test_the_page_sends_only_the_words_of_the_conversation_and_the_masked_flag():
    """The server masks what reaches a cloud model (chat.py); anything else the window kept on a reply (what a model
    was sent, notes, the offer) or an app might add to a request never leaves the page."""
    page = web.page("t0ken").decode()
    code = page.split(REQUEST[0])[1].split("\n", 1)[1].split(REQUEST[1])[0]
    history = [{"role": "user", "content": "Due date?"},
               {"role": "assistant", "content": "April.", "sent": "Due date?", "notes": ["n"], "offer": "x",
                "local": True}]
    probe = (f"const m = {json.dumps(history)};"
             "console.log(JSON.stringify([chatBody(m),"
             " chatBody(m, { masked: true, company: 'Initech', page: 'p' })]));")
    run = subprocess.run(["node", "-e", code + probe], capture_output=True, text=True, check=True)
    plain, masked = (json.loads(s) for s in json.loads(run.stdout))
    words = [{"role": "user", "content": "Due date?"}, {"role": "assistant", "content": "April."}]
    assert plain == {"messages": words, "masked": False}
    assert masked == {"messages": words, "masked": True}
    assert "body: chatBody(messages, extra)" in page
