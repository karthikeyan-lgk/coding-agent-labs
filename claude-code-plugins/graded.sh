#!/usr/bin/env bash
# Graded tasks (user OK 12-18): each task with and without its plugin, 3 runs each, Opus 5.5 high, then grade.
cd "$(dirname "$0")"
d() { python3 -I drive.py "$@" || echo "FAILED: $*"; }
for n in 1 2 3; do
  d g_sec_on $n --task sec --plugins security-guidance;    d g_sec_off $n --task sec --plugins none
  d g_tdd_on $n --task tdd --plugins superpowers;          d g_tdd_off $n --task tdd --plugins none
  d g_review_on $n --task review --plugins pr-review-toolkit; d g_review_off $n --task review --plugins none
  d g_ui_on $n --task ui --plugins frontend-design;        d g_ui_off $n --task ui --plugins none
done
python3 -I grade.py
echo GRADEDDONE
