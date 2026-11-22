"""Next fire times of a 5-field cron expression, evaluated in an IANA time zone.

Public API: :func:`next_runs`.

How it works
------------
The expression is parsed once (and cached) into plain sets of values.  For the
two day fields, every month shape that can exist -- a length of 28..31 days and
a weekday for the 1st -- is pre-resolved into the tuple of matching days, so the
search only visits days that actually fire.  The search walks months forward in
*local* (wall-clock) time, and for each matching day tries the matching hours
and minutes in order.

Daylight saving is handled per candidate wall time using PEP 495 ``fold``:

* a wall time inside a gap has a smaller UTC offset with ``fold=0`` than with
  ``fold=1``; such times never fire;
* a repeated wall time keeps ``fold=0``, i.e. its first occurrence; the second
  occurrence is never produced.

For existing wall times with ``fold=0`` the mapping wall time -> instant is
strictly increasing, so walking wall times in order yields instants in order.

Expressions that can never fire on the calendar (``0 0 30 2 *``) are rejected
at parse time.  Expressions that are possible on the calendar but whose every
time is swallowed by DST gaps in ``tz`` (e.g. ``30 2 * 3 SUN#2`` in
America/New_York) are detected by search: once time-zone rules are purely
rule-based (well before ``_PERIODIC_FROM``), local time repeats with the
400-year Gregorian cycle, so 401 years without a fire means "never again".
"""

from __future__ import annotations

import calendar
import operator
import re
from bisect import bisect_left
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo

__all__ = ["next_runs"]

_MONTH_NAMES = {
    name: number
    for number, name in enumerate(
        ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"),
        start=1,
    )
}
_DOW_NAMES = {
    name: number
    for number, name in enumerate(("SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"))
}
_DIGITS = re.compile(r"[0-9]+")

# Lengths each month can have; February is 28 or 29 days.  In the 400-year
# Gregorian cycle every (month, length, weekday of the 1st) combination occurs.
_MONTH_LENGTHS = {m: (28, 29) if m == 2 else (calendar.monthrange(2001, m)[1],) for m in range(1, 13)}

# Explicit transitions in tzdata end in the 2080s (Gaza, Casablanca); after
# that, offsets follow annual rules and local time is periodic with 400 years.
_PERIODIC_FROM = 2200
_CYCLE_YEARS = 400
_MAX_YEAR = 9999  # datetime.MAXYEAR

_EPOCH = datetime(1970, 1, 1)


@dataclass(frozen=True)
class _Field:
    name: str
    lo: int
    hi: int  # highest value that may be written explicitly
    star_hi: int  # highest value covered by '*' and by open-ended steps like '5/10'
    names: dict[str, int] | None = None


_MINUTE = _Field("minute", 0, 59, 59)
_HOUR = _Field("hour", 0, 23, 23)
_DOM = _Field("day of month", 1, 31, 31)
_MONTH = _Field("month", 1, 12, 12, _MONTH_NAMES)
_DOW = _Field("day of week", 0, 7, 6, _DOW_NAMES)  # 7 is accepted as Sunday


@dataclass(frozen=True)
class _Schedule:
    minutes: tuple[int, ...]
    hours: tuple[int, ...]
    months: frozenset[int]
    # (month length, cron weekday of the 1st with Sunday = 0) -> matching days
    days: dict[tuple[int, int], tuple[int, ...]]


# --------------------------------------------------------------------------
# Parsing
# --------------------------------------------------------------------------

def _value(token: str, field: _Field, item: str) -> int:
    if _DIGITS.fullmatch(token):
        value = int(token)
    elif field.names is not None and token.upper() in field.names:
        value = field.names[token.upper()]
    else:
        raise ValueError(f"invalid {field.name} value {token!r} in {item!r}")
    if not field.lo <= value <= field.hi:
        raise ValueError(
            f"{field.name} value {value} out of range {field.lo}-{field.hi} in {item!r}"
        )
    return value


def _range_item(item: str, field: _Field) -> set[int]:
    """Parse '*', 'a', 'a-b', each optionally followed by '/step'."""
    base, slash, step_text = item.partition("/")
    step = 1
    if slash:
        if not _DIGITS.fullmatch(step_text):
            raise ValueError(f"invalid step {step_text!r} in {field.name} item {item!r}")
        step = int(step_text)
        if step == 0:
            raise ValueError(f"step of 0 in {field.name} item {item!r}")

    if base == "*":
        first, last = field.lo, field.star_hi
    elif "-" in base:
        a, _, b = base.partition("-")
        first, last = _value(a, field, item), _value(b, field, item)
        if first > last:
            raise ValueError(f"{field.name} range {item!r} starts after it ends")
    else:
        first = _value(base, field, item)
        # 'a/step' runs from a up to the field's maximum.
        last = max(field.star_hi, first) if slash else first
    return set(range(first, last + 1, step))


