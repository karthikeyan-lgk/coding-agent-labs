"""Compute the next run times of a 5-field cron expression in a given time zone."""

from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

__all__ = ["next_runs"]

_MONTH_NAMES = {name: i for i, name in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], start=1)}
_DOW_NAMES = {name: i for i, name in enumerate(["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"])}

# The Gregorian calendar repeats exactly every 400 years (146097 days, a whole number of weeks).
_CYCLE_YEARS = 400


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


def _parse_step(text: str) -> int:
    if not (text.isdigit() and text.isascii()):
        raise ValueError(f"invalid step {text!r}")
    step = int(text)
    if step == 0:
        raise ValueError("step must be positive")
    return step


def _parse_plain_item(item: str, lo: int, hi: int, star_hi: int, names: dict | None) -> set[int]:
    """Parse `*`, `*/s`, `a`, `a-b`, `a-b/s`, `a/s` into a set of integers."""
    if item.count("/") > 1:
        raise ValueError(f"invalid item {item!r}")
    base, slash, step_text = item.partition("/")
    step = _parse_step(step_text) if slash else 1
    if base == "*":
        start, end = lo, star_hi
    elif "-" in base:
        a, dash, b = base.partition("-")
        start = _parse_value(a, lo, hi, names)
        end = _parse_value(b, lo, hi, names)
        if start > end:
            raise ValueError(f"range start after end in {item!r}")
    else:
        start = _parse_value(base, lo, hi, names)
        end = star_hi if slash else start
        if slash and start > end:
            # e.g. day-of-week "7/2": start beyond the stepping maximum; just the start itself.
            end = start
    return set(range(start, end + 1, step))


