#!/usr/bin/env bash
# R5, added after the first R3 results (every arm kept all five planted facts): do details Claude *read* survive?
# Runs after batch.sh. Same 5-hour guard.
set -u
cd "$(dirname "$0")"
while pgrep -f "batch.sh" >/dev/null; do sleep 30; done
GUARD=${GUARD:-70}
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
for n in 1 2 3; do
  run r5_detail_auto $n --window 100000
  run r5_detail_none $n
done
echo "=== done R5 at $(date +%T), 5h=$(pct)%"
