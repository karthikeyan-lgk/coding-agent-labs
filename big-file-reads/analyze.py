#!/usr/bin/env python3
"""Per-run and per-cell numbers from the lab's own OpenTelemetry file (out/telemetry.json), joined with the grades.

Tokens: the sum over every claude_code.api_request event of input + output + cache read + cache creation, grouped by
the lab.file / lab.arm / lab.run resource attributes (subagent requests carry the same attributes).
Tool output: the sum of tool_result_size_bytes over claude_code.tool_result events.
SparseRead: its own token log for the run (out/sro/<run>.jsonl), the ratio sro_usage would report.

Only events inside each run's own time window count (out/runs.jsonl ts + secs).

Usage: python3 -I analyze.py   (writes out/summary.json and prints the tables)
"""
import json
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOK = ("input_tokens", "output_tokens", "cache_read_tokens", "cache_creation_tokens")


def val(v):
    for k in ("stringValue", "intValue", "doubleValue", "boolValue"):
        if k in v:
            return v[k]


# A run's events must fall inside its own time window (a re-run after a failure shares the labels).
win = {}
for r in map(json.loads, open(HERE / "out/runs.jsonl")):
    win[f"{r['file']}_{r['arm']}{r['n']}"] = (r["ts"] - 5, r["ts"] + r["secs"] + 60)
runs = defaultdict(lambda: {"tokens": 0, "requests": 0, "by_type": defaultdict(int), "tool_bytes": 0, "tools": defaultdict(int)})
for line in open(HERE / "out/telemetry.json"):
    d = json.loads(line)
    for rl in d.get("resourceLogs", []):
        ra = {a["key"]: val(a["value"]) for a in rl["resource"]["attributes"]}
        if ra.get("lab") != "big_file_reads":
            continue
        tag = f"{ra['lab.file']}_{ra['lab.arm']}{ra['lab.run']}"
        for sl in rl.get("scopeLogs", []):
            for rec in sl.get("logRecords", []):
                t = int(rec.get("timeUnixNano") or rec.get("observedTimeUnixNano") or 0) / 1e9
                if tag in win and not (win[tag][0] <= t <= win[tag][1]):
                    continue
                at = {a["key"]: val(a["value"]) for a in rec.get("attributes", [])}
                ev = at.get("event.name")
                r = runs[tag]
                if ev == "api_request":
                    r["requests"] += 1
                    for k in TOK:
                        n = int(at.get(k) or 0); r["tokens"] += n; r["by_type"][k] += n
                elif ev == "tool_result":
                    r["tool_bytes"] += int(at.get("tool_result_size_bytes") or 0)
                    r["tools"][at.get("tool_name")] += 1

meta = {f"{r['file']}_{r['arm']}{r['n']}": r for r in map(json.loads, open(HERE / "out/runs.jsonl"))}
grades = json.loads((HERE / "out/grades.json").read_text()) if (HERE / "out/grades.json").exists() else {}
rows = {}
for tag in sorted(meta):
    o = runs.get(tag, {}); m = meta[tag]
    sro = None
    p = HERE / f"out/sro/{tag}.jsonl"
    if p.exists():
        recs = [json.loads(l) for l in open(p)]
        full = sum(x["full_tokens"] for x in recs); saved = sum(x["saved"] for x in recs)
        sro = {"ops": len(recs), "full_tokens": full, "sr_tokens": sum(x["sr_tokens"] for x in recs), "saved": saved,
               "ratio": round(saved / full, 4) if full else None, "count_mode": sorted({x["count_mode"] for x in recs})}
    rows[tag] = {"file": m["file"], "arm": m["arm"], "n": m["n"], "secs": m["secs"], "tool_calls": m["tool_calls"],
                 "tokens": o.get("tokens"), "requests": o.get("requests"), "tool_bytes": o.get("tool_bytes"),
                 "by_type": dict(o.get("by_type", {})), "tools": dict(o.get("tools", {})), "cost_usd": m["cost_usd"],
                 "score": grades.get(tag, {}).get("score", None if m["answers"] else 0.0), "sro": sro}
(HERE / "out/summary.json").write_text(json.dumps(rows, indent=1))

print(f"{'run':8s} {'tokens':>10s} {'req':>4s} {'tool KB':>8s} {'calls':>5s} {'secs':>6s} {'score':>5s}  sro_usage")
for t, r in rows.items():
    s = f"{r['sro']['ratio']:.1%}" if r["sro"] else ""
    print(f"{t:8s} {r['tokens'] or 0:>10,} {r['requests'] or 0:>4} {(r['tool_bytes'] or 0) / 1024:>8.1f} {r['tool_calls']:>5} "
          f"{r['secs']:>6} {r['score'] if r['score'] is not None else '-':>5}  {s}")
print("\ncell     runs  tokens (min-max)            secs (min-max)   scores")
cells = defaultdict(list)
for t, r in rows.items():
    cells[(r["file"], r["arm"])].append(r)
for (f, a), rs in sorted(cells.items()):
    tk = [r["tokens"] or 0 for r in rs]; sc = [r["secs"] for r in rs]
    print(f"{f}_{a:4s}  {len(rs):>3}  {min(tk):>10,} - {max(tk):>10,}   {min(sc):>6} - {max(sc):>6}   "
          f"{[r['score'] for r in rs]}")
