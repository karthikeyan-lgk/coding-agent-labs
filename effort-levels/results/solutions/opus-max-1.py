"""Next run times of a standard 5-field cron expression.

The only public function is :func:`next_runs`. Times are naive ``datetime``
objects in UTC (no time zones, no DST) and run times always have 0 seconds.

Fields, in order: minute (0-59), hour (0-23), day of month (1-31),
month (1-12) and day of week (0-6, Sunday = 0; 7 also means Sunday).
Each field is a comma-separated list of items, and each item is one of:

* ``*`` (every value), a number ``5``, or a range ``1-5``;
* any of those followed by a step: ``*/15``, ``10-50/20``, or ``5/10``
  (start at 5, then every 10 up to the field's maximum).

Month names ``JAN``-``DEC`` and day names ``SUN``-``SAT`` are accepted,
case-insensitively, anywhere their field takes a number (e.g. ``MON-FRI``).

Day rule (as in standard cron): if both day of month and day of week are
restricted (neither is ``*``), a day matches when EITHER of them matches;
otherwise only the restricted field, if any, has to match.
"""

from __future__ import annotations

import calendar
import re
from collections.abc import Iterator
from datetime import MAXYEAR, date, datetime, timedelta, timezone
from itertools import islice
from typing import NamedTuple

__all__ = ["next_runs"]


def next_runs(expr: str, start: datetime, n: int) -> list[datetime]:
    """Return the next ``n`` times, strictly after ``start``, at which ``expr`` fires.

    Raises ``ValueError`` if ``expr`` is invalid: wrong number of fields, bad
    syntax, a value out of range, a range whose start is after its end, a step
    of 0, an unknown name, or a schedule that can never fire (``0 0 30 2 *``).

    The search walks the calendar a month and a day at a time rather than
    minute by minute, so it is fast even for schedules that fire rarely.
    Fewer than ``n`` times are returned only if the schedule runs past the
    last minute ``datetime`` can represent (year 9999).

    An aware ``start`` is converted to UTC and the results are then aware UTC
    datetimes; a naive ``start`` (the normal case) gives naive results.
    """
    schedule = _Schedule(expr)
    if not isinstance(start, datetime):
        raise TypeError(f"start must be a datetime, not {type(start).__name__}")
    if n < 0:
        raise ValueError(f"n must not be negative, got {n}")

    tz = None
    if start.utcoffset() is not None:
        start = start.astimezone(timezone.utc).replace(tzinfo=None)
        tz = timezone.utc

    # Runs fall on whole minutes, so the earliest candidate strictly after
    # `start` is the start of the next minute (also when start has seconds).
    try:
        first = start.replace(second=0, microsecond=0) + timedelta(minutes=1)
    except OverflowError:  # start is in the last representable minute
        return []

    runs = list(islice(schedule.runs_from(first), n))
    if tz is not None:
        runs = [run.replace(tzinfo=tz) for run in runs]
    return runs


class _Field(NamedTuple):
    name: str
    low: int
    high: int  # where '*' and open-ended steps such as '5/10' stop
    max_value: int  # largest value accepted: 7 (Sunday) for day of week, else `high`
    names: dict[str, int]


_MONTH_NAMES = {
    name: number
    for number, name in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split(), start=1)
}
_DAY_NAMES = {name: number for number, name in enumerate("SUN MON TUE WED THU FRI SAT".split())}

_MINUTE = _Field("minute", 0, 59, 59, {})
_HOUR = _Field("hour", 0, 23, 23, {})
_DAY = _Field("day of month", 1, 31, 31, {})
_MONTH = _Field("month", 1, 12, 12, _MONTH_NAMES)
_WEEKDAY = _Field("day of week", 0, 6, 7, _DAY_NAMES)

# The most days each month can have (February has 29 in leap years). Index 0 is unused.
_MONTH_MAX_DAYS = (0, 31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)

# One list item: '*', a value or a range of values, optionally followed by '/step'.
_ITEM = re.compile(r"(?:(\*)|([0-9A-Za-z]+)(?:-([0-9A-Za-z]+))?)(?:/([0-9]+))?")


