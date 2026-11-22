import calendar
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

MONTHS = {n: i + 1 for i, n in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
DAYS = {n: i for i, n in enumerate("SUN MON TUE WED THU FRI SAT".split())}

def _val(tok, lo, hi, names):
    t = tok.upper()
    if t in names: return names[t]
    if not t.isdigit(): raise ValueError(f"bad value {tok!r}")
    v = int(t)
    if not lo <= v <= hi: raise ValueError(f"{v} out of range")
    return v

def _plain(part, lo, hi, names):
    step = None
    if "/" in part:
        part, s = part.split("/", 1)
        if not s.isdigit() or int(s) == 0: raise ValueError("bad step")
        step = int(s)
    if part == "*": a, b = lo, hi
    elif "-" in part:
        x, y = part.split("-", 1); a, b = _val(x, lo, hi, names), _val(y, lo, hi, names)
        if a > b: raise ValueError("reversed range")
    else:
        a = _val(part, lo, hi, names); b = hi if step else a
    return set(range(a, b + 1, step or 1))

def _field(text, lo, hi, names):
    out = set()
    for part in text.split(","):
        if not part: raise ValueError("empty list item")
        out |= _plain(part, lo, hi, names)
    return out

class Spec:
    def __init__(self, expr):
        f = expr.split(" ")
        if len(f) != 5: raise ValueError("need 5 fields")
        mi, ho, dom, mo, dow = f
        for x in (mi, ho, mo):
            if "L" in x.upper().replace("JUL", "") or "#" in x: raise ValueError("L/# not allowed here")
        self.minutes = sorted(_field(mi, 0, 59, {}))
        self.hours = sorted(_field(ho, 0, 23, {}))
        self.months = _field(mo, 1, 12, MONTHS)
        self.dom_star, self.dow_star = dom == "*", dow == "*"
        self.dom, self.dom_last = set(), False
        for p in dom.split(","):
            if p.upper() == "L": self.dom_last = True
            elif "L" in p.upper() or "#" in p: raise ValueError("bad L")
            else: self.dom |= _plain(p, 1, 31, {}) if p else _bad()
        self.dow, self.dow_last, self.dow_nth = set(), set(), set()
        for p in dow.split(","):
            P = p.upper()
            if "#" in P:
                d, k = P.split("#", 1)
                if not k.isdigit() or not 1 <= int(k) <= 5 or "-" in d or "/" in d: raise ValueError("bad #")
                self.dow_nth.add((_val(d, 0, 7, DAYS) % 7, int(k)))
            elif P.endswith("L") and P not in DAYS:
                d = P[:-1]
                if not d or "-" in d or "/" in d or "*" in d: raise ValueError("bad L")
                self.dow_last.add(_val(d, 0, 7, DAYS) % 7)
            elif "L" in P.replace("SAT", ""): raise ValueError("bad L")
            else: self.dow |= {v % 7 for v in _plain(p, 0, 7, DAYS)} if p else _bad()
        if not any(self.day_ok(y, m, d) for y in range(2000, 2400) for m in self.months
                   for d in range(1, calendar.monthrange(y, m)[1] + 1)) if self._maybe_never() else False:
            raise ValueError("never fires")

    def _maybe_never(self):
        return not self.dom_star and self.dow_star   # only a pure day-of-month rule can be impossible

    def day_ok(self, y, m, d):
        if m not in self.months: return False
        last = calendar.monthrange(y, m)[1]
        wd = (date(y, m, d).weekday() + 1) % 7
        dom = d in self.dom or (self.dom_last and d == last)
        dow = wd in self.dow or (wd in self.dow_last and d > last - 7) or (wd, (d - 1) // 7 + 1) in self.dow_nth
        if self.dom_star and self.dow_star: return True
        if self.dom_star: return dow
        if self.dow_star: return dom
        return dom or dow

def _bad(): raise ValueError("empty list item")

def _exists_first(naive, z):
    """Aware time for this wall time if it exists (first occurrence), else None."""
    a = naive.replace(tzinfo=z, fold=0)
    back = a.astimezone(timezone.utc).astimezone(z)
    return back if back.replace(tzinfo=None) == naive else None

def next_runs(expr, start, n, tz="UTC"):
    if start.tzinfo is None or start.utcoffset() is None: raise ValueError("start must be aware")
    try: z = ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError, KeyError) as e: raise ValueError(f"unknown tz {tz}") from e
    s = Spec(expr)
    if n <= 0: return []
    su = start.astimezone(timezone.utc)
    out = []
    day = start.astimezone(z).date() - timedelta(days=1)
    while len(out) < n:
        if s.day_ok(day.year, day.month, day.day):
            for h in s.hours:
                for mi in s.minutes:
                    a = _exists_first(datetime(day.year, day.month, day.day, h, mi), z)
                    if a is not None and a.astimezone(timezone.utc) > su:
                        out.append(a)
                        if len(out) == n: return out
        day += timedelta(days=1)
    return out
