#!/usr/bin/env python3
"""Checks the answer key before any review runs.

  python3 -I check_key.py      builds 12 versions of the change and runs every proof on each one

Clean version: every bug proof passes. All ten planted: every bug proof fails. One bug planted: only its own proof
fails. In all versions the pull request's own tests pass, the traps pass, and the old bug on main is there.
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))
import make_repo  # noqa: E402

ok = True
print(f"{'version':<12} {'own tests':<10} {'bug proofs that fail':<34} traps  old bug")
for name, bugs in [("clean", ()), ("all", make_repo.ALL), *((f"only {n}", (n,)) for n in make_repo.ALL)]:
    with tempfile.TemporaryDirectory() as tmp:
        repo = make_repo.build(Path(tmp), bugs)
        own = subprocess.run([sys.executable, "-m", "unittest"], cwd=repo, capture_output=True, text=True)
        p = subprocess.run([sys.executable, "-W", "ignore", str(LAB / "proofs" / "proofs.py"), str(repo)],
                           capture_output=True, text=True, cwd=tmp)
        failed = set(re.findall(r"^(?:FAIL|ERROR): test_(bug_\d+|trap_\d|old_bug)", p.stderr, re.M))
    fails = sorted(int(f[4:]) for f in failed if f.startswith("bug_"))
    traps = sorted(f for f in failed if f.startswith("trap"))
    good = own.returncode == 0 and fails == sorted(bugs) and not traps and "old_bug" in failed
    ok &= good
    print(f"{name:<12} {'pass' if own.returncode == 0 else 'FAIL':<10} {str(fails):<34} "
          f"{'ok' if not traps else traps}     {'there' if 'old_bug' in failed else 'gone'}   {'' if good else '<-- WRONG'}")
    if not good:
        print(p.stderr[-1500:], own.stderr[-800:])
print("ANSWER KEY OK" if ok else "ANSWER KEY WRONG")
sys.exit(0 if ok else 1)
