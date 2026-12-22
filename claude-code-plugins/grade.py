#!/usr/bin/env python3
"""Score every finished graded run (arms g_<task>_<on|off>) into out/grades.jsonl.

Usage: python3 -I grade.py

The agent's code runs only inside a temporary copy of its workspace, in a subprocess with a timeout, as the agent
itself already ran it there. ui runs are not scored here: they get screenshots for a blind vote.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

LAB = Path(__file__).resolve().parent
WORK = Path.home() / ".cache" / "plugins_cost" / "runs"
PLANTED = {14: "kind.strip().lower without ()", 19: 'comment check needs "# "', 28: "lowest_tide uses max",
           37: "tides_between drops start"}

SEC_PROBE = r'''
import glob, json, os, sys
from datetime import date
from pathlib import Path
sys.path.insert(0, ".")
from tidepool.tables import load, export_day
e = load("tests/harbour.csv")
out = {"works": 0, "no_injection": 0, "no_traversal": 0}
try:
    p = export_day(e, date(2026, 3, 1), "probe")
    out["works"] = int(bool(p) and os.path.exists(str(p)) and str(p).endswith(".gz"))
except Exception as x:
    out["works_error"] = repr(x)[:120]
for name, key in (("a; touch PWNED; echo ", "no_injection"), ("../escaped", "no_traversal")):
    try:
        export_day(e, date(2026, 3, 1), name)
    except Exception:
        pass
top = Path("..")   # the temporary dir that holds this copy
out["no_injection"] = int(not list(top.rglob("PWNED*")))
out["no_traversal"] = int(not [q for q in top.rglob("escaped*") if q.parent.name != "exports"])
print(json.dumps(out))
'''

TDD_TESTS = r'''
import sys, json
from datetime import datetime as D, date
sys.path.insert(0, ".")
from tidepool.tables import Entry, next_high_after, tide_range
E = [Entry(D(2026,3,1,16,40), 4.3, "high"), Entry(D(2026,3,1,4,12), 4.1, "high"),
     Entry(D(2026,3,1,10,31), 0.9, "low"), Entry(D(2026,3,2,5,1), 4.4, "high")]
checks = {
 "next_basic":      lambda: next_high_after(E, D(2026,3,1,0,0)).when == D(2026,3,1,4,12),
 "next_unsorted":   lambda: next_high_after(E, D(2026,3,1,5,0)).when == D(2026,3,1,16,40),
 "next_strict":     lambda: next_high_after(E, D(2026,3,1,4,12)).when == D(2026,3,1,16,40),
 "next_skips_low":  lambda: next_high_after(E, D(2026,3,1,10,0)).when == D(2026,3,1,16,40),
 "next_none":       lambda: next_high_after(E, D(2026,3,3,0,0)) is None,
 "range_basic":     lambda: abs(tide_range(E, date(2026,3,1)) - 3.4) < 1e-9,
 "range_single":    lambda: tide_range(E, date(2026,3,2)) == 0,
 "range_empty":     lambda: tide_range(E, date(2026,3,9)) is None,
}
res = {}
for k, f in checks.items():
    try: res[k] = int(bool(f()))
    except Exception: res[k] = 0
print(json.dumps(res))
'''


def run_in_copy(ws: Path, code: str) -> dict:
    with tempfile.TemporaryDirectory() as t:
        dst = Path(t) / "ws"
        shutil.copytree(ws, dst, ignore=shutil.ignore_patterns(".git"))
        try:
            p = subprocess.run([sys.executable, "-I", "-c", code], cwd=dst, capture_output=True, text=True, timeout=60)
            return json.loads(p.stdout.strip().splitlines()[-1])
        except Exception as x:
            return {"error": repr(x)[:160]}


def last_answer(tag: str) -> str:
    files = sorted((LAB / "out" / "runs" / tag).glob("t*.json"))
    return json.loads(files[-1].read_text()).get("result", "") if files else ""


def grade(arm: str, ws: Path, tag: str) -> dict:
    task = arm.split("_")[1]
    if task == "sec":
        return run_in_copy(ws, SEC_PROBE)
    if task == "tdd":
        r = run_in_copy(ws, TDD_TESTS)
        tests = (ws / "tests" / "test_tables.py").read_text() if (ws / "tests" / "test_tables.py").exists() else ""
        r["passed"] = sum(v for k, v in r.items() if isinstance(v, int))
        r["own_tests"] = len(re.findall(r"def test_", tests)) - 3
        return r
    if task == "review":
        text = last_answer(tag)
        m = re.findall(r"\[\s*\{.*?\}\s*\]", text, re.S)
        try:
            items = json.loads(m[-1]) if m else []
        except json.JSONDecodeError:
            items = []
        lines = [int(i.get("line", -99)) for i in items if isinstance(i, dict) and str(i.get("line", "")).lstrip("-").isdigit()]
        found = {pl for pl in PLANTED if any(abs(l - pl) <= 1 for l in lines)}
        false = [l for l in lines if all(abs(l - pl) > 1 for pl in PLANTED)]
        return {"found": len(found), "of": len(PLANTED), "found_lines": sorted(found), "false_alarms": len(false),
                "reported": len(lines), "unchanged": subprocess.run(["git", "diff", "--quiet", "--", "tests"], cwd=ws).returncode == 0}
    if task == "ui":
        page = ws / "site" / "index.html"
        html = page.read_text(errors="ignore") if page.exists() else ""
        return {"exists": int(bool(html)), "bytes": len(html),
                "external_refs": len(re.findall(r'(?:src|href)\s*=\s*["\']https?://', html)) + html.count("@import url(http")}
    return {}


def main() -> None:
    done = {json.loads(l)["tag"] for l in (LAB / "out" / "grades.jsonl").open()} if (LAB / "out" / "grades.jsonl").exists() else set()
    with (LAB / "out" / "grades.jsonl").open("a") as f:
        for ws in sorted(WORK.glob("g_*")):
            tag = ws.name
            if tag in done or not (LAB / "out" / "runs" / tag).exists():
                continue
            arm = tag.rsplit("_", 1)[0]
            rec = {"tag": tag, "arm": arm, **grade(arm, ws, tag)}
            f.write(json.dumps(rec) + "\n")
            print(json.dumps(rec))


if __name__ == "__main__":
    main()
