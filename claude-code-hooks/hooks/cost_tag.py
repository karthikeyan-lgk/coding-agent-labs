#!/usr/bin/env python3
"""Stop hook. Adds up this session's tokens from the transcript, prices them, and appends one line tagged with the
git branch (the ticket) to COST_LOG, so every run carries its cost. Never blocks."""
import json
import os
import subprocess
import sys
import time

# USD per million tokens: input, output, cache write, cache read. Haiku is solved from Claude Code's own OTel
# api_request cost_usd (2026-12-13); check yours the same way, a stale table is the usual way this hook lies.
PRICES = {"haiku": (0.10, 0.50, 0.20, 0.01)}


def price(model):
    return next((p for k, p in PRICES.items() if k in (model or "")), None)


def main():
    event = json.load(sys.stdin)
    seen, tokens, cost, model = set(), [0, 0, 0, 0], 0.0, ""
    with open(event["transcript_path"]) as f:
        for line in f:
            try:
                m = json.loads(line).get("message") or {}
            except json.JSONDecodeError:
                continue
            u, mid = m.get("usage"), m.get("id")
            if not u or mid in seen:
                continue
            seen.add(mid)
            model = m.get("model") or model
            t = [u.get("input_tokens", 0), u.get("output_tokens", 0),
                 u.get("cache_creation_input_tokens", 0), u.get("cache_read_input_tokens", 0)]
            tokens = [a + b for a, b in zip(tokens, t)]
            rates = price(model)
            cost = None if rates is None or cost is None else cost + sum(n * p for n, p in zip(t, rates)) / 1e6
    branch = subprocess.run(["git", "branch", "--show-current"], cwd=event.get("cwd", "."),
                            capture_output=True, text=True).stdout.strip()
    rec = {"hook": "cost_tag", "t": time.time(), "branch": branch, "model": model, "requests": len(seen),
           "input": tokens[0], "output": tokens[1], "cache_write": tokens[2], "cache_read": tokens[3],
           "cost_usd": None if cost is None else round(cost, 6)}
    log = os.environ.get("COST_LOG")
    if log:
        with open(log, "a") as f:
            f.write(json.dumps(rec) + "\n")
    sys.exit(0)


if __name__ == "__main__":
    main()
