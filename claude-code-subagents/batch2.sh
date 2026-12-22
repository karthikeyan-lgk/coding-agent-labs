#!/usr/bin/env bash
# Batch 2 (user OK 12-22): chat runs 2 and 3 per arm, arms interleaved. Opus 5.5 high.
cd "$(dirname "$0")"
d() { python3 -I drive.py "$@" || echo "FAILED: $*"; }
for n in 2 3; do for arm in main sub haiku; do d $arm $n --plan chat; done; done
echo BATCHDONE
