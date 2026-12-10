from datetime import datetime as T
from depot.cron import parse, next_run
def test_parse_step_and_list():
    s = parse("*/15 9-17 * * MON-FRI")
    assert s.minutes == {0, 15, 30, 45} and s.hours == set(range(9, 18)) and s.weekdays == {1, 2, 3, 4, 5}
def test_next_run_weekday():
    assert next_run("30 9 * * MON-FRI", T(2026, 12, 11, 9, 30, 5)) == T(2026, 12, 14, 9, 30)
