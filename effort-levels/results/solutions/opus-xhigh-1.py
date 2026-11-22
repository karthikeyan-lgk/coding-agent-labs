"""Compute the next run times of a standard 5-field cron expression.

Public API: :func:`next_runs`.

Fields: ``minute hour day-of-month month day-of-week``. Each field accepts
``*``, numbers, ranges (``1-5``), lists (``1,15,30``), steps (``*/15``,
``10-50/20``, ``5/10``) and, in the month / day-of-week fields, three-letter
names (``JAN``-``DEC``, ``SUN``-``SAT``, case-insensitive).

Day matching follows the classic cron rule: when both day-of-month and
day-of-week are restricted (neither is literally ``*``) a day matches if
*either* matches; otherwise every restricted day field must match.
"""

from __future__ import annotations

import calendar
import operator
import re
from datetime import MAXYEAR, datetime, timedelta
from functools import lru_cache
from itertools import islice
from typing import Iterator, NamedTuple

__all__ = ["next_runs"]

_MONTH_NAMES = {
    name: number
    for number, name in enumerate(
        ("JAN", "FEB", "MAR", "APR", "MAY", "JUN",
         "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"),
        start=1,
    )
}
_DOW_NAMES = {
    name: number
    for number, name in enumerate(("SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"))
}

# Longest possible length of each month (February can have 29 days).
_MAX_MONTH_DAYS = (None, 31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)

_DIGITS = re.compile(r"[0-9]+")


class _Field(NamedTuple):
    name: str
    low: int        # smallest value accepted
    high: int       # largest value accepted (7 for day of week = Sunday)
    span_high: int  # upper end used by "*" and by open-ended steps like "5/10"
    names: dict


_FIELDS = (
    _Field("minute", 0, 59, 59, {}),
    _Field("hour", 0, 23, 23, {}),
    _Field("day of month", 1, 31, 31, {}),
    _Field("month", 1, 12, 12, _MONTH_NAMES),
    _Field("day of week", 0, 7, 6, _DOW_NAMES),
)


class _Schedule(NamedTuple):
    minutes: tuple[int, ...]   # sorted
    hours: tuple[int, ...]     # sorted
    days: frozenset[int]       # days of month, 1-31
    months: tuple[int, ...]    # sorted
    weekdays: frozenset[int]   # 0-6, Sunday = 0
    either_day: bool           # True: day matches if dom OR dow matches

    def day_matches(self, day: int, weekday: int) -> bool:
        if self.either_day:
            return day in self.days or weekday in self.weekdays
        # An unrestricted field holds every value, so AND is correct here.
        return day in self.days and weekday in self.weekdays


def _parse_value(text: str, field: _Field) -> int:
    if _DIGITS.fullmatch(text):
        value = int(text)
    elif field.names and text.isascii() and text.isalpha():
        try:
            value = field.names[text.upper()]
        except KeyError:
            raise ValueError(f"unknown {field.name} name {text!r}") from None
    else:
        raise ValueError(f"invalid {field.name} value {text!r}")
    if not field.low <= value <= field.high:
        raise ValueError(
            f"{field.name} value {value} out of range {field.low}-{field.high}"
        )
    return value


def _parse_item(item: str, field: _Field) -> range:
    base, slash, step_text = item.partition("/")
    if slash:
        if not _DIGITS.fullmatch(step_text):
            raise ValueError(f"invalid step {step_text!r} in {field.name} field")
        step = int(step_text)
        if step == 0:
            raise ValueError(f"step of 0 in {field.name} field")
    else:
        step = 1

    if base == "*":
        first, last = field.low, field.span_high
    elif "-" in base:
        first_text, _, last_text = base.partition("-")
        first = _parse_value(first_text, field)
        last = _parse_value(last_text, field)
        if first > last:
            raise ValueError(f"range {base!r} in {field.name} field has start after end")
    else:
        first = _parse_value(base, field)
        # "5/10" means "start at 5, then every 10 up to the field's maximum".
        last = max(first, field.span_high) if slash else first
    return range(first, last + 1, step)


