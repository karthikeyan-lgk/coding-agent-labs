"""Next run times of a 5-field cron expression, evaluated on local wall-clock time in an IANA zone.

Public API: ``next_runs(expr, start, n, tz="UTC")``.

How it works
------------
Whether a calendar date matches the day-of-month / month / day-of-week fields depends only on the
month, the month's length and the weekday its 1st falls on.  So the parser precomputes, for every
(first weekday, month length) pair, the matching days.  The search then walks month by month (only
months the expression allows), takes the matching days from that table and tries each hour/minute
pair.  Rare expressions therefore cost a handful of operations per month, not per minute.

Each candidate local time is checked against the zone:

* it is skipped if it falls in a DST gap (it does not exist), and
* it is used with ``fold=0`` -- the first occurrence -- when it is ambiguous.

The Gregorian calendar repeats every 400 years and zoneinfo's rules past the end of its explicit
transition table repeat every year, so once the search is past that point a 400-year stretch without
a single run proves the expression will never run again in that zone.
"""

from __future__ import annotations

import calendar
import operator
import re
from datetime import date, datetime, timedelta
from typing import NamedTuple
from zoneinfo import ZoneInfo

__all__ = ["next_runs"]

_MONTH_NAMES = {
    name: number
    for number, name in enumerate(
        ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"), start=1
    )
}
_DOW_NAMES = {name: number for number, name in enumerate(("SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"))}

_DIGITS = re.compile(r"[0-9]+\Z")  # ASCII digits only; int() alone would accept "+5", " 5", "1_0"...

_EPOCH = datetime(1, 1, 1)
_LAST_YEAR = 9999  # datetime.MAXYEAR

# Some zones (e.g. Africa/Casablanca) list explicit transitions until the late 2080s; after that every
# zone follows a yearly rule.  Past this year, 400 years without a run means "never again".
_RULES_SETTLED_YEAR = 2100
_CALENDAR_CYCLE_YEARS = 400


class _Field(NamedTuple):
    name: str
    lo: int  # smallest accepted value
    hi: int  # largest accepted value
    top: int  # where "*" and "N/step" stop (differs from hi only for day of week, where 7 = Sunday)
    names: dict[str, int]


_MINUTE = _Field("minute", 0, 59, 59, {})
_HOUR = _Field("hour", 0, 23, 23, {})
_DOM = _Field("day-of-month", 1, 31, 31, {})
_MONTH = _Field("month", 1, 12, 12, _MONTH_NAMES)
_DOW = _Field("day-of-week", 0, 7, 6, _DOW_NAMES)


class _Schedule(NamedTuple):
    minutes: tuple[int, ...]
    hours: tuple[int, ...]
    months: tuple[int, ...]
    # (weekday of the 1st with Sunday = 0, days in month) -> matching days of that month, ascending
    days: dict[tuple[int, int], tuple[int, ...]]


# ----------------------------------------------------------------------------------------------------
# Parsing
# ----------------------------------------------------------------------------------------------------


def _value(token: str, field: _Field) -> int:
    if _DIGITS.match(token):
        value = int(token)
    elif token in field.names:
        value = field.names[token]
    elif token.isalpha():
        raise ValueError(f"unknown name {token!r} in {field.name} field")
    else:
        raise ValueError(f"invalid {field.name} value {token!r}")
    if not field.lo <= value <= field.hi:
        raise ValueError(f"{field.name} value {value} is out of range {field.lo}-{field.hi}")
    return value


def _expand(item: str, field: _Field) -> range:
    """Expand ``*``, ``a``, ``a-b`` optionally followed by ``/step``."""
    base, slash, step_text = item.partition("/")
    step = 1
    if slash:
        if not _DIGITS.match(step_text):
            raise ValueError(f"invalid step {step_text!r} in {field.name} field")
        step = int(step_text)
        if step == 0:
            raise ValueError(f"step of 0 in {field.name} field")
    if base == "*":
        first, last = field.lo, field.top
    elif "-" in base:
        first_text, _, last_text = base.partition("-")
        first, last = _value(first_text, field), _value(last_text, field)
        if first > last:
            raise ValueError(f"range {base!r} in {field.name} field starts after it ends")
    else:
        first = _value(base, field)
        last = max(first, field.top) if slash else first  # "5/10": from 5 up to the field's maximum
    return range(first, last + 1, step)


