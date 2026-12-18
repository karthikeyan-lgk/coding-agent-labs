#!/usr/bin/env python3
"""PreToolUse hook (matcher: Bash). Before any `git commit`, runs the test suite; if a test fails, exit 2 blocks the
commit and the failing lines go back to Claude on stderr."""
import json
import os
import re
import subprocess
import sys
import time

COMMIT = re.compile(r"\bgit\b[^|;&]*\bcommit\b")


def main():
    event = json.load(sys.stdin)
    cmd = event.get("tool_input", {}).get("command", "")
    if not COMMIT.search(cmd):
        sys.exit(0)
    t0 = time.time()
    p = subprocess.run([sys.executable, "-m", "unittest", "-q"], cwd=event.get("cwd", "."),
                       capture_output=True, text=True, timeout=120)
    log = os.environ.get("HOOK_LOG")
    if log:
        with open(log, "a") as f:
            f.write(json.dumps({"hook": "test_gate", "t": t0, "secs": round(time.time() - t0, 2),
                                "tests_passed": p.returncode == 0}) + "\n")
    if p.returncode != 0:
        tail = "\n".join((p.stderr or p.stdout).strip().splitlines()[-15:])
        print(f"Commit blocked: the tests fail. Fix them first.\n{tail}", file=sys.stderr)
        sys.exit(1)   # MISTAKE: exit 1 is a non-blocking error
    sys.exit(0)


if __name__ == "__main__":
    main()