class _Cron:
    def __init__(self, expr: str):
        if not isinstance(expr, str):
            raise ValueError("expression must be a string")
        fields = expr.strip().split(" ")
        if len(fields) != 5 or any(f == "" for f in fields):
            raise ValueError(f"expected 5 fields separated by single spaces, got {expr!r}")
        minute, hour, dom, month, dow = fields

        self.minutes = sorted(self._simple_field(minute, 0, 59, 59, None))
        self.hours = sorted(self._simple_field(hour, 0, 23, 23, None))
        self.months = self._simple_field(month, 1, 12, 12, _MONTH_NAMES)

        # Day of month.
        self.dom_restricted = dom != "*"
        self.dom_values: set[int] = set()
        self.dom_last = False
        for item in self._items(dom):
            if item.upper() == "L":
                self.dom_last = True
            else:
                self.dom_values |= _parse_plain_item(item, 1, 31, 31, None)

        # Day of week (cron numbering: Sunday = 0; 7 also means Sunday).
        self.dow_restricted = dow != "*"
        self.dow_values: set[int] = set()
        self.dow_last: set[int] = set()
        self.dow_nth: set[tuple[int, int]] = set()
        for item in self._items(dow):
            upper = item.upper()
            if "#" in upper:
                d_text, _, k_text = upper.partition("#")
                d = _parse_value(d_text, 0, 7, _DOW_NAMES) % 7
                if not (k_text.isdigit() and k_text.isascii()):
                    raise ValueError(f"invalid '#' item {item!r}")
                k = int(k_text)
                if not 1 <= k <= 5:
                    raise ValueError(f"'#' index must be 1-5 in {item!r}")
                self.dow_nth.add((d, k))
            elif upper.endswith("L") and upper not in _DOW_NAMES:
                d_text = upper[:-1]
                if d_text == "":
                    raise ValueError("'L' in day of week needs a day, e.g. 5L")
                self.dow_last.add(_parse_value(d_text, 0, 7, _DOW_NAMES) % 7)
            else:
                self.dow_values |= {v % 7 for v in _parse_plain_item(item, 0, 7, 6, _DOW_NAMES)}

        if not self._fires_in_cycle():
            raise ValueError(f"expression {expr!r} can never fire")

    @staticmethod
    def _items(field: str) -> list[str]:
        items = field.split(",")
        if any(i == "" for i in items):
            raise ValueError(f"empty list item in {field!r}")
        return items

    def _simple_field(self, field: str, lo: int, hi: int, star_hi: int, names) -> set[int]:
        values: set[int] = set()
        for item in self._items(field):
            values |= _parse_plain_item(item, lo, hi, star_hi, names)
        return values

    def _day_matches(self, day: int, weekday: int, last: int) -> bool:
        """`weekday` uses cron numbering (Sunday = 0)."""
        dom_ok = day in self.dom_values or (self.dom_last and day == last)
        dow_ok = (weekday in self.dow_values
                  or (weekday in self.dow_last and day + 7 > last)
                  or (weekday, (day - 1) // 7 + 1) in self.dow_nth)
        if self.dom_restricted and self.dow_restricted:
            return dom_ok or dow_ok
        if self.dom_restricted:
            return dom_ok
        if self.dow_restricted:
            return dow_ok
        return True

    def matching_days(self, year: int, month: int, first_day: int = 1) -> list[int]:
        if month not in self.months:
            return []
        first_weekday, last = calendar.monthrange(year, month)  # Monday = 0
        cron_wd0 = (first_weekday + 1) % 7  # weekday of day 1, Sunday = 0
        return [d for d in range(first_day, last + 1)
                if self._day_matches(d, (cron_wd0 + d - 1) % 7, last)]

    def _fires_in_cycle(self) -> bool:
        for year in range(2000, 2000 + _CYCLE_YEARS):
            for month in sorted(self.months):
                if self.matching_days(year, month):
                    return True
        return False


def next_runs(expr: str, start: datetime, n: int, tz: str = "UTC") -> list[datetime]:
    """Return the next `n` times strictly after `start` at which `expr` fires in time zone `tz`."""
    cron = _Cron(expr)
    if not isinstance(start, datetime):
        raise ValueError("start must be a datetime")
    if start.tzinfo is None or start.utcoffset() is None:
        raise ValueError("start must be timezone-aware")
    if not isinstance(tz, str) or not tz:
        raise ValueError(f"unknown time zone {tz!r}")
    try:
        zone = ZoneInfo(tz)
    except Exception as exc:  # ZoneInfoNotFoundError, invalid keys, ...
        raise ValueError(f"unknown time zone {tz!r}") from exc
    if isinstance(n, bool) or not isinstance(n, int) or n < 0:
        raise ValueError("n must be a non-negative integer")
    if n == 0:
        return []

    start_utc = start.astimezone(timezone.utc)
    local_start = start_utc.astimezone(zone)
    # Begin one day early so ambiguous wall times around midnight can't be missed; the
    # strict "after start" check below filters anything not later than `start`.
    begin = local_start.date() - timedelta(days=1)
    # After this year with no firing at all, the expression will never fire (the calendar and
    # the zone's DST rules are periodic by then), e.g. a time that always falls in a DST gap.
    give_up_year = max(begin.year, 2040) + _CYCLE_YEARS + 1

    results: list[datetime] = []
    year, month, first_day = begin.year, begin.month, begin.day
    while True:
        if year > 9999 or (not results and year > give_up_year):
            break
        for day in cron.matching_days(year, month, first_day):
            for hour in cron.hours:
                for minute in cron.minutes:
                    naive = datetime(year, month, day, hour, minute)
                    candidate = naive.replace(tzinfo=zone)  # fold=0: first occurrence
                    as_utc = candidate.astimezone(timezone.utc)
                    if as_utc <= start_utc:
                        continue
                    if as_utc.astimezone(zone).replace(tzinfo=None) != naive:
                        continue  # wall time skipped by a DST jump: never fires
                    results.append(candidate)
                    if len(results) == n:
                        return results
        first_day = 1
        month += 1
        if month > 12:
            month = 1
            year += 1

    if not results:
        raise ValueError(f"expression {expr!r} never fires in time zone {tz!r}")
    return results
