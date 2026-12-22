#!/usr/bin/env python3
"""Tables from the recorded runs: out/telemetry.json (Claude Code's own api_request events) and out/turns.jsonl.

Usage: python3 -I analyze.py        # out/requests.csv, out/grades.json, out/summary.md

- Cost and tokens: every api_request event, split by query_source (sdk = the main session in `claude -p`,
  agent:custom = the module-reader subagent).
- Main-chat size: input + cache_read + cache_creation of the largest main-session request in each turn, i.e. what
  the main conversation carries.
- Grades: each answer checked against answer_key.json with fixed patterns (numbers, rule IDs, words).
"""
import csv
import json
import re
from collections import defaultdict
from pathlib import Path
from statistics import median

LAB = Path(__file__).resolve().parent
OUT = LAB / "out"
KEY = json.loads((LAB / "answer_key.json").read_text())
ARMS = ["main", "sub", "haiku"]


def requests() -> list[dict]:
    rows = []
    for line in (OUT / "telemetry.json").open():
        d = json.loads(line)
        for rl in d.get("resourceLogs", []):
            for sl in rl["scopeLogs"]:
                for lr in sl["logRecords"]:
                    at = {a["key"]: list(a["value"].values())[0] for a in lr.get("attributes", [])}
                    if at.get("event.name") != "api_request" or at.get("lab") != "subagents":
                        continue
                    rows.append({"plan": at["lab.plan"], "arm": at["lab.arm"], "run": int(at["lab.run"]),
                                 "turn": int(at["lab.turn"]), "source": at.get("query_source"),
                                 "model": at.get("model"), "input": int(at.get("input_tokens", 0)),
                                 "cache_read": int(at.get("cache_read_tokens", 0)),
                                 "cache_write": int(at.get("cache_creation_tokens", 0)),
                                 "output": int(at.get("output_tokens", 0)), "cost": float(at.get("cost_usd", 0)),
                                 "ts": at.get("event.timestamp")})
    return rows


def has(text: str, *needles) -> bool:
    t = text.replace(",", "")
    return all(re.search(rf"(?<![\w-]){re.escape(str(n))}(?![\w-])", t, re.I) for n in needles)


def grade(turns: list[dict]) -> dict:
    g = {}
    for t in turns:
        k = (t["plan"], t["arm"], t["run"])
        a = t.get("answer") or ""
        if t["plan"] == "small":
            s = KEY["small"]
            g.setdefault(k, {})[t["turn"]] = has(a, s["limit"], s["rule"])
        elif t["turn"] == 1:
            rows = {}
            for m, r in KEY["table"].items():
                line = next((l for l in a.splitlines() if re.search(rf"\b{m}\b", l)), "")
                rows[m] = has(line, r["top_limit"], r["top_rule"], r["top_name"]) and has(line, r["functions"])
            g.setdefault(k, {})[1] = rows
        else:
            f = KEY["followups"][t["turn"] - 2]
            g.setdefault(k, {})[t["turn"]] = has(a, f["key"], f["threshold"], f["status"])
    return g


