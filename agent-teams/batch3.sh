#!/usr/bin/env bash
# Task 3 (six modules, sized so one session needs minutes, not seconds): 3 solo and 3 team runs, interleaved.
# Stops at the first run that isn't "done" (usage limit, a permission prompt, or the timeout).
set -eu
cd "$(dirname "$0")"
for r in "3 solo 1" "3 team 1" "3 solo 2" "3 team 2" "3 solo 3" "3 team 3"; do
  python3 -I run_arm.py $r
done
echo done
