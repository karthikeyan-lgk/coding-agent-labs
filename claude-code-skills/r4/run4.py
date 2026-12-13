#!/usr/bin/env python3
"""Part 4, one run: did having the skill installed change the result?

Usage: python3 -I run4.py <pdf|xlsx|docx> <with|without> <run-no>

A fresh workspace holds only that task's input file. "with" installs the matching skill from Anthropic's repo in
.claude/skills/ (the model decides by itself whether to use it; the prompt never names it); "without" has only the
built-in skills. One headless `claude -p` call (Opus 5.5, high, as in parts 1-3), then tools/grade.py scores the
workspace. Results go to ../out/r4.jsonl; the raw JSON reply and transcript to ../out/runs/ (git-ignored).
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

R4 = Path(__file__).resolve().parent
LAB = R4.parent
WORK = Path.home() / ".cache" / "skills_cost"
SKILLS = WORK / "anthropic-skills" / "skills"
INPUT = {"pdf": "harbour_report.pdf", "xlsx": "q1.csv", "docx": "berth_agreement.docx"}
MODEL, EFFORT, OTLP = "claude-opus-5-5", "high", "http://127.0.0.1:28317"


def main() -> None:
    task, arm, run = sys.argv[1], sys.argv[2], int(sys.argv[3])
    tag = f"r4_{task}_{arm}_{run}"
    ws = WORK / "runs" / tag
    if ws.exists():
        raise SystemExit(f"{ws} exists; delete it to re-run")
    ws.mkdir(parents=True)
    shutil.copy(R4 / "fixtures" / INPUT[task], ws)
    if arm == "with":
        shutil.copytree(SKILLS / task, ws / ".claude" / "skills" / task)
    subprocess.run("git init -q && git add -A && git -c user.name=lab -c user.email=lab@localhost commit -qm start",
                   shell=True, cwd=ws, check=True)
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}
    env.update({"CLAUDE_CODE_ENABLE_TELEMETRY": "1", "OTEL_METRICS_EXPORTER": "otlp", "OTEL_LOGS_EXPORTER": "otlp",
                "OTEL_EXPORTER_OTLP_PROTOCOL": "grpc", "OTEL_EXPORTER_OTLP_ENDPOINT": OTLP,
                "OTEL_METRIC_EXPORT_INTERVAL": "5000", "OTEL_LOGS_EXPORT_INTERVAL": "2000",
                "OTEL_RESOURCE_ATTRIBUTES": f"lab=skills_cost,lab.arm=r4_{task}_{arm},lab.run={run},lab.turn=1,"
                                            f"lab.skills={1 if arm == 'with' else 0},lab.skillset={task if arm == 'with' else 'builtin'},"
                                            f"lab.model={MODEL}"})
    prompt = (R4 / "prompts" / f"{task}.txt").read_text().strip()
    cmd = ["claude", "-p", prompt, "--output-format", "json", "--model", MODEL, "--effort", EFFORT,
           "--setting-sources", "project", "--strict-mcp-config", "--dangerously-skip-permissions"]
    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=ws, env=env, capture_output=True, text=True, timeout=1500)
        stdout, rc = p.stdout, p.returncode
    except subprocess.TimeoutExpired as e:
        stdout, rc = (e.stdout or b"").decode() if isinstance(e.stdout, bytes) else (e.stdout or ""), "timeout"
    secs = round(time.time() - t0, 1)
    out = LAB / "out" / "runs" / tag
    out.mkdir(parents=True, exist_ok=True)
    (out / "reply.json").write_text(stdout)
    try:
        r = json.loads(stdout)
    except json.JSONDecodeError:
        r = {}
    g = subprocess.run(["uv", "run", "-q", "--no-project", "--with", "openpyxl", "python", str(R4 / "tools" / "grade.py"),
                        task, str(ws)], capture_output=True, text=True, timeout=300)
    try:
        verdict = json.loads(g.stdout.strip().splitlines()[-1])
    except (json.JSONDecodeError, IndexError):
        verdict = {"pass": False, "checks": {}, "grade_error": g.stderr[-500:]}
    u = r.get("usage", {})
    rec = {"task": task, "arm": arm, "run": run, "rc": rc, "secs": secs, "num_turns": r.get("num_turns"),
           "tokens": sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_read_input_tokens",
                                                       "cache_creation_input_tokens", "output_tokens")),
           "cost_usd": r.get("total_cost_usd"), "pass": verdict["pass"], "checks": verdict["checks"]}
    with (LAB / "out" / "r4.jsonl").open("a") as f:
        f.write(json.dumps(rec) + "\n")
    proj = Path.home() / ".claude" / "projects" / "".join(c if c.isalnum() else "-" for c in str(ws))
    for t in proj.glob("*.jsonl"):
        shutil.copy(t, out / f"transcript__{t.name}")
    print(f"[{tag}] rc={rc} {secs}s calls={rec['num_turns']} tokens={rec['tokens']} pass={rec['pass']} "
          f"{ {k: v for k, v in rec['checks'].items() if not v} or ''}", flush=True)


if __name__ == "__main__":
    main()
