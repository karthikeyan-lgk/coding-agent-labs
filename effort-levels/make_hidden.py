"""Build hidden/cases.json from croniter (the oracle), so grading doesn't depend on our own cron reading."""
import json
from datetime import datetime
from croniter import croniter

CASES = [
    ("*/15 * * * *", "2026-01-01T00:07"), ("0 9 * * MON-FRI", "2026-11-20T10:00"),
    ("5/10 * * * *", "2026-03-01T00:00"), ("10-50/20 * * * *", "2026-03-01T00:00"),
    ("0,30 9-17/2 * * 1-5", "2026-06-05T16:45"), ("*/7 */5 * * *", "2026-02-28T23:50"),
    ("0 0 29 2 *", "2026-03-01T00:00"), ("0 0 31 * *", "2026-04-01T00:00"),
    ("59 23 31 12 *", "2026-12-31T23:59"), ("0 12 13 * FRI", "2026-11-01T00:00"),
    ("0 0 1-7 * MON", "2026-09-01T00:00"), ("0 0 * * 7", "2026-11-20T00:00"),
    ("0 0 * * sun", "2026-11-20T00:00"), ("0 0 * jan,Jul *", "2026-02-01T00:00"),
    ("15 14 1 * *", "2026-01-31T14:15"), ("0 22 * * 1-5", "2026-11-20T22:00"),
    ("0 0 * * SAT,SUN", "2026-11-20T00:00"), ("0 6 1,15 * 3", "2026-07-01T07:00"),
    ("0 0 1 1 *", "2026-01-01T00:00"), ("*/30 0 29 2 MON", "2027-03-01T00:00"),
    ("0 8-10/1 * DEC *", "2026-11-30T09:00"), ("1-3,58-59 * * * *", "2026-05-05T05:57"),
]
INVALID = ["* * * *", "* * * * * *", "60 * * * *", "* 24 * * *", "* * 0 * *", "* * 32 * *", "* * * 13 *",
           "* * * * 8", "5-1 * * * *", "*/0 * * * *", "* * * FOO *", "* * * * FUNDAY", "a * * * *", ""]
out = {"cases": [], "invalid": INVALID}
for expr, start in CASES:
    it = croniter(expr, datetime.fromisoformat(start), day_or=True)
    out["cases"].append({"expr": expr, "start": start, "next": [it.get_next(datetime).isoformat(timespec="minutes") for _ in range(5)]})
json.dump(out, open("hidden/cases.json", "w"), indent=1)
print(len(out["cases"]), "cases,", len(INVALID), "invalid")
