"""`taxtrace ui --view budget,insights`: a view-only page that shows only the named tabs.

The server enforces it, default-deny: only GET, and only the page itself, its icons and scripts, and the read routes
that the named tabs load. Every other route answers 403, a route added later included, until it is listed here. The
replies leave out what the tabs don't need from this computer: folder paths and the names of the files read.
"""

from __future__ import annotations

from pathlib import PurePath

# Each tab a view-only page can show, and the read routes it loads (nothing else answers)
ROUTES = {
    "budget": ("/api/budget", "/api/budget/payments", "/api/budget/sheet"),
    "insights": ("/api/insights",),
}
SHELL = ("/", "/index.html", "/favicon.ico")
NO_FOLDER = "the workspace's budget folder"
FILED = "as taxtrace read it"


def parse(spec: str) -> tuple[str, ...]:
    """The tabs named in `--view` ("budget,insights"), in that order; the first one opens. Unknown names fail."""
    views = tuple(dict.fromkeys(v.strip().lower() for v in spec.split(",") if v.strip()))
    unknown = [v for v in views if v not in ROUTES]
    if not views or unknown:
        raise ValueError(f"--view takes {', '.join(ROUTES)} (comma-separated), not {', '.join(unknown) or 'nothing'}")
    return views


def allowed(views: tuple[str, ...], method: str, path: str, static: set[str] | dict) -> bool:
    """Whether a view-only page answers this request at all: a GET of the page, a static asset or a listed route."""
    if method != "GET":
        return False
    return path in SHELL or path.lstrip("/") in static or any(path in ROUTES[v] for v in views)


def _name(file: str) -> str:
    return PurePath(file).name if file else ""


def scrub(path: str, data: dict) -> dict:
    """A listed route's reply without paths on this computer or the names of the files behind it."""
    if path == "/api/budget":
        return {**data, "folder": NO_FOLDER if data.get("source") == "none" else None}
    if path == "/api/budget/sheet":
        out = {**data, "files": [_name(f) for f in data.get("files", [])],
               "diffs": [{**d, "file": _name(d.get("file", ""))} for d in data.get("diffs", [])]}
        if "/" in str(data.get("reason", "")):
            out["reason"] = "The Sheet's copy can't be checked right now."
        return out
    if path == "/api/insights":
        years = [{**y, "from": {**y["from"], "return": FILED} if y.get("kind") == "filed" else y["from"]}
                 for y in data.get("years", [])]
        return {**data, "years": years, "coverage": [{**c, "file": ""} if "file" in c else c
                                                      for c in data.get("coverage", [])]}
    return data
