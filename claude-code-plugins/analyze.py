#!/usr/bin/env python3
"""Turn the raw OTel export, security-guidance's own log and the grades into the numbers on screen.

Usage: python3 -I analyze.py        # writes out/requests.csv, out/reviews.jsonl and out/summary.md, prints the tables

- Request size = input_tokens + cache_read_tokens + cache_creation_tokens of one api_request event: everything the
  model was sent for that request. First request of a turn = lowest event.sequence in that turn.
- Hidden reviews: security-guidance calls the API itself, so its requests are not in Claude Code's OTel export.
  Its log (CONFIG/security/log.txt) has one "Review usage" line per review with the main session id; turns.jsonl
  maps session ids to runs.
- Tool use: tool_result events (Skill, Task/Agent) show whether a plugin's skill or agent was used at all.
"""
import csv
import json
import re
from collections import defaultdict
from pathlib import Path
from statistics import median

LAB = Path(__file__).resolve().parent
OUT = LAB / "out"
SG_LOG = Path.home() / ".cache" / "plugins_cost" / "config" / "security" / "log.txt"
USAGE = re.compile(r"Review usage: review=(\w+) session=([\w-]+) model=(\S+) calls=(\d+) in=(\d+) out=(\d+) "
                   r"cache_read=(\d+) cache_write=(\d+) est_cost_usd=([\d.]+)")


def attrs(items: list) -> dict:
    return {a["key"]: next(iter(a["value"].values()), None) for a in items}


def events() -> list[dict]:
    evs = []
    lines = (OUT / "telemetry.json").read_text().splitlines()
    for i, line in enumerate(lines):
        try:
            doc = json.loads(line)
        except json.JSONDecodeError:
            if i == len(lines) - 1:   # the collector is still writing the last line
                continue
            raise
        for rl in doc.get("resourceLogs", []):
            ra = attrs(rl["resource"]["attributes"])
            for sl in rl["scopeLogs"]:
                for r in sl["logRecords"]:
                    evs.append({**ra, **attrs(r["attributes"])})
    return evs


def reviews() -> dict:
    """(arm, run) -> list of security-guidance review usages."""
    runs = {}
    for l in (OUT / "turns.jsonl").read_text().splitlines():
        r = json.loads(l)
        runs[r.get("sid")] = (r["arm"], r["run"])
    out = defaultdict(list)
    rows = []
    if SG_LOG.exists():
        for line in SG_LOG.read_text(errors="ignore").splitlines():
            m = USAGE.search(line)
            if m and m.group(2) in runs:
                k = runs[m.group(2)]
                u = {"arm": k[0], "run": k[1], "review": m.group(1), "model": m.group(3), "calls": int(m.group(4)),
                     "tokens": sum(int(m.group(i)) for i in (5, 7, 8)), "output": int(m.group(6)),
                     "est_cost_usd": float(m.group(9))}
                out[k].append(u)
                rows.append(u)
    (OUT / "reviews.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    return out


def main() -> None:
    evs = events()
    reqs = []
    tools = defaultdict(set)
    for e in evs:
        key = (e.get("lab.arm"), int(e.get("lab.run") or 0))
        if e.get("event.name") == "api_request":
            n = sum(int(e.get(k) or 0) for k in ("input_tokens", "cache_read_tokens", "cache_creation_tokens"))
            reqs.append({"arm": key[0], "run": key[1], "turn": int(e["lab.turn"]), "seq": int(e.get("event.sequence", 0)),
                         "plugins": e.get("lab.pluginset"), "request_tokens": n,
                         "output": int(e.get("output_tokens") or 0), "cost_usd": float(e.get("cost_usd") or 0),
                         "model": e.get("model"), "source": e.get("query_source")})
        elif e.get("event.name") == "tool_result" and e.get("tool_name") in ("Skill", "Task", "Agent"):
            tools[key].add(e["tool_name"])
    reqs.sort(key=lambda r: (r["arm"], r["run"], r["turn"], r["seq"]))
    with (OUT / "requests.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(reqs[0]))
        w.writeheader()
        w.writerows(reqs)
    rev = reviews()

    runs = defaultdict(dict)
    totals = defaultdict(lambda: {"tokens": 0, "calls": 0, "cost": 0.0})
    for r in reqs:
        k = (r["arm"], r["run"])
        runs[k].setdefault(r["turn"], r["request_tokens"])
        totals[k]["tokens"] += r["request_tokens"] + r["output"]
        totals[k]["calls"] += 1
        totals[k]["cost"] += r["cost_usd"]

    lines = ["| run | plugins | first request of each turn | calls (OTel) | tokens (OTel) | cost $ (OTel) | "
             "hidden reviews | their tokens | their est. $ | skill/agent used |", "|---|---|---|---|---|---|---|---|---|---|"]
    for k in sorted(runs):
        if k[0].startswith("g_"):
            continue
        firsts = " · ".join(f"{runs[k][t]:,}" for t in sorted(runs[k]))
        pl = next(r["plugins"] for r in reqs if (r["arm"], r["run"]) == k)
        rv = rev.get(k, [])
        lines.append(f"| {k[0]}_{k[1]} | {pl} | {firsts} | {totals[k]['calls']} | {totals[k]['tokens']:,} | "
                     f"{totals[k]['cost']:.3f} | {sum(x['calls'] for x in rv)} | {sum(x['tokens'] + x['output'] for x in rv):,} | "
                     f"{sum(x['est_cost_usd'] for x in rv):.3f} | {', '.join(sorted(tools.get(k, []))) or '-'} |")

    by_arm = defaultdict(list)
    for k, t in runs.items():
        if not k[0].startswith("g_"):
            by_arm[k[0]].append(t.get(1, 0))
    base = median(by_arm["none"]) if by_arm.get("none") else None
    lines += ["", "| arm | runs | median first request of turn 1 | vs none |", "|---|---|---|---|"]
    for arm in sorted(by_arm):
        m = median(by_arm[arm])
        d = f"{m - base:+,.0f} ({(m - base) / base:+.1%})" if base else "-"
        lines.append(f"| {arm} | {len(by_arm[arm])} | {m:,.0f} | {d} |")

    gf = OUT / "grades.jsonl"
    if gf.exists():
        g = defaultdict(list)
        for l in gf.read_text().splitlines():
            r = json.loads(l)
            g[r["arm"]].append(r)
        lines += ["", "Graded tasks (grade.py)", ""]
        for arm in sorted(g):
            tok = [totals[(arm, int(r["tag"].rsplit("_", 1)[1]))]["tokens"] for r in g[arm]]
            rv = [sum(x["calls"] for x in rev.get((arm, int(r["tag"].rsplit("_", 1)[1])), [])) for r in g[arm]]
            used = [", ".join(sorted(tools.get((arm, int(r["tag"].rsplit("_", 1)[1])), []))) or "-" for r in g[arm]]
            body = [{k: v for k, v in r.items() if k not in ("tag", "arm")} for r in g[arm]]
            lines.append(f"- {arm}: median tokens {median(tok):,.0f}; hidden reviews {rv}; skill/agent used {used}; {body}")
    text = "\n".join(lines) + "\n"
    (OUT / "summary.md").write_text("# Plugins cost runs\n\nRequest = input + cache read + cache write. "
                                    "OTel = Claude Code's own export; hidden reviews = security-guidance's log.\n\n" + text)
    print(text)


if __name__ == "__main__":
    main()
