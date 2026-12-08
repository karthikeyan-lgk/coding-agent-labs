#!/usr/bin/env python3
"""Replay the incident folder's OTLP JSON traces into the lab Collector (-> Jaeger :26686), the human view.
Usage: load_traces.py <case dir>. Jaeger keeps them in memory, so run it again after a restart.
The traces are dated Fri 2026-11-20 13:15-14:30 UTC: pick that range in Jaeger's search."""
import json, sys, urllib.request
from pathlib import Path
d = json.loads((Path(sys.argv[1]) / "traces/checkout_traces.otlp.json").read_text())
n = 0
for rs in d["resourceSpans"]:
    spans = rs["scopeSpans"][0]["spans"]
    for i in range(0, len(spans), 500):
        body = {"resourceSpans": [dict(rs, scopeSpans=[dict(rs["scopeSpans"][0], spans=spans[i:i + 500])])]}
        req = urllib.request.Request("http://127.0.0.1:24318/v1/traces", json.dumps(body).encode(), {"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=30).read()
        n += len(spans[i:i + 500])
print("spans sent", n)
