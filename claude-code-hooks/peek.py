#!/usr/bin/env python3
"""Quick look at out/telemetry.json: span names, hook spans, hook and tool_decision events. Prints no identity."""
import collections
import json
import sys

KEEP = ("decision", "source", "tool_name", "hook_event", "hook_name", "num_hooks", "num_blocking", "num_success",
        "num_non_blocking_error", "duration_ms", "total_duration_ms", "cost_usd", "lab.run", "lab.arm")


def attrs(x):
    return {a["key"]: (list(a["value"].values())[0] if a["value"] else None) for a in x.get("attributes", [])}


names, logs = collections.Counter(), collections.Counter()
for line in open(sys.argv[1] if len(sys.argv) > 1 else "out/telemetry.json"):
    d = json.loads(line)
    for rs in d.get("resourceSpans", []):
        for ss in rs["scopeSpans"]:
            for s in ss["spans"]:
                names[s["name"]] += 1
                if "hook" in s["name"]:
                    a = attrs(s)
                    a["duration_ms"] = round((int(s["endTimeUnixNano"]) - int(s["startTimeUnixNano"])) / 1e6, 1)
                    print("SPAN", s["name"], {k: v for k, v in a.items() if k in KEEP})
    for rl in d.get("resourceLogs", []):
        for sl in rl["scopeLogs"]:
            for r in sl["logRecords"]:
                b = r["body"].get("stringValue", "")
                logs[b] += 1
                if "hook" in b or "tool_decision" in b:
                    a = attrs(r)
                    print("LOG ", b, {k: v for k, v in a.items() if k in KEEP})
print("spans:", dict(names))
print("logs:", dict(logs))
