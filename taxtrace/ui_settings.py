"""The Settings tab's saved choices: who answers the chat, and what a cloud model is shown.

They are kept in settings.json in the workspace (no key, password or amount is ever written there) and read when
`taxtrace ui` starts; saving from the page changes the running server at once. With no file the server keeps what
`taxtrace ui --models/--privacy` (or the launchd service) started it with. The page's own choices (theme, width,
Tuck, the budget's layout) live in the browser, not here.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from . import __version__, chat, workspace

FILE = workspace.SETTINGS
# The chat's orders on offer, by the name the page sends: [models in the order tried, a few words for the page].
ORDERS = {
    "local": (("local",), "This Mac only"),
    "cloud": (("claude", "agy", "local"), "Claude, then agy, then this Mac"),
    "cloud-gemini": (("claude", "agy", "gemini", "local"), "Claude, agy, agy with Gemini, then this Mac"),
}
KEYS = {"chat_order": tuple(ORDERS), "privacy": chat.PRIVACY}


def path() -> Path:
    return workspace.home() / FILE


def load() -> dict:
    """The saved choices; nothing for a file that is missing, unreadable or holds a value it doesn't know."""
    try:
        saved = json.loads(path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in saved.items() if k in KEYS and v in KEYS[k]} if isinstance(saved, dict) else {}


def save(changes: dict) -> dict:
    """Merge `changes` into the file and return what is saved. Raises ValueError for a name or value it doesn't know."""
    for k, v in changes.items():
        if k not in KEYS or v not in KEYS[k]:
            raise ValueError(f"{k} can't be set to {v!r}" if k in KEYS else f"there is no setting called {k}")
    merged = {**load(), **changes}
    target = path()
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix(".tmp")
    temp.write_text(json.dumps(merged, indent=2) + "\n", encoding="utf-8")
    os.replace(temp, target)
    return merged


def apply(settings: chat.Settings, saved: dict) -> None:
    """Put the saved choices on the running chat's settings."""
    if "chat_order" in saved:
        settings.order = ORDERS[saved["chat_order"]][0]
    if "privacy" in saved:
        settings.privacy = saved["privacy"]


def order_name(order: tuple[str, ...]) -> str:
    """The page's name for an order, or "custom" for one started by hand with another --models."""
    return next((name for name, (models, _) in ORDERS.items() if models == tuple(order)), "custom")


def view(settings: chat.Settings) -> dict:
    """What the Settings tab shows. Looks at nothing else: no model is asked and no Keychain item is read."""
    home = workspace.home()
    return {"chat_order": order_name(settings.order), "order": list(settings.order), "privacy": settings.privacy,
            "saved": sorted(load()),
            "orders": [{"id": k, "label": label, "models": list(m)} for k, (m, label) in ORDERS.items()],
            "workspace": str(home), "workspace_exists": home.is_dir(), "settings_file": str(path()),
            "todo": str(home / workspace.TODO), "version": __version__}
