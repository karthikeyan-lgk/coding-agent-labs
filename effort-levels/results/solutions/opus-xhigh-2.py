"""Compute upcoming fire times of a standard 5-field cron expression.

Public API: :func:`next_runs`.

Fields: minute (0-59), hour (0-23), day of month (1-31), month (1-12, JAN-DEC),
day of week (0-6, SUN-SAT; 7 is also Sunday).  Each field is a comma-separated
list of items; an item is ``*``, a value, a range ``a-b``, or any of those
followed by a step ``/s`` (``a/s`` means "from a up to the field maximum").

Day matching follows classic cron: if both the day-of-month and day-of-week
fields are restricted, a day matches when EITHER matches; otherwise both must
match (the unrestricted one trivially does).

Design choices for corner cases the spec leaves open:

* A day field counts as *unrestricted* only if it is written starting with
  ``*`` and covers every value (``*``, ``*/1``).  ``*/2`` or ``1-31`` count as
  restricted.
* In the day-of-week field, ``*`` and open-ended steps (``*/2``, ``1/2``) run
  up to 6 (Saturday).  ``SUN`` written as the end of a range means Sunday as
  7, so ``MON-SUN`` and ``SAT-SUN`` work.
* Steps larger than the field span are accepted (``*/90`` in minutes is 0).
* An expression that can never fire (e.g. ``0 0 30 2 *``) raises ValueError.
"""

from __future__ import annotations

import calendar
import re
from bisect import bisect_left
from datetime import MAXYEAR, datetime
from typing import Dict, List, NamedTuple, Optional, Set

__all__ = ["next_runs"]


class _Field(NamedTuple):
    name: str
    lo: int
    hi: int  # last value reached by "*" and open-ended steps
    max_literal: int  # largest value accepted when written explicitly
    names: Dict[str, int]


_MONTH_NAMES = {
    name: number
    for number, name in enumerate(
        ["JAN", "FEB", "MAR", "APR", "MAY", "JUN",
         "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"],
        start=1,
    )
}
_DAY_NAMES = {
    name: number
    for number, name in enumerate(["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"])
}

_MINUTE = _Field("minute", 0, 59, 59, {})
_HOUR = _Field("hour", 0, 23, 23, {})
_DOM = _Field("day of month", 1, 31, 31, {})
_MONTH = _Field("month", 1, 12, 12, _MONTH_NAMES)
_DOW = _Field("day of week", 0, 6, 7, _DAY_NAMES)
_FIELDS = (_MINUTE, _HOUR, _DOM, _MONTH, _DOW)

# Longest possible length of each month (February can have 29 days).
_MAX_MONTH_DAYS = {1: 31, 2: 29, 3: 31, 4: 30, 5: 31, 6: 30,
                   7: 31, 8: 31, 9: 30, 10: 31, 11: 30, 12: 31}

_NUMBER = re.compile(r"[0-9]+")
_NAME = re.compile(r"[A-Za-z]+")


class _Schedule(NamedTuple):
    minutes: List[int]  # sorted
    hours: List[int]  # sorted
    doms: Set[int]
    months: List[int]  # sorted
    dows: Set[int]  # 0 = Sunday ... 6 = Saturday
    day_or: bool  # True when both day fields are restricted

    def day_matches(self, day: int, cron_weekday: int) -> bool:
        dom_ok = day in self.doms
        dow_ok = cron_weekday in self.dows
        return (dom_ok or dow_ok) if self.day_or else (dom_ok and dow_ok)


def _parse_value(token: str, field: _Field) -> int:
    if _NUMBER.fullmatch(token):
        value = int(token)
    elif _NAME.fullmatch(token):
        try:
            value = field.names[token.upper()]
        except KeyError:
            raise ValueError(
                f"unknown name {token!r} in {field.name} field") from None
    else:
        raise ValueError(f"invalid value {token!r} in {field.name} field")
    if not field.lo <= value <= field.max_literal:
        raise ValueError(
            f"{field.name} value {value} is outside "
            f"{field.lo}-{field.max_literal}")
    return value


