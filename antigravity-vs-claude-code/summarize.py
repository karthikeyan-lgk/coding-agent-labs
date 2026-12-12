"""Summarise the 18 runs into out/summary/runs.md and runs.csv (no session or account IDs).

Tokens per run = input + cache read + cache creation + output, from each tool's JSON result.
Model calls are counted from telemetry: agy `chat` spans, Claude Code `api_request` log events.
    python3 summarize.py
"""
import csv, json, statistics as st, subprocess
from collections import Counter
from pathlib import Path

LAB = Path(__file__).resolve().parent
OUT = LAB / "out"
runs = OUT / "runs"

def jl(p):
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()]

grades = {g["run_id"]: g for g in jl(OUT / "grades.jsonl")}
timing = {t["run_id"]: t for t in jl(runs / "timing.jsonl")}

def attrs(resource):
    return {a["key"]: next(iter(a["value"].values()), None) for a in resource.get("attributes", [])}

calls = Counter()
for line in (OUT / "telemetry.json").read_text().splitlines():
    if not line.strip():
        continue
    d = json.loads(line)
    for rs in d.get("resourceSpans", []):
        rid = attrs(rs["resource"]).get("run.id")
        for ss in rs.get("scopeSpans", []):
            calls[rid] += sum(1 for s in ss.get("spans", []) if s["name"].startswith("chat "))
    for rl in d.get("resourceLogs", []):
        rid = attrs(rl["resource"]).get("run.id")
        for sl in rl.get("scopeLogs", []):
            for r in sl.get("logRecords", []):
                if attrs(r).get("event.name") == "api_request":
                    calls[rid] += 1

rows = []
for task in ("t1", "t2", "t3"):
    for tool in ("cc", "agy"):
        for rep in (1, 2, 3):
            rid = f"{task}_{tool}_{rep}"
            f = runs / f"{rid}.json"
            if not f.exists() or rid not in grades:
                continue
            try:
                j = json.loads(f.read_text())
            except json.JSONDecodeError:
                j = {}
            u = j.get("usage", {})
            if tool == "cc":
                parts = (u.get("input_tokens", 0), u.get("cache_read_input_tokens", 0),
                         u.get("cache_creation_input_tokens", 0), u.get("output_tokens", 0))
                cost = j.get("total_cost_usd")
            else:
                parts = (u.get("input_tokens", 0), u.get("cache_read_tokens", 0), 0, u.get("output_tokens", 0))
                cost = None
            ws = Path.home() / "avc_runs" / rid
            diff = subprocess.run(["git", "-C", str(ws), "status", "--porcelain"], capture_output=True, text=True).stdout
            g = grades[rid]
            rows.append(dict(run=rid, task=task, tool=tool, rep=rep, wall_s=timing.get(rid, {}).get("wall_s"),
                             model_calls=calls.get(rid, 0), input=parts[0], cache_read=parts[1],
                             cache_creation=parts[2], output=parts[3], tokens=sum(parts),
                             cost_usd=round(cost, 4) if cost is not None else "",
                             hidden=f'{g["hidden"]["passed"]}/{g["hidden"]["total"]}',
                             visible=f'{g["visible"]["passed"]}/{g["visible"]["total"]}',
                             files_changed=sum(1 for l in diff.splitlines() if "__pycache__" not in l and ".pytest_cache" not in l), status=j.get("subtype") or j.get("status", "?")))

(OUT / "summary").mkdir(exist_ok=True)
with open(OUT / "summary" / "runs.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]))
    w.writeheader(); w.writerows(rows)

md = ["# Antigravity vs Claude Code: 18 runs", "",
      "Tokens = input + cache read + cache creation + output (each tool's JSON result; equals the telemetry sums).",
      "Cost is Claude Code's own estimate; Antigravity reports none.",
      "Files changed counts git status lines, so a staged rename counts differently from a moved folder; compare it within T1/T2 only.", "",
      "| run | wall s | model calls | input | cache read | cache create | output | tokens | cost $ | hidden | visible | files changed |",
      "|---|---|---|---|---|---|---|---|---|---|---|---|"]
for r in rows:
    md.append(f'| {r["run"]} | {r["wall_s"]} | {r["model_calls"]} | {r["input"]:,} | {r["cache_read"]:,} | '
              f'{r["cache_creation"]:,} | {r["output"]:,} | {r["tokens"]:,} | {r["cost_usd"]} | {r["hidden"]} | '
              f'{r["visible"]} | {r["files_changed"]} |')
md += ["", "## Medians per task", "", "| task | tool | wall s | tokens | model calls | hidden passed (all reps) |", "|---|---|---|---|---|---|"]
for task in ("t1", "t2", "t3"):
    for tool in ("cc", "agy"):
        rs = [r for r in rows if r["task"] == task and r["tool"] == tool]
        if not rs:
            continue
        hp = sum(int(r["hidden"].split("/")[0]) for r in rs); ht = sum(int(r["hidden"].split("/")[1]) for r in rs)
        md.append(f'| {task} | {tool} | {st.median(r["wall_s"] for r in rs)} | {int(st.median(r["tokens"] for r in rs)):,} | '
                  f'{st.median(r["model_calls"] for r in rs)} | {hp}/{ht} |')
(OUT / "summary" / "runs.md").write_text("\n".join(md) + "\n")
print("\n".join(md))
