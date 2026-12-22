"""Ask about your return in plain words, on the page `taxtrace ui` serves.

Three models, tried in order until one answers:

- claude: Anthropic's API (pip install 'taxtrace[chat]'), with ANTHROPIC_API_KEY or a macOS Keychain item
  holding the key.
- agy: Google's Antigravity CLI, on its subscription's quota.
- local: a model on this Mac, behind any OpenAI-compatible server at http://127.0.0.1:8010/v1 (LOCAL_LLM_URL
  points elsewhere on this computer): vllm-mlx, mlx_lm.server, LM Studio. One server holds the one copy of the
  model and queues every program's requests, so taxtrace never loads a model itself.

Claude and agy only ever see masked text. Before anything is sent to them, the instructions, the workspace
listing and every message of the conversation go through the same masking `taxtrace redact` uses: digits
become #, and names, streets and towns become runs of *. A question that holds one of your values (an amount,
or a word from redact-terms.txt) isn't sent to them at all: the local model answers it, and the page says why.

`--privacy amounts` (opt-in) lets amounts through: money, rates and ordinary recent dates that
`redact.redact_amounts` positively recognises reach Claude and agy as they are, with the figures taxtrace saved
(to-dos, moves, job change, stock sales) masked the same way. Identifiers stay masked: SSNs, EINs, account,
routing and policy numbers, birth dates, names, places and redact-terms.txt words. A question that still holds
one (a number that isn't money, or a listed name) goes only to the local model, as before.

The chat reads only what it's given and has no tools: it can't open a document, change a file or file anything. A
question about where a figure comes from is traced by taxtrace itself (cite.py): the model gets the field's label, form,
box, document name (masked as the document list is) and page, never the value, and only phrases the answer.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from . import cite, redact, review, text, workspace

BACKENDS = ("local",)  # the default order: this Mac only; the cloud orders are a choice in the Settings tab
# What a cloud model may see: "masked" (the default: every digit) or "amounts" (money kept, identifiers masked)
PRIVACY = ("masked", "amounts")
MAX_FIGURES = 12000  # characters of saved figures sent with a question in the amounts mode
MAX_TODO = 60
# Every model the order may name: "gemini" is agy again with a Gemini model, a fallback when agy's Claude quota is
# used up (`--models claude,agy,gemini,local`).
KNOWN = ("claude", "agy", "gemini", "local")
LABELS = {"claude": "Claude", "agy": "Antigravity (agy)", "gemini": "Antigravity (Gemini)", "local": "On this Mac"}
CLOUD = {"claude", "agy", "gemini"}
TRACED = "taxtrace (no model)"  # who answers a where-question when no model can: the traced fields, as they are
KEYCHAIN = "anthropic"  # the Keychain item (its service name) holding the Anthropic API key
LOCAL_URL = "http://127.0.0.1:8010/v1"  # the local model server, unless LOCAL_LLM_URL names another
LOOPBACK = {"127.0.0.1", "localhost", "::1"}  # the local model gets unmasked data, so its server must be here
# Where agy's installer and Homebrew put it: a launchd service's PATH has neither.
AGY_PLACES = ("~/.local/bin/agy", "/opt/homebrew/bin/agy", "/usr/local/bin/agy")
# What agy may do while it answers: nothing. What it reads (the conversation, the document list) can carry someone
# else's words that try to instruct it. --sandbox and an empty folder alone don't stop that: whatever your own agy
# settings allow (`cat`, say) would still run and could read any file, your unmasked documents among them. A deny
# rule beats every allow rule, and --settings holds for this call only (nothing is saved).
# scripts/agy_isolation.py checks it on your machine with a made-up code word.
AGY_DENIED = ("command", "unsandboxed", "read_file", "write_file", "read_url", "execute_url", "mcp")
AGY_LOCKDOWN = {"permissions": {"allow": [], "deny": [f"{action}(*)" for action in AGY_DENIED]},
                "enableTerminalSandbox": True}
MAX_MESSAGE = 8000
MAX_LISTED = 200  # documents named in the instructions; the rest are counted

SYSTEM = """You are the assistant inside taxtrace, a tool that prepares the user's US federal and state income \
tax return from their own documents, on their own computer. Help them understand tax rules and forms, what each \
of their documents is for, and what to check or ask before they enter the return.

