"""Next run times of standard five-field cron expressions.

The only public function is :func:`next_runs`.  All times are naive UTC
datetimes (no time zones, no DST) and runs always fall on a whole minute.

Fields: minute (0-59), hour (0-23), day of month (1-31), month (1-12 or
JAN-DEC) and day of week (0-6 or SUN-SAT, Sunday = 0; 7 is also Sunday).
Each field is a comma-separated list of items; an item is ``*``, a value, or a
range ``a-b``, optionally followed by a step: ``*/15``, ``10-50/20``, or
``5/10`` (5, 15, 25, ... up to the field's maximum).  Names are
case-insensitive and may appear anywhere a value may, including in ranges.

When both day fields are restricted (neither is ``*``) a day matches if
EITHER of them matches; otherwise only the restricted one (if any) counts.

Choices for cases the task leaves open:

* Only a literal ``*`` counts as unrestricted, so ``*/2`` or ``1-31`` in a day
  field is "restricted" and triggers the OR rule (unlike Vixie cron's quirk of
  treating any field that starts with ``*`` as unrestricted).
* In the day-of-week field ``*`` and ``N/step`` stop at 6, and a range that
  ends in the name ``SUN`` ends at 7, so ``FRI-SUN`` means Friday-Sunday.
  A numeric range such as ``5-0`` is still an error.
* An expression that can never fire, such as ``0 0 30 2 *``, raises
  ``ValueError`` instead of searching forever.
* ``OverflowError`` is raised if fewer than ``n`` runs happen before the end
  of year 9999, the last year ``datetime`` can represent.
* A timezone-aware ``start`` is converted to UTC, and the runs are then
  returned as aware UTC datetimes.
"""

from __future__ import annotations

import operator
import re
from bisect import bisect_right
from calendar import monthrange
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import MAXYEAR, date, datetime, time, timezone
from itertools import islice
from typing import NamedTuple

__all__ = ["next_runs"]


class _Field(NamedTuple):
    name: str
    low: int  # smallest value
    high: int  # largest value; where "*" and "N/step" stop
    limit: int  # largest value that may be written out (7 = Sunday)
    names: Mapping[str, int]


