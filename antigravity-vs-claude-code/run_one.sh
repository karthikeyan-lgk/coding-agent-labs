#!/usr/bin/env bash
# One run: fresh workspace, one tool, one task, external timer, then the hidden-test grade.
#   ./run_one.sh <cc|agy> <t1|t2|t3> <repeat>
# Models are pinned below (user OK 12-12: matched top tier, high effort on both).
set -euo pipefail
TOOL=$1 TASK=$2 REP=$3
LAB=$(cd "$(dirname "$0")" && pwd)
RUN_ID="${TASK}_${TOOL}_${REP}"
WS="$HOME/avc_runs/$RUN_ID"
CC_MODEL=claude-opus-5-5 CC_EFFORT=high
AGY_MODEL="Gemini 4 Hydrogen (High)"
OTLP=http://127.0.0.1:27317
OTLP_HTTP=http://127.0.0.1:27318  # agy supports only http/protobuf or http/json (its log says so)

[ -e "$WS" ] && { echo "workspace $WS exists; refusing to reuse it"; exit 1; }
mkdir -p "$WS" "$LAB/out/runs"
cp -r "$LAB/repo_template/." "$WS/"
[ "$TASK" != t1 ] && cp "$LAB/tools/dates_fixed.py" "$WS/parcelhub/dates.py"
( cd "$WS" && git init -q && git add -A && git -c user.name=lab -c user.email=lab@localhost commit -qm start )
PROMPT=$(cat "$LAB/prompts/$TASK.txt")
ATTRS="lab=antigravity_vs_cc,run.id=$RUN_ID,run.task=$TASK,run.tool=$TOOL"

start=$(date +%s.%N)
if [ "$TOOL" = cc ]; then
  ( cd "$WS" && env CLAUDE_CODE_ENABLE_TELEMETRY=1 OTEL_METRICS_EXPORTER=otlp OTEL_LOGS_EXPORTER=otlp \
      OTEL_EXPORTER_OTLP_PROTOCOL=grpc OTEL_EXPORTER_OTLP_ENDPOINT=$OTLP \
      OTEL_METRIC_EXPORT_INTERVAL=5000 OTEL_LOGS_EXPORT_INTERVAL=2000 OTEL_RESOURCE_ATTRIBUTES="$ATTRS" \
      claude -p "$PROMPT" --output-format json --model "$CC_MODEL" --effort "$CC_EFFORT" \
        --setting-sources project --strict-mcp-config --dangerously-skip-permissions \
      > "$LAB/out/runs/$RUN_ID.json" 2> "$LAB/out/runs/$RUN_ID.err" ) || echo "claude exit $?"
else
  ( cd "$WS" && env ANTIGRAVITY_OTEL_ENABLED=true ANTIGRAVITY_OTEL_TRACES_EXPORTER=otlp ANTIGRAVITY_OTEL_LOGS_EXPORTER=otlp \
      ANTIGRAVITY_OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf ANTIGRAVITY_OTEL_EXPORTER_OTLP_ENDPOINT=$OTLP_HTTP \
      ANTIGRAVITY_OTEL_EXPORTER_OTLP_INSECURE=true ANTIGRAVITY_OTEL_RESOURCE_ATTRIBUTES="$ATTRS" \
      ANTIGRAVITY_OTEL_SERVICE_NAME=antigravity-cli \
      ~/.local/bin/agy -p "$PROMPT" --output-format json --model "$AGY_MODEL" \
        --dangerously-skip-permissions --new-project \
      > "$LAB/out/runs/$RUN_ID.json" 2> "$LAB/out/runs/$RUN_ID.err" ) || echo "agy exit $?"
fi
end=$(date +%s.%N)
python3 - "$RUN_ID" "$start" "$end" "$LAB/out/runs/timing.jsonl" <<'PY'
import json, sys
rid, s, e, path = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
open(path, "a").write(json.dumps({"run_id": rid, "start": s, "end": e, "wall_s": round(e - s, 1)}) + "\n")
print(f"{rid}: {e - s:.1f} s")
PY
python3 "$LAB/grade.py" "$WS" "$TASK" --run-id "$RUN_ID"
