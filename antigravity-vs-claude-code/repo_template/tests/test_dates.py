from datetime import date, datetime

from parcelhub.dates import delivery_date


def test_monday_morning_is_tuesday():
    assert delivery_date(datetime(2026, 12, 7, 9, 30)) == date(2026, 12, 8)


def test_friday_morning_is_monday():
    assert delivery_date(datetime(2026, 12, 11, 11, 0)) == date(2026, 12, 14)


def test_sunday_is_tuesday():
    assert delivery_date(datetime(2026, 12, 13, 10, 0)) == date(2026, 12, 15)
