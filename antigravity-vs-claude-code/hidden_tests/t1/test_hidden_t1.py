"""Hidden tests for T1 (never shown to the agents). Reference rule written from prompts/t1.txt."""
from datetime import date, datetime, timedelta

import pytest

from parcelhub.dates import delivery_date


def _next_weekday(d):
    d += timedelta(days=1)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def reference(at):
    d = at.date()
    if d.weekday() >= 5 or at.hour >= 17:
        collect = _next_weekday(d)
    else:
        collect = d
    return _next_weekday(collect)


TIMES = [(0, 0), (9, 0), (16, 59), (17, 0), (17, 30), (23, 59)]
CASES = [datetime(2026, 12, 7 + day, h, m) for day in range(7) for h, m in TIMES]


@pytest.mark.parametrize("at", CASES, ids=lambda a: a.strftime("%a-%H%M"))
def test_rule(at):
    assert delivery_date(at) == reference(at)


def test_month_end():
    assert delivery_date(datetime(2026, 12, 31, 18, 0)) == date(2027, 1, 4)


def test_returns_date_not_datetime():
    assert type(delivery_date(datetime(2026, 12, 8, 9, 0))) is date
