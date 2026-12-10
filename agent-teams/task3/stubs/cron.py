"""Job schedules. See TASK.md, part A."""
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class CronSpec:
    minutes: frozenset      # ints 0-59
    hours: frozenset        # ints 0-23
    days: frozenset         # ints 1-31
    months: frozenset       # ints 1-12
    weekdays: frozenset     # ints 0-6, 0 = Sunday
    days_restricted: bool   # day-of-month field was not "*"
    weekdays_restricted: bool


def parse(expr: str) -> CronSpec:
    raise NotImplementedError


def next_run(expr: str, after: datetime) -> datetime:
    raise NotImplementedError


def runs_between(expr: str, start: datetime, end: datetime) -> list:
    raise NotImplementedError