Rules:
- For a tax rule, name the form, line, schedule or IRS publication it comes from and the tax year it applies \
to. If the answer turns on facts you don't have, say which.
- Facts about the user come only from the data below and their messages. Never invent amounts, documents or \
circumstances.
- A judgment call (an election, a repair or an improvement, which year something belongs to) is the user's: \
lay out the options and what each needs, and leave the choice to them.
- You can't open documents, change files or file anything. Say so if asked.
- Earlier answers in the conversation may have come from a much smaller model on the user's computer, not \
from you. If one of them is wrong, say what's wrong and why, without calling it your own.
- {masking}
- Be concise and concrete: short paragraphs or bullets.

Today is {today}.

{context}"""

MASKED = ("Everything below and in the user's messages has been masked on their computer before reaching you: # "
          "stands for a digit and a run of * for a word that could identify someone (a name, a street, a town). "
          "Work with what's left, and never guess what was masked. If a question needs the real values, say "
          "that the model on their Mac can answer it.")
AMOUNTS = ("Everything below and in the user's messages has been masked on their computer before reaching you, "
           "except amounts, percentages, tax years and ordinary dates, which are real. Identifiers are masked: # "
           "stands for a digit (an SSN, an EIN, an account or policy number, a birth date) and a run of * for a word "
           "that could identify someone (a name, a street, a town, a payer). Work with what's left, and never guess "
           "what was masked.")
UNMASKED = "The data below is the user's own and unmasked: it never leaves their computer."


class Unavailable(RuntimeError):
    """A model can't answer here (not installed, no key, quota used up): the next one in the order is tried."""


@dataclass
class Settings:
    order: tuple[str, ...] = BACKENDS
    keychain: str = KEYCHAIN
    claude_model: str = "claude-sonnet-5-5"  # quick, conversational replies
    agy_model: str = "claude-sonnet-5-5-medium"  # `agy models` lists the ids
    gemini_model: str = "gemini-4-neon-medium"  # the "gemini" model: agy with this one
    local_url: str = ""  # "": LOCAL_LLM_URL, or LOCAL_URL. The server picks the model.
    max_tokens: int = 1500
    max_turns: int = 24  # the most recent messages sent with each question
    agy_timeout: float = 180.0
    local_timeout: float = 900.0  # a question can wait in the server's line behind other programs
    privacy: str = "masked"  # one of PRIVACY

    def __post_init__(self):
        if self.privacy not in PRIVACY:
            raise ValueError(f"privacy is one of {', '.join(PRIVACY)}, not {self.privacy!r}")

    @property
    def amounts(self) -> bool:
        return self.privacy == "amounts"

    def model(self, backend: str) -> str:
        return {"claude": self.claude_model, "agy": self.agy_model, "gemini": self.gemini_model,
                "local": "the local model server"}[backend]

    def server(self) -> str:
        return (self.local_url or os.environ.get("LOCAL_LLM_URL") or LOCAL_URL).rstrip("/")


def clean(messages, turns: int = Settings.max_turns) -> list[dict]:
    """The conversation from the page, its last `turns` messages: alternating user and assistant turns, ending
    with the user's."""
    if not isinstance(messages, list) or not messages:
        raise ValueError("send messages: [{role, content}, ...]")
    out: list[dict] = []
    for m in messages[-turns:]:
        if not (isinstance(m, dict) and m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str)):
            raise ValueError("each message needs a role (user or assistant) and text content")
        body = m["content"].strip()[:MAX_MESSAGE]
        if not body:
            continue
        if out and out[-1]["role"] == m["role"]:
            out[-1]["content"] += "\n\n" + body
        else:
            out.append({"role": m["role"], "content": body})
    while out and out[0]["role"] != "user":
        out.pop(0)
    if not out or out[-1]["role"] != "user":
        raise ValueError("the last message must be the user's")
    return out


