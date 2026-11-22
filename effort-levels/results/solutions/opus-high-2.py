"""Compute upcoming run times for 5-field cron expressions.

Public API: ``next_runs(expr, start, n)``.
"""

from __future__ import annotations

import re
from datetime import MAXYEAR, datetime, timedelta

__all__ = ["next_runs"]

_MONTH_NAMES = {
    name: i + 1
    for i, name in enumerate(
        ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
    )
}
_DOW_NAMES = {name: i for i, name in enumerate(["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"])}

# (low, high, names) per field. Day of week accepts 0-7 (7 == Sunday).
_FIELDS = [
    (0, 59, {}),           # minute
    (0, 23, {}),           # hour
    (1, 31, {}),           # day of month
    (1, 12, _MONTH_NAMES), # month
    (0, 7, _DOW_NAMES),    # day of week
]

_NUMBER_RE = re.compile(r"[0-9]+\Z")

# A Gregorian calendar repeats (dates and weekdays) every 400 years, so if a
# schedule has not fired within that window it never will.
_SEARCH_YEARS = 401


def _parse_value(token: str, low: int, high: int, names: dict) -> int:
    if _NUMBER_RE.match(token):
        value = int(token)
    elif token.upper() in names:
        value = names[token.upper()]
    else:
        raise ValueError(f"invalid value {token!r}")
    if not low <= value <= high:
        raise ValueError(f"value {value} out of range {low}-{high}")
    return value


def _parse_field(text: str, low: int, high: int, names: dict) -> set[int]:
    values: set[int] = set()
    for item in text.split(","):
        if not item:
            raise ValueError(f"empty list item in field {text!r}")
        base, slash, step_text = item.partition("/")
        if slash:
            if not _NUMBER_RE.match(step_text):
                raise ValueError(f"invalid step {step_text!r}")
            step = int(step_text)
            if step == 0:
                raise ValueError("step must be greater than 0")
        else:
            step = 1

        if base == "*":
            start, end = low, high
        elif "-" in base:
            a, _, b = base.partition("-")
            start = _parse_value(a, low, high, names)
            end = _parse_value(b, low, high, names)
            if start > end:
                raise ValueError(f"range start after end in {base!r}")
        else:
            start = _parse_value(base, low, high, names)
            # "5/10" means start at 5 and step up to the field maximum.
            end = high if slash else start

        values.update(range(start, end + 1, step))
    return values


def _parse(expr: str):
    if not isinstance(expr, str):
        raise ValueError("expression must be a string")
    parts = expr.split()
    if len(parts) != 5:
        raise ValueError(f"expected 5 fields, got {len(parts)}")
    sets = [_parse_field(p, lo, hi, names) for p, (lo, hi, names) in zip(parts, _FIELDS)]
    dows = {0 if d == 7 else d for d in sets[4]}
    dom_restricted = parts[2] != "*"
    dow_restricted = parts[4] != "*"
    return (
        sorted(sets[0]),
        sorted(sets[1]),
        sets[2],
        sorted(sets[3]),
        dows,
        dom_restricted,
        dow_restricted,
    )


def _next_after(value: int, options: list[int]):
    """Smallest option strictly greater than value, or None."""
    for opt in options:
        if opt > value:
            return opt
    return None


def next_runs(expr: str, start: datetime, n: int) -> list[datetime]:
    """Return the next ``n`` times strictly after ``start`` matching ``expr``."""
    minutes, hours, doms, months, dows, dom_r, dow_r = _parse(expr)
    if n < 0:
        raise ValueError("n must be non-negative")

    def day_matches(t: datetime) -> bool:
        dom_ok = t.day in doms
        dow_ok = (t.weekday() + 1) % 7 in dows  # Python Monday=0 -> cron Sunday=0
        if dom_r and dow_r:
            return dom_ok or dow_ok
        if dom_r:
            return dom_ok
        if dow_r:
            return dow_ok
        return True

    def find(t: datetime) -> datetime:
        """Earliest matching time >= t (t is minute-aligned)."""
        limit_year = t.year + _SEARCH_YEARS
        while True:
            if t.year > limit_year:
                raise ValueError(f"cron expression {expr!r} never fires")
            if t.month not in months:
                m = _next_after(t.month, months)
                if m is None:
                    if t.year >= MAXYEAR:
                        raise OverflowError("past datetime.max")
                    t = datetime(t.year + 1, months[0], 1)
                else:
                    t = datetime(t.year, m, 1)
                continue
            if not day_matches(t):
                t = datetime(t.year, t.month, t.day) + timedelta(days=1)
                continue
            if t.hour not in hours:
                h = _next_after(t.hour, hours)
                if h is None:
                    t = datetime(t.year, t.month, t.day) + timedelta(days=1)
                else:
                    t = t.replace(hour=h, minute=0)
                continue
            if t.minute not in minutes:
                m = _next_after(t.minute, minutes)
                if m is None:
                    t = t.replace(minute=0) + timedelta(hours=1)
                else:
                    t = t.replace(minute=m)
                continue
            return t

    results: list[datetime] = []
    t = start.replace(second=0, microsecond=0, tzinfo=None) + timedelta(minutes=1)
    try:
        while len(results) < n:
            t = find(t)
            results.append(t)
            t += timedelta(minutes=1)
    except OverflowError:
        # Ran past datetime.max (year 9999); no further runs are representable.
        pass
    return results
