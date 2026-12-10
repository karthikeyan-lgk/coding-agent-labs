from dataclasses import dataclass
from datetime import datetime, timedelta
@dataclass(frozen=True)
class CronSpec:
    minutes: frozenset
    hours: frozenset
    days: frozenset
    months: frozenset
    weekdays: frozenset
    days_restricted: bool
    weekdays_restricted: bool
MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
DOW = {d: i for i, d in enumerate("SUN MON TUE WED THU FRI SAT".split())}
def _num(s, names):
    u = s.upper()
    if names and u in names: return names[u]
    if not s.isdigit(): raise ValueError(s)
    return int(s)
def _field(text, lo, hi, names=None):
    out = set()
    if text == "": raise ValueError("empty")
    for item in text.split(","):
        if item == "": raise ValueError("empty item")
        step = 1; base = item
        if "/" in item:
            base, st = item.split("/", 1)
            if not st.isdigit() or int(st) == 0: raise ValueError("step")
            if base != "*" and "-" not in base: raise ValueError("step needs * or a range")
            step = int(st)
        if base == "*": a, b = lo, hi
        elif "-" in base:
            x, y = base.split("-", 1); a, b = _num(x, names), _num(y, names)
            if b < a: raise ValueError("range")
        else:
            a = b = _num(base, names)
        if a < lo or b > hi: raise ValueError("bounds")
        out.update(range(a, b + 1, step))
    return out
def parse(expr):
    f = expr.split()
    if len(f) != 5: raise ValueError("fields")
    mi = _field(f[0], 0, 59); h = _field(f[1], 0, 23); d = _field(f[2], 1, 31); mo = _field(f[3], 1, 12, MON)
    w = _field(f[4], 0, 7, DOW); w = {0 if x == 7 else x for x in w}
    return CronSpec(frozenset(mi), frozenset(h), frozenset(d), frozenset(mo), frozenset(w), f[2] != "*", f[4] != "*")
def _day_ok(s, t):
    dom = t.day in s.days; dow = ((t.weekday() + 1) % 7) in s.weekdays
    if s.days_restricted and s.weekdays_restricted: return dom or dow
    return dom and dow
def _next(s, after):
    t = after.replace(second=0, microsecond=0) + timedelta(minutes=1); limit = after + timedelta(days=366 * 5)
    while t <= limit:
        if t.month not in s.months:
            t = (t.replace(day=1, hour=0, minute=0) + timedelta(days=32)).replace(day=1); continue
        if not _day_ok(s, t):
            t = t.replace(hour=0, minute=0) + timedelta(days=1); continue
        if t.hour not in s.hours:
            t = t.replace(minute=0) + timedelta(hours=1); continue
        if t.minute not in s.minutes:
            t += timedelta(minutes=1); continue
        return t
    raise ValueError("no run within 5 years")
def next_run(expr, after): return _next(parse(expr), after)
def runs_between(expr, start, end):
    s = parse(expr); out = []; t = start
    while True:
        try: t = _next(s, t)
        except ValueError: break
        if t > end: break
        out.append(t)
        if len(out) > 1000: raise ValueError("too many")
    return out
