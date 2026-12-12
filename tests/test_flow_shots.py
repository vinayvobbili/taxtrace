"""scripts/videos/flow_shots.py: its steps, and the extra made-up to-do it adds reads as one item with notes and
sub-tasks. Nothing here opens a browser."""

import importlib.util
import sys
from datetime import date
from pathlib import Path

import pytest

from taxtrace import todo

VIDEOS = Path(__file__).resolve().parents[1] / "scripts" / "videos"


@pytest.fixture(scope="module")
def flow():
    sys.path.insert(0, str(VIDEOS))
    try:
        spec = importlib.util.spec_from_file_location("flow_shots", VIDEOS / "flow_shots.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        yield module
    finally:
        sys.path.remove(str(VIDEOS))


def test_steps_and_the_extra_to_do(flow):
    assert flow.parse_step("click:.pagehead .ibtn.info") == ("click", ".pagehead .ibtn.info")
    assert flow.parse_step("fill:#doc-find=w-2") == ("fill", "#doc-find=w-2")
    assert flow.parse_step("hover:.ix-sankey .lnk") == ("hover", ".ix-sankey .lnk")
    assert flow.off_site("https://cdn.example.com/x.js", "http://taxtrace.localhost:9/")
    assert not flow.off_site("http://taxtrace.localhost:9/api/insights", "http://taxtrace.localhost:9/")
    for bad in ("tap:#x", "click:", "fill:#doc-find", "wait:soon", "shot"):
        with pytest.raises(SystemExit):
            flow.parse_step(bad)
    (item,) = todo.parse("## Taxes\n" + flow.EXTRA_TODO.format(day="Mon 12/21"), date(2026, 12, 11))
    assert item.due == date(2026, 12, 21) and len(item.notes) == 2
    assert [s["done"] for s in item.subtasks] == [False, True]
    assert todo.headline(item.text)[1]  # long enough to open in full
