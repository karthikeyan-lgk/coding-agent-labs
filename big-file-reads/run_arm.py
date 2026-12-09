#!/usr/bin/env python3
"""One fresh headless Claude Code session: one file, its three questions, one way of asking.

Usage: run_arm.py <file: pdf|csv> <arm: A|B|C|D> <run number> [--model sonnet] [--work ~/.cache/big_file_reads]

Arms (the prompt is the only difference, except D, which also has the plugin installed):
  A  just ask: prompts/<file>.txt
  B  the same, plus prompts/arm_B.txt ("Search the file for the parts you need before you read anything.")
  C  the same, plus prompts/arm_C.txt ("Use a subagent to find the answers and report back.")
  D  the prompt of A, with SparseRead v0.1.4 in auto mode (its MCP server + its Read/Bash hooks). The treatment.

Same tools in every arm: Read, Grep, Glob, Write, Edit, the subagent tool, and a fixed list of read-only shell
commands. pdftotext is NOT on the list, and the system python3 has no PDF library, so the PDF can only be reached
through Claude Code's Read tool (or SparseRead in arm D). Each run gets its own copy of the folder OUTSIDE the
video repo (--setting-sources project, --strict-mcp-config), so nothing else loads. Telemetry goes to the lab
Collector with lab.file, lab.arm and lab.run as resource attributes (subagent requests carry them too).
Saved: out/runs.jsonl, out/transcripts/<file>_<arm><n>.jsonl, out/answers/<file>_<arm><n>.md, and for D the
SparseRead token-log lines written during the run (out/sro/<file>_D<n>.jsonl).
"""
import argparse, json, os, shutil, subprocess, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRO = Path.home() / ".sparseread/claude/bin/python"
SRO_LOG = Path.home() / ".claude/sro_token_log.jsonl"
SHELL = ["grep", "rg", "awk", "sed", "head", "tail", "wc", "sort", "uniq", "cut", "cat", "ls", "tr", "python3", "file"]

ap = argparse.ArgumentParser()
ap.add_argument("file", choices=["pdf", "csv"]); ap.add_argument("arm", choices=["A", "B", "C", "D"])
ap.add_argument("n", type=int); ap.add_argument("--model", default="sonnet")
ap.add_argument("--work", default=str(Path.home() / ".cache/big_file_reads"))
a = ap.parse_args()
tag = f"{a.file}_{a.arm}{a.n}"
work = Path(a.work); run = work / "runs" / tag
if run.exists():
    raise SystemExit(f"{run} exists; delete it to re-run")
shutil.copytree(work / f"{a.file}_case", run)

prompt = (HERE / f"prompts/{a.file}.txt").read_text().strip()
if a.arm in "BC":
    prompt += "\n\n" + (HERE / f"prompts/arm_{a.arm}.txt").read_text().strip()

tools = ["Read", "Grep", "Glob", "Write", "Edit", "Agent", "Task"] + [f"Bash({c}:*)" for c in SHELL]
extra = []
if a.arm == "D":
    (run / ".claude").mkdir()
    hook = {"type": "command", "command": str(SRO), "args": ["-m", "sparseread_claude.hook", "--single", "--workspace", str(run), "--mode", "auto"]}
    (run / ".claude/settings.json").write_text(json.dumps({"hooks": {
        "PreToolUse": [{"matcher": "Read|Bash", "hooks": [hook]}], "PostToolUse": [{"matcher": "Read|Bash", "hooks": [hook]}]}}, indent=1))
    mcp = work / "mcp" / f"{tag}.json"; mcp.parent.mkdir(exist_ok=True)   # outside the run folder, so the agent never sees it
    mcp.write_text(json.dumps({"mcpServers": {"sparseread": {
        "command": str(SRO), "args": ["-m", "sparseread_claude.claude_mcp", "--workspace", str(run), "--mode", "auto"], "env": {"SRO_ENABLED": "1"}}}}))
    extra = ["--mcp-config", str(mcp)]
    tools += ["mcp__sparseread__sro_preview", "mcp__sparseread__sro_read", "mcp__sparseread__sro_raw", "mcp__sparseread__sro_usage",
              "mcp__sparseread__sro_card"]

