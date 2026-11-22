"""Next run times of a 5-field cron expression, evaluated in an IANA time zone.

The only public function is :func:`next_runs`.

How it works: the expression is matched against local wall-clock times, which are
enumerated in increasing order (jumping straight to the next matching month, day,
hour and minute, so rare schedules cost almost nothing to search).  Each candidate is
taken with ``fold=0`` - its first occurrence when the clock goes back - and dropped if
the clock jumps over it.  Within every tz database zone, mapping local times to their
first occurrence only moves forwards, so candidates come out in chronological order.

Some combinations of schedule and zone can never fire again, e.g. ``30 2 * 3 SUN#2``
in ``America/New_York`` (2:30 on the second Sunday of March is skipped every year).
The search is therefore bounded: after a zone's last explicitly listed transition,
``zoneinfo`` derives transitions from a yearly rule, and both that rule and the
Gregorian calendar repeat every 400 years.  A 400-year stretch past that point
without a single run means there will never be another one.
"""

from __future__ import annotations

import calendar
import functools
import operator
import os
import re
import struct
import zoneinfo
from bisect import bisect_left
from datetime import datetime, timedelta, timezone
from typing import NamedTuple, Optional
from zoneinfo import ZoneInfo

__all__ = ["next_runs"]


class _Field(NamedTuple):
    name: str
    low: int  # smallest valid value
    high: int  # largest valid value
    star_high: int  # largest value covered by "*" and by open-ended steps such as "5/10"
    names: Optional[dict]