def _parse_simple(text: str, field: _Field) -> frozenset[int]:
    values: set[int] = set()
    for item in _items(text, field):
        values |= _range_item(item, field)
    return frozenset(values)


def _items(text: str, field: _Field) -> list[str]:
    items = text.split(",")
    if any(item == "" for item in items):
        raise ValueError(f"empty list item in {field.name} field {text!r}")
    return items


def _parse_dom(text: str) -> tuple[frozenset[int], bool]:
    values: set[int] = set()
    last = False
    for item in _items(text, _DOM):
        if item.upper() == "L":
            last = True
        else:
            values |= _range_item(item, _DOM)
    return frozenset(values), last


def _parse_dow(text: str) -> tuple[frozenset[int], frozenset[int], frozenset[tuple[int, int]]]:
    values: set[int] = set()
    last: set[int] = set()  # weekdays: "last <weekday> of the month"
    nth: set[tuple[int, int]] = set()  # (weekday, k): "k-th <weekday> of the month"
    for item in _items(text, _DOW):
        if "#" in item:
            day_text, _, k_text = item.partition("#")
            if not day_text:
                raise ValueError(f"missing weekday before '#' in {item!r}")
            if not _DIGITS.fullmatch(k_text):
                raise ValueError(f"invalid occurrence {k_text!r} after '#' in {item!r}")
            k = int(k_text)
            if not 1 <= k <= 5:
                raise ValueError(f"occurrence after '#' must be 1-5 in {item!r}")
            nth.add((_value(day_text, _DOW, item) % 7, k))
        elif item.upper().endswith("L"):
            day_text = item[:-1]
            if not day_text:
                raise ValueError(f"'L' in day of week needs a weekday, e.g. '5L', in {item!r}")
            last.add(_value(day_text, _DOW, item) % 7)
        else:
            values |= _range_item(item, _DOW)
    return frozenset(v % 7 for v in values), frozenset(last), frozenset(nth)


def _matching_days(
    length: int,
    first_weekday: int,
    dom: frozenset[int],
    dom_last: bool,
    dow: frozenset[int],
    dow_last: frozenset[int],
    dow_nth: frozenset[tuple[int, int]],
    either: bool,
) -> tuple[int, ...]:
    by_dom = {d for d in dom if d <= length}
    if dom_last:
        by_dom.add(length)

    by_dow = {d for d in range(1, length + 1) if (first_weekday + d - 1) % 7 in dow}
    last_weekday = (first_weekday + length - 1) % 7
    for weekday in dow_last:
        by_dow.add(length - (last_weekday - weekday) % 7)
    for weekday, k in dow_nth:
        day = 1 + (weekday - first_weekday) % 7 + 7 * (k - 1)
        if day <= length:
            by_dow.add(day)

    # Unrestricted ('*') day fields match every day, so intersecting with them
    # leaves just the restricted field -- the standard cron rule.
    return tuple(sorted(by_dom | by_dow if either else by_dom & by_dow))


@lru_cache(maxsize=512)
def _parse(expr: str) -> _Schedule:
    fields = expr.split(" ")
    if len(fields) != 5:
        raise ValueError(
            f"expected 5 fields separated by single spaces, got {len(fields)} in {expr!r}"
        )
    minute_text, hour_text, dom_text, month_text, dow_text = fields

    minutes = tuple(sorted(_parse_simple(minute_text, _MINUTE)))
    hours = tuple(sorted(_parse_simple(hour_text, _HOUR)))
    months = _parse_simple(month_text, _MONTH)
    dom, dom_last = _parse_dom(dom_text)
    dow, dow_last, dow_nth = _parse_dow(dow_text)

    # Both day fields restricted -> a day fires if EITHER matches.
    either = dom_text != "*" and dow_text != "*"
    days = {
        (length, weekday): _matching_days(
            length, weekday, dom, dom_last, dow, dow_last, dow_nth, either
        )
        for length in (28, 29, 30, 31)
        for weekday in range(7)
    }

    if not any(
        days[length, weekday]
        for month in months
        for length in _MONTH_LENGTHS[month]
        for weekday in range(7)
    ):
        raise ValueError(f"cron expression {expr!r} can never fire")

    return _Schedule(minutes, hours, months, days)


