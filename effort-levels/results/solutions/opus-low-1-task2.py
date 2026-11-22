"""Compute next run times of 5-field cron expressions in a given time zone."""
import calendar
import re
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

__all__ = ["next_runs"]

_MONTHS = {n.upper(): i for i, n in enumerate(calendar.month_abbr) if n}
_DAYS = {"SUN": 0, "MON": 1, "TUE": 2, "WED": 3, "THU": 4, "FRI": 5, "SAT": 6}


def _num(tok, lo, hi, names):
    t = tok.upper()
    if names and t in names:
        return names[t]
    if not re.fullmatch(r"\d+", t):
        raise ValueError(f"invalid value {tok!r}")
    v = int(t)
    if not lo <= v <= hi:
        raise ValueError(f"value {v} out of range {lo}-{hi}")
    return v


def _parse_field(text, lo, hi, names=None, kind=None):
    """Return (set_of_values, specials, restricted)."""
    if text == "":
        raise ValueError("empty field")
    values, specials = set(), []
    maxv = 7 if kind == "dow" else hi
    for item in text.split(","):
        if item == "":
            raise ValueError("empty list item")
        up = item.upper()
        if kind == "dom" and up == "L":
            specials.append(("L",))
            continue
        if kind == "dow" and "#" in up:
            d, _, k = up.partition("#")
            dv = _num(d, 0, 7, names) % 7
            if not re.fullmatch(r"\d+", k) or not 1 <= int(k) <= 5:
                raise ValueError(f"bad # in {item!r}")
            specials.append(("#", dv, int(k)))
            continue
        if kind == "dow" and up.endswith("L") and len(up) > 1:
            specials.append(("L", _num(up[:-1], 0, 7, names) % 7))
            continue
        base, slash, step = item.partition("/")
        if slash:
            if not re.fullmatch(r"\d+", step):
                raise ValueError(f"bad step {step!r}")
            step = int(step)
            if step == 0:
                raise ValueError("step of 0")
        else:
            step = 1
        if base == "*":
            a, b = lo, hi
        elif "-" in base:
            sa, _, sb = base.partition("-")
            a, b = _num(sa, lo, maxv, names), _num(sb, lo, maxv, names)
            if a > b:
                raise ValueError(f"range start after end in {item!r}")
        else:
            a = _num(base, lo, maxv, names)
            b = maxv if slash else a
            if slash and kind == "dow":
                b = 6
        for v in range(a, b + 1, step):
            values.add(v % 7 if kind == "dow" else v)
    restricted = text != "*"
    return values, specials, restricted


def _parse(expr):
    if not isinstance(expr, str):
        raise ValueError("expression must be a string")
    fields = expr.split(" ")
    if len(fields) != 5:
        raise ValueError("expected 5 fields")
    minute, _, _ = _parse_field(fields[0], 0, 59)
    hour, _, _ = _parse_field(fields[1], 0, 23)
    dom = _parse_field(fields[2], 1, 31, kind="dom")
    month, _, _ = _parse_field(fields[3], 1, 12, _MONTHS, kind="month")
    dow = _parse_field(fields[4], 0, 6, _DAYS, kind="dow")
    return sorted(minute), sorted(hour), dom, month, dow


def _dom_match(d, last, dom):
    vals, specs, _ = dom
    return d.day in vals or (specs and d.day == last)


def _dow_match(d, last, dow):
    vals, specs, _ = dow
    wd = (d.weekday() + 1) % 7
    if wd in vals:
        return True
    for s in specs:
        if s[1] != wd:
            continue
        if s[0] == "L" and d.day + 7 > last:
            return True
        if s[0] == "#" and (d.day - 1) // 7 + 1 == s[2]:
            return True
    return False


def _day_match(d, last, dom, dow):
    if dom[2] and dow[2]:
        return _dom_match(d, last, dom) or _dow_match(d, last, dow)
    if dom[2]:
        return _dom_match(d, last, dom)
    if dow[2]:
        return _dow_match(d, last, dow)
    return True


def _local_valid(naive, zone):
    """Aware dt for the first occurrence of naive local time, or None if nonexistent."""
    aware = naive.replace(tzinfo=zone, fold=0)
    back = aware.astimezone(timezone.utc).astimezone(zone)
    if back.replace(tzinfo=None) != naive:
        return None
    return aware


def next_runs(expr: str, start: datetime, n: int, tz: str = "UTC") -> list:
    minutes, hours, dom, months, dow = _parse(expr)
    if not isinstance(tz, str):
        raise ValueError("tz must be a string")
    try:
        zone = ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError, OSError) as e:
        raise ValueError(f"unknown time zone {tz!r}") from e
    if start.tzinfo is None or start.utcoffset() is None:
        raise ValueError("start must be timezone-aware")

    # Check the expression can fire at all (calendar repeats every 400 years).
    possible = False
    for y in range(2000, 2028):  # 28-year cycle covers all weekday/leap combos
        for m in months:
            last = calendar.monthrange(y, m)[1]
            for dd in range(1, last + 1):
                if _day_match(date(y, m, dd), last, dom, dow):
                    possible = True
                    break
            if possible:
                break
        if possible:
            break
    if not possible:
        # Leap-day on a specific weekday etc. is handled above (year 2000 is leap);
        # weekday-only combos are covered by scanning a whole year of dates.
        raise ValueError("expression can never fire")
    if n <= 0:
        return []

    out = []
    local_start = start.astimezone(zone)
    d = local_start.date() - timedelta(days=1)
    limit = d.replace(year=min(d.year + 400, 9999)) if d.year < 9599 else date(9999, 12, 31)
    while len(out) < n and d <= limit:
        if d.month not in months:
            # jump to first day of next month
            y, m = (d.year + 1, 1) if d.month == 12 else (d.year, d.month + 1)
            if y > 9999:
                break
            d = date(y, m, 1)
            continue
        last = calendar.monthrange(d.year, d.month)[1]
        if _day_match(d, last, dom, dow):
            for h in hours:
                for mi in minutes:
                    aware = _local_valid(datetime(d.year, d.month, d.day, h, mi), zone)
                    if aware is not None and aware > start:
                        out.append(aware)
                        if len(out) == n:
                            return out
        if d == date(9999, 12, 31):
            break
        d += timedelta(days=1)
    return out
