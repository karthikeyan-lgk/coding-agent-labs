#!/usr/bin/env python3
"""One run: a fresh copy of the tidepool repo, a chosen set of plugins loaded, a fixed plan of turns.

Usage:
  python3 -I drive.py <arm> <run-no> --plan <prompts file stem> --plugins <none|all|name,name,...>

Plugins (sources cloned read-only to ~/.cache/plugins_cost/src, commits pinned in README.md):
  claude-hud, superpowers                          their own repos
  security-guidance, pr-review-toolkit,
  frontend-design                                  anthropics/claude-plugins-official
  none  no plugin (Claude Code's built-in skills and commands only)
  all   all five

The runs use their own Claude Code config, CLAUDE_CONFIG_DIR=~/.cache/plugins_cost/config: signed in to the
user's plan once by the user, with all five plugins installed there from their marketplaces at the pinned commits
(nothing in ~/.claude changes). Each run turns on only its arm's plugins with --settings enabledPlugins.
Why not --plugin-dir: the 12-18 pilot showed Claude Code passes no sign-in to a plugin loaded that way, so
security-guidance's model review never ran; installed from its marketplace it gets the sign-in like a user's would.
Otherwise as in the Skills lab: one headless `claude -p` per turn on one session, --strict-mcp-config, a
throwaway workspace under ~/.cache/plugins_cost/runs (hence --dangerously-skip-permissions), API keys removed.
security-guidance's own review sessions inherit this run's OTel settings, so they land in the same export with
their own (hashed) session.id.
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
WORK = Path.home() / ".cache" / "plugins_cost"
SRC = WORK / "src"
CONFIG = WORK / "config"
PLUGINS = {   # name -> installed id in CONFIG
    "claude-hud": "claude-hud@claude-hud",
    "superpowers": "superpowers@superpowers-dev",
    "security-guidance": "security-guidance@claude-plugins-official",
    "pr-review-toolkit": "pr-review-toolkit@claude-plugins-official",
    "frontend-design": "frontend-design@claude-plugins-official",
}
MODEL, EFFORT = "claude-opus-5-5", "high"     # as in the Skills lab (user OK 12-13); Plugins lab OK 12-18
OTLP = "http://127.0.0.1:28417"


def plugin_names(spec: str) -> list[str]:
    if spec == "none":
        return []
    if spec == "all":
        return list(PLUGINS)
    names = spec.split(",")
    for n in names:
        if n not in PLUGINS:
            raise SystemExit(f"no plugin {n}")
    return names


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("arm")
    ap.add_argument("run", type=int)
    ap.add_argument("--plan", help="prompts/<plan>.txt (cost runs)")
    ap.add_argument("--task", help="tasks/<task>/: prompts.txt, optional pending/ (graded runs)")
    ap.add_argument("--plugins", required=True)
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--effort", default=EFFORT, help="'' to leave it at the model's default")
    a = ap.parse_args()
    if bool(a.plan) == bool(a.task):
        raise SystemExit("give --plan or --task")

    tag = f"{a.arm}_{a.run}"
    ws = WORK / "runs" / tag
    if ws.exists():
        raise SystemExit(f"{ws} exists; delete it to re-run")
    shutil.copytree(LAB / "repo_template", ws)
    subprocess.run("git init -q && git add -A && git -c user.name=lab -c user.email=lab@localhost commit -qm start",
                   shell=True, cwd=ws, check=True)
    if a.task and (LAB / "tasks" / a.task / "pending").exists():   # uncommitted changes for the agent to see
        shutil.copytree(LAB / "tasks" / a.task / "pending", ws, dirs_exist_ok=True)
    names = plugin_names(a.plugins)
    settings = json.dumps({"enabledPlugins": {pid: n in names for n, pid in PLUGINS.items()}})

    steps = [l.strip() for l in (LAB / "tasks" / a.task / "prompts.txt" if a.task else LAB / "prompts" / f"{a.plan}.txt").read_text().splitlines()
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
        env["OTEL_RESOURCE_ATTRIBUTES"] = (f"lab=plugins_cost,lab.arm={a.arm},lab.run={a.run},lab.turn={i},"
                                           f"lab.plugins={len(names)},lab.pluginset={a.plugins.replace(',', '+')},"
                                           f"lab.model={a.model}")
        cmd = ["claude", "-p", step, "--output-format", "json", "--model", a.model,
               "--settings", settings, "--strict-mcp-config", "--dangerously-skip-permissions",
               "--debug-file", str(debug / f"{tag}_t{i:02}.log")]
        if a.effort:
            cmd += ["--effort", a.effort]
        cmd += ["--session-id", sid] if i == 1 else ["--resume", sid]
        t0 = time.time()
        p = subprocess.run(cmd, cwd=ws, env=env, capture_output=True, text=True, timeout=1200)
        (out / f"t{i:02}.json").write_text(p.stdout)
        try:
            r = json.loads(p.stdout)
        except json.JSONDecodeError:
            r = {}
        u = r.get("usage", {})
        rec = {"arm": a.arm, "run": a.run, "turn": i, "sid": sid, "plugins": a.plugins, "n_plugins": len(names), "prompt": step,
               "rc": p.returncode, "secs": round(time.time() - t0, 1), "num_turns": r.get("num_turns"),
               "input": u.get("input_tokens"), "cache_read": u.get("cache_read_input_tokens"),
               "cache_write": u.get("cache_creation_input_tokens"), "output": u.get("output_tokens"),
               "cost_usd": r.get("total_cost_usd"), "is_error": r.get("is_error")}
        with log.open("a") as f:
            f.write(json.dumps(rec) + "\n")
        print(f"[{tag}] t{i} rc={p.returncode} {rec['secs']}s calls={rec['num_turns']} in={rec['input']} "
              f"cr={rec['cache_read']} cw={rec['cache_write']} out={rec['output']} :: {step[:50]}", flush=True)
        if p.returncode != 0 or r.get("is_error"):
            (out / f"t{i:02}.err").write_text(p.stderr)
            raise SystemExit(f"turn {i} failed")
    # keep the transcript (git-ignored: it holds session ids)
    proj = CONFIG / "projects" / "".join(c if c.isalnum() else "-" for c in str(ws))
    for t in proj.glob("*.jsonl"):
        shutil.copy(t, out / f"transcript__{t.name}")
    print(f"[{tag}] done", flush=True)


if __name__ == "__main__":
    main()
