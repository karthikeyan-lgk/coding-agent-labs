#!/usr/bin/env python3
"""Score one run: which files differ from the clean source (planted file restored = fixed), and nothing else touched.

usage: score.py <typo|failing_test> <work copy>   prints JSON
"""
import filecmp, json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); from prepare import SRC, PLANTS

def changed(a, b, rel=""):
    """Files that differ by content (dircmp alone compares size + mtime, which a same-size edit can pass)."""
    c = filecmp.dircmp(a / rel, b / rel, ignore=["__pycache__", ".pytest_cache"])
    out = [str(Path(rel) / n) for n in c.left_only + c.right_only if not n.endswith(".pyc")]
    out += [str(Path(rel) / n) for n in c.common_files if not filecmp.cmp(a / rel / n, b / rel / n, shallow=False)]
    for d in c.common_dirs: out += changed(a, b, str(Path(rel) / d))
    return out


job, work = sys.argv[1], Path(sys.argv[2])
path, old, new = PLANTS[job]
diff = changed(SRC, work)
fixed = (work / path).read_text() == (SRC / path).read_text()
print(json.dumps({"fixed": fixed, "files_changed_vs_clean": sorted(diff)}))