def main() -> None:
    reqs = requests()
    with (OUT / "requests.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(reqs[0]))
        w.writeheader()
        w.writerows(sorted(reqs, key=lambda r: (r["plan"], r["arm"], r["run"], r["ts"])))
    turns = [json.loads(l) for l in (OUT / "turns.jsonl").open()]
    turns = [t for t in turns if t["rc"] == 0 and not t.get("is_error")]
    grades = grade(turns)
    (OUT / "grades.json").write_text(json.dumps({"|".join(map(str, k)): v for k, v in grades.items()}, indent=1) + "\n")

    per = defaultdict(lambda: defaultdict(float))       # (plan, arm, run) -> source -> cost
    tok = defaultdict(lambda: defaultdict(int))         # (plan, arm, run) -> source -> tokens sent + written
    chat_turn = defaultdict(lambda: defaultdict(float))  # (arm, run) -> turn -> cost
    main_size = defaultdict(lambda: defaultdict(int))   # (arm, run) -> turn -> largest main request
    for r in reqs:
        k = (r["plan"], r["arm"], r["run"])
        src = "main" if r["source"] == "sdk" else ("subagent" if r["source"].startswith("agent") else r["source"])
        per[k][src] += r["cost"]
        tok[k][src] += r["input"] + r["cache_read"] + r["cache_write"] + r["output"]
        if r["plan"] == "chat":
            chat_turn[(r["arm"], r["run"])][r["turn"]] += r["cost"]
            if src == "main":
                size = r["input"] + r["cache_read"] + r["cache_write"]
                main_size[(r["arm"], r["run"])][r["turn"]] = max(main_size[(r["arm"], r["run"])][r["turn"]], size)

    L = ["# Subagents lab: summary", "", "Cost is Claude Code's own `cost_usd` per request (API prices; on a plan it is "
         "what the requests are worth against your limits). Medians over the runs.", ""]
    for plan in ("small", "chat"):
        L += [f"## {plan}", "", "| arm | runs | cost total | main | subagent | tokens main | tokens subagent | correct |",
              "|---|---|---|---|---|---|---|---|"]
        for arm in ARMS:
            ks = sorted(k for k in per if k[0] == plan and k[1] == arm)
            if not ks:
                continue
            tot = [sum(per[k].values()) for k in ks]
            ok = []
            for k in ks:
                gg = grades.get(k, {})
                if plan == "small":
                    ok.append(f"{sum(bool(v) for v in gg.values())}/1")
                else:
                    t1 = sum(gg.get(1, {}).values()) if isinstance(gg.get(1), dict) else 0
                    fu = sum(bool(v) for t, v in gg.items() if t > 1)
                    ok.append(f"{t1}/12+{fu}/10")
            L.append(f"| {arm} | {len(ks)} | ${median(tot):.3f} | ${median(per[k]['main'] for k in ks):.3f} | "
                     f"${median(per[k]['subagent'] for k in ks):.3f} | {median(tok[k]['main'] for k in ks):,.0f} | "
                     f"{median(tok[k]['subagent'] for k in ks):,.0f} | {' '.join(ok)} |")
        L.append("")
    if chat_turn:
        L += ["## chat: cumulative cost and main-chat size by turn (median over runs)", "",
              "| turn | " + " | ".join(f"{a} cum $ | {a} main size" for a in ARMS) + " |",
              "|---|" + "---|---|" * len(ARMS)]
        for turn in range(1, 12):
            cells = []
            for arm in ARMS:
                runs = [r for (a, r) in chat_turn if a == arm]
                if not runs:
                    cells += ["", ""]
                    continue
                cum = median(sum(v for t, v in chat_turn[(arm, r)].items() if t <= turn) for r in runs)
                size = median(main_size[(arm, r)].get(turn, 0) for r in runs)
                cells += [f"${cum:.3f}", f"{size:,.0f}"]
            L.append(f"| {turn} | " + " | ".join(cells) + " |")
        L.append("")
    # per chat run: turn 1 vs follow-ups, and whether the main session sent follow-ups back to the subagent
    L += ["## chat: per run", "", "| arm | run | total | turn 1 | of which subagent | follow-ups | of which subagent "
          "| follow-ups handled by |", "|---|---|---|---|---|---|---|---|"]
    split = defaultdict(lambda: defaultdict(float))
    for r in reqs:
        if r["plan"] == "chat":
            src = "sub" if r["source"].startswith("agent") else "main"
            split[(r["arm"], r["run"])][("t1" if r["turn"] == 1 else "fu", src)] += r["cost"]
    for arm in ARMS:
        for run in sorted(r for (a, r) in split if a == arm):
            v = split[(arm, run)]
            t1, fu = v[("t1", "main")] + v[("t1", "sub")], v[("fu", "main")] + v[("fu", "sub")]
            tr = next((LAB / "out" / "runs" / f"chat_{arm}_{run}").glob("transcript__*.jsonl"), None)
            resend = tr is not None and '"name":"SendMessage"' in tr.read_text()
            how = "-" if arm == "main" else ("the subagent again" if resend else "the main session itself")
            L.append(f"| {arm} | {run} | ${t1 + fu:.3f} | ${t1:.3f} | ${v[('t1', 'sub')]:.3f} | ${fu:.3f} | "
                     f"${v[('fu', 'sub')]:.3f} | {how} |")
    L.append("")
    (OUT / "summary.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