def _parse_field(text: str, field: _Field) -> set[int]:
    values: set[int] = set()
    for item in text.split(","):
        if not item:
            raise ValueError(f"empty list item in {field.name} field {text!r}")
        values.update(_parse_item(item, field))
    return values


@lru_cache(maxsize=256)
def _parse(expr: str) -> _Schedule:
    parts = expr.split()
    if len(parts) != 5:
        raise ValueError(f"cron expression must have 5 fields, got {len(parts)}: {expr!r}")
    minutes, hours, days, months, weekdays = (
        _parse_field(text, field) for text, field in zip(parts, _FIELDS)
    )
    weekdays = {d % 7 for d in weekdays}  # 7 is another name for Sunday

    dom_restricted = parts[2] != "*"
    dow_restricted = parts[4] != "*"
    schedule = _Schedule(
        minutes=tuple(sorted(minutes)),
        hours=tuple(sorted(hours)),
        days=frozenset(days),
        months=tuple(sorted(months)),
        weekdays=frozenset(weekdays),
        either_day=dom_restricted and dow_restricted,
    )

    # Every month contains every weekday, so the only way an expression can
    # never fire is a day-of-month-only restriction that no chosen month can
    # satisfy (e.g. "0 0 30 2 *"). Reject it instead of searching forever.
    if dom_restricted and not dow_restricted and not any(
        day <= _MAX_MONTH_DAYS[month] for month in months for day in days
    ):
        raise ValueError(f"cron expression never fires: {expr!r}")
    return schedule


def _iter_runs(schedule: _Schedule, first: datetime) -> Iterator[datetime]:
    """Yield every firing time >= ``first`` (a minute-aligned datetime), in order.

    Walks the calendar field by field, so months / days that cannot match are
    skipped without visiting their hours and minutes; rare schedules such as
    "only on 29 February" cost a few loop iterations per skipped year.
    """
    y0, m0, d0, h0, min0 = first.year, first.month, first.day, first.hour, first.minute
    tz = first.tzinfo
    for year in range(y0, MAXYEAR + 1):
        in_first_year = year == y0
        for month in schedule.months:
            if in_first_year and month < m0:
                continue
            in_first_month = in_first_year and month == m0
            monday_based, month_days = calendar.monthrange(year, month)
            weekday_of_1st = (monday_based + 1) % 7  # cron numbering, Sunday = 0
            for day in range(d0 if in_first_month else 1, month_days + 1):
                if not schedule.day_matches(day, (weekday_of_1st + day - 1) % 7):
                    continue
                on_first_day = in_first_month and day == d0
                for hour in schedule.hours:
                    if on_first_day and hour < h0:
                        continue
                    on_first_hour = on_first_day and hour == h0
                    for minute in schedule.minutes:
                        if on_first_hour and minute < min0:
                            continue
                        yield datetime(year, month, day, hour, minute, tzinfo=tz)


def next_runs(expr: str, start: datetime, n: int) -> list[datetime]:
    """Return the next ``n`` times strictly after ``start`` at which ``expr`` fires.

    ``start`` is a naive UTC datetime; returned datetimes are naive (seconds and
    microseconds are 0). Raises ``ValueError`` for an invalid expression
    (including one that can never fire) or a negative ``n``. If the calendar
    ends (year 9999) before ``n`` runs are found, the runs found are returned.
    """
    if not isinstance(expr, str):
        raise TypeError(f"expr must be a str, not {type(expr).__name__}")
    schedule = _parse(expr)
    if not isinstance(start, datetime):
        raise TypeError(f"start must be a datetime, not {type(start).__name__}")
    n = operator.index(n)
    if n < 0:
        raise ValueError(f"n must be non-negative, got {n}")
    if n == 0:
        return []

    try:
        first = start.replace(second=0, microsecond=0) + timedelta(minutes=1)
    except OverflowError:  # start is in the last minute representable
        return []
    return list(islice(_iter_runs(schedule, first), n))
