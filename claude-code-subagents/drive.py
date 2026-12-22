#!/usr/bin/env python3
"""One run: a fresh copy of the berthline repo, one arm, a fixed plan of turns.

Usage:
  python3 -I drive.py <arm> <run-no> --plan <small|chat>

Arms:
  main   the main session does all the work; the subagent tool is turned off (--disallowedTools Agent Task)
  sub    a project subagent "module-reader" (Read, Grep, Glob) on the main session's model (model: inherit)
  haiku  the same subagent with model: haiku
In sub and haiku the first prompt asks for the module-reader subagent. The follow-ups say nothing about it, so the
main session decides for itself whether to delegate again or read the files itself.

As in the Skills and Plugins labs: one headless `claude -p` per turn on one session, Opus 5.5 at high effort,
--strict-mcp-config, a throwaway workspace under ~/.cache/subagents_lab/runs (hence
--dangerously-skip-permissions), API keys removed. The runs use the Plugins lab's own Claude Code config
(CLAUDE_CONFIG_DIR=~/.cache/plugins_cost/config, signed in to the user's plan) with every plugin turned off, so
nothing in ~/.claude is loaded or changed. Subagent requests inherit the run's OTel settings and land in the same
export; Claude Code marks them with query_source.
"""
import argparse
import json
import os
import shutil
import subprocess
import time
import uuid
from pathlib import Path

LAB = Path(__file__).resolve().parent
WORK = Path.home() / ".cache" / "subagents_lab"
REPO = WORK / "repo"
CONFIG = Path.home() / ".cache" / "plugins_cost" / "config"
PLUGINS_OFF = {"enabledPlugins": {p: False for p in (
    "claude-hud@claude-hud", "superpowers@superpowers-dev", "security-guidance@claude-plugins-official",
    "pr-review-toolkit@claude-plugins-official", "frontend-design@claude-plugins-official")}}
MODEL, EFFORT = "claude-opus-5-5", "high"
OTLP = "http://127.0.0.1:28517"
ARMS = {"main": None, "sub": "inherit", "haiku": "haiku"}
DELEGATE = "Use the module-reader subagent for the reading. "

AGENT = """---
name: module-reader
description: Reads berthline source modules and reports the facts asked for. Use it for questions that need module files read.
tools: Read, Grep, Glob
model: {model}
---
You read the berthline modules named in the task (src/berthline/) and answer exactly what was asked, briefly.
Quote function names, numbers, rule IDs and status words exactly as they are in the code.
"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("arm", choices=ARMS)
    ap.add_argument("run", type=int)
    ap.add_argument("--plan", required=True, choices=["small", "chat"])
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--effort", default=EFFORT)
    a = ap.parse_args()

    tag = f"{a.plan}_{a.arm}_{a.run}"
    ws = WORK / "runs" / tag
    if ws.exists():
        raise SystemExit(f"{ws} exists; delete it to re-run")
    shutil.copytree(REPO, ws)
    if ARMS[a.arm]:
        (ws / ".claude" / "agents").mkdir(parents=True)
        (ws / ".claude" / "agents" / "module-reader.md").write_text(AGENT.format(model=ARMS[a.arm]))
    subprocess.run("git init -q && git add -A && git -c user.name=lab -c user.email=lab@localhost commit -qm start",
                   shell=True, cwd=ws, check=True)

    steps = [l.strip() for l in (LAB / "prompts" / f"{a.plan}.txt").read_text().splitlines()
             if l.strip() and not l.startswith("#")]
    out = LAB / "out" / "runs" / tag
    out.mkdir(parents=True, exist_ok=True)
    debug = LAB / "out" / "debug"
    debug.mkdir(exist_ok=True)
    sid = str(uuid.uuid4())
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}
    env.update({"CLAUDE_CODE_ENABLE_TELEMETRY": "1", "OTEL_METRICS_EXPORTER": "otlp", "OTEL_LOGS_EXPORTER": "otlp",
                "OTEL_EXPORTER_OTLP_PROTOCOL": "grpc", "OTEL_EXPORTER_OTLP_ENDPOINT": OTLP,
                "OTEL_METRIC_EXPORT_INTERVAL": "5000", "OTEL_LOGS_EXPORT_INTERVAL": "2000",
                "CLAUDE_CONFIG_DIR": str(CONFIG)})
    log = LAB / "out" / "turns.jsonl"
    for i, step in enumerate(steps, 1):
        prompt = (DELEGATE + step) if (i == 1 and ARMS[a.arm]) else step
        env["OTEL_RESOURCE_ATTRIBUTES"] = (f"lab=subagents,lab.plan={a.plan},lab.arm={a.arm},lab.run={a.run},"
                                           f"lab.turn={i},lab.model={a.model}")
        cmd = ["claude", "-p", prompt, "--output-format", "json", "--model", a.model, "--effort", a.effort,
               "--settings", json.dumps(PLUGINS_OFF), "--strict-mcp-config", "--dangerously-skip-permissions",
               "--debug-file", str(debug / f"{tag}_t{i:02}.log")]
        if not ARMS[a.arm]:
            cmd += ["--disallowedTools", "Agent", "Task"]
        cmd += ["--session-id", sid] if i == 1 else ["--resume", sid]
        t0 = time.time()
        p = subprocess.run(cmd, cwd=ws, env=env, capture_output=True, text=True, timeout=1800)
        (out / f"t{i:02}.json").write_text(p.stdout)
        try:
            r = json.loads(p.stdout)
        except json.JSONDecodeError:
            r = {}
        u = r.get("usage", {})
        rec = {"plan": a.plan, "arm": a.arm, "run": a.run, "turn": i, "sid": sid, "prompt": step,
               "rc": p.returncode, "secs": round(time.time() - t0, 1), "num_turns": r.get("num_turns"),
               "input": u.get("input_tokens"), "cache_read": u.get("cache_read_input_tokens"),
               "cache_write": u.get("cache_creation_input_tokens"), "output": u.get("output_tokens"),
               "cost_usd": r.get("total_cost_usd"), "model_usage": r.get("modelUsage"),
               "is_error": r.get("is_error"), "answer": r.get("result")}
        with log.open("a") as f:
            f.write(json.dumps(rec) + "\n")
        print(f"[{tag}] t{i} rc={p.returncode} {rec['secs']}s calls={rec['num_turns']} in={rec['input']} "
              f"cr={rec['cache_read']} cw={rec['cache_write']} out={rec['output']} ${rec['cost_usd']} :: {step[:40]}",
              flush=True)
        if p.returncode != 0 or r.get("is_error"):
            (out / f"t{i:02}.err").write_text(p.stderr)
            raise SystemExit(f"turn {i} failed")
    proj = CONFIG / "projects" / "".join(c if c.isalnum() else "-" for c in str(ws))
    for t in proj.glob("*.jsonl"):
        shutil.copy(t, out / f"transcript__{t.name}")
    for t in proj.glob("*/subagents/*.jsonl"):
        shutil.copy(t, out / f"subagent__{t.name}")
    print(f"[{tag}] done", flush=True)


if __name__ == "__main__":
    main()