def _items(text: str, field: _Field) -> list[str]:
    items = text.split(",")
    if "" in items:
        raise ValueError(f"empty list item in {field.name} field {text!r}")
    return items


def _parse_simple(text: str, field: _Field) -> set[int]:
    values: set[int] = set()
    for item in _items(text, field):
        values.update(_expand(item, field))
    return values


def _parse_dom(text: str) -> tuple[set[int], bool]:
    """Day of month: returns (days, whether ``L`` -- last day of the month -- is included)."""
    days: set[int] = set()
    last = False
    for item in _items(text, _DOM):
        if item == "L":
            last = True
        else:
            days.update(_expand(item, _DOM))
    return days, last


def _weekday(token: str) -> int:
    if "-" in token or "/" in token or token == "*":
        raise ValueError("'L' and '#' can't be combined with a range or step in day-of-week field")
    return _value(token, _DOW) % 7


def _parse_dow(text: str) -> tuple[set[int], set[int], set[tuple[int, int]]]:
    """Day of week: returns (weekdays, weekdays wanted on their last occurrence, (weekday, k) pairs)."""
    weekdays: set[int] = set()
    last: set[int] = set()
    nth: set[tuple[int, int]] = set()
    for item in _items(text, _DOW):
        if "#" in item:
            day_text, _, k_text = item.partition("#")
            if not _DIGITS.match(k_text) or not 1 <= int(k_text) <= 5:
                raise ValueError(f"invalid '#' occurrence in {item!r}: must be 1-5")
            nth.add((_weekday(day_text), int(k_text)))
        elif item.endswith("L"):  # no day name ends in L, so "FRIL" is unambiguous
            day_text = item[:-1]
            if not day_text:
                raise ValueError("'L' in day-of-week field needs a day, e.g. '5L' or 'FRIL'")
            last.add(_weekday(day_text))
        else:
            weekdays.update(value % 7 for value in _expand(item, _DOW))
    return weekdays, last, nth


