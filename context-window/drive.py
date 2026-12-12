#!/usr/bin/env python3
"""Drive one interactive Claude Code session in tmux through a run plan, and label everything it exports.

Usage:
  python3 drive.py <plan> <run-no> [--window N] [--fill K] [--model sonnet] [--sparseread]

Plans (prompts/<plan>.txt): one step per line.
  plain text            typed as one turn
  /compact, /clear      slash commands
  @fill N               read the next N modules, one per turn
  @fill-until-compact N read modules until auto-compaction fires (at most N), then stop
  @fill-k               read --fill K modules (K comes from the auto arm: one fewer than it needed to compact)

Interactive on purpose: only interactive sessions run the status line, and the status line is the only place
Claude Code reports context_window.used_percentage. Each run gets its own copy of the berthline repo under
~/.cache/context_window/runs/<tag>, so its transcript and telemetry are its own. --window sets
CLAUDE_CODE_AUTO_COMPACT_WINDOW (the documented way to move the auto-compact point); without it the session
runs at Claude Code's default.

Telemetry: OTEL_RESOURCE_ATTRIBUTES carries lab.plan and lab.run. The session starts with
--setting-sources project and --strict-mcp-config, so this machine's own CLAUDE.md, plugins and MCP servers
don't load.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

LAB = Path(__file__).resolve().parent
WORK = Path.home() / ".cache" / "context_window"
SESSION = "ctx-lab"
QUIET = 8
TURN_TIMEOUT = 600
SRO = Path.home() / ".sparseread/claude/bin/python"
FILL = "Read src/berthline/{m}.py in full, then tell me in one sentence what the module does. Keep the reply short."


def tmux(*args: str) -> str:
    return subprocess.run(["tmux", *args], capture_output=True, text=True).stdout


def pane() -> str:
    return tmux("capture-pane", "-p", "-t", SESSION)


def readings(log: Path) -> list[dict]:
    return [json.loads(l) for l in log.read_text().splitlines()] if log.exists() else []


def wait_done(log: Path, before: int, need_meter: bool = True) -> bool:
    """Wait for a new status-line reading, then for the pane to go still."""
    start, last, still_since = time.time(), None, time.time()
    while time.time() - start < TURN_TIMEOUT:
        time.sleep(1)
        now = pane()
        if now != last:
            last, still_since = now, time.time()
        if "esc to interrupt" in now.lower():
            still_since = time.time()
        fired = len(readings(log)) > before or not need_meter
        if fired and time.time() - still_since >= QUIET:
            return True
    return False


def send(text: str) -> None:
    tmux("send-keys", "-t", SESSION, "-l", text)
    time.sleep(0.5)
    tmux("send-keys", "-t", SESSION, "Enter")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("plan")
    ap.add_argument("run", type=int)
    ap.add_argument("--window", type=int)
    ap.add_argument("--fill", type=int, default=0)
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--sparseread", action="store_true")
    ap.add_argument("--claude-md", help="file copied into the run folder as CLAUDE.md")
    a = ap.parse_args()

    tag = f"{a.plan}_{a.run}"
    run = WORK / "runs" / tag
    if run.exists():
        raise SystemExit(f"{run} exists; delete it to re-run")
    shutil.copytree(WORK / "berthline", run)
    if a.claude_md:
        shutil.copy(LAB / a.claude_md, run / "CLAUDE.md")
    meter = LAB / "out" / "meter" / f"{tag}.jsonl"
    meter.parent.mkdir(parents=True, exist_ok=True)
    modules = sorted(p.stem for p in (run / "src/berthline").glob("*.py") if p.stem != "__init__")

    extra = ""
    if a.sparseread:
        hook = {"type": "command", "command": str(SRO),
                "args": ["-m", "sparseread_claude.hook", "--single", "--workspace", str(run), "--mode", "auto"]}
        s = json.loads((run / ".claude/settings.json").read_text())
        s["hooks"] = {"PreToolUse": [{"matcher": "Read|Bash", "hooks": [hook]}],
                      "PostToolUse": [{"matcher": "Read|Bash", "hooks": [hook]}]}
        s["permissions"]["allow"] += ["mcp__sparseread__sro_preview", "mcp__sparseread__sro_read",
                                      "mcp__sparseread__sro_raw", "mcp__sparseread__sro_card"]
        (run / ".claude/settings.json").write_text(json.dumps(s, indent=2))
        mcp = WORK / "mcp" / f"{tag}.json"   # outside the run folder, so the agent never sees it
        mcp.parent.mkdir(exist_ok=True)
        mcp.write_text(json.dumps({"mcpServers": {"sparseread": {
            "command": str(SRO), "args": ["-m", "sparseread_claude.claude_mcp", "--workspace", str(run), "--mode", "auto"],
            "env": {"SRO_ENABLED": "1"}}}}))
        extra = f"--mcp-config {mcp}"

    env = {
        "CLAUDE_CODE_ENABLE_TELEMETRY": "1", "OTEL_METRICS_EXPORTER": "otlp", "OTEL_LOGS_EXPORTER": "otlp",
        "OTEL_EXPORTER_OTLP_PROTOCOL": "grpc", "OTEL_EXPORTER_OTLP_ENDPOINT": "http://127.0.0.1:26317",
        "OTEL_METRIC_EXPORT_INTERVAL": "5000", "OTEL_LOGS_EXPORT_INTERVAL": "2000",
        "OTEL_RESOURCE_ATTRIBUTES": f"lab=context_window,lab.plan={a.plan},lab.run={a.run}",
        "LAB_ARM": a.plan, "LAB_RUN": str(a.run), "LIMIT_METER_LOG": str(meter),
    }
    if a.window:
        env["CLAUDE_CODE_AUTO_COMPACT_WINDOW"] = str(a.window)
    envs = " ".join(f"{k}={v}" for k, v in env.items())
    cmd = (f"cd {run} && env -u ANTHROPIC_API_KEY -u ANTHROPIC_AUTH_TOKEN {envs} claude --model {a.model} "
           f"--setting-sources project --strict-mcp-config {extra}")

    tmux("kill-session", "-t", SESSION)
    tmux("new-session", "-d", "-s", SESSION, "-x", "160", "-y", "48", cmd)
    time.sleep(8)
    if "trust this folder" in pane().lower():  # our own generated repo; the default option is "No, exit"
        tmux("send-keys", "-t", SESSION, "Down")
        time.sleep(0.5)
        tmux("send-keys", "-t", SESSION, "Enter")
        time.sleep(6)

    steps: list[str] = []
    for line in (LAB / "prompts" / f"{a.plan}.txt").read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            steps.append(line.strip())

    turns = LAB / "out" / "turns.jsonl"
    nxt, turn = 0, 0

    def do(text: str, kind: str) -> dict:
        nonlocal turn
        turn += 1
        before = len(readings(meter))
        t0 = time.time()
        send(text)
        ok = wait_done(meter, before, need_meter=not text.startswith("/clear"))
        r = (readings(meter) or [{}])[-1]
        rec = {"plan": a.plan, "run": a.run, "window": a.window, "turn": turn, "kind": kind, "prompt": text, "ok": ok,
               "t0": t0, "t1": time.time(), "context_pct": r.get("context_pct"),
               "request_tokens": r.get("last_request_input"), "context_window_size": r.get("context_window_size"),
               "five_hour_pct": r.get("five_hour_pct"), "compacted_in_pane": "compact" in pane().lower()}
        with turns.open("a") as f:
            f.write(json.dumps(rec) + "\n")
        print(f"[{tag}] t{turn:>2} {kind:<7} ok={ok} req={rec['request_tokens']} ctx={rec['context_pct']} "
              f"5h={rec['five_hour_pct']} :: {text[:50]}", flush=True)
        if not ok:
            raise SystemExit(f"turn {turn} timed out")
        return rec

    fills_done = 0
    for step in steps:
        if step.startswith("@fill-until-compact"):
            limit, prev = int(step.split()[1]), None
            for _ in range(limit):
                rec = do(FILL.format(m=modules[nxt]), "fill")
                nxt += 1
                fills_done += 1
                cur = rec["request_tokens"] or 0
                if prev and cur < prev * 0.7:   # the request shrank: the history was summarised
                    print(f"[{tag}] compaction after {fills_done} fills ({prev} -> {cur})", flush=True)
                    break
                prev = cur
        elif step.startswith("@fill"):
            n = a.fill if step == "@fill-k" else int(step.split()[1])
            for _ in range(n):
                do(FILL.format(m=modules[nxt]), "fill")
                nxt += 1
                fills_done += 1
        else:
            do(step, "slash" if step.startswith("/") else "say")

    send("/exit")
    time.sleep(5)
    tmux("kill-session", "-t", SESSION)
    # keep the session transcript: it holds the recall answers that grade.py scores
    proj = Path.home() / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(run))
    dest = LAB / "out" / "transcripts"
    dest.mkdir(exist_ok=True)
    for t in sorted(proj.glob("*.jsonl")):
        shutil.copy(t, dest / f"{tag}__{t.name}")
    print(f"[{tag}] done: {turn} turns, {fills_done} fills", flush=True)


if __name__ == "__main__":
    main()
