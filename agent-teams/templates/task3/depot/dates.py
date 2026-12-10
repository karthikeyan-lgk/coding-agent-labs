from datetime import date, datetime, timedelta
def _bd(d, h): return d.weekday() < 5 and d not in h
def add_business_days(start, n, holidays=()):
    h = set(holidays); d = start
    if n == 0:
        while not _bd(d, h): d += timedelta(days=1)
        return d
    step = 1 if n > 0 else -1
    for _ in range(abs(n)):
        d += timedelta(days=step)
        while not _bd(d, h): d += timedelta(days=step)
    return d
def business_days_between(a, b, holidays=()):
    if b < a: return -business_days_between(b, a, holidays)
    h = set(holidays); return sum(1 for i in range(1, (b - a).days + 1) if _bd(a + timedelta(days=i), h))
def ship_date(order_time, cutoff_hour=14, holidays=()):
    h = set(holidays); d = order_time.date()
    if _bd(d, h) and order_time.hour < cutoff_hour: return d
    return add_business_days(d, 1, h)
