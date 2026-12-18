"""What the Overview's stock sales card says of a year's wash sale windows (static/page/sales-card.js)."""

import json
import shutil
import subprocess
from importlib import resources

import pytest


def window(symbol, until, *, open=True, bought=(), lost=False):
    return {"symbol": symbol, "until": until, "open": open, "bought": list(bought), "lost_for_good": lost}


@pytest.mark.skipif(shutil.which("node") is None, reason="node isn't installed")
def test_open_windows_are_grouped_by_the_last_day_of_each_symbols_latest_one(tmp_path):
    windows = [window("ZZZ", "2026-03-10"), window("AAA", "2026-03-10"), window("BBB", "2026-03-02"),
               window("BBB", "2026-03-20", bought=["x"]), window("OLD", "2026-01-05", open=False),
               window("WASH", "2026-01-05", open=False, bought=["x"]),
               window("IRA", "2026-01-06", open=False, bought=["x"], lost=True)]
    part = resources.files("taxtrace").joinpath("static", "page", "sales-card.js").read_text(encoding="utf-8")
    script = tmp_path / "group.js"
    script.write_text(f"{part}\nconsole.log(JSON.stringify(groupWindows({json.dumps(windows)})));\n", encoding="utf-8")
    run = subprocess.run(["node", str(script)], capture_output=True, text=True, check=True)
    assert json.loads(run.stdout) == {
        "open": [{"until": "2026-03-10", "symbols": ["AAA", "ZZZ"]}, {"until": "2026-03-20", "symbols": ["BBB"]}],
        "lost": 1, "washed": 2, "clear": 1}
