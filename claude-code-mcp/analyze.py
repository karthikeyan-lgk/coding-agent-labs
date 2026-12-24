#!/usr/bin/env python3
"""Numbers for the MCP-vs-CLI video, from Claude Code's own OTel export and the graded answers.

  python3 -I analyze.py     # writes out/summary.md, out/runs.csv, out/grades.json

- Per run (one `claude -p` session): every api_request event with this run's lab.task/lab.arm/lab.run.
  First request = the one with the lowest event.sequence; its prompt size = input + cache read + cache write.
  Session tokens = the sum over all requests; cost = Claude Code's cost_usd (API prices; the runs used a Pro login).
- Tool calls and failures: tool_result events (success=false is a failure). GitHub calls = Bash commands that run `gh` (a loop counts once) or mcp_tool on server github.
- Grades: lookup and multi from the final answer with fixed patterns (answer_key.json); bulk from the repo itself
  (make_repo.py diff, taken before the reset): exactly the right issues closed, each with the right comment, nothing else.
"""
import csv
import json
import re
import statistics as st
from collections import defaultdict
from pathlib import Path

LAB = Path(__file__).resolve().parent
OUT = LAB / "out"
KEY = json.loads((LAB / "answer_key.json").read_text())
ARMS = ["cli", "mcp", "mcp_ts_off"]
ARM_NAME = {"cli": "gh CLI", "mcp": "GitHub MCP, tool search on", "mcp_ts_off": "GitHub MCP, tool search off"}
TASKS = ["lookup", "multi", "bulk"]


def attrs(lst):
    return {a["key"]: list(a["value"].values())[0] if a["value"] else None for a in lst}


def events():
    for line in (OUT / "telemetry.json").open():
        d = json.loads(line)
        for rl in d.get("resourceLogs", []):
            res = attrs(rl["resource"]["attributes"])
            for sl in rl["scopeLogs"]:
                for r in sl["logRecords"]:
                    a = attrs(r["attributes"])
                    a.update({k: v for k, v in res.items() if k.startswith("lab")})
                    yield a


def grade(rec):
    t, ans = rec["task"], rec.get("answer") or ""
    if t == "lookup":
        k = KEY["lookup"]
        return bool(re.search(rf"#?\b{k['issue']}\b", ans)) and bool(re.search(rf"\b{k['comments']}\b", ans))
    if t == "multi":
        ok = True
        for row in KEY["multi"]:
            ok &= bool(re.search(rf"#?\b{row['pr']}\b", ans)) and bool(re.search(rf"#{row['fixes']}\b", ans))
            ok &= all(f.split("/")[-1] in ans for f in row["files"])
        closed = [r for r in KEY["multi"] if not r["issue_open"]]
        return ok and all(re.search(rf"#{r['fixes']}\b[^\n]*closed|closed[^\n]*#{r['fixes']}\b", ans, re.I) for r in closed)
    after = rec.get("repo_after")
    if not isinstance(after, list):
        return False
    want = set(KEY["bulk"]["close"])
    closed = {r["n"] for r in after if r["kind"] == "state" and r["x"] == "closed"}
    comments = defaultdict(list)
    for r in after:
        if r["kind"] == "comment":
            comments[r["n"]].append(r.get("body", ""))
    other = [r for r in after if r["kind"] not in ("state", "comment")]
    right_comments = all(any(KEY["bulk"]["comment"][str(n)] in b for b in comments[n]) for n in want)
    return closed == want and set(comments) == want and right_comments and not other


