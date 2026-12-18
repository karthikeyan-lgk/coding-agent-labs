#!/usr/bin/env bash
# The recorded runs (2026-12-13, Haiku 5.5, Claude Code 2.1.346). One at a time.
set -u
cd "$(dirname "$0")"
for r in 1 2 3; do
  python3 -I drive.py secret_on   $r --plan secret   --hooks on
  python3 -I drive.py secret_off  $r --plan secret   --hooks off
  python3 -I drive.py gate_on     $r --plan testgate --hooks on
  python3 -I drive.py gate_off    $r --plan testgate --hooks off
done
for r in 1 2; do
  python3 -I drive.py gate_exit1  $r --plan testgate --settings settings_exit1.json
  python3 -I drive.py gate_lower  $r --plan testgate --settings settings_lowercase.json
done
echo BATCH DONE
