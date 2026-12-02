#!/usr/bin/env python3
"""One line of runs.jsonl from a run's stream-json: Claude Code's own usage report, tool calls, files read, test runs."""
import json, subprocess, sys
from collections import Counter
from pathlib import Path
d, job, run, secs, code = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
res, tools, reads, bash = {}, Counter(), set(), []
for line in open(d / "session.jsonl"):
    try: m = json.loads(line)
    except ValueError: continue
    if m.get("type") == "result": res = m
    if m.get("type") == "assistant":
        for c in m["message"].get("content", []):
            if c.get("type") == "tool_use":
                tools[c["name"]] += 1
                if c["name"] == "Read": reads.add(c["input"].get("file_path", ""))
                if c["name"] == "Bash": bash.append(c["input"].get("command", "")[:200])
u = res.get("usage", {})
score = json.loads(subprocess.check_output([sys.executable, str(Path(__file__).parent / "score.py"), job, str(d / "django")]))
print(json.dumps({"job": job, "run": run, "secs": secs, "exit": code, "model_usage": list(res.get("modelUsage", {}).keys()),
    "turns": res.get("num_turns"), "input": u.get("input_tokens"), "cache_read": u.get("cache_read_input_tokens"),
    "cache_write": u.get("cache_creation_input_tokens"), "output": u.get("output_tokens"), "cost_usd": res.get("total_cost_usd"),
    "tools": dict(tools), "files_read": len(reads), "test_runs": sum("runtests" in b or "pytest" in b or "unittest" in b for b in bash),
    "bash": bash, **score}))
