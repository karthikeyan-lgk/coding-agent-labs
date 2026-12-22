#!/usr/bin/env bash
# Batch 1 (user OK 12-22): the chat job once per arm, then the rest of the small job. Opus 5.5 high.
# small_main_1 and small_sub_1 were the pilot.
cd "$(dirname "$0")"
d() { python3 -I drive.py "$@" || echo "FAILED: $*"; }
d main 1 --plan chat
d sub 1 --plan chat
d haiku 1 --plan chat
d haiku 1 --plan small
for n in 2 3; do for arm in main sub haiku; do d $arm $n --plan small; done; done
echo BATCHDONE
