#!/usr/bin/env python3
"""One fresh INTERACTIVE Claude Code session on a copy of the depot repo, driven through tmux.

Agent teams need an interactive session: with `claude -p`, Claude doesn't spawn teammates (official docs,
code.claude.com/docs/en/agent-teams, read 12-09). So this script starts `claude` in a detached tmux window,
types the prompt, and waits for the session to create LAB_DONE (its last instruction) or for the timeout.

Usage: run_arm.py <task: 1|2> <arm: solo|team> <run number> [--model sonnet] [--timeout 2400]

Both arms: same repo copy, same TASK.md, same model, same tool list, agent teams switched on. The solo arm is
told to work alone and has the Agent tool removed; the team arm is told to use a team of 3 teammates.
Each run gets its own folder OUTSIDE the video repo (~/.cache/agent_teams/runs/t<task><arm><n>), with its own git
repo, so no CLAUDE.md, project settings or hooks from elsewhere load (--setting-sources project).

After the session: the hidden tests run on the result (the agents never see them), every transcript of the
session (lead + teammates) is copied to out/transcripts/<run>/, and one record goes to out/runs.jsonl.
"""
import argparse, json, os, re, shutil, subprocess, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = Path.home() / ".cache/agent_teams"
VENV = WORK / "venv/bin"

ap = argparse.ArgumentParser()
ap.add_argument("task", choices=["1", "2", "3"]); ap.add_argument("arm", choices=["solo", "team"]); ap.add_argument("n", type=int)
ap.add_argument("--model", default="sonnet"); ap.add_argument("--timeout", type=int, default=3600)
a = ap.parse_args()
name = f"t{a.task}{a.arm}{a.n}"
run = WORK / "runs" / name
if run.exists():
    raise SystemExit(f"{run} exists; delete it to re-run")
shutil.copytree(WORK / "templates" / f"task{a.task}", run)
git = lambda *args: subprocess.run(["git", *args], cwd=run, check=True, capture_output=True)
git("init", "-q"); git("add", "-A"); git("-c", "user.name=lab", "-c", "user.email=lab@localhost", "commit", "-qm", "start")

common = ("Read TASK.md in this folder and do it. Run the tests with `python3 -m pytest -q`. "
          "Don't commit; leave your changes in the working tree. ")
if a.arm == "solo":
    prompt = common + "Work on your own in this session: don't start subagents or an agent team. "
else:
    prompt = common + ("Do it with an agent team: create a team of 3 teammates, use Sonnet for each teammate, and split "
                       "the work between them as you see fit. Wait for your teammates to finish, then ask them to shut "
                       "down and clean up the team. ")
prompt += "When everything is finished, create an empty file named LAB_DONE in this folder as your very last action."

tools = ["Read", "Edit", "Write", "Glob", "Grep", "TaskCreate", "TaskUpdate", "TaskList", "TaskGet", "SendMessage",
         "TeammateTool", "TeamDelete", "Bash(python3 -m pytest:*)", "Bash(python3:*)", "Bash(ls:*)", "Bash(cat:*)",
         "Bash(git diff:*)", "Bash(git status:*)", "Bash(touch LAB_DONE)", "Bash(touch:*)"]
deny = ["WebFetch", "WebSearch", "NotebookEdit"]
if a.arm == "team":
    tools.append("Agent")
else:
    deny.append("Agent")

env = {"CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS": "1", "DISABLE_AUTOUPDATER": "1",
       "CLAUDE_CODE_ENABLE_TELEMETRY": "1", "OTEL_METRICS_EXPORTER": "otlp", "OTEL_LOGS_EXPORTER": "otlp",
       "OTEL_EXPORTER_OTLP_PROTOCOL": "grpc", "OTEL_EXPORTER_OTLP_ENDPOINT": "http://127.0.0.1:34317",
       "OTEL_METRIC_EXPORT_INTERVAL": "5000", "OTEL_LOGS_EXPORT_INTERVAL": "2000", "OTEL_LOG_TOOL_DETAILS": "1",
       "OTEL_RESOURCE_ATTRIBUTES": f"lab=agent_teams,lab.task={a.task},lab.arm={a.arm},lab.run={a.n}",
       "PATH": f"{VENV}:{os.environ['PATH']}"}
cmd = ["claude", "--model", a.model, "--setting-sources", "project", "--strict-mcp-config",
       "--allowedTools", ",".join(tools), "--disallowedTools", ",".join(deny)]
script = run / ".lab_start.sh"   # kept out of git diff by .git/info/exclude
script.write_text("#!/bin/sh\n" + "".join(f"export {k}={json.dumps(v)}\n" for k, v in env.items())
                  + "exec " + " ".join(json.dumps(c) for c in cmd) + "\n")
