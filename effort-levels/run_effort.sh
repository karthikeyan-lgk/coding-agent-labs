#!/usr/bin/env bash
# One run of the cron task at one effort level, headless, traced, then graded on the hidden tests.
#   ./run_effort.sh <low|medium|high|xhigh|max> <run number>      (MODEL=opus by default)
# Fresh folder outside the repo with only TASK.md + test_visible.py; no user plugins, CLAUDE.md or MCP.
# The hidden tests (hidden/, cases from croniter) are copied in only after the agent has finished.
set -euo pipefail
LEVEL=${1:?effort level}; RUN=${2:?run}
LAB=$(cd "$(dirname "$0")" && pwd)
MODEL=${MODEL:-opus}
TASK=${TASK:-task}                 # task = round 1, task2 = round 2 (time zones, L, #)
HID=hidden; [ "$TASK" = task ] || HID="hidden${TASK#task}"
SUF=""; [ "$TASK" = task ] || SUF="-$TASK"
DIR="${EFFORT_RUNS:-$HOME/.cache/effort-runs}/$MODEL-$LEVEL-$RUN$SUF"
[ -e "$DIR" ] && { echo "$DIR exists" >&2; exit 1; }
mkdir -p "$DIR"
cp "$LAB/$TASK/TASK.md" "$LAB/$TASK/test_visible.py" "$DIR/"

export CLAUDE_CODE_ENABLE_TELEMETRY=1 OTEL_METRICS_EXPORTER=otlp OTEL_LOGS_EXPORTER=otlp
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:24317
export OTEL_METRIC_EXPORT_INTERVAL=5000 OTEL_LOGS_EXPORT_INTERVAL=2000
export OTEL_RESOURCE_ATTRIBUTES="lab=effort_levels,lab.effort=$LEVEL,lab.run=$RUN,lab.model=$MODEL,lab.task=$TASK"
unset CLAUDE_CODE_EFFORT_LEVEL   # it would override --effort
export PATH="$HOME/.cache/effort-venv/bin:$PATH"   # python3 + pytest for the agent and the grader

PROMPT="Do the task in TASK.md. Work only in this folder; Python 3 and pytest are installed. Don't ask me questions; make sensible choices and finish."
cd "$DIR"
START=$(date +%s)
set +e
timeout 60m claude -p "$PROMPT" --model "$MODEL" --effort "$LEVEL" \
  --setting-sources project --strict-mcp-config \
  --permission-mode acceptEdits --allowedTools Bash Read Write Edit Glob Grep \
  --output-format stream-json --verbose > session.jsonl 2> stderr.log
CODE=$?
set -e
END=$(date +%s)

# Grade outside the runs folder, so no later run can find the hidden tests or an earlier solution.
G="${EFFORT_GRADES:-$HOME/.cache/effort-grades}/$MODEL-$LEVEL-$RUN$SUF"; mkdir -p "$G"
cp "$DIR/cron_next.py" "$G/" 2>/dev/null || true
cp "$LAB/$HID/test_hidden.py" "$LAB/$HID/cases.json" "$G/"
(cd "$G" && timeout 300 python3 -m pytest -q -p no:cacheprovider test_hidden.py > grade.txt 2>&1) || true

python3 - "$DIR" "$LEVEL" "$RUN" "$MODEL" "$((END-START))" "$CODE" "$G" "$TASK" <<'EOF' | tee -a "$LAB/out/runs.jsonl"
import json, re, sys
def limit_use(path):
    """First and last five-hour / seven-day utilisation the session saw (Pro plan meter, 0-1)."""
    first = last = None
    try:
        for line in open(path):
            try: m = json.loads(line)
            except ValueError: continue
            if m.get("type") == "rate_limit_event":
                w = m.get("rate_limit_info", {}).get("unifiedWindows", {})
                u = (w.get("five_hour", {}).get("utilization"), w.get("seven_day", {}).get("utilization"))
                first = first or u; last = u
    except OSError: pass
    return {"five_hour_start": first and first[0], "five_hour_end": last and last[0],
            "seven_day_start": first and first[1], "seven_day_end": last and last[1]}
d, level, run, model, secs, code = sys.argv[1:7]
results = []
for line in open(f"{d}/session.jsonl"):
    try: m = json.loads(line)
    except ValueError: continue
    if m.get("type") == "result": results.append(m)
res = results[-1] if results else {}
mu = {}
for v in res.get("modelUsage", {}).values():
    for k, n in v.items():
        if isinstance(n, (int, float)): mu[k] = mu.get(k, 0) + n
g = open(sys.argv[7] + "/grade.txt").read()
passed = int((re.search(r"(\d+) passed", g) or [0, 0])[1]); failed = int((re.search(r"(\d+) failed", g) or [0, 0])[1])
errors = int((re.search(r"(\d+) error", g) or [0, 0])[1])
print(json.dumps({"model": model, "effort": level, "run": run, "exit": int(code), "wall_s": int(secs),
    "turns": sum(r.get("num_turns") or 0 for r in results), "cost_usd": res.get("total_cost_usd"),
    "input": mu.get("inputTokens"), "cache_read": mu.get("cacheReadInputTokens"),
    "cache_write": mu.get("cacheCreationInputTokens"), "output": mu.get("outputTokens"),
    "hidden_passed": passed, "hidden_failed": failed + errors, "task": sys.argv[8], "hidden_total": (lambda c: len(c["cases"]) + len(c["invalid"]) + (2 if "naive_start_must_raise" in c else 0))(json.load(open(sys.argv[7] + "/cases.json"))), **limit_use(f"{d}/session.jsonl")}))
EOF
# Archive the finished run outside the runs folder: the next run starts with no siblings to look at.
A="${EFFORT_ARCHIVE:-$HOME/.cache/effort-archive}"; mkdir -p "$A" && mv "$DIR" "$A/"
