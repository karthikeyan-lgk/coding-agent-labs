"""Business days and ship dates. See TASK.md, part B."""
from datetime import date, datetime


def add_business_days(start: date, n: int, holidays=()) -> date:
    raise NotImplementedError


def business_days_between(a: date, b: date, holidays=()) -> int:
    raise NotImplementedError


def ship_date(order_time: datetime, cutoff_hour: int = 14, holidays=()) -> date:
    raise NotImplementedError
