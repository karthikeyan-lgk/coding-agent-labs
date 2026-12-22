#!/usr/bin/env bash
# Pilot (user OK 12-18): baseline + security-guidance, to confirm the telemetry (incl. its hidden review sessions).
cd "$(dirname "$0")"
python3 -I drive.py none 1 --plan work --plugins none
python3 -I drive.py sg 1 --plan work --plugins security-guidance
echo PILOTDONE
