from datetime import date, datetime
from depot.dates import add_business_days, business_days_between, ship_date
def test_add_over_weekend():
    assert add_business_days(date(2026, 12, 11), 1) == date(2026, 12, 14)   # Fri -> Mon
def test_between():
    assert business_days_between(date(2026, 12, 7), date(2026, 12, 14)) == 5
def test_ship_before_cutoff():
    assert ship_date(datetime(2026, 12, 9, 13, 59)) == date(2026, 12, 9)
