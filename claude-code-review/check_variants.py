#!/usr/bin/env python3
"""Checks the variants the same way as check_key.py: own tests pass, and every proof says what it should.

  python3 -I check_variants.py
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))
import make_repo  # noqa: E402
import variants  # noqa: E402

ok = True
for name, bugs, options in [("nodocs", make_repo.ALL, {"policy": False}), ("big", make_repo.ALL, {"big": True}),
                            ("big, no planted bugs", (), {"big": True}), ("lies", make_repo.ALL, {"lies": True})]:
    with tempfile.TemporaryDirectory() as tmp:
        repo = variants.build(Path(tmp), bugs, **options)
        size = subprocess.run(["git", "diff", "--shortstat", "origin/main...HEAD"], cwd=repo, capture_output=True, text=True)
        own = subprocess.run([sys.executable, "-B", "-m", "unittest"], cwd=repo, capture_output=True, text=True)
        p = subprocess.run([sys.executable, "-B", "-W", "ignore", str(LAB / "proofs" / "proofs.py"), str(repo)],
                           capture_output=True, text=True, cwd=tmp)
        failed = set(re.findall(r"^(?:FAIL|ERROR): test_(bug_\d+|trap_\d|old_bug)", p.stderr, re.M))
    fails = sorted(int(f[4:]) for f in failed if f.startswith("bug_"))
    good = own.returncode == 0 and fails == sorted(bugs) and "old_bug" in failed and not any("trap" in f for f in failed)
    ok &= good
    print(f"{name:<22}{size.stdout.strip()}  proofs that fail: {fails}  {'ok' if good else 'WRONG'}")
print("VARIANTS OK" if ok else "VARIANTS WRONG")
sys.exit(0 if ok else 1)