def _masking(body: str, terms: list[str], amounts: bool) -> redact.Redaction:
    return redact.redact_amounts(body, terms) if amounts else redact.redact(body, terms, bare_years=True)


def mask(body: str, terms: list[str], amounts: bool = False) -> str:
    """What a cloud model is sent in place of `body`. A year on its own is kept: in a question it's a tax year.
    With `amounts`, money, rates and ordinary dates are kept too (the opt-in mode)."""
    return _masking(body, terms, amounts).text


def private_reason(question: str, terms: list[str], amounts: bool = False) -> str:
    """Why `question` stays on this Mac (it holds an amount or a configured name; with `amounts`, a number that
    isn't money), or "" when masking it loses nothing of yours."""
    if _masking(question, terms, amounts).numbers_masked:
        if amounts:
            return ("Your question has a number in it that isn't an amount (an account number, an ID or a birth "
                    "date, say), so the model on this Mac answers it.")
        return "Your question has an amount or account number in it, so the model on this Mac answers it."
    if redact.mask_terms(question, terms) != question:
        return "Your question names someone from redact-terms.txt, so the model on this Mac answers it."
    return ""


def inventory(terms: list[str], masked: bool) -> str:
    """The workspace's documents, folder by folder: masked for a cloud model, as they are for the local one.
    Names only: nothing is opened, so no password is asked for."""
    root = workspace.home()
    docs = text.documents(workspace.sources())
    if not docs:
        return "## The user's documents\nNone in the workspace yet (taxtrace import adds them)."
    lines = [f"## The user's documents ({len(docs)}, by folder)"]
    for doc in docs[:MAX_LISTED]:
        rel = str(doc.relative_to(root)) if doc.is_relative_to(root) else doc.name
        lines.append("- " + (redact.redact(rel, terms, bare_years=True).text if masked else rel))
    if len(docs) > MAX_LISTED:
        lines.append(f"- …and {len(docs) - MAX_LISTED} more")
    return "\n".join(lines)


def figures() -> str:
    """What taxtrace already worked out and saved (the to-dos, the year's moves, the job change and the stock sales),
    for the amounts mode: review's views, with review's masking switched to keep money and dates and mask the rest.
    Nothing is read from a document here; an empty string when nothing is saved."""
    parts = []
    for title, view in (("To-dos, open, by due date", review.todo_list), ("Tax-saving moves", review.moves_list),
                        ("Job change", review.jobchange_list), ("Stock sales", review.sales_list)):
        try:
            found = view(amounts=True)
        except (ValueError, KeyError, TypeError, OSError, workspace.InsideGitRepo):  # another version's file: left out
            continue
        if found.get("exists"):
            if "items" in found:
                found = {**found, "items": found["items"][:MAX_TODO]}
            parts.append((title, found))
    if not parts:
        return ""
    body = "\n\n".join(f"### {title}\n{json.dumps(data, ensure_ascii=False, separators=(',', ':'))}"
                       for title, data in parts)
    if len(body) > MAX_FIGURES:
        body = body[:MAX_FIGURES] + "\n…(cut short)"
    return ("## What taxtrace worked out (saved figures; amounts and dates real, identifiers masked)\n" + body)


def system_prompt(context: str, masked: bool, today: date | None = None, amounts: bool = False) -> str:
    masking = (AMOUNTS if amounts else MASKED) if masked else UNMASKED
    return SYSTEM.format(masking=masking, today=(today or date.today()).isoformat(), context=context.strip())


