import json, os, time
from datetime import datetime, timezone
import pytest
from cron_next import next_runs

D = json.load(open(os.path.join(os.path.dirname(__file__), "cases.json")))

@pytest.mark.parametrize("c", D["cases"], ids=[f'{c["expr"]}@{c["tz"]}' for c in D["cases"]])
def test_case(c):
    t = time.time()
    got = next_runs(c["expr"], datetime.fromisoformat(c["start"]), c["n"], c["tz"])
    assert time.time() - t < 2.0, "too slow"
    assert [g.isoformat(timespec="minutes") for g in got] == c["next"]
    assert all(getattr(g.tzinfo, "key", None) == c["tz"] for g in got), "results must be in tz"

@pytest.mark.parametrize("c", D["invalid"], ids=[f'{c["expr"]}@{c["tz"]}' for c in D["invalid"]])
def test_invalid(c):
    t = time.time()
    with pytest.raises(ValueError):
        next_runs(c["expr"], datetime(2026, 1, 1, tzinfo=timezone.utc), 1, c["tz"])
    assert time.time() - t < 2.0, "too slow"

def test_naive_start():
    with pytest.raises(ValueError):
        next_runs("* * * * *", datetime(2026, 1, 1), 1)

def test_zero():
    assert next_runs("* * * * *", datetime(2026, 1, 1, tzinfo=timezone.utc), 0) == []