_MINUTE = _Field("minute", 0, 59, 59, {})
_HOUR = _Field("hour", 0, 23, 23, {})
_DAY = _Field("day-of-month", 1, 31, 31, {})
_MONTH = _Field("month", 1, 12, 12, {
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
    "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12})
_WEEKDAY = _Field("day-of-week", 0, 6, 7, {
    "SUN": 0, "MON": 1, "TUE": 2, "WED": 3, "THU": 4, "FRI": 5, "SAT": 6})
_FIELDS = (_MINUTE, _HOUR, _DAY, _MONTH, _WEEKDAY)

# The most days each month can have (index 0 unused; February in leap years).
_LONGEST_MONTH = (0, 31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)

# One list item: "*", "v" or "v-v", then optionally "/step"; v is a number or name.
_VALUE = r"[0-9]+|[A-Za-z]+"
_ITEM = re.compile(
    rf"(?:(?P<star>\*)|(?P<first>{_VALUE})(?:-(?P<last>{_VALUE}))?)"
    r"(?:/(?P<step>[0-9]+))?")


@dataclass(frozen=True)
class _Schedule:
    times: tuple[time, ...]  # times of day it fires at, ascending
    days: frozenset[int]  # days of the month
    months: tuple[int, ...]  # ascending
    weekdays: frozenset[int]  # Sunday = 0
    either_day: bool  # both day fields restricted: days OR weekdays must match

    def day_matches(self, day: int, weekday: int) -> bool:
        if self.either_day:
            return day in self.days or weekday in self.weekdays
        return day in self.days and weekday in self.weekdays


def _parse_value(token: str, field: _Field) -> int:
    if token.isdigit():
        value = int(token)
        if not field.low <= value <= field.limit:
            raise ValueError(f"{field.name} value {value} is out of range "
                             f"{field.low}-{field.limit}")
        return value
    try:
        return field.names[token.upper()]
    except KeyError:
        raise ValueError(f"unknown {field.name} name {token!r}") from None


def _parse_field(text: str, field: _Field) -> frozenset[int]:
    """Return the values a field selects: minute "1-3,*/20" -> {0, 1, 2, 3, 20, 40}."""
    values: set[int] = set()
    for item in text.split(","):
        match = _ITEM.fullmatch(item)
        if match is None:
            raise ValueError(f"cannot parse {field.name} item {item!r}")
        step = 1 if match["step"] is None else int(match["step"])
        if step == 0:
            raise ValueError(f"step of 0 in {field.name} item {item!r}")
        if match["star"]:
            first, last = field.low, field.high
        else:
            first = _parse_value(match["first"], field)
            if match["last"] is not None:
                last = _parse_value(match["last"], field)
                if (field is _WEEKDAY and last == 0 and first > 0
                        and match["last"].isalpha()):
                    last = 7  # "FRI-SUN": a range ending in SUN runs to 7
            elif match["step"] is not None:
                last = field.high  # "5/10": from 5 to the field's maximum
            else:
                last = first
            if first > last:
                raise ValueError(f"{field.name} range {item!r} starts after it "
                                 f"ends ({first} > {last})")
        values.update(range(first, last + 1, step))
    if field is _WEEKDAY:
        values = {value % 7 for value in values}  # 7 is Sunday, like 0
    return frozenset(values)


def _parse(expr: str) -> _Schedule:
    """Parse and validate a whole expression; raise ValueError if it is invalid."""
    if not isinstance(expr, str):
        raise TypeError(f"cron expression must be a str, not {type(expr).__name__}")
    texts = expr.split()
    if len(texts) != 5:
        raise ValueError(f"invalid cron expression {expr!r}: expected 5 fields, "
                         f"got {len(texts)}")
    try:
        minutes, hours, days, months, weekdays = (
            _parse_field(text, field) for text, field in zip(texts, _FIELDS))
    except ValueError as exc:
        raise ValueError(f"invalid cron expression {expr!r}: {exc}") from None

    days_restricted, weekdays_restricted = texts[2] != "*", texts[4] != "*"
    # Every month contains every weekday, so the only way to never fire is a
    # day of the month that none of the chosen months is long enough to have.
    if (days_restricted and not weekdays_restricted
            and min(days) > max(_LONGEST_MONTH[month] for month in months)):
        raise ValueError(f"invalid cron expression {expr!r}: it never fires, as "
                         f"none of its months has {min(days)} days")
    return _Schedule(
        times=tuple(time(hour, minute)
                    for hour in sorted(hours) for minute in sorted(minutes)),
        days=days,
        months=tuple(sorted(months)),
        weekdays=weekdays,
        either_day=days_restricted and weekdays_restricted,
    )


def _matching_dates(schedule: _Schedule, first: date) -> Iterator[date]:
    """Yield, in order, the dates from ``first`` through year 9999 that match.

    Only the chosen months are visited, so even a schedule that fires once
    every few years (29 February) costs a few dozen checks per year.
    """
    for year in range(first.year, MAXYEAR + 1):
        for month in schedule.months:
            if (year, month) < (first.year, first.month):
                continue
            weekday_of_1st, length = monthrange(year, month)  # Monday = 0
            from_day = first.day if (year, month) == (first.year, first.month) else 1
            for day in range(from_day, length + 1):
                # (weekday_of_1st + day) % 7 is the cron weekday of `day`.
                if schedule.day_matches(day, (weekday_of_1st + day) % 7):
                    yield date(year, month, day)


def _runs_after(schedule: _Schedule, after: datetime, tzinfo: timezone | None
                ) -> Iterator[datetime]:
    """Yield, in order, the runs strictly after the whole-minute ``after``."""
    first_date = after.date()
    later_today = bisect_right(schedule.times, after.time())
    for day in _matching_dates(schedule, first_date):
        times = schedule.times[later_today:] if day == first_date else schedule.times
        for time_of_day in times:
            yield datetime.combine(day, time_of_day, tzinfo)


def next_runs(expr: str, start: datetime, n: int) -> list[datetime]:
    """Return the first ``n`` times strictly after ``start`` at which ``expr`` fires.

    ``expr`` is a five-field cron expression (see the module docstring) and
    ``start`` a naive UTC datetime, which may have seconds and microseconds.
    The result is in ascending order and every entry has second == 0.

    Raises ``ValueError`` for an invalid expression (including one that can
    never fire) or a negative ``n``, and ``OverflowError`` if fewer than ``n``
    runs happen before the end of year 9999.
    """
    schedule = _parse(expr)
    n = operator.index(n)
    if n < 0:
        raise ValueError(f"n must not be negative, got {n}")
    if not isinstance(start, datetime):
        raise TypeError(f"start must be a datetime, not {type(start).__name__}")

    tzinfo = None
    if start.utcoffset() is not None:
        start = start.astimezone(timezone.utc).replace(tzinfo=None)
        tzinfo = timezone.utc
    # Runs fall on whole minutes, so "after start" equals "after its minute".
    after = start.replace(second=0, microsecond=0)
    runs = list(islice(_runs_after(schedule, after, tzinfo), n))
    if len(runs) < n:
        raise OverflowError(f"{expr!r} fires only {len(runs)} of the requested {n} "
                            f"times after {start} before the year {MAXYEAR + 1}")
    return runs