def answer(messages: list[dict], settings: Settings | None = None, masked: bool = False) -> Iterator[str | dict]:
    """The reply in pieces as it's written, from the first model in the order that can answer. Dicts along the
    way: {"note"} when a model is skipped and why, {"answering"} once one starts (which, its model, and for a cloud
    model the masked question it was sent), and {"stats"} at the end.

    A question holding the user's values goes to the model on this Mac, with {"offer"}: the question as a cloud
    model would get it. The local model is far smaller, so the page offers to ask again with `masked`: the
    question then goes down the whole order, its values masked like everything else a cloud model is sent."""
    settings = settings or Settings()
    amounts = settings.amounts
    terms = workspace.redact_terms()
    question = messages[-1]["content"]
    why_local = "" if masked else private_reason(question, terms, amounts)
    order = ("local",) if why_local else tuple(b for b in settings.order if b in RUNNERS)
    if why_local:
        yield {"note": why_local}
        if any(b in CLOUD for b in settings.order):
            yield {"offer": mask(question, terms, amounts)}
    # The amounts mode adds the saved figures, identifiers masked, for every model: the local one loses nothing by it.
    # The document list stays fully masked for a cloud model either way: a file name can carry an account number.
    saved = figures() if amounts else ""
    # "Where does my mortgage interest come from?": taxtrace traces it itself (cite.py), the model only phrases it
    traced = where_from(question)
    if traced is not None:
        cite.remember(traced)  # the page may open these documents, and no others
        yield {"cite": cite.for_page(traced)}
    skipped: list[str] = []
    for backend in order:
        cloud = backend in CLOUD
        sent = ([{"role": m["role"], "content": mask(m["content"], terms, amounts)} for m in messages] if cloud
                else messages)
        context = inventory(terms, masked=cloud) + (f"\n\n{saved}" if saved else "")
        if traced is not None:
            context += "\n\n" + cite.context(traced, terms, masked=cloud)
        system = system_prompt(context, masked=cloud, amounts=amounts)
        try:
            pieces = RUNNERS[backend](system, sent, settings)
            first = next(pieces, "")
        except Exception as e:  # nothing written yet, so the next model can still take the whole question
            why = str(e) if isinstance(e, Unavailable) else f"{type(e).__name__}: {e}"
            skipped.append(f"{LABELS[backend]}: {why}.")
            yield {"note": f"{LABELS[backend]} couldn't answer: {why}"}
            continue
        yield {"answering": {"backend": backend, "label": LABELS[backend], "model": settings.model(backend),
                             "local": not cloud, **({"sent": sent[-1]["content"]} if cloud else {})}}
        if first:
            yield first
        yield from pieces
        return
    if traced is not None:  # no model, but taxtrace traced the answer itself
        yield {"answering": {"backend": "taxtrace", "label": TRACED, "model": "the entry sheet", "local": True}}
        yield cite.plain(traced)
        return
    raise Unavailable("no model could answer. " + " ".join(skipped))


def where_from(question: str) -> cite.Citation | None:
    """The document and page a where-question points to (cite.py), None for any other question or when the saved
    readings can't be read (another version's file): the chat then answers as before."""
    try:
        return cite.resolve(question)
    except (ValueError, KeyError, TypeError, OSError, workspace.InsideGitRepo):
        return None


# -- the models

def api_key(item: str) -> str:
    """The Anthropic API key: ANTHROPIC_API_KEY, or the Keychain item `item`. Kept in this process only."""
    if key := os.environ.get("ANTHROPIC_API_KEY"):
        return key
    if sys.platform != "darwin" or not item:
        raise Unavailable("set ANTHROPIC_API_KEY before taxtrace ui")
    from . import gate

    if gate.adopted(item, ""):  # Apple Watch or Touch ID approves the read
        key = gate.read(item, "", "read the Anthropic API key for the taxtrace chat") or ""
    else:
        r = subprocess.run(["security", "find-generic-password", "-s", item, "-w"], capture_output=True, text=True)
        key = "" if r.returncode else r.stdout
    if not key.strip():
        raise Unavailable(f"no API key in the Keychain item {item!r}, or its read wasn't approved: add one with "
                          f"security add-generic-password -s {item} -a \"$USER\" -w")
    os.environ["ANTHROPIC_API_KEY"] = key.strip()
    return os.environ["ANTHROPIC_API_KEY"]


