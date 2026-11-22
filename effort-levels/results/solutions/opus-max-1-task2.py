"""Next run times of a five-field cron expression, evaluated in an IANA time zone.

The only public function is :func:`next_runs`.
"""

import calendar
import operator
import re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

__all__ = ["next_runs"]


def next_runs(expr: str, start: datetime, n: int, tz: str = "UTC") -> list[datetime]:
    """Return the next ``n`` times strictly after ``start`` at which ``expr`` fires in ``tz``.

    ``expr`` has five space-separated fields (minute, hour, day of month, month, day of week) and
    is matched against the local wall-clock time in ``tz``, an IANA time zone name.  ``start`` must
    be timezone-aware but can be in any zone.  The results are aware datetimes with
    ``tzinfo=ZoneInfo(tz)``, on whole minutes, in increasing order.

    Around daylight-saving changes, a wall-clock time the clock skips over never fires, and a
    wall-clock time that happens twice fires only at its first occurrence.

    Raises ``ValueError`` for a malformed expression, an expression that can never fire, a naive
    ``start``, an unknown ``tz`` or a negative ``n``.  It also raises ``ValueError`` if fewer than
    ``n`` runs exist: the time zone's rules skip every remaining match (for example 01:30 on the
    last Sunday of March in Europe/London), or the runs would fall after the year 9999.
    """
    schedule = _parse(expr)
    if not isinstance(start, datetime):
        raise TypeError(f"start must be a datetime, not {type(start).__name__}")
    if start.utcoffset() is None:
        raise ValueError("start must be timezone-aware")
    zone = _load_zone(tz)
    n = operator.index(n)
    if n < 0:
        raise ValueError(f"n must not be negative, got {n}")
    if n == 0:
        return []
    return _search(schedule, start, n, zone)


# --------------------------------------------------------------------------- parsing

_DIGITS = re.compile(r"[0-9]+")

