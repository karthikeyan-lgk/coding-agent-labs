#!/usr/bin/env python3
"""One run: a fresh copy of the tidepool repo, a chosen set of skills installed, a fixed plan of turns.

Usage:
  python3 -I drive.py <arm> <run-no> --plan <prompts file stem> --skills <none|builtin|all|name,name,...>

Skills:
  none      --disable-slash-commands: no skills at all, not even the ones built into Claude Code
  builtin   only the skills that ship with Claude Code (nothing installed)
  all       built-ins + every skill in Anthropic's repo (github.com/anthropics/skills, pinned commit in
            README.md) except claude-api, whose name clashes with the built-in skill of the same name
  a,b,c     built-ins + those skills from the repo

Each turn is a separate headless `claude -p` call on one session (--session-id, then --resume), so every
api_request event carries lab.arm, lab.run and lab.turn as resource attributes. Settings come from the project
only (--setting-sources project), so this machine's own skills, plugins and CLAUDE.md don't load, and no MCP
server starts (--strict-mcp-config). Skills go into the run's .claude/skills/ (the project location).
The workspace is a throwaway copy under ~/.cache/skills_cost/runs, hence --dangerously-skip-permissions,
as in the Antigravity lab.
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
WORK = Path.home() / ".cache" / "skills_cost"
REPO_SKILLS = WORK / "anthropic-skills" / "skills"
MODEL, EFFORT = "claude-opus-5-5", "high"  # Opus 5.5, high, as in the Antigravity long
OTLP = "http://127.0.0.1:28317"
CLASH = {"claude-api"}


def skill_names(spec: str) -> list[str]:
    if spec in ("none", "builtin"):
        return []
    if spec == "all":
        return sorted(p.name for p in REPO_SKILLS.iterdir() if (p / "SKILL.md").exists() and p.name not in CLASH)
    names = spec.split(",")
    for n in names:
        if not (REPO_SKILLS / n / "SKILL.md").exists():
            raise SystemExit(f"no skill {n}")
    return names


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("arm")
    ap.add_argument("run", type=int)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--skills", required=True)
    ap.add_argument("--hide", action="store_true", help="add disable-model-invocation: true to each installed skill")
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--effort", default=EFFORT, help="'' to leave it at the model's default")
    a = ap.parse_args()

    tag = f"{a.arm}_{a.run}"
    ws = WORK / "runs" / tag
    if ws.exists():
        raise SystemExit(f"{ws} exists; delete it to re-run")
    shutil.copytree(LAB / "repo_template", ws)
    names = skill_names(a.skills)
    for n in names:
        shutil.copytree(REPO_SKILLS / n, ws / ".claude" / "skills" / n)
        if a.hide:   # user-invocable only: should keep the skill out of the listing Claude sees
            f = ws / ".claude" / "skills" / n / "SKILL.md"
            f.write_text(f.read_text().replace("---\n", "---\ndisable-model-invocation: true\n", 1))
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
                "OTEL_METRIC_EXPORT_INTERVAL": "5000", "OTEL_LOGS_EXPORT_INTERVAL": "2000"})
    log = LAB / "out" / "turns.jsonl"
    for i, step in enumerate(steps, 1):
        env["OTEL_RESOURCE_ATTRIBUTES"] = (f"lab=skills_cost,lab.arm={a.arm},lab.run={a.run},lab.turn={i},"
                                           f"lab.skills={len(names)},lab.skillset={a.skills.replace(',', '+')},lab.model={a.model}")
        cmd = ["claude", "-p", step, "--output-format", "json", "--model", a.model,
               "--setting-sources", "project", "--strict-mcp-config", "--dangerously-skip-permissions",
               "--debug-file", str(debug / f"{tag}_t{i:02}.log")]
        if a.effort:
            cmd += ["--effort", a.effort]
        cmd += ["--session-id", sid] if i == 1 else ["--resume", sid]
        if a.skills == "none":
            cmd.append("--disable-slash-commands")
        t0 = time.time()
        p = subprocess.run(cmd, cwd=ws, env=env, capture_output=True, text=True, timeout=900)
        (out / f"t{i:02}.json").write_text(p.stdout)
        try:
            r = json.loads(p.stdout)
        except json.JSONDecodeError:
            r = {}
        u = r.get("usage", {})
        rec = {"arm": a.arm, "run": a.run, "turn": i, "skills": a.skills, "n_skills": len(names), "prompt": step,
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
    proj = Path.home() / ".claude" / "projects" / "".join(c if c.isalnum() else "-" for c in str(ws))
    for t in proj.glob("*.jsonl"):
        shutil.copy(t, out / f"transcript__{t.name}")
    print(f"[{tag}] done", flush=True)


if __name__ == "__main__":
    main()
