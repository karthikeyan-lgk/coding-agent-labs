#!/usr/bin/env python3
"""Rebuild running totals from the Collector's file export, for Grafana.

Claude Code sends its metrics with DELTA temporality. The Collector's Prometheus exporter only adds deltas together
while each point starts where the last one ended, so whenever a series goes quiet for a while (a teammate waiting, the
lead sleeping) the count starts again and Prometheus shows less than was spent. out/telemetry.json keeps every delta,
so this script adds them up per series and writes OpenMetrics that promtool backfills into Prometheus:

    python3 replay.py > out/replay.om
    docker cp out/replay.om teams-prometheus-1:/tmp/replay.om
    docker exec teams-prometheus-1 promtool tsdb create-blocks-from openmetrics /tmp/replay.om /prometheus
    docker restart teams-prometheus-1

Series get source="replay" so they never mix with the live ones.
"""
import json
from collections import defaultdict
from pathlib import Path

OUT = Path(__file__).resolve().parent / "out"
NAMES = {"claude_code.token.usage": "claude_code_token_usage_tokens", "claude_code.cost.usage": "claude_code_cost_usage_USD"}
KEEP = ("query_source", "type", "model")


def kv(attrs):
    return {a["key"]: next(iter(a["value"].values())) for a in attrs or []}


points = defaultdict(list)          # (metric, labels) -> [(t_seconds, delta)]
for line in open(OUT / "telemetry.json"):
    for rm in json.loads(line).get("resourceMetrics", []):
        ra = kv(rm["resource"].get("attributes"))
        if ra.get("lab") != "agent_teams":
            continue
        base = {"lab_task": ra["lab.task"], "lab_arm": ra["lab.arm"], "lab_run": ra["lab.run"], "source": "replay"}
        for sm in rm["scopeMetrics"]:
            for m in sm["metrics"]:
                if m["name"] not in NAMES:
                    continue
                for p in m["sum"]["dataPoints"]:
                    pa = kv(p.get("attributes"))
                    labels = {**base, **{k: str(pa[k]) for k in KEEP if k in pa}}
                    key = (NAMES[m["name"]], tuple(sorted(labels.items())))
                    points[key].append((int(p["timeUnixNano"]) / 1e9, float(p.get("asDouble", p.get("asInt", 0)))))

by_metric = defaultdict(list)
for (name, labels), pts in points.items():
    by_metric[name].append((labels, sorted(pts)))
for name in sorted(by_metric):
    print(f"# TYPE {name} counter")
    for labels, pts in by_metric[name]:
        lab = ",".join(f'{k}="{v}"' for k, v in labels)
        total = 0.0
        for t, v in pts:
            total += v
            print(f"{name}_total{{{lab}}} {total:.6f} {t:.3f}")
print("# EOF")