_MONTH_NAMES = {name: number for number, name in enumerate(
    ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"), start=1)}
_DAY_NAMES = {name: number for number, name in enumerate(
    ("SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"))}


class _Field:
    """Value limits and accepted names of one cron field."""

    def __init__(self, label, low, high, max_value=None, names=None):
        self.label = label
        self.low = low
        self.high = high  # the end of "*" and of "start/step"
        self.max_value = high if max_value is None else max_value  # largest explicit value
        self.names = names


_MINUTE = _Field("minute", 0, 59)
_HOUR = _Field("hour", 0, 23)
_DAY_OF_MONTH = _Field("day-of-month", 1, 31)
_MONTH = _Field("month", 1, 12, names=_MONTH_NAMES)
_DAY_OF_WEEK = _Field("day-of-week", 0, 6, max_value=7, names=_DAY_NAMES)  # 7 is Sunday too


class _Schedule:
    """A parsed cron expression."""

    def __init__(self, minutes, hours, months, dom, dom_last, dow, dow_last, dow_nth,
                 dom_any, dow_any):
        self.minutes = tuple(sorted(minutes))
        self.hours = tuple(sorted(hours))
        self.months = tuple(sorted(months))
        self._dom = frozenset(dom)  # days of the month
        self._dom_last = dom_last  # "L": the last day of the month
        self._dow = frozenset(dow)  # weekdays, 0 = Sunday
        self._dow_last = frozenset(dow_last)  # "<d>L": the last <d> of the month
        self._dow_nth = frozenset(dow_nth)  # "<d>#<k>": (weekday, k)
        # The day-of-month and day-of-week fields are "restricted" unless they are exactly "*".
        # When both are restricted a day matches if either matches; otherwise both must match
        # (which, for a "*" field, always holds).
        self._either_day_field = not dom_any and not dow_any
        self._day_cache = {}

    def days(self, month_length, first_weekday):
        """Matching days of a month with ``month_length`` days starting on ``first_weekday``.

        Weekdays count from 0 = Sunday.  The result is a sorted tuple.
        """
        key = (month_length, first_weekday)
        days = self._day_cache.get(key)
        if days is None:
            days = tuple(day for day in range(1, month_length + 1)
                         if self._day_matches(day, (first_weekday + day - 1) % 7, month_length))
            self._day_cache[key] = days
        return days

    def _day_matches(self, day, weekday, month_length):
        dom_ok = day in self._dom or (self._dom_last and day == month_length)
        dow_ok = (weekday in self._dow
                  or (weekday in self._dow_last and day + 7 > month_length)
                  or (weekday, (day + 6) // 7) in self._dow_nth)
        if self._either_day_field:
            return dom_ok or dow_ok
        return dom_ok and dow_ok

    def can_ever_fire(self):
        # The Gregorian calendar repeats every 400 years, and in that cycle every month starts on
        # every weekday with each of its possible lengths (28 or 29 days for February).
        for month in self.months:
            lengths = (28, 29) if month == 2 else (calendar.mdays[month],)
            for month_length in lengths:
                for first_weekday in range(7):
                    if self.days(month_length, first_weekday):
                        return True
        return False


def _parse(expr):
    if not isinstance(expr, str):
        raise TypeError(f"expr must be a str, not {type(expr).__name__}")
    fields = expr.split(" ")
    if len(fields) != 5:
        raise ValueError(
            f"a cron expression needs 5 fields separated by single spaces, got {len(fields)}: "
            f"{expr!r}")
    minute_text, hour_text, dom_text, month_text, dow_text = fields
    minutes = _parse_plain_field(minute_text, _MINUTE)
    hours = _parse_plain_field(hour_text, _HOUR)
    dom, dom_last = _parse_day_of_month(dom_text)
    months = _parse_plain_field(month_text, _MONTH)
    dow, dow_last, dow_nth = _parse_day_of_week(dow_text)
    schedule = _Schedule(minutes, hours, months, dom, dom_last, dow, dow_last, dow_nth,
                         dom_any=dom_text == "*", dow_any=dow_text == "*")
    if not schedule.can_ever_fire():
        raise ValueError(f"cron expression {expr!r} can never fire")
    return schedule


def _list_items(text, field):
    items = text.split(",")
    if not all(items):
        raise ValueError(f"empty list item in {field.label} field {text!r}")
    return items


def _parse_plain_field(text, field):
    values = set()
    for item in _list_items(text, field):
        values.update(_expand(item, field))
    return values


def _parse_day_of_month(text):
    days, last = set(), False
    for item in _list_items(text, _DAY_OF_MONTH):
        if item in ("L", "l"):
            last = True
        else:
            days.update(_expand(item, _DAY_OF_MONTH))
    return days, last


def _parse_day_of_week(text):
    weekdays, last, nth = set(), set(), set()
    for item in _list_items(text, _DAY_OF_WEEK):
        if "#" in item:
            day_text, _, k_text = item.partition("#")
            weekday = _value(day_text, _DAY_OF_WEEK, item) % 7
            if not _DIGITS.fullmatch(k_text) or not 1 <= int(k_text) <= 5:
                raise ValueError(f"{item!r} in day-of-week field: the number after '#' must be 1-5")
            nth.add((weekday, int(k_text)))
        elif item[-1] in "Ll":
            last.add(_value(item[:-1], _DAY_OF_WEEK, item) % 7)
        else:
            weekdays.update(value % 7 for value in _expand(item, _DAY_OF_WEEK))
    return weekdays, last, nth


def _expand(item, field):
    """Values of a list item that is "*", a value, a range, or one of those with a step."""
    base, slash, step_text = item.partition("/")
    step = 1
    if slash:
        if not _DIGITS.fullmatch(step_text):
            raise ValueError(f"invalid step {step_text!r} in {field.label} field item {item!r}")
        step = int(step_text)
        if step == 0:
            raise ValueError(f"step of 0 in {field.label} field item {item!r}")
    if base == "*":
        first, last = field.low, field.high
    else:
        first_text, dash, last_text = base.partition("-")
        first = _value(first_text, field, item)
        if dash:
            last = _value(last_text, field, item)
            if first > last:
                raise ValueError(f"range {base!r} in {field.label} field starts after it ends")
        elif slash:  # "5/10": from 5 up to the field's maximum
            last = max(first, field.high)
        else:
            last = first
    return range(first, last + 1, step)


def _value(text, field, item):
    """A single number or name of ``field``, as an int."""
    if _DIGITS.fullmatch(text):
        value = int(text)
    elif field.names is not None and text.isascii() and text.upper() in field.names:
        value = field.names[text.upper()]
    else:
        word = text.isascii() and text.isalpha()
        if "#" in item or text.upper() == "L" or (item[-1] in "Ll" and not word):
            problem = "'L' or '#' is misplaced or malformed"
        elif word and field.names is not None:
            problem = f"unknown name {text!r}"
        else:
            problem = f"invalid value {text!r}"
        raise ValueError(f"{problem} in {field.label} field item {item!r}")
    if not field.low <= value <= field.max_value:
        raise ValueError(f"value {value} in {field.label} field is outside "
                         f"{field.low}-{field.max_value}")
    return value


def _load_zone(tz):
    if not isinstance(tz, str):
        raise TypeError(f"tz must be a str, not {type(tz).__name__}")
    try:
        return ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError, OSError) as exc:
        raise ValueError(f"unknown time zone {tz!r}") from exc


# --------------------------------------------------------------------------- searching

_EPOCH = datetime(1, 1, 1)

# Every zone's rules are periodic from this year on: after the transitions listed explicitly in
# the tz database (currently none later than 2086) a zone follows a fixed yearly rule, which
# repeats with the 400-year Gregorian cycle, as does the cron calendar.  So if an expression hasn't
# fired for a whole cycle after this year, it never will.
_RULES_PERIODIC_FROM = 2200
_CYCLE_YEARS = 400


def _search(schedule, start, n, zone):
    # Instants are compared as timedeltas since 0001-01-01 UTC, which cannot overflow.
    start_key = (start.replace(tzinfo=None) - _EPOCH) - start.utcoffset()
    origin = _local_origin(start, zone)
    first_year, first_month, first_day = origin.year, origin.month, origin.day
    times = [(hour, minute, timedelta(hours=hour, minutes=minute))
             for hour in schedule.hours for minute in schedule.minutes]
    runs = []
    last_active_year = first_year
    year = first_year
    while year <= min(datetime.max.year, max(last_active_year, _RULES_PERIODIC_FROM) + _CYCLE_YEARS):
        for month in schedule.months:
            if year == first_year and month < first_month:
                continue
            monday_based_weekday, month_length = calendar.monthrange(year, month)
            for day in schedule.days(month_length, (monday_based_weekday + 1) % 7):
                if year == first_year and month == first_month and day < first_day:
                    continue
                since_epoch = timedelta(days=date(year, month, day).toordinal() - 1)
                for hour, minute, time_of_day in times:
                    # fold=0 is the first occurrence of a repeated wall-clock time.
                    run = datetime(year, month, day, hour, minute, tzinfo=zone)
                    offset = run.utcoffset()
                    if run.replace(fold=1).utcoffset() > offset:
                        continue  # the clock jumps forward over this time: it doesn't exist
                    if since_epoch + time_of_day - offset <= start_key:
                        continue
                    runs.append(run)
                    if len(runs) == n:
                        return runs
                    last_active_year = year
        year += 1
    if year > datetime.max.year:
        raise ValueError(f"only {len(runs)} of the {n} run times fall before the year 10000")
    if runs:
        raise ValueError(f"the cron expression fires only {len(runs)} more time(s) in {zone.key}")
    raise ValueError(f"the cron expression never fires in {zone.key} after {start.isoformat()}")


def _local_origin(start, zone):
    """Naive local time in ``zone`` from whose date the search begins."""
    try:
        return start.astimezone(zone).replace(tzinfo=None)
    except OverflowError:
        # ``start`` is within a day or so of the datetime range limits.  Begin a little early;
        # runs that aren't after ``start`` are filtered out anyway.
        naive = start.replace(tzinfo=None)
        early = datetime.min + timedelta(days=2)
        return naive - timedelta(days=2) if naive >= early else datetime.min
