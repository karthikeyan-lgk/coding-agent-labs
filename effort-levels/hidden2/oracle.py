"""Deliberately dumb oracle for task2: walk real UTC minutes and test each local wall time against the fields.

No cleverness, so it can be trusted: DST falls out of zoneinfo (skipped wall times are never produced by a UTC walk,
and a repeated wall time shows up twice, the second with fold=1). For long gaps in zones without DST in the window,
it walks whole days first (a day whose date can't match is skipped) — only used with tz=UTC.
"""
import calendar
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

MON = {n: i + 1 for i, n in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
DOW = {n: i for i, n in enumerate("SUN MON TUE WED THU FRI SAT".split())}

def _num(s, names):
    s = s.upper()
    return names[s] if s in names else int(s)

def _simple(field, lo, hi, names):
    out = set()
    for part in field.split(","):
        step = 1
        if "/" in part: part, st = part.split("/"); step = int(st)
        if part == "*": a, b = lo, hi
        elif "-" in part: a, b = (_num(x, names) for x in part.split("-"))
        else:
            a = _num(part, names); b = hi if step != 1 else a
        out |= set(range(a, b + 1, step))
    return out

def parse(expr):
    mi, ho, dom, mo, dow = expr.split(" ")
    p = {"min": _simple(mi, 0, 59, {}), "hour": _simple(ho, 0, 23, {}), "mon": _simple(mo, 1, 12, MON),
         "dom_star": dom == "*", "dow_star": dow == "*", "dom": set(), "dom_L": False, "dow": set(), "dow_L": set(), "dow_nth": set()}
    for part in dom.split(","):
        if part == "L": p["dom_L"] = True
        else: p["dom"] |= _simple(part, 1, 31, {})
    for part in dow.split(","):
        if "#" in part:
            d, k = part.split("#"); p["dow_nth"].add((_num(d, DOW) % 7, int(k)))
        elif part.upper().endswith("L") and part.upper() not in DOW:
            p["dow_L"].add(_num(part[:-1], DOW) % 7)
        else: p["dow"] |= {x % 7 for x in _simple(part, 0, 7, DOW)}
    return p

def date_ok(p, y, m, d):
    if m not in p["mon"]: return False
    last = calendar.monthrange(y, m)[1]
    wd = (calendar.weekday(y, m, d) + 1) % 7          # Sunday = 0
    dom_hit = d in p["dom"] or (p["dom_L"] and d == last)
    dow_hit = wd in p["dow"] or (wd in p["dow_L"] and d + 7 > last) or ((wd, (d - 1) // 7 + 1) in p["dow_nth"])
    if p["dom_star"] and p["dow_star"]: return True
    if p["dom_star"]: return dow_hit
    if p["dow_star"]: return dom_hit
    return dom_hit or dow_hit

def next_runs(expr, start, n, tz="UTC", day_skip=False):
    p, z = parse(expr), ZoneInfo(tz)
    u = start.astimezone(timezone.utc).replace(second=0, microsecond=0) + timedelta(minutes=1)
    out = []
    while len(out) < n:
        loc = u.astimezone(z)
        if day_skip and not date_ok(p, loc.year, loc.month, loc.day):
            u = (loc.replace(hour=0, minute=0) + timedelta(days=1)).astimezone(timezone.utc); continue
        if loc.fold == 0 and loc.minute in p["min"] and loc.hour in p["hour"] and date_ok(p, loc.year, loc.month, loc.day):
            out.append(loc)
        u += timedelta(minutes=1)
    return out
