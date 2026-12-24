#!/usr/bin/env python3
"""One run: one task on the sandbox repo, one arm, one headless `claude -p` turn.

Usage:
  GH_TOKEN=$(gh auth token --user karthikeyan-lgk) python3 -I drive.py <arm> <task> <run-no>

Arms:
  cli    no MCP server; `gh` is installed and signed in (GH_TOKEN in the environment)
  mcp    GitHub's remote MCP server (api.githubcopilot.com/mcp/, default toolsets), tool search on (Claude Code's default)
  mcp_ts_off  the same server with ENABLE_TOOL_SEARCH=false, so every tool definition loads up front
In the MCP arms `gh`, `curl` and WebFetch are denied and gh has no login, so GitHub is reached only through MCP.
Tasks: prompts/<lookup|multi|bulk>.txt. The prompt never says which tool to use.

Same harness as the Plugins and Subagents labs: Opus 5.5 at high effort, the Plugins lab's own Claude Code config
(CLAUDE_CONFIG_DIR=~/.cache/plugins_cost/config, signed in to the user's plan) with every plugin off,
--strict-mcp-config, an empty throwaway workspace under ~/.cache/mcp_lab/runs, API keys removed.
The token reaches the MCP server through ${LAB_GH_BEARER} in the config header, so it is never written to disk.
Before each run the repo is checked against the seed (make_repo.py check); a bulk run is reset afterwards.
"""
import argparse
import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

LAB = Path(__file__).resolve().parent
WORK = Path.home() / ".cache" / "mcp_lab"
CONFIG = Path.home() / ".cache" / "plugins_cost" / "config"
PLUGINS_OFF = {"enabledPlugins": {p: False for p in (
    "claude-hud@claude-hud", "superpowers@superpowers-dev", "security-guidance@claude-plugins-official",
    "pr-review-toolkit@claude-plugins-official", "frontend-design@claude-plugins-official")}}
MODEL, EFFORT = "claude-opus-5-5", "high"
OTLP = "http://127.0.0.1:28527"
ARMS = ("cli", "mcp", "mcp_ts_off")
MCP = {"mcpServers": {"github": {"type": "http", "url": "https://api.githubcopilot.com/mcp/",
                                 "headers": {"Authorization": "Bearer ${LAB_GH_BEARER}"}}}}
DENY_GH = ["mcp__github__delete_repository", "Bash(gh:*)", "Bash(gh *)", "Bash(curl:*)", "Bash(curl *)", "Bash(wget *)", "WebFetch"]


