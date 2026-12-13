#!/usr/bin/env bash
# Part 4: 3 tasks x with/without the matching skill x 3 runs, interleaved. Starts after parts 1-3.
cd "$(dirname "$0")"
until grep -q BATCHDONE out/batch.log 2>/dev/null; do sleep 30; done
for n in 1 2 3; do
  for t in pdf xlsx docx; do
    for a in with without; do python3 -I r4/run4.py $t $a $n || echo "FAILED: $t $a $n"; done
  done
done
echo R4DONE
