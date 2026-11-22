from datetime import datetime
from cron_next import next_runs

def test_every_15_minutes():
    assert next_runs("*/15 * * * *", datetime(2026, 1, 1, 0, 7), 3) == [
        datetime(2026, 1, 1, 0, 15), datetime(2026, 1, 1, 0, 30), datetime(2026, 1, 1, 0, 45)]

def test_weekdays_at_nine():
    assert next_runs("0 9 * * MON-FRI", datetime(2026, 11, 20, 10, 0), 2) == [
        datetime(2026, 11, 23, 9, 0), datetime(2026, 11, 24, 9, 0)]

def test_strictly_after_start():
    assert next_runs("30 12 * * *", datetime(2026, 5, 1, 12, 30), 1) == [datetime(2026, 5, 2, 12, 30)]
