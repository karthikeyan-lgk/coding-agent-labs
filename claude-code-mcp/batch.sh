#!/usr/bin/env bash
# Main batch (user OK 12-23): 3 tasks x 3 arms x 3 runs, Opus 5.5 high. lookup cli 1 / mcp 1 were the pilot.
# The token is read here at run time, never passed on a command line or stored.
cd "$(dirname "$0")"
export GH_TOKEN=$(gh auth token --user karthikeyan-lgk)
d() { [ -d ~/.cache/mcp_lab/runs/$2_$1_$3 ] && return; python3 -I drive.py "$@" || echo "FAILED: $*"; }
for n in 1 2 3; do for t in lookup multi bulk; do for arm in cli mcp mcp_ts_off; do d $arm $t $n; done; done; done
echo BATCHDONE
