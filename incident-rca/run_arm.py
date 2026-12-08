#!/usr/bin/env python3
"""One fresh headless Claude Code session on the incident folder. Same prompt in every arm.

Usage: run_arm.py <arm: N|S|H|L> <run number> [--model sonnet] [--work ~/.cache/incident_rca]

Arms:
  N  native Claude Code: Read, Grep, Glob and read-only shell tools, no plugins, no MCP servers.
  S  SparseRead v0.1.4 in auto mode (its MCP server + its Read/Bash hooks), otherwise the same as N.
  H  control: the same as N, but the folder holds a script-cut slice (13:50-14:20, checkout and inventory only).
  L  the same as N, but without change_log.txt: logs and traces only.

Each run gets its own copy of the folder OUTSIDE the video repo, so no CLAUDE.md, project settings or hooks from
anywhere else load (--setting-sources project reads only the run folder's own .claude/settings.json, which only
the S arm has). Telemetry goes to the lab Collector with lab.arm and lab.run as resource attributes.
Saved: out/runs.jsonl (Claude Code's own result: tokens, cost, turns, time), out/transcripts/<arm><n>.jsonl
(every tool call, for the decoy count) and out/postmortems/<arm><n>.md (for blind grading).
"""
import argparse, json, os, shutil, subprocess, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRO = Path.home() / ".sparseread/claude/bin/python"
SHELL = ["grep", "rg", "awk", "sed", "head", "tail", "wc", "sort", "uniq", "cut", "jq", "cat", "ls", "zcat", "tr", "python3"]

ap = argparse.ArgumentParser()
ap.add_argument("arm", choices=["N", "S", "H", "L"]); ap.add_argument("n", type=int)
ap.add_argument("--model", default="sonnet"); ap.add_argument("--work", default=str(Path.home() / ".cache/incident_rca"))
a = ap.parse_args()
work = Path(a.work); run = work / "runs" / f"{a.arm}{a.n}"
src = work / ("case_slice" if a.arm == "H" else "case_full")
if run.exists():
    raise SystemExit(f"{run} exists; delete it to re-run")
shutil.copytree(src, run)
if a.arm == "L":
    (run / "change_log.txt").unlink()

tools = ["Read", "Grep", "Glob", "Write", "Edit"] + [f"Bash({c}:*)" for c in SHELL]
extra = []
if a.arm == "S":
    (run / ".claude").mkdir()
    hook = {"type": "command", "command": str(SRO), "args": ["-m", "sparseread_claude.hook", "--single", "--workspace", str(run), "--mode", "auto"]}
    (run / ".claude/settings.json").write_text(json.dumps({"hooks": {
        "PreToolUse": [{"matcher": "Read|Bash", "hooks": [hook]}], "PostToolUse": [{"matcher": "Read|Bash", "hooks": [hook]}]}}, indent=1))
    (run / "sro_mcp.json").write_text(json.dumps({"mcpServers": {"sparseread": {
        "command": str(SRO), "args": ["-m", "sparseread_claude.claude_mcp", "--workspace", str(run), "--mode", "auto"], "env": {"SRO_ENABLED": "1"}}}}))
    extra = ["--mcp-config", str(run / "sro_mcp.json")]
    tools += ["mcp__sparseread__sro_preview", "mcp__sparseread__sro_read", "mcp__sparseread__sro_raw", "mcp__sparseread__sro_usage"]

env = dict(os.environ)
env.update(CLAUDE_CODE_ENABLE_TELEMETRY="1", OTEL_METRICS_EXPORTER="otlp", OTEL_LOGS_EXPORTER="otlp", OTEL_EXPORTER_OTLP_PROTOCOL="grpc",
           OTEL_EXPORTER_OTLP_ENDPOINT="http://127.0.0.1:24317", OTEL_METRIC_EXPORT_INTERVAL="5000", OTEL_LOGS_EXPORT_INTERVAL="2000",
           OTEL_LOG_TOOL_DETAILS="1", OTEL_RESOURCE_ATTRIBUTES=f"lab=incident_rca,lab.arm={a.arm},lab.run={a.n}")
prompt = (HERE / "prompt.txt").read_text().strip()
cmd = ["claude", "-p", prompt, "--model", a.model, "--output-format", "stream-json", "--verbose",
       "--setting-sources", "project", "--strict-mcp-config", *extra,
       "--allowedTools", ",".join(tools), "--disallowedTools", "WebFetch,WebSearch,Task,NotebookEdit"]
(HERE / "out/transcripts").mkdir(parents=True, exist_ok=True); (HERE / "out/postmortems").mkdir(exist_ok=True)
t0 = time.time()
r = subprocess.run(cmd, cwd=run, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=1500)
secs = round(time.time() - t0, 1)
(HERE / f"out/transcripts/{a.arm}{a.n}.jsonl").write_text(r.stdout)
events = [json.loads(l) for l in r.stdout.splitlines() if l.startswith("{")]
res = next((e for e in reversed(events) if e.get("type") == "result"), {})
calls = []
for e in events:
    if e.get("type") == "assistant":
        for c in e["message"].get("content", []):
            if c.get("type") == "tool_use":
                calls.append({"tool": c["name"], "input": json.dumps(c["input"])[:300]})
pm = run / "postmortem.md"
if pm.exists():
    shutil.copy(pm, HERE / f"out/postmortems/{a.arm}{a.n}.md")
u = res.get("usage", {})
rec = {"ts": t0, "arm": a.arm, "n": a.n, "model": a.model, "secs": secs, "turns": res.get("num_turns"), "cost_usd": res.get("total_cost_usd"),
       "is_error": res.get("is_error"), "usage": u, "model_usage": res.get("modelUsage"), "tool_calls": len(calls),
       "calls": calls, "postmortem": pm.exists(), "answer": (res.get("result") or "")[:2000], "stderr": r.stderr[-500:]}
with open(HERE / "out/runs.jsonl", "a") as f:
    f.write(json.dumps(rec) + "\n")
print(a.arm, a.n, "secs", secs, "turns", rec["turns"], "calls", len(calls), "cost", rec["cost_usd"], "in", u.get("input_tokens"),
      "cr", u.get("cache_read_input_tokens"), "cw", u.get("cache_creation_input_tokens"), "out", u.get("output_tokens"), "postmortem", pm.exists())
if rec["is_error"] or not res:
    print("STOP: the run failed (often the usage limit)"); raise SystemExit(3)
