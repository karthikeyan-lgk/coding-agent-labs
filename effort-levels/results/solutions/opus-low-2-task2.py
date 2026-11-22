"""Compute next run times of a 5-field cron expression in a given time zone."""
import calendar
import re
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

__all__ = ["next_runs"]

_MONTHS = {m: i for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}
_DAYS = {d: i for i, d in enumerate(["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"])}

# Gregorian calendar repeats every 400 years; scan a little more than that.
_SCAN_YEARS = 401


def _value(tok, lo, hi, names):
    t = tok.upper()
    if names and t in names:
        return names[t]
    if not re.fullmatch(r"\d+", t):
        raise ValueError(f"invalid value {tok!r}")
    v = int(t)
    if not lo <= v <= hi:
        raise ValueError(f"value {v} out of range {lo}-{hi}")
    return v


def _parse_field(field, lo, hi, names, kind):
    """Return (set_of_values, specials). specials: list of ('L',) / ('LW', d) / ('#', d, k)."""
    if field == "":
        raise ValueError("empty field")
    values, specials = set(), []
    for item in field.split(","):
        if item == "":
            raise ValueError("empty list item")
        up = item.upper()
        if kind == "dom" and up == "L":
            specials.append(("L",))
            continue
        if kind == "dow" and "#" in up:
            d, _, k = up.partition("#")
            if "/" in d or "-" in d or not re.fullmatch(r"\d+", k):
                raise ValueError(f"malformed {item!r}")
            dv, kv = _value(d, lo, hi, names) % 7, int(k)
            if not 1 <= kv <= 5:
                raise ValueError(f"malformed {item!r}")
            specials.append(("#", dv, kv))
            continue
        if kind == "dow" and up.endswith("L") and len(up) > 1 and up not in names:
            d = up[:-1]
            if "/" in d or "-" in d:
                raise ValueError(f"malformed {item!r}")
            specials.append(("LW", _value(d, lo, hi, names) % 7))
            continue
        if "#" in up or (kind != "month" and "L" in up):
            raise ValueError(f"'L'/'#' not allowed in {item!r}")
        base, slash, step = item.partition("/")
        if slash:
            if not re.fullmatch(r"\d+", step):
                raise ValueError(f"bad step {item!r}")
            st = int(step)
            if st == 0:
                raise ValueError("step of 0")
        else:
            st = 1
        if base == "*":
            a, b = lo, hi
        elif "-" in base:
            x, _, y = base.partition("-")
            a, b = _value(x, lo, hi, names), _value(y, lo, hi, names)
            if a > b:
                raise ValueError(f"range start after end in {item!r}")
        else:
            a = _value(base, lo, hi, names)
            b = hi if slash else a
        values.update(range(a, b + 1, st))
    if kind == "dow":
        values = {v % 7 for v in values}
    return values, specials


class _Cron:
    def __init__(self, expr):
        if not isinstance(expr, str):
            raise ValueError("expression must be a string")
        parts = expr.split(" ")
        if len(parts) != 5:
            raise ValueError("expected 5 fields")
        mi, hr, dom, mon, dow = parts
        self.minutes = sorted(_parse_field(mi, 0, 59, None, "min")[0])
        self.hours = sorted(_parse_field(hr, 0, 23, None, "hour")[0])
        self.dom, self.dom_sp = _parse_field(dom, 1, 31, None, "dom")
        self.months = _parse_field(mon, 1, 12, _MONTHS, "month")[0]
        self.dow, self.dow_sp = _parse_field(dow, 0, 7, _DAYS, "dow")
        self.dom_star = dom == "*"
        self.dow_star = dow == "*"

    def _dom_match(self, d, last):
        if d.day in self.dom:
            return True
        return any(s[0] == "L" and d.day == last for s in self.dom_sp)

    def _dow_match(self, d, last):
        wd = (d.weekday() + 1) % 7  # Sunday = 0
        if wd in self.dow:
            return True
        for s in self.dow_sp:
            if s[1] != wd:
                continue
            if s[0] == "LW" and d.day + 7 > last:
                return True
            if s[0] == "#" and (d.day - 1) // 7 + 1 == s[2]:
                return True
        return False

    def day_matches(self, d, last):
        if self.dom_star and self.dow_star:
            return True
        if self.dom_star:
            return self._dow_match(d, last)
        if self.dow_star:
            return self._dom_match(d, last)
        return self._dom_match(d, last) or self._dow_match(d, last)


def _local(naive, tz):
    """Return aware datetime for naive local time (first occurrence), or None if it doesn't exist."""
    aware = naive.replace(tzinfo=tz, fold=0)
    back = aware.astimezone(timezone.utc).astimezone(tz)
    if back.replace(tzinfo=None) != naive:
        return None
    return aware


def next_runs(expr: str, start: datetime, n: int, tz: str = "UTC") -> list:
    cron = _Cron(expr)
    if not isinstance(start, datetime) or start.tzinfo is None or start.utcoffset() is None:
        raise ValueError("start must be timezone-aware")
    try:
        zone = ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError, TypeError) as e:
        raise ValueError(f"unknown time zone {tz!r}") from e
    except Exception as e:  # e.g. malformed key
        raise ValueError(f"unknown time zone {tz!r}") from e

    if n <= 0:
        return []
    # Begin one day before the local start date to be safe around DST/offsets.
    local_start = start.astimezone(zone)
    day = local_start.date() - timedelta(days=1)
    out = []
    y, m = day.year, day.month
    first = True
    found_any = False
    years_without = 0
    scan_end_year = y + _SCAN_YEARS
    while True:
        if m in cron.months:
            last = calendar.monthrange(y, m)[1]
            d0 = day.day if first else 1
            for dd in range(d0, last + 1):
                d = date(y, m, dd)
                if not cron.day_matches(d, last):
                    continue
                for h in cron.hours:
                    for mi in cron.minutes:
                        t = _local(datetime(y, m, dd, h, mi), zone)
                        if t is None or t <= start:
                            continue
                        out.append(t)
                        found_any = True
                        if len(out) >= n:
                            return out
        first = False
        m += 1
        if m > 12:
            m = 1
            y += 1
            if not found_any and y > scan_end_year:
                raise ValueError("expression never fires")
            if y > 9999:
                return out