def _zone(tz: str) -> ZoneInfo:
    if not isinstance(tz, str):
        raise ValueError(f"time zone must be an IANA name string, got {tz!r}")
    try:
        return ZoneInfo(tz)
    except Exception as exc:  # ZoneInfoNotFoundError, bad keys, directories, ...
        raise ValueError(f"unknown time zone {tz!r}") from exc


# --------------------------------------------------------------------------
# Search
# --------------------------------------------------------------------------

def next_runs(expr: str, start: datetime, n: int, tz: str = "UTC") -> list[datetime]:
    """Return the next ``n`` fire times of ``expr`` strictly after ``start``.

    ``expr`` is a 5-field cron expression matched against local wall-clock
    time in the IANA zone ``tz``.  ``start`` must be timezone-aware (any zone).
    Results are aware datetimes with ``tzinfo=ZoneInfo(tz)``, whole minutes,
    in increasing order.

    Wall times skipped by a DST gap never fire; wall times repeated by a DST
    fold fire once, at their first occurrence.

    Raises ``ValueError`` for an invalid expression, an expression that can
    never fire, a naive ``start``, an unknown ``tz`` or a negative ``n``.  If
    the expression stops firing for good (possible only because of the time
    zone's rules) or the year 9999 is reached, fewer than ``n`` times are
    returned; if it would never fire at all after ``start``, ``ValueError``.
    """
    if not isinstance(expr, str):
        raise TypeError(f"expr must be a str, got {type(expr).__name__}")
    if not isinstance(start, datetime):
        raise TypeError(f"start must be a datetime, got {type(start).__name__}")
    n = operator.index(n)

    schedule = _parse(expr)
    if start.tzinfo is None or start.utcoffset() is None:
        raise ValueError("start must be timezone-aware")
    zone = _zone(tz)
    if n < 0:
        raise ValueError(f"n must be >= 0, got {n}")
    if n == 0:
        return []

    runs, stopped_firing = _search(schedule, start, n, zone)
    if stopped_firing and not runs:
        raise ValueError(f"cron expression {expr!r} never fires after {start} in {tz}")
    return runs


def _search(
    schedule: _Schedule, start: datetime, n: int, zone: ZoneInfo
) -> tuple[list[datetime], bool]:
    """Return ``(runs, stopped_firing)``.

    ``stopped_firing`` is True when the search gave up because a whole
    400-year cycle of periodic time-zone rules passed without a run, i.e. the
    expression will never fire again in this zone.  It is False when ``n``
    runs were found or the end of the datetime range was reached.
    """
    # The start instant as an offset from the Unix epoch; pure arithmetic, so
    # it can't overflow even at the edges of the datetime range.
    start_instant = start.replace(tzinfo=None) - _EPOCH - start.utcoffset()

    try:
        local = start.astimezone(zone)
    except OverflowError:
        if start_instant > timedelta(0):
            return [], False  # nothing representable lies after start
        year, month, first_day, first_hour, first_minute = 1, 1, None, 0, 0
    else:
        year, month = local.year, local.month
        first_day = (local.year, local.month, local.day)
        first_hour, first_minute = local.hour, local.minute

    minutes, hours, months, days = schedule.minutes, schedule.hours, schedule.months, schedule.days
    runs: list[datetime] = []
    after_start = False  # once one run is after start, all later ones are too
    periodic_from = max(year, _PERIODIC_FROM)
    last_run_year = year

    while year <= _MAX_YEAR and year <= max(periodic_from, last_run_year) + _CYCLE_YEARS:
        if month in months:
            weekday, length = calendar.monthrange(year, month)  # Monday = 0
            for day in days[length, (weekday + 1) % 7]:
                hour_list = hours
                on_first_day = False
                if first_day is not None and not after_start:
                    today = (year, month, day)
                    if today < first_day:
                        continue
                    if today == first_day:
                        on_first_day = True
                        hour_list = hours[bisect_left(hours, first_hour):]

                for hour in hour_list:
                    minute_list = minutes
                    if on_first_day and hour == first_hour:
                        minute_list = minutes[bisect_left(minutes, first_minute):]
                    for minute in minute_list:
                        run = datetime(year, month, day, hour, minute, tzinfo=zone)
                        offset = run.utcoffset()
                        if offset < run.replace(fold=1).utcoffset():
                            continue  # inside a DST gap: this wall time doesn't exist
                        if not after_start:
                            if run.replace(tzinfo=None) - _EPOCH - offset <= start_instant:
                                continue
                            after_start = True
                        runs.append(run)
                        if len(runs) == n:
                            return runs, False
                        last_run_year = year

        month += 1
        if month == 13:
            month = 1
            year += 1

    return runs, year <= _MAX_YEAR
