"""Compute the next run times of a 5-field cron expression in a given time zone."""
from __future__ import annotations

import calendar
import re
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

__all__ = ["next_runs"]

_MONTHS = {n: i for i, n in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}
_DAYS = {n: i for i, n in enumerate(["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"])}

# (min, max, names)
_FIELDS = [
    (0, 59, None),       # minute
    (0, 23, None),       # hour
    (1, 31, None),       # day of month
    (1, 12, _MONTHS),    # month
    (0, 7, _DAYS),       # day of week (7 == Sunday)
]

_CYCLE_YEARS = 400  # the Gregorian calendar (incl. weekdays) repeats every 400 years


def _value(tok: str, lo: int, hi: int, names) -> int:
    if tok.isdigit() and tok.isascii():
        v = int(tok)
    elif names is not None and tok.upper() in names:
        v = names[tok.upper()]
    else:
        raise ValueError(f"invalid value {tok!r}")
    if not lo <= v <= hi:
        raise ValueError(f"value {v} out of range {lo}-{hi}")
    return v


def _parse_item(item: str, lo: int, hi: int, names) -> set[int]:
    if item == "":
        raise ValueError("empty list item")
    step = None
    if "/" in item:
        base, _, step_s = item.partition("/")
        if not (step_s.isdigit() and step_s.isascii()):
            raise ValueError(f"invalid step {step_s!r}")
        step = int(step_s)
        if step == 0:
            raise ValueError("step of 0")
    else:
        base = item
    if base == "*":
        start, end = lo, hi
    elif "-" in base:
        a, _, b = base.partition("-")
        start, end = _value(a, lo, hi, names), _value(b, lo, hi, names)
        if start > end:
            raise ValueError(f"range start after end in {item!r}")
    else:
        start = _value(base, lo, hi, names)
        end = hi if step is not None else start
    return set(range(start, end + 1, step or 1))


def _parse_expr(expr: str):
    if not isinstance(expr, str):
        raise ValueError("expression must be a string")
    parts = expr.split(" ")
    if len(parts) != 5 or any(p == "" for p in parts):
        raise ValueError("expression must have exactly 5 space-separated fields")

    sets = []
    dom_last = False
    dow_last: set[int] = set()       # weekdays for "<d>L"
    dow_nth: set[tuple[int, int]] = set()  # (weekday, k) for "<d>#<k>"
    for idx, (field, (lo, hi, names)) in enumerate(zip(parts, _FIELDS)):
        values: set[int] = set()
        for item in field.split(","):
            if idx == 2 and item.upper() == "L":
                dom_last = True
                continue
            if idx == 4:
                m = re.fullmatch(r"([^#/\-,]+)L", item, re.IGNORECASE)
                if m:
                    dow_last.add(_value(m.group(1), lo, hi, names) % 7)
                    continue
                if "#" in item:
                    m = re.fullmatch(r"([^#/\-,]+)#(\d)", item)
                    if not m:
                        raise ValueError(f"malformed '#' item {item!r}")
                    d = _value(m.group(1), lo, hi, names) % 7
                    k = int(m.group(2))
                    if not 1 <= k <= 5:
                        raise ValueError(f"'#' index out of range in {item!r}")
                    dow_nth.add((d, k))
                    continue
            # Any stray 'L' or '#' ends up as an invalid value and raises here.
            values |= _parse_item(item, lo, hi, names)
        if idx == 4:
            values = {v % 7 for v in values}
        sets.append(values)

    minutes, hours, dom, months, dow = sets
    dom_star = parts[2] == "*"
    dow_star = parts[4] == "*"
    return (sorted(minutes), sorted(hours), dom, dom_last, sorted(months),
            dow, dow_last, dow_nth, dom_star, dow_star)


def _month_days(spec, year: int, month: int) -> list[int]:
    (_, _, dom, dom_last, _, dow, dow_last, dow_nth, dom_star, dow_star) = spec
    ndays = calendar.monthrange(year, month)[1]
    first_wd = (date(year, month, 1).weekday() + 1) % 7  # Sunday = 0
    out = []
    for d in range(1, ndays + 1):
        wd = (first_wd + d - 1) % 7
        dom_ok = d in dom or (dom_last and d == ndays)
        dow_ok = (wd in dow
                  or (wd in dow_last and d + 7 > ndays)
                  or (wd, (d - 1) // 7 + 1) in dow_nth)
        if dom_star and dow_star:
            ok = True
        elif dom_star:
            ok = dow_ok
        elif dow_star:
            ok = dom_ok
        else:
            ok = dom_ok or dow_ok
        if ok:
            out.append(d)
    return out


def _can_ever_fire(spec) -> bool:
    months = spec[4]
    if not spec[0] or not spec[1] or not months:
        return False
    for y in range(2000, 2000 + _CYCLE_YEARS):
        for mo in months:
            if _month_days(spec, y, mo):
                return True
    return False


def next_runs(expr: str, start: datetime, n: int, tz: str = "UTC") -> list[datetime]:
    if not isinstance(start, datetime) or start.tzinfo is None or start.utcoffset() is None:
        raise ValueError("start must be a timezone-aware datetime")
    try:
        zone = ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError, TypeError) as e:
        raise ValueError(f"unknown time zone {tz!r}") from e
    spec = _parse_expr(expr)
    if not _can_ever_fire(spec):
        raise ValueError("expression can never fire")
    if n <= 0:
        return []

    minutes, hours, months = spec[0], spec[1], spec[4]
    start_utc = start.astimezone(timezone.utc)
    # Start one day early in local time to be safe around offsets.
    local_start = (start_utc - timedelta(days=1)).astimezone(zone)
    year, month = local_start.year, local_start.month
    first_day = local_start.date()

    results: list[datetime] = []
    # Bound the search: one full calendar cycle plus a margin.
    end_year = min(year + _CYCLE_YEARS + 2, 9999)
    while year <= end_year:
        if month in months:
            for d in _month_days(spec, year, month):
                if date(year, month, d) < first_day:
                    continue
                for h in hours:
                    for mi in minutes:
                        cand = datetime(year, month, d, h, mi, tzinfo=zone)  # fold=0: first occurrence
                        cand_utc = cand.astimezone(timezone.utc)
                        back = cand_utc.astimezone(zone)
                        if back.replace(tzinfo=None) != cand.replace(tzinfo=None):
                            continue  # nonexistent local time (spring forward gap)
                        if cand_utc <= start_utc:
                            continue
                        results.append(back.replace(fold=0))
                        if len(results) == n:
                            return results
        month += 1
        if month > 12:
            month = 1
            year += 1
    return results
