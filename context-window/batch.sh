#!/usr/bin/env bash
# Every run in order. Stops before a run if the 5-hour limit is at or above GUARD % (latest status-line reading).
# R1 and R2 run at Claude Code's default auto-compact window; R3 and R4 at CLAUDE_CODE_AUTO_COMPACT_WINDOW=100000.
# K=2: the R3 pilot (run 0) auto-compacted on its 3rd module read at 100K, so manual/handoff fill 2 first.
set -u
cd "$(dirname "$0")"
GUARD=${GUARD:-70}; W=100000; K=${K:-2}
pct() { cat out/meter/*.jsonl 2>/dev/null | python3 -c '
import json, sys, time
rs = [json.loads(l) for l in sys.stdin if l.strip()]
r = max(rs, key=lambda r: r["ts"]) if rs else {}
print(0 if (r.get("five_hour_resets_at") or 0) < time.time() else int(r.get("five_hour_pct") or 0))'; }
run() {
  local p; p=$(pct)
  while [ "$p" -ge "$GUARD" ]; do echo "WAIT before $*: 5-hour limit at $p% (guard $GUARD%)"; sleep 900; p=$(pct); done
  echo "=== $* at $(date +%T), 5h=$p%"
  python3 -I drive.py "$@" || echo "FAILED: $*"
}
run r1_fill 1
run r2_big 1
for n in 1 2 3; do
  run r3_auto $n --window $W
  run r3_manual $n --window $W --fill $K
  run r3_handoff $n --window $W --fill $K
done
for n in 1 2 3; do
  run r4_default $n --window $W
  run r4_clear $n --window $W
  run r4_targeted $n --window $W --claude-md claude_md_targeted.md
  run r4_sparseread $n --window $W --sparseread
done
echo "=== done at $(date +%T), 5h=$(pct)%"