def _day_table(
    dom: set[int],
    dom_last: bool,
    dow: set[int],
    dow_last: set[int],
    dow_nth: set[tuple[int, int]],
    either: bool,
) -> dict[tuple[int, int], tuple[int, ...]]:
    table = {}
    for first_weekday in range(7):
        for length in (28, 29, 30, 31):
            matching = []
            for day in range(1, length + 1):
                weekday = (first_weekday + day - 1) % 7
                dom_ok = day in dom or (dom_last and day == length)
                dow_ok = (
                    weekday in dow
                    or (weekday in dow_last and day > length - 7)
                    or (weekday, (day - 1) // 7 + 1) in dow_nth
                )
                if (dom_ok or dow_ok) if either else (dom_ok and dow_ok):
                    matching.append(day)
            table[first_weekday, length] = tuple(matching)
    return table


def _month_lengths(month: int) -> tuple[int, ...]:
    if month == 2:
        return (28, 29)
    return (30,) if month in (4, 6, 9, 11) else (31,)


def _parse(expr: str) -> _Schedule:
    if not isinstance(expr, str):
        raise TypeError(f"expr must be a str, not {type(expr).__name__}")
    if not expr.isascii():
        raise ValueError(f"invalid cron expression {expr!r}: non-ASCII characters")
    fields = expr.upper().split(" ")
    if len(fields) != 5:
        raise ValueError(f"cron expression must have 5 fields separated by single spaces, got {expr!r}")
    minute_text, hour_text, dom_text, month_text, dow_text = fields

    minutes = _parse_simple(minute_text, _MINUTE)
    hours = _parse_simple(hour_text, _HOUR)
    dom, dom_last = _parse_dom(dom_text)
    months = _parse_simple(month_text, _MONTH)
    dow, dow_last, dow_nth = _parse_dow(dow_text)

    # Unrestricted ("*") day fields match every day, so OR-ing is only right when both are restricted.
    either = dom_text != "*" and dow_text != "*"
    days = _day_table(dom, dom_last, dow, dow_last, dow_nth, either)

    # Every (month, length, weekday of the 1st) combination occurs in each 400-year Gregorian cycle.
    if not any(days[first, length] for month in months for length in _month_lengths(month) for first in range(7)):
        raise ValueError(f"cron expression {expr!r} can never fire")

    return _Schedule(tuple(sorted(minutes)), tuple(sorted(hours)), tuple(sorted(months)), days)


# ----------------------------------------------------------------------------------------------------
# Searching
# ----------------------------------------------------------------------------------------------------


def _zone(tz: str) -> ZoneInfo:
    if not isinstance(tz, str) or not tz:
        raise ValueError(f"unknown time zone {tz!r}")
    try:
        return ZoneInfo(tz)
    except Exception as exc:  # ZoneInfoNotFoundError, invalid keys, unreadable/non-TZif files...
        raise ValueError(f"unknown time zone {tz!r}") from exc


def _instant(dt: datetime) -> timedelta:
    """Absolute position of an aware datetime on the UTC time line (honours ``fold``; can't overflow).

    Aware datetimes sharing a tzinfo compare by wall clock and ignore ``fold``, so they can't be
    compared directly around a DST fall-back.
    """
    return dt.replace(tzinfo=None) - _EPOCH - dt.utcoffset()


def _first_local_date(start: datetime, zone: ZoneInfo) -> date | None:
    """Local date of ``start`` in ``zone``: no earlier local date can hold a run after ``start``."""
    try:
        return start.astimezone(zone).date()
    except OverflowError:  # start's instant is outside datetime's range when shown in zone
        return date.min if start.year == 1 else None


def next_runs(expr: str, start: datetime, n: int, tz: str = "UTC") -> list[datetime]:
    """Return the next ``n`` times strictly after ``start`` at which ``expr`` fires in zone ``tz``.

    The expression is matched against local wall-clock time in ``tz``.  Local times skipped by a DST
    jump never fire; local times that happen twice fire only at their first occurrence.  Results are
    aware datetimes in ``ZoneInfo(tz)``, whole minutes, ascending.

    Raises ``ValueError`` for a malformed expression, one that can never fire, an unknown ``tz`` or a
    naive ``start`` (and if fewer than ``n`` runs exist before the year 10000).
    """
    schedule = _parse(expr)
    zone = _zone(tz)
    if not isinstance(start, datetime):
        raise TypeError(f"start must be a datetime, not {type(start).__name__}")
    if start.tzinfo is None or start.utcoffset() is None:
        raise ValueError("start must be timezone-aware")
    if isinstance(n, bool):
        raise TypeError("n must be an int, not bool")
    n = operator.index(n)  # TypeError for non-integers
    if n < 0:
        raise ValueError(f"n must not be negative, got {n}")
    if n == 0:
        return []

    after = _instant(start)
    begin = _first_local_date(start, zone)
    if begin is None:
        raise ValueError(f"no run of {expr!r} after {start.isoformat()} is representable")

    runs: list[datetime] = []
    last_run_year = begin.year
    for year in range(begin.year, _LAST_YEAR + 1):
        if year > max(last_run_year, _RULES_SETTLED_YEAR) + _CALENDAR_CYCLE_YEARS:
            if runs:
                raise ValueError(f"{expr!r} fires only {len(runs)} more time(s) in {tz}, not {n}")
            raise ValueError(f"{expr!r} can never fire again in time zone {tz}")
        for month in schedule.months:
            if year == begin.year and month < begin.month:
                continue
            monday_based_first, length = calendar.monthrange(year, month)
            for day in schedule.days[(monday_based_first + 1) % 7, length]:
                if year == begin.year and month == begin.month and day < begin.day:
                    continue
                for hour in schedule.hours:
                    for minute in schedule.minutes:
                        wall = datetime(year, month, day, hour, minute)
                        candidate = wall.replace(tzinfo=zone)  # fold=0: the first occurrence
                        offset = candidate.utcoffset()
                        if offset < candidate.replace(fold=1).utcoffset():
                            continue  # inside a DST gap: this wall time doesn't exist
                        if wall - _EPOCH - offset <= after:
                            continue
                        runs.append(candidate)
                        if len(runs) == n:
                            return runs
                        last_run_year = year
    raise ValueError(f"{expr!r} fires only {len(runs)} more time(s) before the year 10000, not {n}")
