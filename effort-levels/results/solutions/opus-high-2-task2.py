"""Compute the next run times of a 5-field cron expression in a given time zone."""

from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

__all__ = ["next_runs"]

_MONTH_NAMES = {name.upper(): i for i, name in enumerate(calendar.month_abbr) if name}
_DAY_NAMES = {"SUN": 0, "MON": 1, "TUE": 2, "WED": 3, "THU": 4, "FRI": 5, "SAT": 6}

_MAX_YEAR = 9999


class _Spec:
    __slots__ = ("minutes", "hours", "dom", "dom_last", "dom_star",
                 "months", "dow", "dow_last", "dow_nth", "dow_star")


def _parse_value(text: str, lo: int, hi: int, names: dict | None) -> int:
    if text.isdigit() and text.isascii():
        value = int(text)
    elif names is not None and text.upper() in names:
        value = names[text.upper()]
    else:
        raise ValueError(f"invalid value {text!r}")
    if not lo <= value <= hi:
        raise ValueError(f"value {value} out of range {lo}-{hi}")
    return value


def _parse_simple(item: str, lo: int, hi: int, names: dict | None) -> set[int]:
    """Parse '*', 'a', 'a-b', with optional '/step'."""
    if not item:
        raise ValueError("empty field item")
    step = None
    base = item
    if "/" in item:
        base, step_text = item.split("/", 1)
        if not (step_text.isdigit() and step_text.isascii()):
            raise ValueError(f"invalid step {step_text!r}")
        step = int(step_text)
        if step == 0:
            raise ValueError("step of 0")
    if base == "*":
        start, end = lo, hi
    elif "-" in base:
        a, b = base.split("-", 1)
        start = _parse_value(a, lo, hi, names)
        end = _parse_value(b, lo, hi, names)
        if start > end:
            raise ValueError(f"range start after end in {item!r}")
    else:
        start = _parse_value(base, lo, hi, names)
        end = hi if step is not None else start
    return set(range(start, end + 1, step or 1))


def _parse_field(text: str, lo: int, hi: int, names: dict | None = None) -> set[int]:
    values: set[int] = set()
    for item in text.split(","):
        values |= _parse_simple(item, lo, hi, names)
    return values


def _parse_dom(text: str) -> tuple[set[int], bool]:
    values: set[int] = set()
    last = False
    for item in text.split(","):
        if item.upper() == "L":
            last = True
        else:
            values |= _parse_simple(item, 1, 31, None)
    return values, last


def _parse_dow(text: str) -> tuple[set[int], set[int], set[tuple[int, int]]]:
    values: set[int] = set()
    last: set[int] = set()
    nth: set[tuple[int, int]] = set()
    for item in text.split(","):
        if "#" in item:
            d_text, k_text = item.split("#", 1)
            d = _parse_value(d_text, 0, 7, _DAY_NAMES) % 7
            if not (k_text.isdigit() and k_text.isascii()):
                raise ValueError(f"invalid '#' item {item!r}")
            k = int(k_text)
            if not 1 <= k <= 5:
                raise ValueError(f"'#' index must be 1-5 in {item!r}")
            nth.add((d, k))
        elif len(item) > 1 and item[-1] in "Ll" and "-" not in item and "/" not in item:
            last.add(_parse_value(item[:-1], 0, 7, _DAY_NAMES) % 7)
        else:
            values |= {v % 7 for v in _parse_simple(item, 0, 7, _DAY_NAMES)}
    return values, last, nth


def _parse(expr: str) -> _Spec:
    if not isinstance(expr, str):
        raise ValueError("expression must be a string")
    fields = expr.split(" ")
    if len(fields) != 5:
        raise ValueError(f"expected 5 fields, got {len(fields)}")
    minute, hour, dom, month, dow = fields
    spec = _Spec()
    spec.minutes = sorted(_parse_field(minute, 0, 59))
    spec.hours = sorted(_parse_field(hour, 0, 23))
    spec.dom, spec.dom_last = _parse_dom(dom)
    spec.dom_star = dom == "*"
    spec.months = _parse_field(month, 1, 12, _MONTH_NAMES)
    spec.dow, spec.dow_last, spec.dow_nth = _parse_dow(dow)
    spec.dow_star = dow == "*"
    return spec