env = dict(os.environ)
for k in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"):
    env.pop(k, None)   # subscription login; also keeps SparseRead's tracker in its documented estimate mode
env.update(CLAUDE_CODE_ENABLE_TELEMETRY="1", OTEL_METRICS_EXPORTER="otlp", OTEL_LOGS_EXPORTER="otlp", OTEL_EXPORTER_OTLP_PROTOCOL="grpc",
           OTEL_EXPORTER_OTLP_ENDPOINT="http://127.0.0.1:25317", OTEL_METRIC_EXPORT_INTERVAL="5000", OTEL_LOGS_EXPORT_INTERVAL="2000",
           OTEL_LOG_TOOL_DETAILS="1", OTEL_RESOURCE_ATTRIBUTES=f"lab=big_file_reads,lab.file={a.file},lab.arm={a.arm},lab.run={a.n}")
cmd = ["claude", "-p", prompt, "--model", a.model, "--output-format", "stream-json", "--verbose",
       "--setting-sources", "project", "--strict-mcp-config", *extra,
       "--allowedTools", ",".join(tools), "--disallowedTools", "WebFetch,WebSearch,NotebookEdit"]
for d in ("transcripts", "answers", "sro"):
    (HERE / "out" / d).mkdir(parents=True, exist_ok=True)
sro_before = SRO_LOG.stat().st_size if SRO_LOG.exists() else 0
t0 = time.time()
r = subprocess.run(cmd, cwd=run, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=1500)
secs = round(time.time() - t0, 1)
(HERE / f"out/transcripts/{tag}.jsonl").write_text(r.stdout)
if SRO_LOG.exists() and SRO_LOG.stat().st_size > sro_before:
    with open(SRO_LOG) as f:
        f.seek(sro_before); (HERE / f"out/sro/{tag}.jsonl").write_text(f.read())
events = [json.loads(l) for l in r.stdout.splitlines() if l.startswith("{")]
res = next((e for e in reversed(events) if e.get("type") == "result"), {})
calls = []
for e in events:
    if e.get("type") == "assistant":
        for c in e["message"].get("content", []):
            if c.get("type") == "tool_use":
                calls.append({"tool": c["name"], "sub": bool(e.get("parent_tool_use_id")), "input": json.dumps(c["input"])[:300]})
ans = run / "answers.md"
if ans.exists():
    shutil.copy(ans, HERE / f"out/answers/{tag}.md")
u = res.get("usage", {})
rec = {"ts": t0, "file": a.file, "arm": a.arm, "n": a.n, "model": a.model, "secs": secs, "turns": res.get("num_turns"),
       "cost_usd": res.get("total_cost_usd"), "is_error": res.get("is_error"), "usage": u, "model_usage": res.get("modelUsage"),
       "tool_calls": len(calls), "calls": calls, "answers": ans.exists(), "result": (res.get("result") or "")[:2000],
       "stderr": r.stderr[-500:]}
with open(HERE / "out/runs.jsonl", "a") as f:
    f.write(json.dumps(rec) + "\n")
tot = sum((m.get("inputTokens", 0) + m.get("outputTokens", 0) + m.get("cacheReadInputTokens", 0) + m.get("cacheCreationInputTokens", 0))
          for m in (res.get("modelUsage") or {}).values())
print(tag, "secs", secs, "turns", rec["turns"], "calls", len(calls), "tools", sorted({c["tool"] for c in calls}),
      "tokens", tot, "cost", rec["cost_usd"], "answers", ans.exists())
if rec["is_error"] or not res:
    print("STOP: the run failed (often the usage limit)"); raise SystemExit(3)
