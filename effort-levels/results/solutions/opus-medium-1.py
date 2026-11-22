"""Compute the next run times of a 5-field cron expression."""
from datetime import datetime, timedelta, date

__all__ = ["next_runs"]

_MONTHS = {name: i for i, name in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], start=1)}
_DAYS = {name: i for i, name in enumerate(["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"])}

# (min, max, names) per field; day-of-week accepts 7 as an alias for Sunday.
_FIELDS = [
    (0, 59, None),       # minute
    (0, 23, None),       # hour
    (1, 31, None),       # day of month
    (1, 12, _MONTHS),    # month
    (0, 7, _DAYS),       # day of week
]

# The Gregorian calendar repeats every 400 years, so if nothing matches within
# that span the expression can never fire.
_SEARCH_YEARS = 401


def _value(token, lo, hi, names):
    token = token.strip()
    if names and token.upper() in names:
        return names[token.upper()]
    if not token.isdigit():
        raise ValueError(f"invalid value {token!r}")
    v = int(token)
    if not lo <= v <= hi:
        raise ValueError(f"value {v} out of range {lo}-{hi}")
    return v


def _parse_field(text, lo, hi, names, open_hi):
    values = set()
    for item in text.split(","):
        if not item:
            raise ValueError(f"empty list item in {text!r}")
        if "/" in item:
            base, _, step_s = item.partition("/")
            if not step_s.isdigit():
                raise ValueError(f"invalid step {step_s!r}")
            step = int(step_s)
            if step == 0:
                raise ValueError("step of 0")
        else:
            base, step = item, None

        if base == "*":
            start, end = lo, open_hi
        elif "-" in base:
            a, _, b = base.partition("-")
            start, end = _value(a, lo, hi, names), _value(b, lo, hi, names)
            if start > end:
                raise ValueError(f"range start after end in {item!r}")
        else:
            start = _value(base, lo, hi, names)
            # "5/10" means start at 5, every 10, up to the field maximum.
            end = open_hi if step is not None else start
            if step is not None and start > open_hi:
                end = start
        values.update(range(start, end + 1, step or 1))
    return values


def _parse(expr):
    if not isinstance(expr, str):
        raise ValueError("expression must be a string")
    parts = expr.split()
    if len(parts) != 5:
        raise ValueError(f"expected 5 fields, got {len(parts)}")
    sets = []
    for i, (part, (lo, hi, names)) in enumerate(zip(parts, _FIELDS)):
        open_hi = 6 if i == 4 else hi
        sets.append(_parse_field(part, lo, hi, names, open_hi))
    minutes, hours, doms, months, dows = sets
    dows = {0 if d == 7 else d for d in dows}
    dom_star = parts[2] == "*"
    dow_star = parts[4] == "*"
    return sorted(minutes), sorted(hours), doms, months, dows, dom_star, dow_star


def _day_matches(d, doms, dows, dom_star, dow_star):
    dom_ok = d.day in doms
    dow_ok = (d.weekday() + 1) % 7 in dows  # Python Monday=0 -> cron Monday=1
    if dom_star and dow_star:
        return True
    if dom_star:
        return dow_ok
    if dow_star:
        return dom_ok
    return dom_ok or dow_ok


def next_runs(expr: str, start: datetime, n: int) -> list:
    minutes, hours, doms, months, dows, dom_star, dow_star = _parse(expr)
    if n <= 0:
        return []

    # First candidate minute strictly after start.
    t = start.replace(second=0, microsecond=0) + timedelta(minutes=1)
    results = []
    day = t.date()
    first_day = True
    limit_year = day.year + _SEARCH_YEARS
    last_hit_year = day.year

    while len(results) < n:
        if day.year > max(limit_year, last_hit_year + _SEARCH_YEARS):
            raise ValueError(f"cron expression {expr!r} never fires")
        if day.month not in months:
            # Jump to the first day of the next month.
            if day.month == 12:
                day = date(day.year + 1, 1, 1)
            else:
                day = date(day.year, day.month + 1, 1)
            first_day = False
            continue
        if _day_matches(day, doms, dows, dom_star, dow_star):
            for h in hours:
                if first_day and h < t.hour:
                    continue
                for m in minutes:
                    if first_day and h == t.hour and m < t.minute:
                        continue
                    results.append(datetime(day.year, day.month, day.day, h, m))
                    if len(results) == n:
                        return results
            last_hit_year = day.year
        day += timedelta(days=1)
        first_day = False
    return results