def _month_days(spec: _Spec, first_wd: int, ndays: int) -> list[int]:
    """Matching days of a month whose day 1 has cron weekday `first_wd` (Sunday=0)."""
    dom_days = {d for d in spec.dom if d <= ndays}
    if spec.dom_last:
        dom_days.add(ndays)

    dow_days = set()
    for d in range(1, ndays + 1):
        if (first_wd + d - 1) % 7 in spec.dow:
            dow_days.add(d)
    for wd in spec.dow_last:
        first = 1 + (wd - first_wd) % 7
        dow_days.add(first + 7 * ((ndays - first) // 7))
    for wd, k in spec.dow_nth:
        day = 1 + (wd - first_wd) % 7 + 7 * (k - 1)
        if day <= ndays:
            dow_days.add(day)

    if spec.dom_star and spec.dow_star:
        days = set(range(1, ndays + 1))
    elif spec.dom_star:
        days = dow_days
    elif spec.dow_star:
        days = dom_days
    else:
        days = dom_days | dow_days
    return sorted(days)


def _can_fire(spec: _Spec) -> bool:
    # Every (month, first weekday, length) combination below occurs in the
    # 400-year Gregorian cycle, so this is an exact check.
    for month in spec.months:
        lengths = (28, 29) if month == 2 else (calendar.monthrange(2001, month)[1],)
        for ndays in lengths:
            for first_wd in range(7):
                if _month_days(spec, first_wd, ndays):
                    return True
    return False


def next_runs(expr: str, start: datetime, n: int, tz: str = "UTC") -> list[datetime]:
    spec = _parse(expr)
    if not isinstance(start, datetime):
        raise ValueError("start must be a datetime")
    if start.tzinfo is None or start.utcoffset() is None:
        raise ValueError("start must be timezone-aware")
    if not isinstance(tz, str):
        raise ValueError("tz must be a string")
    try:
        zone = ZoneInfo(tz)
    except Exception as exc:  # ZoneInfoNotFoundError, malformed keys, ...
        raise ValueError(f"unknown time zone {tz!r}") from exc
    if not isinstance(n, int) or n < 0:
        raise ValueError("n must be a non-negative integer")
    if not _can_fire(spec):
        raise ValueError(f"expression {expr!r} can never fire")
    if n == 0:
        return []

    start_utc = start.astimezone(timezone.utc)
    # Begin a little before the local start date to be safe around large
    # offset changes; anything not strictly after `start` is filtered out.
    try:
        begin = start.astimezone(zone).date() - timedelta(days=2)
    except OverflowError:
        begin = date.min
    year, month = begin.year, begin.month

    results: list[datetime] = []
    while year <= _MAX_YEAR:
        if month in spec.months:
            first_wd = (date(year, month, 1).weekday() + 1) % 7
            ndays = calendar.monthrange(year, month)[1]
            for day in _month_days(spec, first_wd, ndays):
                if (year, month, day) < (begin.year, begin.month, begin.day):
                    continue
                for hour in spec.hours:
                    for minute in spec.minutes:
                        naive = datetime(year, month, day, hour, minute)
                        local = naive.replace(tzinfo=zone)  # fold=0: first occurrence
                        try:
                            utc = local.astimezone(timezone.utc)
                            # Skip wall-clock times that don't exist (DST gap).
                            if utc.astimezone(zone).replace(tzinfo=None) != naive:
                                continue
                        except OverflowError:
                            continue
                        if utc <= start_utc:
                            continue
                        results.append(local)
                        if len(results) == n:
                            return results
        month += 1
        if month > 12:
            month = 1
            year += 1
    return results
