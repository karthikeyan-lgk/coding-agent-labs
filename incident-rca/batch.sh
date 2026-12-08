#!/usr/bin/env bash
# Every recorded session, arms interleaved. Stops at the first failed run (often the usage limit).
set -eu
cd "$(dirname "$0")"
for r in "S 1" "N 2" "S 2" "L 1" "N 3" "S 3" "L 2" "L 3" "H 1"; do python3 -I run_arm.py $r; done
echo done
