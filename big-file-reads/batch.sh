#!/usr/bin/env bash
# Every recorded session, files and arms interleaved. Stops at the first failed run (often the usage limit).
# pdf A1 was the first (smoke) run and is part of the set.
set -eu
cd "$(dirname "$0")"
for r in "csv A 1" "pdf D 1" "csv D 1" "pdf B 1" "csv B 1" "pdf C 1" "csv C 1" \
         "pdf A 2" "csv A 2" "pdf D 2" "csv D 2" "pdf B 2" "csv B 2" "pdf C 2" "csv C 2" \
         "pdf A 3" "csv A 3" "pdf D 3" "csv D 3" "pdf B 3" "csv B 3" "pdf C 3" "csv C 3"; do
  [ -d ~/.cache/big_file_reads/runs/$(echo $r | awk '{print $1"_"$2$3}') ] && continue
  nice python3 -I run_arm.py $r
done
echo done
