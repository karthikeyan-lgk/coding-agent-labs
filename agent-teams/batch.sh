#!/usr/bin/env bash
# The remaining recorded sessions, arms and tasks interleaved. Stops at the first run that isn't "done"
# (usage limit, a permission prompt, or the timeout). Run 1 of each arm on task 1 was run by hand first.
set -eu
cd "$(dirname "$0")"
for r in "2 solo 1" "2 team 1" "1 solo 2" "1 team 2" "2 solo 2" "2 team 2" "1 solo 3" "1 team 3" "2 solo 3" "2 team 3"; do
  python3 -I run_arm.py $r
done
echo done
