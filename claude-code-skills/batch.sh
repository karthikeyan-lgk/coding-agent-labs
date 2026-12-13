#!/usr/bin/env bash
# Full batch parts 1-3. Opus 5.5 high unless noted; Haiku 5.5 (default effort) for the overflow arm.
cd "$(dirname "$0")"
d() { python3 -I drive.py "$@" || echo "FAILED: $*"; }
TEN=algorithmic-art,brand-guidelines,canvas-design,docx,frontend-design,mcp-builder,pdf,pptx,skill-creator,xlsx
# R2 first run: tells us Haiku's context window (the listing budget is 1% of it)
d r2_hk_base 1 --plan work --skills builtin --model claude-haiku-5-5 --effort ''
# R1: cost of being installed
d r1_none 1 --plan work --skills none
d r1_none 2 --plan work --skills none
d r1_base 2 --plan work --skills builtin
d r1_one 1 --plan work --skills pdf
d r1_one 2 --plan work --skills pdf
d r1_ten 1 --plan work --skills $TEN
d r1_ten 2 --plan work --skills $TEN
d r1_all 2 --plan work --skills all
# R3: cost after use, small (pdf) and big (skill-creator)
d r3_use 2 --plan use_pdf --skills pdf
d r3_ask 2 --plan ask_pdf --skills pdf
for n in 1 2; do
  d r3_usebig $n --plan use_creator --skills skill-creator
  d r3_askbig $n --plan ask_creator --skills skill-creator
done
# R2 rest: overflow on the smaller window
d r2_hk_base 2 --plan work --skills builtin --model claude-haiku-5-5 --effort ''
d r2_hk_all 1 --plan work --skills all --model claude-haiku-5-5 --effort ''
d r2_hk_all 2 --plan work --skills all --model claude-haiku-5-5 --effort ''
echo BATCHDONE
