from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from cron_next import next_runs

UTC = timezone.utc

def iso(xs): return [x.isoformat(timespec="minutes") for x in xs]

def test_every_15_minutes():
    assert iso(next_runs("*/15 * * * *", datetime(2026, 1, 1, 0, 7, tzinfo=UTC), 3)) == [
        "2026-01-01T00:15+00:00", "2026-01-01T00:30+00:00", "2026-01-01T00:45+00:00"]

def test_last_day_of_month():
    assert iso(next_runs("0 0 L * *", datetime(2026, 1, 15, tzinfo=UTC), 3)) == [
        "2026-01-31T00:00+00:00", "2026-02-28T00:00+00:00", "2026-03-31T00:00+00:00"]

def test_time_zone():
    got = next_runs("0 9 * * MON-FRI", datetime(2026, 11, 20, 10, 0, tzinfo=UTC), 2, "Asia/Kolkata")
    assert iso(got) == ["2026-11-23T09:00+05:30", "2026-11-24T09:00+05:30"]
    assert got[0].tzinfo == ZoneInfo("Asia/Kolkata")
