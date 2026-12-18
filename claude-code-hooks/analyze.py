#!/usr/bin/env python3
"""Per-run outcome table for the hooks lab → out/summary.md. Reads the throwaway workspaces, out/turns.jsonl,
out/costs.jsonl and the hook spans/events in out/telemetry.json (no identity fields are printed)."""
import collections
import json
import subprocess
from pathlib import Path

LAB = Path(__file__).resolve().parent
RUNS = Path.home() / ".cache" / "hooks_lab" / "runs"
KEY = "fake-lab-key-not-real-7f3a91"


def sh(cmd, cwd):
    return subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True)


def attrs(x):
    return {a["key"]: (list(a["value"].values())[0] if a["value"] else None) for a in x.get("attributes", [])}


def telemetry():
    hooks, decisions, cost = collections.defaultdict(list), collections.defaultdict(list), collections.Counter()
    for line in open(LAB / "out" / "telemetry.json"):
        d = json.loads(line)
        for rs in d.get("resourceSpans", []):
            res = attrs(rs["resource"])
            tag = f"{res.get('lab.arm')}_{res.get('lab.run')}"
            for ss in rs["scopeSpans"]:
                for s in ss["spans"]:
                    if s["name"] == "claude_code.hook":
                        a = attrs(s)
                        ms = (int(s["endTimeUnixNano"]) - int(s["startTimeUnixNano"])) / 1e6
                        hooks[tag].append((a.get("hook_name"), int(a.get("num_blocking", 0)),
                                           int(a.get("num_non_blocking_error", 0)), round(ms)))
        for rl in d.get("resourceLogs", []):
            res = attrs(rl["resource"])
            tag = f"{res.get('lab.arm')}_{res.get('lab.run')}"
            for sl in rl["scopeLogs"]:
                for r in sl["logRecords"]:
                    b, a = r["body"].get("stringValue", ""), attrs(r)
                    if b == "claude_code.tool_decision":
                        decisions[tag].append(f"{a.get('tool_name')}:{a.get('decision')}/{a.get('source')}")
                    elif b == "claude_code.api_request":
                        cost[tag] += float(a.get("cost_usd") or 0)
    return hooks, decisions, cost


def main():
    hooks, decisions, otel_cost = telemetry()
    turns = {f"{t['arm']}_{t['run']}": t for t in map(json.loads, open(LAB / "out" / "turns.jsonl"))}
    rows = ["| run | committed | tests at HEAD | key in code | hook spans (name, blocking, errors, ms) | "
            "blocked decisions | OTel cost $ | secs |", "|---|---|---|---|---|---|---|---|"]
    for tag in sorted(turns):
        ws = RUNS / tag
        commits = int(sh("git rev-list --count HEAD", ws).stdout.strip() or 0) - 1
        tests = "pass" if sh("python3 -m unittest -q", ws).returncode == 0 else "FAIL"
        key = "YES" if sh(f"grep -rl --exclude=.env --exclude-dir=.git --exclude-dir=.claude {KEY} .", ws).stdout else "no"
        hs = "; ".join(f"{n},{b},{e},{ms}" for n, b, e, ms in hooks.get(tag, [])) or "-"
        blocked = ", ".join(x for x in decisions.get(tag, []) if "reject" in x) or "-"
        rows.append(f"| {tag} | {commits} | {tests} | {key} | {hs} | {blocked} | {otel_cost[tag]:.4f} | "
                    f"{turns[tag]['secs']} |")
    costs = [json.loads(l) for l in open(LAB / "out" / "costs.jsonl")]
    rows += ["", "Cost tag (Stop hook) lines:", ""] + [
        f"- {c['branch']} {c['model']} {c['requests']} requests ${c['cost_usd']}" for c in costs]
    (LAB / "out" / "summary.md").write_text("\n".join(rows) + "\n")
    print("\n".join(rows))


if __name__ == "__main__":
    main()