class _Schedule:
    """A parsed and validated cron expression."""

    def __init__(self, expr: str) -> None:
        if not isinstance(expr, str):
            raise TypeError(f"cron expression must be a str, not {type(expr).__name__}")
        fields = expr.split()
        if len(fields) != 5:
            raise ValueError(f"cron expression must have 5 fields, got {len(fields)}: {expr!r}")
        minute, hour, day, month, weekday = fields

        self.minutes = sorted(_parse_field(minute, _MINUTE))
        self.hours = sorted(_parse_field(hour, _HOUR))
        self.days = _parse_field(day, _DAY)
        self.months = _parse_field(month, _MONTH)
        self.weekdays = frozenset(value % 7 for value in _parse_field(weekday, _WEEKDAY))  # 7 -> 0

        # With both day fields restricted, a day matches if either field does. Otherwise
        # requiring both is right: an unrestricted ('*') field matches every day anyway.
        self.either_day = day != "*" and weekday != "*"

        # Only a day-of-month-only rule can be impossible (every month contains every
        # weekday): e.g. '30 2' or '31 4,6,9,11'. Searching for it would never end.
        if not self.either_day and min(self.days) > max(_MONTH_MAX_DAYS[m] for m in self.months):
            raise ValueError(f"cron expression can never fire: {expr!r}")

    def runs_from(self, moment: datetime) -> Iterator[datetime]:
        """Yield every run time at or after ``moment`` (a whole minute), in order."""
        first_day = moment.date()
        for day in self._days_from(first_day):
            earliest = (moment.hour, moment.minute) if day == first_day else (0, 0)
            for hour in self.hours:
                for minute in self.minutes:
                    if (hour, minute) >= earliest:
                        yield datetime(day.year, day.month, day.day, hour, minute)

    def _days_from(self, first_day: date) -> Iterator[date]:
        """Yield every day on or after ``first_day`` on which the schedule fires, in order."""
        year, month, first = first_day.year, first_day.month, first_day.day
        while year <= MAXYEAR:
            if month in self.months:
                weekday_of_1st, length = calendar.monthrange(year, month)  # Monday = 0
                for dom in range(first, length + 1):
                    # Cron weekday (Sunday = 0) of day `dom` of this month.
                    weekday = (weekday_of_1st + dom) % 7
                    if self.either_day:
                        fires = dom in self.days or weekday in self.weekdays
                    else:
                        fires = dom in self.days and weekday in self.weekdays
                    if fires:
                        yield date(year, month, dom)
            first = 1
            year, month = (year + 1, 1) if month == 12 else (year, month + 1)


def _parse_field(text: str, field: _Field) -> frozenset[int]:
    """Expand one field of an expression into the set of values it selects."""
    values: set[int] = set()
    for item in text.split(","):
        match = _ITEM.fullmatch(item)
        if match is None:
            raise ValueError(f"invalid {field.name} field: {text!r}")
        star, first, last, step = match.groups()
        if star:
            low, high = field.low, field.high
        else:
            low = _parse_value(first, field, text)
            if last is not None:
                high = _parse_value(last, field, text)
                if low > high:
                    raise ValueError(f"range {item!r} starts after it ends in {field.name} field {text!r}")
            elif step is not None:  # '5/10': from 5 up to the field's maximum
                high = max(low, field.high)
            else:
                high = low
        increment = 1 if step is None else int(step)
        if increment == 0:
            raise ValueError(f"step of 0 in {field.name} field: {text!r}")
        values.update(range(low, high + 1, increment))
    return frozenset(values)


def _parse_value(token: str, field: _Field, text: str) -> int:
    """Convert a number or a (case-insensitive) name to its value, checking its range."""
    if token.isdigit():
        value = int(token)
    elif token.upper() in field.names:
        value = field.names[token.upper()]
    else:
        raise ValueError(f"unknown {field.name} value {token!r} in field {text!r}")
    if not field.low <= value <= field.max_value:
        raise ValueError(
            f"{field.name} value {value} out of range {field.low}-{field.max_value} in field {text!r}"
        )
    return value
