"""Compute next run times for 5-field cron expressions."""
from datetime import datetime, timedelta, date

_MONTHS = {n: i + 1 for i, n in enumerate(
    "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
_DAYS = {n: i for i, n in enumerate("SUN MON TUE WED THU FRI SAT".split())}

# (min, max, names)
_FIELDS = [(0, 59, None), (0, 23, None), (1, 31, None), (1, 12, _MONTHS), (0, 7, _DAYS)]


def _value(tok, lo, hi, names):
    t = tok.strip().upper()
    if names and t in names:
        return names[t]
    if not t.isdigit():
        raise ValueError(f"invalid value: {tok!r}")
    v = int(t)
    if not lo <= v <= hi:
        raise ValueError(f"value out of range: {tok!r}")
    return v


def _parse_field(text, lo, hi, names):
    if text == "":
        raise ValueError("empty field")
    result = set()
    for item in text.split(","):
        if item == "":
            raise ValueError("empty list item")
        base, sep, step_s = item.partition("/")
        step = 1
        if sep:
            if not step_s.isdigit():
                raise ValueError(f"invalid step: {item!r}")
            step = int(step_s)
            if step == 0:
                raise ValueError("step of 0")
        if base == "*":
            start, end = lo, hi
        elif "-" in base:
            a, _, b = base.partition("-")
            start, end = _value(a, lo, hi, names), _value(b, lo, hi, names)
            if start > end:
                raise ValueError(f"range start after end: {item!r}")
        else:
            start = _value(base, lo, hi, names)
            end = hi if sep else start
        result.update(range(start, end + 1, step))
    return result


def _parse(expr):
    if not isinstance(expr, str):
        raise ValueError("expression must be a string")
    parts = expr.split()
    if len(parts) != 5:
        raise ValueError("expected 5 fields")
    sets = [_parse_field(p, *f) for p, f in zip(parts, _FIELDS)]
    dow = {0 if d == 7 else d for d in sets[4]}
    dom_star = parts[2].startswith("*")
    dow_star = parts[4].startswith("*")
    return sets[0], sets[1], sets[2], sets[3], dow, dom_star, dow_star


def next_runs(expr: str, start: datetime, n: int) -> list:
    minutes, hours, doms, months, dows, dom_star, dow_star = _parse(expr)
    mins = sorted(minutes)
    hrs = sorted(hours)

    def day_ok(d: date) -> bool:
        if d.month not in months:
            return False
        dom_ok = d.day in doms
        dow_ok = (d.isoweekday() % 7) in dows
        if dom_star and dow_star:
            return True
        if dom_star:
            return dow_ok
        if dow_star:
            return dom_ok
        return dom_ok or dow_ok

    out = []
    if n <= 0:
        return out
    t = start.replace(second=0, microsecond=0) + timedelta(minutes=1)
    d = t.date()
    limit = d + timedelta(days=366 * 400)  # full Gregorian cycle
    first = True
    while len(out) < n:
        if d > limit:
            raise ValueError("expression never fires")
        if day_ok(d):
            for h in hrs:
                if first and h < t.hour:
                    continue
                for m in mins:
                    if first and h == t.hour and m < t.minute:
                        continue
                    out.append(datetime(d.year, d.month, d.day, h, m))
                    if len(out) == n:
                        return out
        first = False
        d += timedelta(days=1)
    return out