def main():
    recs = {}
    for line in (OUT / "turns.jsonl").open():
        r = json.loads(line)
        recs[(r["task"], r["arm"], int(r["run"]))] = r      # the last record of a re-run wins
    reqs, tools = defaultdict(list), defaultdict(list)
    for e in events():
        if e.get("lab") != "mcp_vs_cli":
            continue
        key = (e.get("lab.task"), e.get("lab.arm"), int(e.get("lab.run")))
        if e.get("event.name") == "api_request":
            reqs[key].append(e)
        elif e.get("event.name") == "tool_result":
            tools[key].append(e)
    rows = []
    for key, rec in sorted(recs.items()):
        rq = sorted(reqs[key], key=lambda e: int(e["event.sequence"]))
        if not rq:
            continue
        size = lambda e: int(e["input_tokens"]) + int(e["cache_read_tokens"]) + int(e["cache_creation_tokens"])
        tr = tools[key]
        gh_calls = [t for t in tr if (t["tool_name"] == "mcp_tool" and '"mcp_server_name":"github"' in (t.get("tool_parameters") or ""))
                    or (t["tool_name"] == "Bash" and re.search(r"(^|[\s;&|(])gh\s", json.loads(t.get("tool_parameters") or "{}").get("full_command", "")))]
        rows.append({
            "task": key[0], "arm": key[1], "run": key[2], "requests": len(rq),
            "first_request_tokens": size(rq[0]), "largest_request_tokens": max(size(e) for e in rq),
            "session_tokens": sum(size(e) + int(e["output_tokens"]) for e in rq),
            "cache_write": sum(int(e["cache_creation_tokens"]) for e in rq),
            "cost_usd": round(sum(float(e["cost_usd"]) for e in rq), 4), "secs": rec["secs"],
            "tool_calls": len(tr), "github_calls": len(gh_calls),
            "tool_search_calls": sum(t["tool_name"] == "ToolSearch" for t in tr),
            "failures": sum(t.get("success") == "false" for t in tr), "correct": grade(rec)})
    with (OUT / "runs.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (OUT / "grades.json").write_text(json.dumps({f"{r['task']}_{r['arm']}_{r['run']}": r["correct"] for r in rows}, indent=1))

    med = lambda xs: st.median(xs) if xs else None
    L = ["# MCP vs CLI: GitHub MCP server vs `gh` in Claude Code", "",
         f"{len(rows)} sessions. Medians per task and arm; cost is Claude Code's cost_usd at API prices.", ""]
    for t in TASKS:
        L += [f"## {t}", "", "| arm | runs | correct | first request | session tokens | cache write | cost | secs | "
              "tool calls | GitHub calls | ToolSearch | failures |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for arm in ARMS:
            rs = [r for r in rows if r["task"] == t and r["arm"] == arm]
            if not rs:
                continue
            m = lambda k: med([r[k] for r in rs])
            L.append(f"| {ARM_NAME[arm]} | {len(rs)} | {sum(r['correct'] for r in rs)}/{len(rs)} | "
                     f"{m('first_request_tokens'):,.0f} | {m('session_tokens'):,.0f} | {m('cache_write'):,.0f} | "
                     f"${m('cost_usd'):.3f} | {m('secs'):.0f} | {m('tool_calls'):g} | {m('github_calls'):g} | "
                     f"{m('tool_search_calls'):g} | {sum(r['failures'] for r in rs)} |")
        L.append("")
    L += ["## All tasks", "", "| arm | correct | total cost (all runs) | median first request |", "|---|---|---|---|"]
    for arm in ARMS:
        rs = [r for r in rows if r["arm"] == arm]
        if rs:
            L.append(f"| {ARM_NAME[arm]} | {sum(r['correct'] for r in rs)}/{len(rs)} | "
                     f"${sum(r['cost_usd'] for r in rs):.2f} | {med([r['first_request_tokens'] for r in rs]):,.0f} |")
    L += ["", "## Every run", "", "| run | correct | first req | session tokens | cost | calls | failures |",
          "|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['task']}_{r['arm']}_{r['run']} | {'yes' if r['correct'] else 'NO'} | "
                 f"{r['first_request_tokens']:,} | {r['session_tokens']:,} | ${r['cost_usd']:.3f} | "
                 f"{r['tool_calls']} | {r['failures']} |")
    (OUT / "summary.md").write_text("\n".join(L) + "\n")
    print("\n".join(L[:40]))


if __name__ == "__main__":
    main()