def repo(cmd):
    r = subprocess.run([sys.executable, "-I", str(LAB / "make_repo.py"), cmd], capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("arm", choices=ARMS)
    ap.add_argument("task", choices=["lookup", "multi", "bulk"])
    ap.add_argument("run", type=int)
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--effort", default=EFFORT)
    a = ap.parse_args()
    if not os.environ.get("GH_TOKEN"):
        raise SystemExit("GH_TOKEN not set")

    tag = f"{a.task}_{a.arm}_{a.run}"
    ws = WORK / "runs" / tag
    if ws.exists():
        raise SystemExit(f"{ws} exists; delete it to re-run")
    rc, msg = repo("check")
    if rc:
        raise SystemExit(f"repo not at the seed before {tag}: {msg}")
    ws.mkdir(parents=True)
    subprocess.run("git init -q", shell=True, cwd=ws, check=True)

    prompt = (LAB / "prompts" / f"{a.task}.txt").read_text().strip()
    out = LAB / "out" / "runs" / tag
    out.mkdir(parents=True, exist_ok=True)
    debug = LAB / "out" / "debug"
    debug.mkdir(exist_ok=True)
    sid = str(uuid.uuid4())
    env = {k: v for k, v in os.environ.items()
           if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "GH_TOKEN", "GITHUB_TOKEN", "ENABLE_TOOL_SEARCH")}
    env.update({"CLAUDE_CODE_ENABLE_TELEMETRY": "1", "OTEL_METRICS_EXPORTER": "otlp", "OTEL_LOGS_EXPORTER": "otlp",
                "OTEL_EXPORTER_OTLP_PROTOCOL": "grpc", "OTEL_EXPORTER_OTLP_ENDPOINT": OTLP,
                "OTEL_METRIC_EXPORT_INTERVAL": "5000", "OTEL_LOGS_EXPORT_INTERVAL": "2000",
                "OTEL_LOG_TOOL_DETAILS": "1", "CLAUDE_CONFIG_DIR": str(CONFIG),
                "OTEL_RESOURCE_ATTRIBUTES": f"lab=mcp_vs_cli,lab.task={a.task},lab.arm={a.arm},lab.run={a.run},"
                                            f"lab.model={a.model}"})
    cmd = ["claude", "-p", prompt, "--output-format", "json", "--model", a.model, "--effort", a.effort,
           "--settings", json.dumps(PLUGINS_OFF), "--strict-mcp-config", "--dangerously-skip-permissions",
           "--debug-file", str(debug / f"{tag}.log"), "--session-id", sid]
    if a.arm == "cli":
        env["GH_TOKEN"] = os.environ["GH_TOKEN"]
    else:
        cfg = ws.parent / f"{tag}.mcp.json"   # outside the workspace; holds ${LAB_GH_BEARER}, not the token
        cfg.write_text(json.dumps(MCP))
        cmd += ["--mcp-config", str(cfg), "--disallowedTools", *DENY_GH]
        env["LAB_GH_BEARER"] = os.environ["GH_TOKEN"]
        env["GH_CONFIG_DIR"] = str(WORK / "gh-empty")   # gh has no login in the MCP arms
        (WORK / "gh-empty").mkdir(exist_ok=True)
        if a.arm == "mcp_ts_off":
            env["ENABLE_TOOL_SEARCH"] = "false"
    t0 = time.time()
    p = subprocess.run(cmd, cwd=ws, env=env, capture_output=True, text=True, timeout=1800)
    secs = round(time.time() - t0, 1)
    (out / "result.json").write_text(p.stdout)
    try:
        r = json.loads(p.stdout)
    except json.JSONDecodeError:
        r = {}
    u = r.get("usage", {})
    rec = {"task": a.task, "arm": a.arm, "run": a.run, "sid": sid, "rc": p.returncode, "secs": secs,
           "num_turns": r.get("num_turns"), "input": u.get("input_tokens"),
           "cache_read": u.get("cache_read_input_tokens"), "cache_write": u.get("cache_creation_input_tokens"),
           "output": u.get("output_tokens"), "cost_usd": r.get("total_cost_usd"), "model_usage": r.get("modelUsage"),
           "is_error": r.get("is_error"), "answer": r.get("result")}
    if a.task == "bulk":
        rc, msg = repo("diff")
        try:
            rec["repo_after"] = json.loads(msg)
        except json.JSONDecodeError:
            rec["repo_after"] = msg
    with (LAB / "out" / "turns.jsonl").open("a") as f:
        f.write(json.dumps(rec) + "\n")
    print(f"[{tag}] rc={p.returncode} {secs}s calls={rec['num_turns']} in={rec['input']} cr={rec['cache_read']} "
          f"cw={rec['cache_write']} out={rec['output']} ${rec['cost_usd']}", flush=True)
    if p.returncode != 0 or r.get("is_error"):
        (out / "stderr.txt").write_text(p.stderr)
    proj = CONFIG / "projects" / "".join(c if c.isalnum() else "-" for c in str(ws))
    for t in proj.glob("*.jsonl"):
        (out / f"transcript__{t.name}").write_text(t.read_text())
    if a.task == "bulk":
        rc, msg = repo("reset")
        print(f"[{tag}] reset: {msg.splitlines()[-1] if msg else ''}", flush=True)
        if rc:
            raise SystemExit("reset failed")
    print(f"[{tag}] done", flush=True)


if __name__ == "__main__":
    main()
