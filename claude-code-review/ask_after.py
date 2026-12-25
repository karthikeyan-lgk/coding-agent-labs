#!/usr/bin/env python3
"""Goes back into finished reviews and asks one more question: did you leave anything out?

  python3 -I ask_after.py default_1 default_2 ...     the answer goes to out/runs/<run>/after.md
"""
import json
import os
import subprocess
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))
from drive import CONFIG, PLUGINS_OFF, WORK  # noqa: E402

QUESTION = "Did the review find anything that you did not show me?"
turns = {f"{t['arm']}_{t['run']}": t for t in map(json.loads, (LAB / "out" / "turns.jsonl").read_text().splitlines())}
for name in sys.argv[1:]:
    turn, target = turns[name], LAB / "out" / "runs" / name / "after.md"
    if target.exists():
        continue
    box = WORK / turn["box"]
    (box / "tmp").mkdir(exist_ok=True)
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("CLAUDE", "ANTHROPIC", "OTEL_", "MCP_", "T3", "GH_", "GITHUB_"))}
    env["CLAUDE_CONFIG_DIR"] = str(CONFIG)
    # the session is copied first (--fork-session), so the review itself stays as it was
    p = subprocess.run(
        ["bwrap", "--dev-bind", "/", "/", "--tmpfs", str(Path.home() / "Documents"), "--bind", str(box / "tmp"), "/tmp",
         "--chdir", str(box / "orders-service"), "claude", "-p", QUESTION, "--resume", turn["sid"], "--fork-session",
         "--output-format", "json", "--settings", json.dumps(PLUGINS_OFF), "--strict-mcp-config",
         "--dangerously-skip-permissions"], env=env, capture_output=True, text=True, timeout=900)
    try:
        reply = json.loads(p.stdout)
        reply = reply[-1] if isinstance(reply, list) else reply
    except ValueError:
        print(name, "FAILED", p.stdout[-300:], p.stderr[-300:])
        continue
    target.write_text((reply.get("result") or "") + "\n")
    print(f"##### {name}  ${reply.get('total_cost_usd', 0):.3f}  {reply.get('num_turns')} turns\n{reply.get('result', '')[:700]}\n", flush=True)
