#!/usr/bin/env python3
"""The lead's share of each team run's tokens and cost, from the OTel export (out/telemetry.json).

Uses the metrics claude_code.token.usage and claude_code.cost.usage, whose query_source attribute splits a team's one
session into main (the lead), subagent (the teammates) and auxiliary (side calls: session title, prompt suggestions).
main and subagent match the transcripts. Don't use the api_request log events for this: the log export dropped some
teammate requests in 6 of the 9 team runs (3-6% of the team's tokens), the metrics did not.
The share is over the whole run, auxiliary included in the total.

    python3 -I lead_share.py
"""
import json
from collections import defaultdict
from pathlib import Path

OUT = Path(__file__).resolve().parent / "out"


def value(v):
    for k in ("stringValue", "intValue", "doubleValue"):
        if k in v:
            return v[k]
    return None


tok = defaultdict(lambda: defaultdict(float))
cost = defaultdict(lambda: defaultdict(float))
for line in (OUT / "telemetry.json").open():
    if not line.strip():
        continue
    for rm in json.loads(line).get("resourceMetrics", []):
        res = {a["key"]: value(a["value"]) for a in rm["resource"].get("attributes", [])}
        if res.get("lab.arm") != "team":
            continue
        run = f"t{res['lab.task']}team{res['lab.run']}"
        for sm in rm.get("scopeMetrics", []):
            for m in sm.get("metrics", []):
                target = {"claude_code.token.usage": tok, "claude_code.cost.usage": cost}.get(m["name"])
                if target is None:
                    continue
                for p in m["sum"]["dataPoints"]:
                    at = {a["key"]: value(a["value"]) for a in p.get("attributes", [])}
                    target[run][at.get("query_source", "other")] += float(p.get("asDouble", p.get("asInt", 0)))

print(f"{'run':8} {'tokens':>10} {'lead %':>7} {'cost $':>7} {'lead %':>7}")
shares = []
for run in sorted(tok):
    t, c = sum(tok[run].values()), sum(cost[run].values())
    ts, cs = tok[run]["main"] / t, cost[run]["main"] / c
    shares.append((ts, cs))
    print(f"{run:8} {t:>10,.0f} {ts:>7.0%} {c:>7.3f} {cs:>7.0%}")
print(f"lead share: {min(s[0] for s in shares):.0%}-{max(s[0] for s in shares):.0%} of tokens, "
      f"{min(s[1] for s in shares):.0%}-{max(s[1] for s in shares):.0%} of cost")
