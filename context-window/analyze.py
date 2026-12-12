#!/usr/bin/env python3
"""Turn the raw OTel export and the session transcripts into the numbers on screen.

Usage: python3 -I analyze.py            # writes out/requests.csv, out/compactions.csv, out/grades.json, prints tables

- Request size = input_tokens + cache_read_tokens + cache_creation_tokens of each main-thread api_request event
  (query_source repl_main_thread). That is everything the model was sent for that request: the window's contents.
- Compactions come from Claude Code's own `compaction` event (trigger, pre_tokens, post_tokens).
- Recall (R3) and the R4 lookups are graded against answer_key.json with fixed regexes, from the transcript text,
  without looking at which arm a run belongs to until the table is printed.
"""
import csv
import json
import re
from collections import defaultdict
from pathlib import Path

LAB = Path(__file__).resolve().parent
OUT = LAB / "out"
KEY = json.loads((LAB / "answer_key.json").read_text())


def attrs(items: list) -> dict:
    return {a["key"]: next(iter(a["value"].values()), None) for a in items}


def otel() -> tuple[list[dict], list[dict]]:
    reqs, comps = [], []
    for line in (OUT / "telemetry.json").read_text().splitlines():
        for rl in json.loads(line).get("resourceLogs", []):
            ra = attrs(rl["resource"]["attributes"])
            for sl in rl["scopeLogs"]:
                for r in sl["logRecords"]:
                    at = {**ra, **attrs(r["attributes"])}
                    ev = at.get("event.name")
                    base = {"plan": at.get("lab.plan"), "run": at.get("lab.run"), "seq": int(at.get("event.sequence", 0)),
                            "ts": at.get("event.timestamp")}
                    if ev == "api_request":
                        n = sum(int(at.get(k) or 0) for k in ("input_tokens", "cache_read_tokens", "cache_creation_tokens"))
                        reqs.append({**base, "source": at.get("query_source"), "model": at.get("model"), "request_tokens": n,
                                     "output_tokens": int(at.get("output_tokens") or 0)})
                    elif ev == "compaction":
                        comps.append({**base, "trigger": at.get("trigger"), "pre_tokens": int(at.get("pre_tokens") or 0),
                                      "post_tokens": int(at.get("post_tokens") or 0)})
    key = lambda r: (r["plan"] or "", int(r["run"] or 0), r["ts"] or "", r["seq"])
    return sorted(reqs, key=key), sorted(comps, key=key)


def exchanges(tag: str) -> list[tuple[str, str]]:
    """(user prompt, assistant reply text) pairs, in order, across every transcript file of a run."""
    pairs: list[list[str]] = []
    files = sorted((OUT / "transcripts").glob(f"{tag}__*.jsonl"), key=lambda p: p.stat().st_mtime)
    events = []
    for f in files:
        events += [json.loads(l) for l in f.read_text().splitlines() if l.strip()]
    events.sort(key=lambda e: e.get("timestamp") or "")
    for e in events:
        msg = e.get("message") or {}
        if e.get("type") == "user" and not e.get("isCompactSummary") and isinstance(msg.get("content"), str):
            pairs.append([msg["content"], ""])
        elif e.get("type") == "assistant" and pairs:
            pairs[-1][1] += "".join(c.get("text", "") for c in msg.get("content", []) if c.get("type") == "text")
    return [tuple(p) for p in pairs]


def grade_recall(tag: str) -> dict:
    reply = next((r for u, r in reversed(exchanges(tag)) if u.startswith("Quick check")), "")
    return {k: bool(re.search(rx, reply, re.I)) for k, rx in KEY["facts"].items()}


def grade_r4(tag: str) -> dict:
    out = {}
    pairs = exchanges(tag)
    for t, k in KEY["r4"].items():
        reply = next((r for u, r in pairs if k["function"] in u), "")
        out[t] = bool(re.search(rf"\b{k['limit']}\b", reply)) and bool(re.search(rf"\b{k['status_bad']}\b", reply, re.I))
    return out


def grade_r5(tag: str) -> dict:
    out = {}
    pairs = exchanges(tag)
    for m, k in KEY["r5"].items():
        reply = next((r for u, r in pairs if u.startswith("From memory") and k["function"] in u), "")
        out[f"{m}.limit"] = bool(re.search(rf"\b{k['limit']}\b", reply))
        out[f"{m}.rule"] = k["rule"] in reply
    return out


def main() -> None:
    reqs, comps = otel()
    with (OUT / "requests.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(reqs[0]))
        w.writeheader(); w.writerows(reqs)
    with (OUT / "compactions.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["plan", "run", "seq", "ts", "trigger", "pre_tokens", "post_tokens"])
        w.writeheader(); w.writerows(comps)

    main_reqs = defaultdict(list)
    for r in reqs:
        if r["source"] == "repl_main_thread":
            main_reqs[(r["plan"], r["run"])].append(r)
    comp_by = defaultdict(list)
    for c in comps:
        comp_by[(c["plan"], c["run"])].append(c)

    grades = {}
    print(f"{'run':<18}{'main reqs':>10}{'max req':>10}{'last req':>10}  compactions (trigger pre->post)")
    for (plan, run), rs in sorted(main_reqs.items()):
        tag = f"{plan}_{run}"
        cs = ", ".join(f"{c['trigger']} {c['pre_tokens']}->{c['post_tokens']}" for c in comp_by[(plan, run)]) or "-"
        print(f"{tag:<18}{len(rs):>10}{max(r['request_tokens'] for r in rs):>10}{rs[-1]['request_tokens']:>10}  {cs}")
        if plan.startswith("r3"):
            grades[tag] = grade_recall(tag)
        elif plan.startswith("r4"):
            grades[tag] = grade_r4(tag)
        elif plan.startswith("r5"):
            grades[tag] = grade_r5(tag)
    (OUT / "grades.json").write_text(json.dumps(grades, indent=1) + "\n")

    print("\nR3 recall (facts kept of 5)")
    for tag, g in sorted(grades.items()):
        if tag.startswith("r3"):
            print(f"  {tag:<16}{sum(g.values())}/5  missed: {[k for k, v in g.items() if not v] or '-'}")
    print("\nR5 details read before compaction (correct of 4)")
    for tag, g in sorted(grades.items()):
        if tag.startswith("r5"):
            print(f"  {tag:<18}{sum(g.values())}/4  missed: {[k for k, v in g.items() if not v] or '-'}")
    print("\nR4 lookups (correct of 10, compactions, largest request, sum of main-thread request tokens)")
    for tag, g in sorted(grades.items()):
        if tag.startswith("r4"):
            plan, run = tag.rsplit("_", 1)
            rs = main_reqs[(plan, run)]
            print(f"  {tag:<18}{sum(g.values())}/10  comp={len(comp_by[(plan, run)])}  "
                  f"max={max(r['request_tokens'] for r in rs)}  total={sum(r['request_tokens'] for r in rs)}")


if __name__ == "__main__":
    main()
