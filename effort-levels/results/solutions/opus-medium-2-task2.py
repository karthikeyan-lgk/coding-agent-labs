"""Compute the next run times of a 5-field cron expression in a given time zone."""

from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

__all__ = ["next_runs"]

_MONTHS = {n: i for i, n in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}
_DAYS = {n: i for i, n in enumerate(["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"])}

# The Gregorian calendar repeats every 400 years (146097 days, a whole number of weeks).
_CYCLE_YEARS = 400


def _value(tok: str, lo: int, hi: int, names: dict | None) -> int:
    t = tok.strip().upper()
    if names and t in names:
        return names[t]
    if not t.isdigit():
        raise ValueError(f"invalid value {tok!r}")
    v = int(t)
    if not lo <= v <= hi:
        raise ValueError(f"value {v} out of range {lo}-{hi}")
    return v


def _parse_simple(item: str, lo: int, hi: int, names: dict | None, step_hi: int) -> set[int]:
    """Parse '*', 'a', 'a-b', and their '/step' forms."""
    if "/" in item:
        base, _, step_s = item.partition("/")
        if not step_s.isdigit():
            raise ValueError(f"invalid step in {item!r}")
        step = int(step_s)
        if step == 0:
            raise ValueError("step of 0")
    else:
        base, step = item, None
    if base == "*":
        a, b = lo, step_hi
    elif "-" in base:
        sa, _, sb = base.partition("-")
        a, b = _value(sa, lo, hi, names), _value(sb, lo, hi, names)
        if a > b:
            raise ValueError(f"range start after end in {item!r}")
    else:
        a = _value(base, lo, hi, names)
        b = step_hi if step is not None else a
        if a > b:
            raise ValueError(f"invalid step start in {item!r}")
    return set(range(a, b + 1, step or 1))


class _Spec:
    def __init__(self, expr: str):
        if not isinstance(expr, str):
            raise ValueError("expression must be a string")
        fields = expr.split(" ")
        if len(fields) != 5 or any(f == "" for f in fields):
            raise ValueError("expected 5 fields separated by single spaces")
        mi, hr, dom, mon, dow = fields
        self.minutes = sorted(self._plain(mi, 0, 59, None))
        self.hours = sorted(self._plain(hr, 0, 23, None))
        self.months = self._plain(mon, 1, 12, _MONTHS)
        self.dom_star = dom.startswith("*")
        self.dow_star = dow.startswith("*")
        self.dom_set: set[int] = set()
        self.dom_last = False
        for item in dom.split(","):
            if item.upper() == "L":
                self.dom_last = True
            else:
                self._check_plain(item)
                self.dom_set |= _parse_simple(item, 1, 31, None, 31)
        self.dow_set: set[int] = set()
        self.dow_last: set[int] = set()
        self.dow_nth: set[tuple[int, int]] = set()
        for item in dow.split(","):
            u = item.upper()
            if "#" in u:
                d, _, k = u.partition("#")
                if not k.isdigit() or not 1 <= int(k) <= 5:
                    raise ValueError(f"invalid '#' item {item!r}")
                self.dow_nth.add((_value(d, 0, 7, _DAYS) % 7, int(k)))
            elif u.endswith("L") and u != "L" and not any(c in u for c in "-/*,"):
                self.dow_last.add(_value(u[:-1], 0, 7, _DAYS) % 7)
            else:
                self._check_plain(item)
                self.dow_set |= {v % 7 for v in _parse_simple(item, 0, 7, _DAYS, 6)}

    @staticmethod
    def _check_plain(item: str) -> None:
        if item == "":
            raise ValueError("empty list item")
        u = item.upper()
        for ch in "#":
            if ch in u:
                raise ValueError(f"{ch!r} not allowed in {item!r}")
        # 'L' may appear only inside names (e.g. JUL); bare L handled by callers.
        if "L" in u and not any(n in u for n in list(_MONTHS) + list(_DAYS)):
            raise ValueError(f"'L' not allowed in {item!r}")

    def _plain(self, field: str, lo: int, hi: int, names: dict | None) -> set[int]:
        out: set[int] = set()
        for item in field.split(","):
            self._check_plain(item)
            out |= _parse_simple(item, lo, hi, names, hi)
        return out

    def days_in_month(self, year: int, month: int) -> list[int]:
        """Days of the given month that match the day-of-month/day-of-week rules."""
        ndays = calendar.monthrange(year, month)[1]
        first_dow = (date(year, month, 1).weekday() + 1) % 7  # Sunday = 0
        result = []
        for d in range(1, ndays + 1):
            dom_ok = d in self.dom_set or (self.dom_last and d == ndays)
            wd = (first_dow + d - 1) % 7
            dow_ok = (
                wd in self.dow_set
                or (wd in self.dow_last and d + 7 > ndays)
                or (wd, (d - 1) // 7 + 1) in self.dow_nth
            )
            if self.dom_star and self.dow_star:
                ok = True
            elif self.dom_star:
                ok = dow_ok
            elif self.dow_star:
                ok = dom_ok
            else:
                ok = dom_ok or dow_ok
            if ok:
                result.append(d)
        return result


def _resolve(naive: datetime, zone: ZoneInfo) -> datetime | None:
    """Return the first occurrence of the local wall time, or None if it doesn't exist."""
    aware = naive.replace(tzinfo=zone, fold=0)
    back = aware.astimezone(timezone.utc).astimezone(zone)
    if back.replace(tzinfo=None, fold=0) != naive:
        return None
    return aware


def next_runs(expr: str, start: datetime, n: int, tz: str = "UTC") -> list[datetime]:
    spec = _Spec(expr)
    if not isinstance(start, datetime) or start.tzinfo is None or start.utcoffset() is None:
        raise ValueError("start must be a timezone-aware datetime")
    try:
        zone = ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError, TypeError, OSError) as e:
        raise ValueError(f"unknown time zone {tz!r}") from e
    if n < 0:
        raise ValueError("n must be non-negative")

    # Static check: does any calendar date ever match (ignoring DST)?
    if not any(spec.days_in_month(y, m) for y in range(2000, 2000 + _CYCLE_YEARS)
               for m in spec.months):
        raise ValueError(f"expression {expr!r} can never fire")
    if n == 0:
        return []

    start_ts = start.timestamp()
    local_start = start.astimezone(zone)
    year, month = local_start.year, local_start.month
    start_day = local_start.date() - timedelta(days=1)  # margin for DST/offset edge cases
    months_sorted = sorted(spec.months)
    out: list[datetime] = []
    last_hit_year = year

    while len(out) < n:
        if year > 9999:
            break
        if year - last_hit_year > _CYCLE_YEARS + 1:
            # Matching dates exist, but every candidate time is skipped by DST.
            raise ValueError(f"expression {expr!r} can never fire in {tz}")
        if month in spec.months:
            for d in spec.days_in_month(year, month):
                if date(year, month, d) < start_day:
                    continue
                for h in spec.hours:
                    for mi in spec.minutes:
                        cand = _resolve(datetime(year, month, d, h, mi), zone)
                        if cand is None or cand.timestamp() <= start_ts:
                            continue
                        out.append(cand)
                        last_hit_year = year
                        if len(out) == n:
                            return out
        # advance to the next month in the set
        nxt = [m for m in months_sorted if m > month]
        if nxt:
            month = nxt[0]
        else:
            year, month = year + 1, months_sorted[0]
    return out
