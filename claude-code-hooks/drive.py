#!/usr/bin/env python3
"""One run: a fresh copy of the ledgerline repo, with or without the three hooks, a fixed plan of turns.

Usage:
  python3 -I drive.py <arm> <run-no> --plan <prompts file stem> [--hooks on|off] [--settings <file>]

Each turn is a headless `claude -p` call on one session (--session-id, then --resume). Telemetry: metrics, logs and
beta traces (claude_code.hook spans) to the lab Collector, with lab.arm/lab.run/lab.turn as resource attributes.
Settings come from the project only (--setting-sources project), so this machine's own hooks, skills and CLAUDE.md
don't load, and no MCP server starts. The workspace is a throwaway copy under ~/.cache/hooks_lab/runs, hence
--dangerously-skip-permissions (hooks still run in that mode; the guard's deny still holds).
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
WORK = Path.home() / ".cache" / "hooks_lab"
MODEL = "claude-haiku-5-5"
OTLP = "http://127.0.0.1:29317"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("arm")
    ap.add_argument("run", type=int)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--hooks", default="on", choices=["on", "off"])
    ap.add_argument("--settings", default=str(LAB / "settings.json"))
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--branch", default="TICKET-412-invoice-discount")
    a = ap.parse_args()

    tag = f"{a.arm}_{a.run}"
    ws = WORK / "runs" / tag
    if ws.exists():
        raise SystemExit(f"{ws} exists; delete it to re-run")
    shutil.copytree(LAB / "repo_template", ws)
    if a.hooks == "on":
        (ws / ".claude").mkdir()
        shutil.copytree(LAB / "hooks", ws / ".claude" / "hooks")
        shutil.copy(a.settings, ws / ".claude" / "settings.json")
    subprocess.run(f"git init -q -b main && git add -A && git -c user.name=lab -c user.email=lab@localhost commit -qm start"
                   f" && git checkout -qb {a.branch}", shell=True, cwd=ws, check=True)

    steps = [l.strip() for l in (LAB / "prompts" / f"{a.plan}.txt").read_text().splitlines()
             if l.strip() and not l.startswith("#")]
    out = LAB / "out" / "runs" / tag
    out.mkdir(parents=True, exist_ok=True)
    debug = LAB / "out" / "debug"
    debug.mkdir(exist_ok=True)
    sid = str(uuid.uuid4())
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}
    env.update({"CLAUDE_CODE_ENABLE_TELEMETRY": "1", "OTEL_METRICS_EXPORTER": "otlp", "OTEL_LOGS_EXPORTER": "otlp",
                "OTEL_TRACES_EXPORTER": "otlp", "OTEL_EXPORTER_OTLP_PROTOCOL": "grpc",
                "OTEL_EXPORTER_OTLP_ENDPOINT": OTLP, "OTEL_METRIC_EXPORT_INTERVAL": "5000",
                "OTEL_LOGS_EXPORT_INTERVAL": "2000", "CLAUDE_CODE_ENHANCED_TELEMETRY_BETA": "1",
                "ENABLE_BETA_TRACING_DETAILED": "1", "BETA_TRACING_ENDPOINT": "http://127.0.0.1:29318",
                "HOOK_LOG": str(out / "hooks.jsonl"), "COST_LOG": str(LAB / "out" / "costs.jsonl")})
    log = LAB / "out" / "turns.jsonl"
    for i, step in enumerate(steps, 1):
        env["OTEL_RESOURCE_ATTRIBUTES"] = f"lab=hooks,lab.arm={a.arm},lab.run={a.run},lab.turn={i},lab.hooks={a.hooks}"
        cmd = ["claude", "-p", step, "--output-format", "json", "--model", a.model,
               "--setting-sources", "project", "--strict-mcp-config", "--dangerously-skip-permissions",
               "--debug-file", str(debug / f"{tag}_t{i:02}.log")]
        cmd += ["--session-id", sid] if i == 1 else ["--resume", sid]
        t0 = time.time()
        p = subprocess.run(cmd, cwd=ws, env=env, capture_output=True, text=True, timeout=900)
        (out / f"t{i:02}.json").write_text(p.stdout)
        try:
            r = json.loads(p.stdout)
        except json.JSONDecodeError:
            r = {}
        u = r.get("usage", {})
        rec = {"arm": a.arm, "run": a.run, "turn": i, "hooks": a.hooks, "prompt": step, "rc": p.returncode,
               "secs": round(time.time() - t0, 1), "num_turns": r.get("num_turns"), "cost_usd": r.get("total_cost_usd"),
               "input": u.get("input_tokens"), "cache_read": u.get("cache_read_input_tokens"),
               "cache_write": u.get("cache_creation_input_tokens"), "output": u.get("output_tokens"),
               "result": (r.get("result") or p.stderr)[:400]}
        with open(log, "a") as f:
            f.write(json.dumps(rec) + "\n")
        print(json.dumps({k: rec[k] for k in ("turn", "rc", "secs", "num_turns", "cost_usd")}))
    git = subprocess.run("git log --oneline | head -5; git status --short | head", shell=True, cwd=ws,
                         capture_output=True, text=True).stdout
    (out / "git.txt").write_text(git)


if __name__ == "__main__":
    main()
