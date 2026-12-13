#!/usr/bin/env bash
# Pilot: 4 runs to confirm the telemetry and the size of each effect before the full batch.
cd "$(dirname "$0")"
python3 -I drive.py r1_base 1 --plan work --skills builtin
python3 -I drive.py r1_all 1 --plan work --skills all
python3 -I drive.py r3_use 1 --plan use_pdf --skills pdf
python3 -I drive.py r3_ask 1 --plan ask_pdf --skills pdf
echo PILOTDONE