_MONTH_NAMES = {name: number for number, name in enumerate(
    ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"), start=1)}
_DAY_NAMES = {name: number for number, name in enumerate(
    ("SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"))}

_MINUTE = _Field("minute", 0, 59, 59, None)
_HOUR = _Field("hour", 0, 23, 23, None)
_DAY_OF_MONTH = _Field("day-of-month", 1, 31, 31, None)
_MONTH = _Field("month", 1, 12, 12, _MONTH_NAMES)
_DAY_OF_WEEK = _Field("day-of-week", 0, 7, 6, _DAY_NAMES)  # 7 is another way to say Sunday (0)

# The longest each month can be (February in leap years); index 0 is unused.
_LONGEST_MONTH = (0, 31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)

_PLAIN_ITEM = re.compile(r"(\*|[0-9A-Za-z]+(?:-[0-9A-Za-z]+)?)(?:/([0-9]+))?")
_LAST_WEEKDAY = re.compile(r"([0-9A-Z]+)L")  # matched against the upper-cased item
_NTH_WEEKDAY = re.compile(r"([0-9A-Z]+)#([0-9]+)")  # matched against the upper-cased item

_MAX_YEAR = datetime.max.year
_CYCLE_YEARS = 400  # the Gregorian calendar (and so every yearly DST rule) repeats every 400 years
_FALLBACK_RULES_END_YEAR = 2200  # used if a zone's data file can't be inspected


# --------------------------------------------------------------------------- parsing


def _value(token: str, field: _Field) -> int:
    """A single number or name, range-checked."""
    if token.isascii() and token.isdigit():
        value = int(token)
    else:
        value = (field.names or {}).get(token.upper())
        if value is None:
            raise ValueError(f"unknown {field.name} value {token!r}")
    if not field.low <= value <= field.high:
        raise ValueError(f"{field.name} value {value} is out of range {field.low}-{field.high}")
    return value


def _plain_values(item: str, field: _Field) -> range:
    """Values of a list item without L/#: '*', '5', '1-5', or any of those with '/step'."""
    match = _PLAIN_ITEM.fullmatch(item)
    if match is None:
        raise ValueError(f"invalid {field.name} item {item!r}")
    base, step = match.groups()
    if base == "*":
        first, last = field.low, field.star_high
    elif "-" in base:
        first, last = (_value(token, field) for token in base.split("-"))
        if first > last:
            raise ValueError(f"{field.name} range {base!r} starts after it ends")
    else:
        first = _value(base, field)
        # "5/10" means "5, 15, 25, ... up to the field's maximum".
        last = max(first, field.star_high) if step is not None else first
    if step is None:
        return range(first, last + 1)
    if int(step) == 0:
        raise ValueError(f"{field.name} item {item!r} has a step of 0")
    return range(first, last + 1, int(step))


def _simple_field(text: str, field: _Field) -> tuple:
    values = set()
    for item in text.split(","):
        values.update(_plain_values(item, field))
    return tuple(sorted(values))


class _Schedule:
    """A parsed cron expression."""

    def __init__(self, expr: str):
        if not isinstance(expr, str):
            raise TypeError(f"expr must be a str, not {type(expr).__name__}")
        fields = expr.split()
        if len(fields) != 5:
            raise ValueError(f"a cron expression has 5 fields, got {len(fields)} in {expr!r}")
        minute, hour, day_of_month, month, day_of_week = fields

        self.minutes = _simple_field(minute, _MINUTE)
        self.hours = _simple_field(hour, _HOUR)
        self.months = _simple_field(month, _MONTH)

        # Day of month: plain days, plus "L" (last day of the month).
        self.monthdays = set()
        self.last_monthday = False
        for item in day_of_month.split(","):
            if item.upper() == "L":
                self.last_monthday = True
            else:
                self.monthdays.update(_plain_values(item, _DAY_OF_MONTH))

        # Day of week (Sunday = 0): plain weekdays, "<d>L" (last <d> of the month) and
        # "<d>#<k>" (k-th <d> of the month).
        self.weekdays = set()
        self.last_weekdays = set()
        self.nth_weekdays = set()  # (weekday, k)
        for item in day_of_week.split(","):
            upper = item.upper()
            nth = _NTH_WEEKDAY.fullmatch(upper)
            last = _LAST_WEEKDAY.fullmatch(upper)
            if nth:
                k = int(nth[2])
                if not 1 <= k <= 5:
                    raise ValueError(f"day-of-week item {item!r}: '#' must be followed by 1-5")
                self.nth_weekdays.add((_value(nth[1], _DAY_OF_WEEK) % 7, k))
            elif last:
                self.last_weekdays.add(_value(last[1], _DAY_OF_WEEK) % 7)
            else:
                self.weekdays.update(value % 7 for value in _plain_values(item, _DAY_OF_WEEK))

        # Standard cron rule: when both day fields are restricted, either one may match.
        self.any_monthday = day_of_month == "*"
        self.any_weekday = day_of_week == "*"
        self.either_day = not self.any_monthday and not self.any_weekday

        # Every weekday item fires in some month (the 5th <d> of February happens in the
        # leap years whose February starts on <d>), so a schedule can only be impossible
        # when it is restricted by day of month alone, to days its months never have.
        if self.any_weekday and not self.last_monthday:
            if min(self.monthdays) > max(_LONGEST_MONTH[m] for m in self.months):
                raise ValueError(f"cron expression {expr!r} can never fire")

        self._days_cache = {}

    def _days(self, year: int, month: int) -> tuple:
        """Sorted days of the given month that match the day-of-month/day-of-week fields."""
        key = (year, month)
        days = self._days_cache.get(key)
        if days is None:
            if len(self._days_cache) >= 512:  # searches move forwards; old months aren't needed
                self._days_cache.clear()
            first_weekday, length = calendar.monthrange(year, month)  # Monday = 0
            matching = []
            for day in range(1, length + 1):
                weekday = (first_weekday + day) % 7  # Sunday = 0
                monthday_ok = (self.any_monthday or day in self.monthdays
                               or (self.last_monthday and day == length))
                weekday_ok = (self.any_weekday or weekday in self.weekdays
                              or (weekday in self.last_weekdays and day + 7 > length)
                              or (weekday, (day + 6) // 7) in self.nth_weekdays)
                if (monthday_ok or weekday_ok) if self.either_day else (monthday_ok and weekday_ok):
                    matching.append(day)
            days = self._days_cache[key] = tuple(matching)
        return days

    def next_match(self, year, month, day, hour, minute, last_year):
        """The first matching local (year, month, day, hour, minute) at or after the given
        one, or None if there is none up to the end of `last_year`.  The arguments may
        overflow their field by one (e.g. minute 60); that carries into the next field."""
        months, hours, minutes = self.months, self.hours, self.minutes
        while year <= last_year:
            i = bisect_left(months, month)
            if i == len(months):
                year, month, day, hour, minute = year + 1, 1, 1, 0, 0
                continue
            if months[i] != month:
                month, day, hour, minute = months[i], 1, 0, 0
            days = self._days(year, month)
            i = bisect_left(days, day)
            if i == len(days):
                month, day, hour, minute = month + 1, 1, 0, 0
                continue
            if days[i] != day:
                day, hour, minute = days[i], 0, 0
            i = bisect_left(hours, hour)
            if i == len(hours):
                day, hour, minute = day + 1, 0, 0
                continue
            if hours[i] != hour:
                hour, minute = hours[i], 0
            i = bisect_left(minutes, minute)
            if i == len(minutes):
                hour, minute = hour + 1, 0
                continue
            return year, month, day, hour, minutes[i]
        return None


@functools.lru_cache(maxsize=64)
def _schedule(expr: str) -> _Schedule:
    return _Schedule(expr)


# --------------------------------------------------------------------------- time zones


def _zone(tz) -> ZoneInfo:
    if isinstance(tz, ZoneInfo):
        return tz
    if not isinstance(tz, str):
        raise TypeError(f"tz must be an IANA time zone name, not {type(tz).__name__}")
    try:
        return ZoneInfo(tz)
    except Exception as exc:  # ZoneInfoNotFoundError, invalid keys, unreadable files, ...
        raise ValueError(f"unknown time zone {tz!r}") from exc


def _read_tzif(key: str) -> Optional[bytes]:
    """The zone's TZif data, found the same way zoneinfo finds it."""
    for root in zoneinfo.TZPATH:
        path = os.path.join(root, key)
        if os.path.isfile(path):
            with open(path, "rb") as file:
                return file.read()
    from importlib import resources

    *package, name = key.split("/")
    return resources.files(".".join(["tzdata", "zoneinfo", *package])).joinpath(name).read_bytes()


def _last_transition(data: bytes) -> Optional[int]:
    """Unix time of the last transition listed in TZif data (None if there are none)."""
    if data[:4] != b"TZif":
        raise ValueError("not a TZif file")
    counts = struct.unpack_from(">6l", data, 20)  # isut, isstd, leap, time, type, char counts
    start, size, fmt = 44, 4, ">l"
    if data[4] >= ord("2"):  # skip the 32-bit block; the 64-bit one follows with its own header
        isut, isstd, leap, times, types, chars = counts
        start += times * 5 + types * 6 + chars + leap * 8 + isstd + isut
        counts = struct.unpack_from(">6l", data, start + 20)
        start, size, fmt = start + 44, 8, ">q"
    times = counts[3]
    if times == 0:
        return None
    return struct.unpack_from(fmt, data, start + (times - 1) * size)[0]


@functools.lru_cache(maxsize=None)
def _rules_end_year(key: Optional[str]) -> int:
    """Year of the zone's last explicitly listed UTC-offset change.  After it, zoneinfo
    computes transitions from a yearly rule, so the zone repeats every 400 years."""
    try:
        last = _last_transition(_read_tzif(key))
        return 1 if last is None else (datetime(1970, 1, 1) + timedelta(seconds=last)).year
    except Exception:  # no key, data not found or unreadable, out-of-range timestamp, ...
        return _FALLBACK_RULES_END_YEAR


# --------------------------------------------------------------------------- search


def _first_position(start: datetime, zone: ZoneInfo) -> tuple:
    """Local (year, month, day, hour, minute) to start searching from: the minute after
    start's own local time in `zone`.  Earlier local times can't fire after `start`,
    because mapping local times to instants never goes backwards."""
    try:
        local = start.astimezone(zone)
    except OverflowError:  # start is within a day of datetime's limits
        # Its local time in `zone` is within two days of its own wall time; candidates
        # before `start` are filtered out later anyway.
        try:
            local = start.replace(tzinfo=None) - timedelta(days=2)
        except OverflowError:
            return 1, 1, 1, 0, 0
        return local.year, local.month, local.day, local.hour, local.minute
    return local.year, local.month, local.day, local.hour, local.minute + 1


def _exists(local: datetime) -> bool:
    """Whether the aware local time really occurs.  In a gap (the clock jumps over it)
    fold=0 gives the offset before the jump and fold=1 the larger one after it; for
    any other time fold=0 gives the same or (when the clock goes back) a larger one."""
    return local.utcoffset() >= local.replace(fold=1).utcoffset()


def _first_minute_after_gap(local: datetime) -> tuple:
    """`local` lies in a gap: return the first whole local minute after it that exists,
    as (year, month, day, hour, minute).  Everything in between is in the gap too, so a
    schedule firing every minute of it (``* 2 * * *`` on a 2:00 -> 3:00 change) costs a
    handful of checks instead of one per minute."""
    naive = local.replace(tzinfo=None)
    minute = timedelta(minutes=1)
    jump = local.replace(fold=1).utcoffset() - local.utcoffset()  # how far the clock jumps
    skipped, present = 0, max(1, -(-jump // minute))  # minutes after `local`
    if present > 1 and not _exists((naive + present * minute).replace(tzinfo=local.tzinfo)):
        present = 1  # not a simple jump; fall back to stepping minute by minute
    while present - skipped > 1:
        middle = (skipped + present) // 2
        if _exists((naive + middle * minute).replace(tzinfo=local.tzinfo)):
            present = middle
        else:
            skipped = middle
    first = naive + present * minute
    return first.year, first.month, first.day, first.hour, first.minute


# --------------------------------------------------------------------------- public API


def next_runs(expr: str, start: datetime, n: int, tz: str = "UTC") -> list[datetime]:
    """Return the next `n` times, strictly after `start`, at which the cron expression
    `expr` fires in the time zone `tz` (an IANA name such as "Europe/London").

    `expr` has five fields - minute, hour, day of month, month, day of week - and is
    matched against local wall-clock time in `tz`.  A local time that is skipped when
    the clock jumps forward never fires; one that happens twice fires only the first
    time.  `start` must be timezone-aware (in any zone).  The result is in increasing
    order, each value aware in `tz` (``tzinfo=ZoneInfo(tz)``) with zero seconds.

    Raises ValueError for an invalid or never-firing expression, a naive `start`, an
    unknown `tz`, a negative `n`, or when fewer than `n` run times remain (the schedule
    stops firing in this zone, or the datetime range ends at year 9999).
    """
    schedule = _schedule(expr)
    zone = _zone(tz)

    if not isinstance(start, datetime):
        raise TypeError(f"start must be a datetime, not {type(start).__name__}")
    offset = start.utcoffset() if start.tzinfo is not None else None
    if offset is None:
        raise ValueError("start must be timezone-aware")
    try:
        count = operator.index(n)
    except TypeError:
        raise TypeError(f"n must be an integer, not {type(n).__name__}") from None
    if count < 0:
        raise ValueError("n must not be negative")
    if count == 0:
        return []

    # The same instant with a fixed-offset tzinfo: subtracting it from a local time in
    # `zone` compares true instants (a shared tzinfo would compare wall times and ignore
    # fold) and, unlike converting to UTC, can't overflow at the ends of the date range.
    start = start.replace(tzinfo=timezone(offset))
    position = _first_position(start, zone)
    # A year from which the zone (if not the schedule) is known to repeat every 400 years:
    # if the 400 years after it hold no run, there will never be another.
    progress_year = max(position[0], _rules_end_year(zone.key))
    no_time = timedelta(0)
    runs = []
    while len(runs) < count:
        last_year = min(progress_year + _CYCLE_YEARS + 2, _MAX_YEAR)
        found = schedule.next_match(*position, last_year)
        if found is None:
            if last_year == _MAX_YEAR:
                raise ValueError(f"cron expression {expr!r} has fewer than {count} run times "
                                 f"in {zone.key} between {start} and the end of year {_MAX_YEAR}")
            raise ValueError(f"cron expression {expr!r} never fires in {zone.key} after "
                             f"{runs[-1] if runs else start}")
        year, month, day, hour, minute = found
        position = (year, month, day, hour, minute + 1)
        candidate = datetime(year, month, day, hour, minute, tzinfo=zone)  # fold=0: first occurrence
        if candidate - start <= no_time:
            continue
        if not _exists(candidate):
            try:
                position = _first_minute_after_gap(candidate)
            except OverflowError:  # a gap at the very end of year 9999
                pass
            continue
        runs.append(candidate)
        progress_year = max(progress_year, year)
    return runs
