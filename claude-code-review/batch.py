#!/usr/bin/env python3
"""Runs the reviews two at a time and keeps the plan's five-hour meter below a limit.

  python3 -I batch.py default:2-5 clean:1-3 ...      runs that already exist are skipped
  python3 -I batch.py --lanes 1 big:1-5
"""
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

LAB = Path(__file__).resolve().parent
LIMIT, LANES = 0.70, 2
arguments = sys.argv[1:]
if arguments[:1] == ["--lanes"]:
    LANES, arguments = int(arguments[1]), arguments[2:]
jobs, lock = [], threading.Lock()
for arg in arguments:
    arm, _, span = arg.partition(":")
    first, _, last = span.partition("-")
    jobs += [(arm, n) for n in range(int(first), int(last or first) + 1)]


def meter() -> tuple[float, float]:
    """The newest five-hour reading in any run, and when that window ends."""
    newest = (0, 0.0, 0.0)
    for path in (LAB / "out" / "runs").glob("*/stream.jsonl"):
        for line in path.read_text().splitlines():
            if '"rate_limit_event"' in line:
                window = json.loads(line)["rate_limit_info"].get("unifiedWindows", {}).get("five_hour", {})
                newest = max(newest, (path.stat().st_mtime, window.get("utilization") or 0.0,
                                      window.get("resetsAt") or window.get("resets_at") or 0.0))
    return newest[1], float(newest[2])


def lane() -> None:
    while True:
        used, ends = meter()
        if used >= LIMIT and time.time() < ends:
            print(f"meter {used:.0%}, waiting for the reset at {time.strftime('%H:%M', time.localtime(ends))}", flush=True)
            time.sleep(min(600, ends - time.time() + 30))
            continue
        with lock:
            if not jobs:
                return
            arm, n = jobs.pop(0)
        if (LAB / "out" / "runs" / f"{arm}_{n}").exists():
            continue
        p = subprocess.run([sys.executable, "-I", str(LAB / "drive.py"), arm, str(n)], capture_output=True, text=True)
        print((p.stdout.strip() or f"FAILED {arm} {n}: {p.stderr[-400:]}"), flush=True)


threads = [threading.Thread(target=lane) for _ in range(LANES)]
[t.start() for t in threads]
[t.join() for t in threads]
print("BATCHDONE", flush=True)