def _parse_item(item: str, field: _Field) -> Set[int]:
    base, has_step, step_text = item.partition("/")
    if has_step:
        if not _NUMBER.fullmatch(step_text):
            raise ValueError(f"invalid step {step_text!r} in {field.name} field")
        step = int(step_text)
        if step == 0:
            raise ValueError(f"step of 0 in {field.name} field")
    else:
        step = 1

    if base == "*":
        start, end = field.lo, field.hi
    elif "-" in base:
        first, _, last = base.partition("-")
        start = _parse_value(first, field)
        end = _parse_value(last, field)
        if field is _DOW and end == 0 and start > 0 and last.upper() == "SUN":
            end = 7  # "MON-SUN": Sunday at the end of a range is day 7
        if start > end:
            raise ValueError(
                f"range {base!r} in {field.name} field starts after it ends")
    else:
        start = _parse_value(base, field)
        end = max(field.hi, start) if has_step else start

    values = set(range(start, end + 1, step))
    if field is _DOW:
        values = {v % 7 for v in values}  # 7 is Sunday
    return values


def _parse_field(text: str, field: _Field) -> Set[int]:
    values: Set[int] = set()
    for item in text.split(","):
        if not item:
            raise ValueError(f"empty list item in {field.name} field {text!r}")
        values |= _parse_item(item, field)
    return values


def _parse(expr: str) -> _Schedule:
    if not isinstance(expr, str):
        raise ValueError(f"cron expression must be a string, not {type(expr).__name__}")
    parts = expr.split()
    if len(parts) != 5:
        raise ValueError(
            f"cron expression must have 5 fields, got {len(parts)}: {expr!r}")

    minutes, hours, doms, months, dows = (
        _parse_field(text, field) for text, field in zip(parts, _FIELDS))

    def restricted(text: str, values: Set[int], field: _Field) -> bool:
        full = set(range(field.lo, field.hi + 1))
        return not (text.startswith("*") and values == full)

    day_or = restricted(parts[2], doms, _DOM) and restricted(parts[4], dows, _DOW)

    # With AND semantics an unrestricted day-of-week matches every day, so the
    # expression fires only if some chosen day of month exists in some chosen
    # month.  (A restricted day-of-week always occurs in every month.)
    if not day_or and not any(
            d <= _MAX_MONTH_DAYS[m] for m in months for d in doms):
        raise ValueError(f"cron expression {expr!r} can never fire")

    return _Schedule(
        minutes=sorted(minutes),
        hours=sorted(hours),
        doms=doms,
        months=sorted(months),
        dows=dows,
        day_or=day_or,
    )


def _first_match(sched: _Schedule, year: int, month: int, day: int,
                 hour: int, minute: int, tzinfo) -> Optional[datetime]:
    """Earliest firing time at or after the given (possibly overflowing)
    components, e.g. ``minute == 60`` means "the start of the next hour".

    Returns None if there is none before the end of year ``MAXYEAR``.
    """
    while year <= MAXYEAR:
        for m in sched.months[bisect_left(sched.months, month):]:
            same_month = m == month
            first_weekday, days_in_month = calendar.monthrange(year, m)
            for d in range(day if same_month else 1, days_in_month + 1):
                # calendar weekday: Monday=0; cron weekday: Sunday=0.
                if not sched.day_matches(d, (first_weekday + d) % 7):
                    continue
                same_day = same_month and d == day
                first_hour = hour if same_day else 0
                for h in sched.hours[bisect_left(sched.hours, first_hour):]:
                    first_minute = minute if (same_day and h == hour) else 0
                    i = bisect_left(sched.minutes, first_minute)
                    if i < len(sched.minutes):
                        return datetime(year, m, d, h, sched.minutes[i],
                                        tzinfo=tzinfo)
        year, month, day, hour, minute = year + 1, 1, 1, 0, 0
    return None


def next_runs(expr: str, start: datetime, n: int) -> List[datetime]:
    """Return the next ``n`` times strictly after ``start`` at which the
    5-field cron expression ``expr`` fires.

    Times are naive datetimes interpreted as UTC, with seconds and
    microseconds equal to 0.  Raises ValueError for an invalid expression
    (or one that can never fire) and for negative ``n``.  If the schedule runs
    past the largest representable datetime, fewer than ``n`` times are
    returned.
    """
    sched = _parse(expr)
    if not isinstance(start, datetime):
        raise TypeError(f"start must be a datetime, not {type(start).__name__}")
    if isinstance(n, bool) or not isinstance(n, int):
        raise TypeError(f"n must be an int, not {type(n).__name__}")
    if n < 0:
        raise ValueError(f"n must be non-negative, got {n}")

    runs: List[datetime] = []
    # Cron fires at second 0, so the first candidate is the next whole minute.
    cursor = (start.year, start.month, start.day, start.hour, start.minute + 1)
    while len(runs) < n:
        found = _first_match(sched, *cursor, tzinfo=start.tzinfo)
        if found is None:
            break
        runs.append(found)
        cursor = (found.year, found.month, found.day, found.hour,
                  found.minute + 1)
    return runs
