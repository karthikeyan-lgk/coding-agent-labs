"""Build hidden2/cases.json for task2 from the brute-force oracle (oracle.py)."""
import json, os, sys
from datetime import datetime
sys.path.insert(0, os.path.dirname(__file__))
from oracle import next_runs

# (expr, start ISO with offset, tz, n, day_skip)  day_skip only for UTC long-gap cases
CASES = [
    # baseline (round 1 features, now aware)
    ("*/15 * * * *", "2026-01-01T00:07+00:00", "UTC", 5, False),
    ("0 9 * * MON-FRI", "2026-11-20T10:00+00:00", "UTC", 5, False),
    ("5/10 * * * *", "2026-03-01T00:00+00:00", "UTC", 5, False),
    ("0 12 13 * FRI", "2026-11-01T00:00+00:00", "UTC", 5, True),
    ("0 0 * * MON-FRI/2", "2026-11-20T00:00+00:00", "UTC", 5, True),
    # L, <d>L, <d>#k
    ("0 0 L * *", "2026-01-15T00:00+00:00", "UTC", 5, True),
    ("0 0 L 2 *", "2027-01-01T00:00+00:00", "UTC", 3, True),
    ("30 23 1,15,L * *", "2026-04-14T00:00+00:00", "UTC", 5, True),
    ("0 9 * * 5L", "2026-11-20T00:00+00:00", "UTC", 5, True),
    ("0 9 * * fril", "2026-11-28T00:00+00:00", "UTC", 3, True),
    ("0 9 * * 7L", "2026-05-01T00:00+00:00", "UTC", 4, True),
    ("0 9 * * MON#2", "2026-11-20T00:00+00:00", "UTC", 4, True),
    ("0 9 * * 1#5", "2026-11-20T00:00+00:00", "UTC", 5, True),
    ("0 9 * * MON#1,FRIL", "2026-11-20T00:00+00:00", "UTC", 6, True),
    ("0 0 13 * 5#2", "2026-11-01T00:00+00:00", "UTC", 5, True),
    ("0 0 L * SUN", "2026-11-20T00:00+00:00", "UTC", 6, True),
    ("0 0 31 4 MON", "2026-03-31T00:00+00:00", "UTC", 5, True),
    # rare: performance
    ("0 0 * 2 1#5", "2026-01-01T00:00+00:00", "UTC", 3, True),
    ("0 0 29 2 *", "2026-03-01T00:00+00:00", "UTC", 3, True),
    ("59 23 L 2 SUNL", "2026-03-01T00:00+00:00", "UTC", 3, True),
    # time zones without DST, start in another zone
    ("0 0 * * *", "2026-11-20T18:00+00:00", "Asia/Kolkata", 3, False),
    ("30 9 * * *", "2026-11-20T09:00+05:30", "Pacific/Chatham", 3, False),
    # DST: London spring forward 2027-03-28 01:00 -> 02:00
    ("30 1 * * *", "2027-03-26T12:00+00:00", "Europe/London", 4, False),
    ("*/20 0-3 28 3 *", "2027-03-27T23:00+00:00", "Europe/London", 9, False),
    # DST: London fall back 2026-10-25 02:00 -> 01:00
    ("30 1 * * *", "2026-10-23T12:00+00:00", "Europe/London", 4, False),
    ("*/30 * * * *", "2026-10-24T23:10+00:00", "Europe/London", 6, False),
    ("0 1 * * *", "2026-10-25T00:30+00:00", "Europe/London", 2, False),
    # DST: New York spring forward 2027-03-14 02:00 -> 03:00, fall back 2026-11-01
    ("0 2 * * *", "2027-03-12T12:00+00:00", "America/New_York", 3, False),
    ("15 1 * * SUN", "2026-10-30T00:00+00:00", "America/New_York", 3, False),
    # DST: Lord Howe 30-minute shift, spring 2026-10-04 02:00 -> 02:30, autumn 2027-04-04 02:00 -> 01:30
    ("15 2 * * *", "2026-10-02T00:00+00:00", "Australia/Lord_Howe", 3, False),
    ("45 2 * * *", "2026-10-02T00:00+00:00", "Australia/Lord_Howe", 3, False),
    ("*/15 1-2 4 4 *", "2027-04-03T12:00+00:00", "Australia/Lord_Howe", 8, False),
    # strictly after start; start mid-minute
    ("0 0 * * *", "2026-11-21T00:00+00:00", "UTC", 2, False),
    ("* * * * *", "2026-11-21T00:00:30+00:00", "UTC", 2, False),
]
INVALID = [
    ("* * * *", "UTC"), ("60 * * * *", "UTC"), ("* * 32 * *", "UTC"), ("5-1 * * * *", "UTC"), ("*/0 * * * *", "UTC"),
    ("* * * FOO *", "UTC"), ("L * * * *", "UTC"), ("* * * * MON#0", "UTC"), ("* * * * MON#6", "UTC"),
    ("* * L-5 * *", "UTC"), ("* * * * 1#2-3", "UTC"), ("* * L/2 * *", "UTC"), ("* * * L *", "UTC"),
    ("* * * * 8L", "UTC"), ("0 0 30 2 *", "UTC"), ("0 0 31 4,6,9,11 *", "UTC"), ("0 0 * * *", "Mars/Olympus"),
]
here = os.path.dirname(__file__)
out = {"cases": [], "invalid": [{"expr": e, "tz": z} for e, z in INVALID], "naive_start_must_raise": True}
for expr, start, tz, n, skip in CASES:
    got = next_runs(expr, datetime.fromisoformat(start), n, tz, day_skip=skip)
    out["cases"].append({"expr": expr, "start": start, "tz": tz, "n": n, "next": [g.isoformat(timespec="minutes") for g in got]})
json.dump(out, open(os.path.join(here, "cases.json"), "w"), indent=1)
print(len(out["cases"]), "cases,", len(INVALID), "invalid")