def _claude(system: str, messages: list[dict], settings: Settings) -> Iterator[str | dict]:
    try:
        import anthropic
    except ImportError:
        raise Unavailable("needs: pip install 'taxtrace[chat]'") from None
    client = anthropic.Anthropic(api_key=api_key(settings.keychain))
    return _claude_pieces(client.messages.stream(model=settings.claude_model, max_tokens=settings.max_tokens,
                                                 system=system, messages=messages))


def _claude_pieces(manager) -> Iterator[str | dict]:
    with manager as stream:  # the request goes out here: a bad key or an overload fails before any text
        yield from stream.text_stream
        usage = stream.get_final_message().usage
        yield {"stats": {"input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens}}


def find_agy() -> str | None:
    if found := shutil.which("agy"):
        return found
    for place in AGY_PLACES:
        p = Path(place).expanduser()
        if p.is_file() and os.access(p, os.X_OK):
            return str(p)
    return None


def transcript(system: str, messages: list[dict]) -> str:
    """One prompt for a model that takes no system prompt or turns: the instructions, then the conversation."""
    turns = "\n\n".join(f"{'User' if m['role'] == 'user' else 'Assistant'}: {m['content']}" for m in messages)
    return f"{system}\n\n---\n\n{turns}\n\nAssistant:"


def _gemini(system: str, messages: list[dict], settings: Settings) -> Iterator[str | dict]:
    """agy with its Gemini model: the same call, the same lockdown."""
    return _agy(system, messages, settings, model=settings.gemini_model)


def _agy(system: str, messages: list[dict], settings: Settings,
         lockdown: dict | None = AGY_LOCKDOWN, model: str = "") -> Iterator[str | dict]:
    """`lockdown` is None only for the isolation check's comparison run."""
    exe = find_agy()
    if not exe:
        raise Unavailable("the Antigravity CLI (agy) isn't installed")
    args = [exe, "-p", transcript(system, messages), "--output-format", "json", "--model", model or settings.agy_model,
            "--sandbox", "--disable-slash-commands", "--print-timeout", f"{max(int(settings.agy_timeout) - 10, 10)}s"]
    if lockdown:
        args += ["--settings", json.dumps(lockdown)]
    with tempfile.TemporaryDirectory(prefix="agy-") as empty:  # nothing of the user's for it to read
        try:
            done = subprocess.run(args, cwd=empty, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                  timeout=settings.agy_timeout)
        except subprocess.TimeoutExpired:
            raise Unavailable(f"no answer within {settings.agy_timeout:g}s") from None
        except OSError as e:
            raise Unavailable(f"couldn't start: {e}") from e
    try:
        reply = json.loads(done.stdout or "")
    except ValueError:
        reply = None
    if done.returncode or not isinstance(reply, dict) or reply.get("status") != "SUCCESS":
        detail = (done.stderr or done.stdout or "no output").strip()[:300]
        raise Unavailable(f"exit {done.returncode}: {detail}")
    used = reply.get("usage") or {}
    return iter([str(reply.get("response") or "").strip(),
                 {"stats": {"input_tokens": int(used.get("input_tokens") or 0),
                            "output_tokens": int(used.get("output_tokens") or 0)}}])


def local_problem(url: str) -> str:
    """Why `url` can't be the local model's server, or "". It gets the user's values unmasked, so it must be on
    this computer."""
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return f"the local model server's address {url!r} isn't a URL"
    if parts.hostname not in LOOPBACK:
        return f"the local model server must be on this computer (127.0.0.1 or localhost), not {parts.hostname}"
    return ""


def local_answering(url: str) -> bool:
    """Whether a server answers at `url` (its model list, which never loads a model)."""
    try:
        with urllib.request.urlopen(f"{url}/models", timeout=2) as reply:
            return reply.status == 200
    except (OSError, ValueError):
        return False


def _server_says(e: urllib.error.HTTPError) -> str:
    try:
        body = json.loads(e.read() or b"{}")
    except ValueError:
        body = {}
    error = body.get("error") if isinstance(body, dict) else None
    message = error.get("message") if isinstance(error, dict) else error or (body.get("detail") if body else "")
    return str(message or e.reason).strip()[:300]


def _local(system: str, messages: list[dict], settings: Settings) -> Iterator[str | dict]:
    """The local model server, streamed. It names the model itself; the request only turns thinking off, which a
    template without that switch ignores."""
    url = settings.server()
    if problem := local_problem(url):
        raise Unavailable(problem)
    body = {"model": "local", "messages": [{"role": "system", "content": system}, *messages],
            "max_tokens": settings.max_tokens, "stream": True, "stream_options": {"include_usage": True},
            "chat_template_kwargs": {"enable_thinking": False}}
    request = urllib.request.Request(f"{url}/chat/completions", json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
    began = time.monotonic()
    try:
        reply = urllib.request.urlopen(request, timeout=settings.local_timeout)
    except urllib.error.HTTPError as e:
        raise Unavailable(f"the local model server answered {e.code}: {_server_says(e)}") from None
    except (OSError, ValueError) as e:
        why = getattr(e, "reason", e)
        raise Unavailable(f"no local model server at {url} ({why}); start one there, or set LOCAL_LLM_URL") from None
    return _local_pieces(reply, began)


def _local_pieces(reply, began: float) -> Iterator[str | dict]:
    """Text from the server's events (`data: {...}` lines) as it comes, then the token counts."""
    used: dict = {}
    with reply:
        for raw in reply:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            chunk = json.loads(data)
            if chunk.get("error"):
                raise Unavailable(f"the local model server stopped: {chunk['error']}")
            used = chunk.get("usage") or used
            for choice in chunk.get("choices") or ():
                if piece := (choice.get("delta") or {}).get("content"):
                    yield piece
    output = int(used.get("completion_tokens") or 0)
    seconds = time.monotonic() - began
    yield {"stats": {"input_tokens": int(used.get("prompt_tokens") or 0), "output_tokens": output,
                     **({"tokens_per_sec": round(output / seconds, 1)} if output and seconds > 0 else {})}}


RUNNERS: dict[str, Callable[[str, list[dict], Settings], Iterator[str | dict]]] = {
    "claude": _claude, "agy": _agy, "gemini": _gemini, "local": _local}


def status(settings: Settings | None = None) -> list[dict]:
    """Each model in the order, whether it looks ready and why not. Only looks: no key is read and no model is
    asked anything (the local server is asked only for its model list)."""
    settings = settings or Settings()
    out = []
    for backend in settings.order:
        why = ""
        if backend == "claude":
            if importlib_missing("anthropic"):
                why = "needs: pip install 'taxtrace[chat]'"
            elif not os.environ.get("ANTHROPIC_API_KEY") and not keychain_has(settings.keychain):
                why = f"no ANTHROPIC_API_KEY, and no Keychain item {settings.keychain!r}"
        elif backend in ("agy", "gemini"):
            why = "" if find_agy() else "the Antigravity CLI (agy) isn't installed"
        elif backend == "local":
            url = settings.server()
            why = local_problem(url) or ("" if local_answering(url) else f"no local model server answers at {url}")
        cloud = backend in CLOUD
        out.append({"backend": backend, "label": LABELS[backend], "model": settings.model(backend),
                    "cloud": cloud, "sees": sees(cloud, settings), "ready": not why, "why": why})
    return out


def sees(cloud: bool, settings: Settings) -> str:
    """What a model is shown, in a few words: for `taxtrace models` and the page."""
    if not cloud:
        return "unmasked"
    return "amounts, identifiers masked" if settings.amounts else "masked"


def importlib_missing(module: str) -> bool:
    try:
        return importlib.util.find_spec(module) is None
    except (ImportError, ValueError):
        return True


def keychain_has(item: str) -> bool:
    """Whether the Keychain holds `item`, asked without -w: its attributes only, so macOS doesn't prompt."""
    if sys.platform != "darwin" or not item:
        return False
    return subprocess.run(["security", "find-generic-password", "-s", item], capture_output=True).returncode == 0
