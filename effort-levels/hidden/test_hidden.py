import json, os, time
from datetime import datetime
import pytest
from cron_next import next_runs

D = json.load(open(os.path.join(os.path.dirname(__file__), "cases.json")))

@pytest.mark.parametrize("c", D["cases"], ids=[c["expr"] for c in D["cases"]])
def test_case(c):
    t = time.time()
    got = next_runs(c["expr"], datetime.fromisoformat(c["start"]), 5)
    assert [g.isoformat(timespec="minutes") for g in got] == c["next"]
    assert time.time() - t < 2.0, "too slow"

@pytest.mark.parametrize("expr", D["invalid"])
def test_invalid(expr):
    with pytest.raises(ValueError):
        next_runs(expr, datetime(2026, 1, 1), 1)
