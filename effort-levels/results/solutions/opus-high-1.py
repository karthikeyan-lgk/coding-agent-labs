"""Compute the next run times of a standard 5-field cron expression.

Public API: ``next_runs(expr, start, n)``.
"""

from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta

__all__ = ["next_runs"]

_MONTH_NAMES = {name.upper(): i for i, name in enumerate(calendar.month_abbr) if name}
_DOW_NAMES = {"SUN": 0, "MON": 1, "TUE": 2, "WED": 3, "THU": 4, "FRI": 5, "SAT": 6}

# (name, min, max, names) for each field, in expression order.
_FIELDS = [
    ("minute", 0, 59, None),
    ("hour", 0, 23, None),
    ("day of month", 1, 31, None),
    ("month", 1, 12, _MONTH_NAMES),
    ("day of week", 0, 7, _DOW_NAMES),  # 7 is accepted as an alias for Sunday
]

# Searching further than one full Gregorian cycle (400 years) can never find
# a match that wasn't found already, so this bounds the search for
# expressions that never fire.
_SEARCH_LIMIT_DAYS = 366 * 401


def _parse_value(token: str, lo: int, hi: int, names, fname: str) -> int:
    if not token:
        raise ValueError(f"empty value in {fname} field")
    if token.isdigit():
        value = int(token)
    elif names is not None and token.upper() in names:
        value = names[token.upper()]
    else:
        raise ValueError(f"invalid value {token!r} in {fname} field")
    if not lo <= value <= hi:
        raise ValueError(f"value {value} out of range {lo}-{hi} in {fname} field")
    return value


def _parse_field(text: str, lo: int, hi: int, names, fname: str) -> set[int]:
    values: set[int] = set()
    for item in text.split(","):
        if not item:
            raise ValueError(f"empty list item in {fname} field")
        base, sep, step_text = item.partition("/")
        if sep:
            if not step_text.isdigit():
                raise ValueError(f"invalid step {step_text!r} in {fname} field")
            step = int(step_text)
            if step == 0:
                raise ValueError(f"step of 0 in {fname} field")
        else:
            step = 1

        if base == "*":
            start, end = lo, hi
            if fname == "day of week":
                end = 6  # don't produce both 0 and 7 for '*'
        elif "-" in base:
            a, _, b = base.partition("-")
            start = _parse_value(a, lo, hi, names, fname)
            end = _parse_value(b, lo, hi, names, fname)
            if start > end:
                raise ValueError(f"range {base!r} has start after end in {fname} field")
        else:
            start = _parse_value(base, lo, hi, names, fname)
            # "5/10" means start at 5 and continue to the field maximum.
            end = hi if sep else start

        values.update(range(start, end + 1, step))

    if fname == "day of week" and 7 in values:
        values.discard(7)
        values.add(0)
    return values


def _is_unrestricted(text: str) -> bool:
    """A day field counts as unrestricted when it is '*' (or the equivalent '*/1')."""
    return text in ("*", "*/1")


class _Cron:
    def __init__(self, expr: str):
        if not isinstance(expr, str):
            raise ValueError("cron expression must be a string")
        parts = expr.split()
        if len(parts) != 5:
            raise ValueError(f"expected 5 fields, got {len(parts)}: {expr!r}")
        parsed = [
            _parse_field(text, lo, hi, names, fname)
            for text, (fname, lo, hi, names) in zip(parts, _FIELDS)
        ]
        self.minutes = sorted(parsed[0])
        self.hours = sorted(parsed[1])
        self.doms = parsed[2]
        self.months = parsed[3]
        self.dows = parsed[4]  # cron numbering: Sunday = 0
        self.dom_any = _is_unrestricted(parts[2])
        self.dow_any = _is_unrestricted(parts[4])
        self._check_satisfiable()

    def _check_satisfiable(self) -> None:
        # Only day-of-month vs. month can be contradictory (e.g. 30 February);
        # when day of week also participates (OR rule), some day always matches.
        if self.dom_any or not self.dow_any:
            return
        max_days = {m: calendar.monthrange(2000, m)[1] for m in range(1, 13)}  # leap year
        if not any(d <= max_days[m] for m in self.months for d in self.doms):
            raise ValueError("cron expression can never fire")

    def day_matches(self, d: date) -> bool:
        dom_ok = d.day in self.doms
        dow_ok = (d.isoweekday() % 7) in self.dows
        if self.dom_any and self.dow_any:
            return True
        if self.dom_any:
            return dow_ok
        if self.dow_any:
            return dom_ok
        return dom_ok or dow_ok

    def next_after(self, t: datetime) -> datetime:
        """First firing time strictly after ``t`` (minute resolution)."""
        t = t.replace(second=0, microsecond=0) + timedelta(minutes=1)
        d = t.date()
        hour, minute = t.hour, t.minute
        limit = d + timedelta(days=_SEARCH_LIMIT_DAYS) if d.year < 9999 - 401 else date.max

        while d <= limit:
            if d.month not in self.months:
                # Jump to the first day of the next month.
                if d.month == 12:
                    if d.year == 9999:
                        break
                    d = date(d.year + 1, 1, 1)
                else:
                    d = date(d.year, d.month + 1, 1)
                hour = minute = 0
                continue
            if self.day_matches(d):
                for h in self.hours:
                    if h < hour:
                        continue
                    for m in self.minutes:
                        if h == hour and m < minute:
                            continue
                        return datetime(d.year, d.month, d.day, h, m)
            if d == date.max:
                break
            d += timedelta(days=1)
            hour = minute = 0

        raise ValueError("no matching time found for cron expression")


def next_runs(expr: str, start: datetime, n: int) -> list[datetime]:
    """Return the next ``n`` times strictly after ``start`` at which ``expr`` fires."""
    cron = _Cron(expr)
    if n < 0:
        raise ValueError("n must be non-negative")
    results: list[datetime] = []
    t = start
    for _ in range(n):
        t = cron.next_after(t)
        results.append(t)
    return results
