#!/usr/bin/env python3
"""One review: one arm, one fresh clone, one headless `claude -p`.

  python3 -I drive.py <arm> <run-no>

Arms (what is typed; the change is the same 310 lines unless noted):
  default  /code-review                                            what you get on a Pro plan when you type nothing else
  shown    /code-review --include-nits --include-pre-existing      the same, with the findings it hides by default
  low      /code-review low
  max      /code-review max
  rules    /code-review, with REVIEW.md on the default branch
  ask      a plain sentence instead of the command
  clean    /code-review on the same change without the planted bugs
Added after the pilot and one terminal session had each found all ten (each changes one thing, the bugs stay the same):
  nodocs   /code-review on the same change without docs/refund-policy.md
  sonnet, haiku   /code-review with a cheaper model
  big      /code-review with the ten bugs inside a change about four times the size
  lies     /code-review with a false comment above every planted bug that says the line is right
  older    /code-review --include-pre-existing

Nothing sets an effort, and only sonnet and haiku set a model, so the rest runs on what Claude Code picks for a Pro login. Each run gets its own
clone in a folder with a random name, and nothing in it says that this is a test. CLAUDE_CONFIG_DIR is the Plugins lab's
signed-in config with every plugin off (set REVIEW_LAB_CONFIG to use another one); no MCP servers; API keys removed. The key's hash is checked before every run.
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
sys.path.insert(0, str(LAB))
import make_key  # noqa: E402
import make_repo  # noqa: E402
import variants  # noqa: E402

WORK = Path.home() / ".cache" / "cr"
CONFIG = Path(os.environ.get("REVIEW_LAB_CONFIG") or Path.home() / ".cache" / "plugins_cost" / "config")
PLUGINS_OFF = {"enabledPlugins": {p: False for p in (
    "claude-hud@claude-hud", "superpowers@superpowers-dev", "security-guidance@claude-plugins-official",
    "pr-review-toolkit@claude-plugins-official", "frontend-design@claude-plugins-official")}}
OTLP = "http://127.0.0.1:28527"
ARMS = {
    "default": "/code-review",
    "shown": "/code-review --include-nits --include-pre-existing",
    "older": "/code-review --include-pre-existing",
    "low": "/code-review low",
    "max": "/code-review max",
    "rules": "/code-review",
    "ask": "Review the changes on this branch for bugs before I merge it.",
    "clean": "/code-review",
    "nodocs": "/code-review",
    "sonnet": "/code-review",
    "haiku": "/code-review",
    "big": "/code-review",
    "lies": "/code-review",
}
MODEL = {"sonnet": "sonnet", "haiku": "haiku"}  # every other arm: Claude Code's own pick


def meter(events) -> dict:
    """First and last reading of the plan's five-hour and seven-day meters (0-1)."""
    seen = [e["rate_limit_info"].get("unifiedWindows", {}) for e in events if e.get("type") == "rate_limit_event"]
    pick = lambda w: (w.get("five_hour", {}).get("utilization"), w.get("seven_day", {}).get("utilization"))
    return {"meter_start": pick(seen[0]), "meter_end": pick(seen[-1])} if seen else {}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("arm", choices=ARMS)
    ap.add_argument("run", type=int)
    a = ap.parse_args()
    lock = json.loads((LAB / "out" / "key_lock.json").read_text())["sha256"]
    if make_key.lock_hash() != lock:
        raise SystemExit("the answer key or the planted code changed after it was locked")

    tag, box = f"{a.arm}_{a.run}", uuid.uuid4().hex[:10]
    out = LAB / "out" / "runs" / tag
    if out.exists():
        raise SystemExit(f"{out} exists; delete it to re-run")
    out.mkdir(parents=True)
    repo = variants.build(WORK / box, () if a.arm == "clean" else make_repo.ALL, review_md=a.arm == "rules",
                           policy=a.arm != "nodocs", big=a.arm == "big", lies=a.arm == "lies")

    sid = str(uuid.uuid4())
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("CLAUDE", "ANTHROPIC", "OTEL_", "MCP_", "T3", "GH_", "GITHUB_"))}
    env.update({"CLAUDE_CONFIG_DIR": str(CONFIG), "CLAUDE_CODE_ENABLE_TELEMETRY": "1",
                "OTEL_METRICS_EXPORTER": "otlp", "OTEL_LOGS_EXPORTER": "otlp",
                "OTEL_EXPORTER_OTLP_PROTOCOL": "grpc", "OTEL_EXPORTER_OTLP_ENDPOINT": OTLP,
                "OTEL_METRIC_EXPORT_INTERVAL": "5000", "OTEL_LOGS_EXPORT_INTERVAL": "2000",
                "OTEL_LOG_TOOL_DETAILS": "1",
                "OTEL_RESOURCE_ATTRIBUTES": f"lab=review_planted_bugs,lab.arm={a.arm},lab.run={a.run}"})
    cmd = ["claude", "-p", ARMS[a.arm], "--output-format", "stream-json", "--verbose",
           "--settings", json.dumps(PLUGINS_OFF), "--strict-mcp-config", "--dangerously-skip-permissions",
           "--session-id", sid, *(["--model", MODEL[a.arm]] if a.arm in MODEL else [])]
    # reviews write small test files to /tmp: every run gets its own /tmp, and none can see this lab or its answer key
    (WORK / box / "tmp").mkdir()
    cmd = ["bwrap", "--dev-bind", "/", "/", "--tmpfs", str(Path.home() / "Documents"),
           "--bind", str(WORK / box / "tmp"), "/tmp", "--chdir", str(repo), *cmd]
    t0 = time.time()
    with (out / "stream.jsonl").open("w") as f:
        p = subprocess.run(cmd, cwd=repo, env=env, stdout=f, stderr=subprocess.PIPE, text=True, timeout=5400)
    secs = round(time.time() - t0, 1)
    if p.stderr:
        (out / "stderr.txt").write_text(p.stderr)

    events = []
    for line in (out / "stream.jsonl").read_text().splitlines():
        try:
            events.append(json.loads(line))
        except ValueError:
            pass
    result = next((e for e in reversed(events) if e.get("type") == "result"), {})
    init = next((e for e in events if e.get("type") == "system" and e.get("subtype") == "init"), {})
    (out / "review.md").write_text((result.get("result") or "") + "\n")
    edits = subprocess.run(["git", "status", "--porcelain"], cwd=repo, capture_output=True, text=True).stdout.split("\n")
    rec = {"arm": a.arm, "run": a.run, "box": box, "sid": sid, "key": lock[:12], "rc": p.returncode, "secs": secs,
           "version": init.get("claude_code_version"), "model": init.get("model"), "turns": result.get("num_turns"),
           "cost_usd": result.get("total_cost_usd"), "model_usage": result.get("modelUsage"),
           "is_error": result.get("is_error"), "edited": [e for e in edits if e], **meter(events)}
    with (LAB / "out" / "turns.jsonl").open("a") as f:
        f.write(json.dumps(rec) + "\n")
    slug = "".join(c if c.isalnum() else "-" for c in str(repo))
    for t in (CONFIG / "projects" / slug).rglob("*.jsonl"):
        (out / f"transcript__{t.parent.name[:12]}__{t.name}").write_text(t.read_text())
    print(f"[{tag}] rc={p.returncode} {secs}s model={rec['model']} turns={rec['turns']} ${rec['cost_usd']} "
          f"meter {rec.get('meter_start')} -> {rec.get('meter_end')} edited={len(rec['edited'])}", flush=True)


if __name__ == "__main__":
    main()
