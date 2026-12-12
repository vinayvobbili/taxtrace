"""The Insights tab's clickable mock (mocks/insights): its made-up figures agree across charts, and it loads nothing
from the network."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

MOCK = Path(__file__).resolve().parent.parent / "mocks" / "insights"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node isn't installed")


def _block(name: str, start: str, end: str) -> str:
    return (MOCK / "js" / name).read_text().split(start)[1].split("\n", 1)[1].split(end)[0]


def _node(probe: str):
    code = _block("data.js", "// -- the mock's data", "// -- end of the mock's data") \
        + _block("figures.js", "// -- the mock's figures", "// -- end of the mock's figures")
    run = subprocess.run(["node", "-e", code + f"console.log(JSON.stringify({probe}));"],
                         capture_output=True, text=True, check=True)
    return json.loads(run.stdout)


@needs_node
def test_the_charts_tell_one_story():
    year, sankey, fall, owed = _node("[ixYear(IX_DATA), ixSankey(IX_DATA), ixWaterfall(IX_DATA), "
                                     "ixWaterfall(IX_DATA, undefined, {estimates: false})]")
    # every node of the Sankey passes on what it takes in, and what came in is what went out
    for node in sankey["nodes"]:
        into = sum(link["value"] for link in sankey["links"] if link["target"] == node["id"])
        out = sum(link["value"] for link in sankey["links"] if link["source"] == node["id"])
        assert into == 0 or out == 0 or into == out, node["id"]
    ends = [n for n in sankey["nodes"] if not any(link["source"] == n["id"] for link in sankey["links"])]
    assert sum(n["value"] for n in ends) == year["gross"] == sankey["total"]
    assert next(n for n in sankey["nodes"] if n["id"] == "takeHome")["value"] == year["takeHome"]
    # the waterfall's runs add up to their totals and land on the refund, or on what's still to pay without the estimate
    for run in (fall["income"], fall["tax"]):
        level = 0
        for step in run:
            if step["kind"] == "total":
                assert step["value"] == level, step
            elif step["kind"] in ("refund", "owe"):
                assert step["value"] == -level, step
            else:
                level = step["value"] if step["kind"] == "start" else level + step["value"]
    assert fall["income"][-1]["value"] == year["taxable"] and fall["end"] == year["refund"] > 0
    assert owed["end"] < 0 and owed["tax"][-1]["kind"] == "owe"
    # the bracket ladder holds the taxable income, slice by slice
    assert sum(b["filled"] for b in year["bands"]) == year["taxable"]


def test_the_mock_loads_nothing_from_the_network():
    for path in MOCK.rglob("*"):
        if path.suffix in (".html", ".js", ".css"):
            # SVG's namespace is a name, not a load
            assert not re.search(r"https?://(?!www\.w3\.org/2000/svg)|//cdn|@import", path.read_text()), path
