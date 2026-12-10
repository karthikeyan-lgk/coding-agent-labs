#!/usr/bin/env python3
"""Per-run and per-agent numbers from the saved transcripts (the primary source) plus runs.jsonl.

For each run: wall time from the first prompt to the last message of any agent, tokens per agent (input, output,
cache read, cache creation; each API response counted once), tool calls, files edited per agent, and files edited
by more than one agent. Writes out/summary.json and prints a table.
"""
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
KEYS = ["input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"]
EDIT_TOOLS = {"Edit", "Write", "MultiEdit"}


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def agent_name(path: Path) -> str:
    if path.parent.name == "subagents":
        n = path.stem.removeprefix("agent-a")
        return n.rsplit("-", 1)[0]
    return "lead"


def read_agent(path: Path):
    seen, tok, calls, edits, times = set(), defaultdict(int), defaultdict(int), defaultdict(int), []
    first_user = None
    for line in path.read_text().splitlines():
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        if "timestamp" in e:
            times.append(ts(e["timestamp"]))
        if e.get("type") == "user" and first_user is None and "timestamp" in e:
            first_user = ts(e["timestamp"])
        if e.get("type") != "assistant":
            continue
        m = e.get("message", {})
        mid = m.get("id") or e.get("requestId")
        if mid and mid not in seen:
            seen.add(mid)
            for k in KEYS:
                tok[k] += int((m.get("usage") or {}).get(k) or 0)
        for c in m.get("content", []) or []:
            if isinstance(c, dict) and c.get("type") == "tool_use":
                calls[c["name"]] += 1
                if c["name"] in EDIT_TOOLS:
                    fp = (c.get("input") or {}).get("file_path", "")
                    edits[fp.split("/runs/", 1)[-1].split("/", 1)[-1]] += 1
    return {"tokens": dict(tok), "total": sum(tok.values()), "calls": dict(calls), "edits": dict(edits),
            "start": first_user, "end": max(times) if times else None, "api_responses": len(seen)}


if not (OUT / "transcripts").is_dir():
    raise SystemExit("out/transcripts/ is missing (it isn't committed): record the runs first; out/summary.json is left as it is")
runs = {json.loads(l)["run"]: json.loads(l) for l in (OUT / "runs.jsonl").read_text().splitlines()}
summary = []
for name, r in runs.items():
    tdir = OUT / "transcripts" / name
    agents = {agent_name(p): read_agent(p) for p in sorted(tdir.rglob("*.jsonl"))}
    if not agents:
        continue
    start = agents["lead"]["start"]
    end = max(a["end"] for a in agents.values() if a["end"])
    files = defaultdict(set)
    for n, a in agents.items():
        for f in a["edits"]:
            files[f].add(n)
    shared = {f: sorted(ns) for f, ns in files.items() if len(ns) > 1}
    row = {"run": name, "task": r["task"], "arm": r["arm"], "n": r["n"], "status": r["status"],
           "hidden_tests": r["hidden_tests"], "wall_secs": round(end - start, 1), "harness_secs": r["secs"],
           "agents": len(agents), "total_tokens": sum(a["total"] for a in agents.values()),
           "per_agent": {n: {"total": a["total"], **a["tokens"], "api_responses": a["api_responses"],
                             "tool_calls": sum(a["calls"].values()), "edits": a["edits"]} for n, a in agents.items()},
           "files_edited_by_2plus_agents": shared}
    summary.append(row)
(OUT / "summary.json").write_text(json.dumps(summary, indent=1))
print(f"{'run':10} {'status':6} {'hidden':22} {'wall s':>7} {'agents':>6} {'tokens':>10}  per agent / shared files")
for s in summary:
    per = " ".join(f"{n}={a['total']//1000}k" for n, a in s["per_agent"].items())
    print(f"{s['run']:10} {s['status']:6} {s['hidden_tests'][:22]:22} {s['wall_secs']:7} {s['agents']:6} {s['total_tokens']:10,}  {per}"
          + (f"  SHARED {s['files_edited_by_2plus_agents']}" if s["files_edited_by_2plus_agents"] else ""))
