"""What does Claude Pro's five-hour meter count? A fit of the meter readings in our lab runs against the session files.

  uv run -q --no-project --with numpy --with scipy python -I meter_fit.py

The review lab's runs on 25 Dec 2026 stored a reading of the meter at their start (`rate_limit_event`). For each reading this adds
up what the account had used since the window opened, split by kind, and finds the weights that explain the readings.
The answer is in out/meter_fit.json: rereading the cache did not move the meter, saving new text to it did. So "one window =
$X" is not one number. One account, one day: the limits can change, so date every claim.
"""
import datetime as dt, importlib.util, json
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.optimize import nnls

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("my_month", HERE / "my_month.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
KINDS = ["cache write, 5 minutes", "cache write, 1 hour", "rereading the cache", "answers"]

roots = [Path("~/.claude/projects"), Path("~/.cache/plugins_cost/config/projects")]      # the chat and the lab runs, same plan
answers, _, _ = m.read(roots, "2026-12-25T05:00:00", "2026-12-25T18:30:00", [])
times = np.array([m.local(a[0]).timestamp() for a in answers])
used = np.cumsum(np.array([m.cost(a[2], *a[4])[1:] for a in answers]), axis=0)      # without new input: a few cents that day


def upto(t):
    k = np.searchsorted(times, t)
    return used[k - 1] if k else np.zeros(len(KINDS))


def sessions(opened, t):
    """How many sessions worked since the window opened, and the share of its dollars that came from the biggest one."""
    each = Counter()
    for a, when in zip(answers, times):
        if opened <= when < t: each[a[3]] += sum(m.cost(a[2], *a[4]))
    return len(each), round(max(each.values()) / sum(each.values()), 2) if each else 0


X, y, clock, who = [], [], [], []
for path in (HERE.parent / "review_planted_bugs/out/runs").glob("*/stream.jsonl"):
    rows = []
    for line in path.read_text(errors="ignore").splitlines():
        try: rows.append(json.loads(line))
        except ValueError: pass
    reading = next((r["rate_limit_info"]["unifiedWindows"]["five_hour"] for r in rows if r.get("type") == "rate_limit_event"), None)
    if not reading: continue
    opened = float(reading.get("resetsAt") or reading.get("resets_at")) - 5 * 3600
    began = path.stat().st_mtime - max((r.get("duration_ms") or 0 for r in rows), default=0) / 1000
    X.append(upto(began) - upto(opened)); y.append(reading["utilization"]); clock.append(dt.datetime.fromtimestamp(began).strftime("%H:%M")); who.append(sessions(opened, began))
X, y = np.array(X), np.array(y)
weights, _ = nnls(X, y)
miss = np.abs(X @ weights - y).max()
flat = (X.sum(axis=1) @ y) / (X.sum(axis=1) @ X.sum(axis=1))             # the other idea: every dollar counts the same
out = {"day": "2026-12-25", "plan": "Claude Pro", "readings": len(y), "worst_miss_points_of_100": round(100 * miss, 1),
       "worst_miss_if_every_dollar_counts_the_same": round(100 * np.abs(X.sum(axis=1) * flat - y).max(), 1),
       "used_usd_between_first_and_last_reading": {k: round(float(v), 2) for k, v in zip(KINDS, X.max(axis=0))},
       "fills_a_window_usd": {k: round(1 / w, 1) if w > 1e-9 else None for k, w in zip(KINDS, weights)},
       "each_reading": [{"at": c, "meter": round(float(v), 2), "used_usd": [round(float(x), 2) for x in row], "sessions": n, "from_the_biggest": top}
                        for c, v, row, (n, top) in sorted(zip(clock, y, X.tolist(), who))]}
(HERE / "out/meter_fit.json").write_text(json.dumps(out, indent=1) + "\n")
print(json.dumps(out, indent=1))
