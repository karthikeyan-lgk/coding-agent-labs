#!/usr/bin/env bash
# Cost batch (user OK 12-18): every arm x 2 runs, Opus 5.5 high. none_1 and sg_1 are the pilot.
cd "$(dirname "$0")"
d() { python3 -I drive.py "$@" || echo "FAILED: $*"; }
d none 2 --plan work --plugins none
d sg 2 --plan work --plugins security-guidance
for n in 1 2; do
  d hud $n --plan work --plugins claude-hud
  d sp $n --plan work --plugins superpowers
  d prt $n --plan work --plugins pr-review-toolkit
  d fd $n --plan work --plugins frontend-design
  d all $n --plan work --plugins all
done
echo BATCHDONE
