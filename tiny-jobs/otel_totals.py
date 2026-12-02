#!/usr/bin/env python3
"""Tokens per run from Claude Code's own OpenTelemetry metric (claude_code.token.usage), read from the Collector's raw
file, next to Claude Code's usage report (out/runs.jsonl).

Claude Code exports this metric as DELTA points; the Collector's Prometheus exporter dropped the first delta of some
runs, so Prometheus/Grafana under-count them. Summing the raw points matches the report exactly.
usage: otel_totals.py [raw telemetry.json]   prints JSON lines {lab_arm, otel, report}
"""
import json, sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "usage-limits/out/telemetry.json"


def otel():
    tot = defaultdict(float)
    for line in open(RAW):
        try: d = json.loads(line)
        except ValueError: continue
        for rm in d.get("resourceMetrics", []):
            ra = {a["key"]: list(a["value"].values())[0] for a in rm["resource"]["attributes"]}
            if ra.get("lab") != "tiny_jobs": continue
            for sm in rm["scopeMetrics"]:
                for m in sm["metrics"]:
                    if m["name"] == "claude_code.token.usage":
                        assert m["sum"].get("aggregationTemporality") == 1, "expected delta points"
                        for dp in m["sum"]["dataPoints"]: tot[ra["lab_arm"]] += float(dp.get("asDouble") or dp.get("asInt"))
    return tot


if __name__ == "__main__":
    o = otel()
    for l in open(HERE / "out/runs.jsonl"):
        r = json.loads(l); arm = f"{r['job']}-{r['run']}"
        rep = r["input"] + r["cache_read"] + r["cache_write"] + r["output"]
        print(json.dumps({"lab_arm": arm, "otel": int(o.get(arm, 0)), "report": rep}))
