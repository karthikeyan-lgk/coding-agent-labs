#!/usr/bin/env python3
"""Turn the raw OTel export into the numbers on screen.

Usage: python3 -I analyze.py        # writes out/requests.csv and out/summary.md, prints the tables

- Request size = input_tokens + cache_read_tokens + cache_creation_tokens of one api_request event: everything the
  model was sent for that request.
- First request of a turn = the lowest event.sequence in that turn (lab.turn); its size before any tool output is
  the cleanest view of what the session carries into the turn.
- Skill use = a tool_decision / tool_result event with tool_name "Skill".
"""
import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import median

LAB = Path(__file__).resolve().parent
OUT = LAB / "out"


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


def main() -> None:
    evs = events()
    reqs = []
    skill_uses = defaultdict(list)
    for e in evs:
        key = (e.get("lab.arm"), int(e.get("lab.run") or 0))
        if e.get("event.name") == "api_request":
            n = sum(int(e.get(k) or 0) for k in ("input_tokens", "cache_read_tokens", "cache_creation_tokens"))
            reqs.append({"arm": key[0], "run": key[1], "turn": int(e["lab.turn"]), "seq": int(e.get("event.sequence", 0)),
                         "skills": e.get("lab.skillset"), "n_skills": e.get("lab.skills"), "request_tokens": n,
                         "input": int(e.get("input_tokens") or 0), "cache_read": int(e.get("cache_read_tokens") or 0),
                         "cache_write": int(e.get("cache_creation_tokens") or 0), "output": int(e.get("output_tokens") or 0),
                         "cost_usd": float(e.get("cost_usd") or 0), "model": e.get("model"), "source": e.get("query_source")})
        elif e.get("event.name") == "tool_result" and e.get("tool_name") == "Skill":
            skill_uses[key].append(int(e["lab.turn"]))
    reqs.sort(key=lambda r: (r["arm"], r["run"], r["turn"], r["seq"]))
    with (OUT / "requests.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(reqs[0]))
        w.writeheader()
        w.writerows(reqs)

    # per run: first request of each turn, and the run's totals
    runs = defaultdict(dict)
    totals = defaultdict(lambda: {"tokens": 0, "calls": 0, "cost": 0.0})
    for r in reqs:
        k = (r["arm"], r["run"])
        runs[k].setdefault(r["turn"], r["request_tokens"])
        totals[k]["tokens"] += r["request_tokens"] + r["output"]
        totals[k]["calls"] += 1
        totals[k]["cost"] += r["cost_usd"]

    lines = ["| run | skills | first request of each turn | calls | tokens (all requests) | cost $ | Skill used at turn |",
             "|---|---|---|---|---|---|---|"]
    for k in sorted(runs):
        firsts = " · ".join(f"{runs[k][t]:,}" for t in sorted(runs[k]))
        sk = next(r["skills"] for r in reqs if (r["arm"], r["run"]) == k)
        lines.append(f"| {k[0]}_{k[1]} | {sk} | {firsts} | {totals[k]['calls']} | {totals[k]['tokens']:,} | "
                     f"{totals[k]['cost']:.3f} | {skill_uses.get(k) or '-'} |")

    # arm medians of the first request of turn 1 (the listing cost shows up here, before any work)
    by_arm = defaultdict(list)
    for k, t in runs.items():
        by_arm[k[0]].append(t.get(1, 0))
    lines += ["", "| arm | runs | median first request of turn 1 |", "|---|---|---|"]
    for arm in sorted(by_arm):
        lines.append(f"| {arm} | {len(by_arm[arm])} | {median(by_arm[arm]):,.0f} |")
    r4 = OUT / "r4.jsonl"
    if r4.exists():
        rows = [json.loads(l) for l in r4.read_text().splitlines() if l.strip()]
        g = defaultdict(list)
        for r in rows:
            g[(r["task"], r["arm"])].append(r)
        lines += ["", "Part 4: did the matching skill change the result? (graded by r4/tools/grade.py)", "",
                  "| task | arm | passed | median tokens | median calls | median s | Skill tool used |", "|---|---|---|---|---|---|---|"]
        for k in sorted(g):
            v = g[k]
            used = sum(skill_uses.get((f"r4_{k[0]}_{k[1]}", r["run"]), []) != [] for r in v)
            lines.append(f"| {k[0]} | {k[1]} | {sum(r['pass'] for r in v)}/{len(v)} | {median(r['tokens'] for r in v):,.0f} | "
                         f"{median(r['num_turns'] or 0 for r in v):.0f} | {median(r['secs'] for r in v):.1f} | {used}/{len(v)} |")
    text = "\n".join(lines) + "\n"
    (OUT / "summary.md").write_text("# Skills cost runs\n\nRequest = input + cache read + cache write.\n\n" + text)
    print(text)


if __name__ == "__main__":
    main()
