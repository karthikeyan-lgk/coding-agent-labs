"""Compute next run times for 5-field cron expressions."""
from datetime import datetime, timedelta, date

_MONTHS = {n: i + 1 for i, n in enumerate(
    "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
_DAYS = {n: i for i, n in enumerate("SUN MON TUE WED THU FRI SAT".split())}

# (min, max, names)
_FIELDS = [(0, 59, {}), (0, 23, {}), (1, 31, {}), (1, 12, _MONTHS), (0, 7, _DAYS)]


def _value(tok, lo, hi, names):
    t = tok.strip().upper()
    if t in names:
        return names[t]
    if not t.isdigit():
        raise ValueError(f"invalid value {tok!r}")
    v = int(t)
    if not lo <= v <= hi:
        raise ValueError(f"value {v} out of range {lo}-{hi}")
    return v


def _parse_field(text, lo, hi, names):
    if not text:
        raise ValueError("empty field")
    result = set()
    for item in text.split(","):
        if not item:
            raise ValueError("empty list item")
        step = 1
        if "/" in item:
            base, _, s = item.partition("/")
            if not s.isdigit():
                raise ValueError(f"invalid step {s!r}")
            step = int(s)
            if step == 0:
                raise ValueError("step of 0")
        else:
            base = item
        if base == "*":
            a, b = lo, hi
        elif "-" in base:
            x, _, y = base.partition("-")
            a, b = _value(x, lo, hi, names), _value(y, lo, hi, names)
            if a > b:
                raise ValueError(f"range start after end: {base!r}")
        else:
            a = _value(base, lo, hi, names)
            b = hi if "/" in item else a
        result.update(range(a, b + 1, step))
    return result


def _parse(expr):
    parts = expr.split()
    if len(parts) != 5:
        raise ValueError("cron expression must have 5 fields")
    sets = [_parse_field(p, *f) for p, f in zip(parts, _FIELDS)]
    dow = sets[4]
    if 7 in dow:
        dow.discard(7)
        dow.add(0)
    dom_r = not parts[2].startswith("*")
    dow_r = not parts[4].startswith("*")
    return sets, dom_r, dow_r


def next_runs(expr: str, start: datetime, n: int) -> list:
    (mins, hours, doms, months, dows), dom_r, dow_r = _parse(expr)
    mins, hours = sorted(mins), sorted(hours)
    out = []
    if n <= 0:
        return out
    start = start.replace(second=0, microsecond=0)
    day = start.date()
    # 400 years covers the full Gregorian cycle; beyond that nothing ever fires.
    limit = day + timedelta(days=366 * 400 + 1)
    while day <= limit:
        if day.month in months:
            dm = day.day in doms
            dw = (day.isoweekday() % 7) in dows
            if dom_r and dow_r:
                ok = dm or dw
            elif dom_r:
                ok = dm
            elif dow_r:
                ok = dw
            else:
                ok = True
            if ok:
                for h in hours:
                    for m in mins:
                        t = datetime(day.year, day.month, day.day, h, m)
                        if t > start:
                            out.append(t)
                            if len(out) == n:
                                return out
        else:
            # skip to first day of next month
            day = date(day.year + (day.month == 12), day.month % 12 + 1, 1)
            continue
        day += timedelta(days=1)
    return out
