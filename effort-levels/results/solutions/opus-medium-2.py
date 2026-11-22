"""Compute the next run times of a 5-field cron expression."""
from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta

__all__ = ["next_runs"]

_MONTHS = {name.upper(): i for i, name in enumerate(calendar.month_abbr) if name}
_DAYS = {"SUN": 0, "MON": 1, "TUE": 2, "WED": 3, "THU": 4, "FRI": 5, "SAT": 6}

# (min, max, names) per field; day-of-week accepts 7 as an alias for Sunday.
_FIELDS = [
    (0, 59, {}),
    (0, 23, {}),
    (1, 31, {}),
    (1, 12, _MONTHS),
    (0, 7, _DAYS),
]

# Search horizon: the Gregorian calendar repeats every 400 years, so if nothing
# matches in that window, nothing ever will.
_MAX_YEARS = 400


def _value(token: str, lo: int, hi: int, names: dict) -> int:
    if not token:
        raise ValueError("empty value in cron field")
    if token.isdigit():
        v = int(token)
    elif token.upper() in names:
        v = names[token.upper()]
    else:
        raise ValueError(f"invalid value {token!r}")
    if not lo <= v <= hi:
        raise ValueError(f"value {v} out of range {lo}-{hi}")
    return v


def _parse_field(text: str, lo: int, hi: int, names: dict) -> set[int]:
    result: set[int] = set()
    for item in text.split(","):
        if not item:
            raise ValueError(f"empty list item in {text!r}")
        base, sep, step_s = item.partition("/")
        if sep:
            if not step_s.isdigit():
                raise ValueError(f"invalid step {step_s!r}")
            step = int(step_s)
            if step == 0:
                raise ValueError("step of 0")
        else:
            step = 1
        if base == "*":
            start, end = lo, hi
        elif "-" in base:
            a, _, b = base.partition("-")
            start, end = _value(a, lo, hi, names), _value(b, lo, hi, names)
            if start > end:
                raise ValueError(f"range start after end in {item!r}")
        else:
            start = _value(base, lo, hi, names)
            end = hi if sep else start
        result.update(range(start, end + 1, step))
    return result


def _parse(expr: str):
    if not isinstance(expr, str):
        raise ValueError("cron expression must be a string")
    parts = expr.split()
    if len(parts) != 5:
        raise ValueError(f"expected 5 fields, got {len(parts)}")
    sets = [_parse_field(p, lo, hi, names) for p, (lo, hi, names) in zip(parts, _FIELDS)]
    minutes, hours, doms, months, dows = sets
    if 7 in dows:
        dows.discard(7)
        dows.add(0)
    # Vixie cron: a day field counts as unrestricted when it starts with '*'.
    dom_star = parts[2].startswith("*")
    dow_star = parts[4].startswith("*")
    return sorted(minutes), sorted(hours), doms, months, dows, dom_star, dow_star


def next_runs(expr: str, start: datetime, n: int) -> list[datetime]:
    """Return the next ``n`` times strictly after ``start`` at which ``expr`` fires."""
    minutes, hours, doms, months, dows, dom_star, dow_star = _parse(expr)
    if n <= 0:
        return []

    def day_matches(d: date) -> bool:
        if d.month not in months:
            return False
        dom_ok = d.day in doms
        dow_ok = (d.isoweekday() % 7) in dows
        if dom_star or dow_star:
            return dom_ok and dow_ok
        return dom_ok or dow_ok

    # First candidate minute strictly after start.
    t = start.replace(second=0, microsecond=0) + timedelta(minutes=1)
    results: list[datetime] = []
    day = t.date()
    first_day = True
    limit = date(min(day.year + _MAX_YEARS, 9999), 12, 31)

    while len(results) < n:
        if day > limit:
            if not results:
                raise ValueError(f"cron expression {expr!r} never fires")
            break
        if day.month not in months:
            # Jump to the first day of the next month.
            y, m = (day.year + 1, 1) if day.month == 12 else (day.year, day.month + 1)
            try:
                day = date(y, m, 1)
            except ValueError:
                break
            first_day = False
            continue
        if day_matches(day):
            for h in hours:
                if first_day and h < t.hour:
                    continue
                for mi in minutes:
                    if first_day and h == t.hour and mi < t.minute:
                        continue
                    results.append(datetime(day.year, day.month, day.day, h, mi))
                    if len(results) == n:
                        return results
        first_day = False
        try:
            day += timedelta(days=1)
        except OverflowError:
            break
    return results