script.chmod(0o755)
(run / ".git/info/exclude").write_text(".lab_start.sh\nLAB_DONE\n.pytest_cache/\n__pycache__/\n")

proj = Path.home() / ".claude/projects" / re.sub(r"[^A-Za-z0-9]", "-", str(run))
before = set(proj.rglob("*.jsonl")) if proj.exists() else set()
sess = f"lab-{name}"
tm = lambda *args: subprocess.run(["tmux", *args], capture_output=True, text=True)
pane = lambda: tm("capture-pane", "-p", "-t", sess).stdout
tm("new-session", "-d", "-s", sess, "-x", "220", "-y", "60", "-c", str(run), str(script))
# Wait for the input box; accept the folder-trust question for this throwaway folder only.
for _ in range(60):
    time.sleep(2); p = pane()
    if "trust this folder" in p:   # throwaway folder this script just created; default is "No, exit"
        tm("send-keys", "-t", sess, "Down"); time.sleep(0.5); tm("send-keys", "-t", sess, "Enter"); continue
    if "❯ " in p and "trust this folder" not in p:
        break
time.sleep(2)
t0 = time.time()
tm("send-keys", "-t", sess, "-l", prompt); time.sleep(1); tm("send-keys", "-t", sess, "Enter")
status, stuck = "timeout", None
while time.time() - t0 < a.timeout:
    time.sleep(10)
    if (run / "LAB_DONE").exists():
        status = "done"; break
    p = pane()
    if "Do you want to" in p or "permission" in p.lower() and "allow" in p.lower():
        status, stuck = "permission_prompt", p[-1500:]; break
    if "usage limit" in p.lower() or "limit reached" in p.lower():
        status, stuck = "limit", p[-800:]; break
secs = round(time.time() - t0, 1)
# The lead may write LAB_DONE before its teammates have shut down: wait until the screen has been still,
# with nothing running, for 30 s (max 10 min). The real end time comes from the transcripts (analyze.py).
if status == "done":
    last, still, t_end = None, 0, time.time() + 600
    while time.time() < t_end and still < 3:
        time.sleep(10); p = pane()
        busy = "esc to interrupt" in p or re.search(r"↓ [\d.]+k? tokens\s*$", p, re.M) is not None
        still = still + 1 if (p == last and not busy) else 0; last = p
time.sleep(15)   # let telemetry flush
final_pane = pane()
tm("send-keys", "-t", sess, "Escape"); tm("send-keys", "-t", sess, "-l", "/exit"); tm("send-keys", "-t", sess, "Enter")
time.sleep(8); tm("kill-session", "-t", sess)

# Hidden tests on the result, in a scratch copy.
scratch = WORK / "grade" / name
shutil.rmtree(scratch, ignore_errors=True); shutil.copytree(run, scratch, ignore=shutil.ignore_patterns(".git"))
for f in (HERE / "hidden" / f"task{a.task}").glob("*.py"):
    shutil.copy(f, scratch / "tests" / f.name)
t = subprocess.run([str(VENV / "python3"), "-m", "pytest", "-q", "-p", "no:cacheprovider"], cwd=scratch,
                   capture_output=True, text=True, timeout=120)
summary = (t.stdout.strip().splitlines() or [""])[-1]
shutil.rmtree(scratch, ignore_errors=True)
diff = subprocess.run(["git", "diff", "--stat"], cwd=run, capture_output=True, text=True).stdout

# Transcripts of this session (lead + teammates), copied whole for the per-agent analysis.
tdir = HERE / "out/transcripts" / name
tdir.mkdir(parents=True, exist_ok=True)
new = sorted(set(proj.rglob("*.jsonl")) - before) if proj.exists() else []
for f in new:
    dest = tdir / f.relative_to(proj); dest.parent.mkdir(parents=True, exist_ok=True); shutil.copy(f, dest)
(tdir / "final_pane.txt").write_text(final_pane)

rec = {"ts": t0, "run": name, "task": a.task, "arm": a.arm, "n": a.n, "model": a.model, "status": status,
       "secs": secs, "hidden_tests": summary, "diffstat": diff[-1500:], "transcripts": [str(f.relative_to(proj)) for f in new],
       "stuck": stuck, "claude_version": subprocess.run(["claude", "--version"], capture_output=True, text=True).stdout.strip()}
(HERE / "out").mkdir(exist_ok=True)
with open(HERE / "out/runs.jsonl", "a") as fh:
    fh.write(json.dumps(rec) + "\n")
print(name, status, "secs", secs, "| hidden:", summary, "| transcripts:", len(new))
if status != "done":
    print("STOP:", status); print(stuck or final_pane[-1200:]); raise SystemExit(3)
