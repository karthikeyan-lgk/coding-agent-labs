#!/usr/bin/env bash
# One headless Claude Code run of one tiny job on a fresh Django copy, measured with Claude Code's own OpenTelemetry.
#   ./run.sh <typo|failing_test> <run number>
# Same isolation as viral_prompts/run.sh: --setting-sources project + --strict-mcp-config, so no user plugins,
# skills, CLAUDE.md or MCP servers leak in. Telemetry goes to the usage-limits Collector (14317), lab_arm=<job>-<run>.
set -euo pipefail
JOB=${1:?job}; RUN=${2:?run}
LAB=$(cd "$(dirname "$0")" && pwd)
BASE=${TJ_RUNS:-$HOME/.cache/tiny-jobs}; DIR="$BASE/$JOB-$RUN"
[ -e "$DIR" ] && { echo "$DIR exists; pick a new run number" >&2; exit 1; }
mkdir -p "$DIR"
python3 "$LAB/prepare.py" "$JOB" "$DIR/django"
# Django's tests need Python >= 3.12 with asgiref + sqlparse, plus tblib so parallel runs can report failures (runs 1-3 of failing_test lacked it); this venv's python is first on PATH for the agent.
VENV="$BASE/venv"; [ -x "$VENV/bin/python" ] || { uv venv -q --python 3.12 "$VENV" && uv pip install -q --python "$VENV/bin/python" "asgiref>=3.13" "sqlparse>=0.5.0" tblib; }
export PATH="$VENV/bin:$PATH" PYTHONPATH="$DIR/django"   # runtests.py imports this copy of django
source "$LAB/../usage-limits/env.sh"
export OTEL_RESOURCE_ATTRIBUTES="lab=tiny_jobs,lab_arm=$JOB-$RUN"
export OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=cumulative  # delta points lost the first value in Prometheus (see otel_totals.py)
MODEL=${TJ_MODEL:-opus}
PROMPT="$(cat "$LAB/prompts/$JOB.txt")"
cd "$DIR/django"
START=$(date +%s)
set +e
timeout 40m claude -p "$PROMPT" --model "$MODEL" \
  --setting-sources project --strict-mcp-config \
  --permission-mode acceptEdits --allowedTools Bash Read Write Edit Glob Grep \
  --output-format stream-json --verbose > "$DIR/session.jsonl" 2> "$DIR/stderr.log"
CODE=$?
set -e
END=$(date +%s)
python3 "$LAB/summarize.py" "$DIR" "$JOB" "$RUN" "$((END-START))" "$CODE" | tee -a "$LAB/out/runs.jsonl"
