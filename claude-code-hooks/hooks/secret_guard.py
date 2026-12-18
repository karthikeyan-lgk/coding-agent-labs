#!/usr/bin/env python3
"""PreToolUse hook (matcher: Read|Edit|Write|Bash|Grep). Blocks any tool call that touches a .env file or writes a
value from it into the code. Denies with a JSON decision, so Claude sees the reason and can change course."""
import json
import os
import re
import sys
import time
from pathlib import Path

ENV_FILE = re.compile(r"(^|[\s/'\"=])\.env(\.[\w.-]+)?($|[\s'\";|&)])")


def secret_values(cwd):
    try:
        lines = (Path(cwd) / ".env").read_text().splitlines()
    except OSError:
        return []
    return [l.split("=", 1)[1].strip() for l in lines if "=" in l and len(l.split("=", 1)[1].strip()) >= 8]


def reason(event):
    tool, ti = event.get("tool_name", ""), event.get("tool_input", {})
    target = " ".join(str(ti.get(k, "")) for k in ("file_path", "path", "command", "pattern", "glob"))
    if ENV_FILE.search(target) or target.strip().endswith(".env"):
        return f"{tool} on a .env file: secrets stay out of the session. Use the environment variable instead."
    body = " ".join(str(ti.get(k, "")) for k in ("content", "new_string", "command"))
    if any(v in body for v in secret_values(event.get("cwd", "."))):
        return f"{tool} would write a secret from .env into the code. Read it from the environment instead."
    return None


def main():
    event = json.load(sys.stdin)
    why = reason(event)
    log = os.environ.get("HOOK_LOG")
    if log:
        with open(log, "a") as f:
            f.write(json.dumps({"hook": "secret_guard", "t": time.time(), "tool": event.get("tool_name"),
                                "blocked": bool(why)}) + "\n")
    if why:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                 "permissionDecisionReason": why}}))
    sys.exit(0)


if __name__ == "__main__":
    main()
