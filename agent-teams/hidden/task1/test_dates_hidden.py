from datetime import date, datetime
from depot.dates import add_business_days, business_days_between, ship_date
XMAS = [date(2026, 12, 25)]
def test_negative():
    assert add_business_days(date(2026, 12, 14), -1) == date(2026, 12, 11)
def test_zero_on_weekend():
    assert add_business_days(date(2026, 12, 12), 0) == date(2026, 12, 14)
    assert add_business_days(date(2026, 12, 9), 0) == date(2026, 12, 9)
def test_holiday_skip():
    assert add_business_days(date(2026, 12, 24), 1, XMAS) == date(2026, 12, 28)
def test_between_reverse_and_equal():
    assert business_days_between(date(2026, 12, 14), date(2026, 12, 7)) == -5
    assert business_days_between(date(2026, 12, 9), date(2026, 12, 9)) == 0
def test_between_holiday():
    assert business_days_between(date(2026, 12, 21), date(2026, 12, 28), XMAS) == 4
def test_ship_at_cutoff():
    assert ship_date(datetime(2026, 12, 9, 14, 0)) == date(2026, 12, 10)
def test_ship_weekend_and_holiday():
    assert ship_date(datetime(2026, 12, 12, 9, 0)) == date(2026, 12, 14)
    assert ship_date(datetime(2026, 12, 24, 15, 0), holidays=XMAS) == date(2026, 12, 28)
def test_custom_cutoff():
    assert ship_date(datetime(2026, 12, 9, 16, 30), cutoff_hour=17) == date(2026, 12, 9)
