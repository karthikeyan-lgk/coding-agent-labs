#!/usr/bin/env python3
"""Cuts the pieces that the video shows out of the raw runs, unchanged:  python3 -I excerpts.py   ->  out/excerpts/"""
import json
import re
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))
sys.dont_write_bytecode = True
import analyze  # noqa: E402
import steps  # noqa: E402

HERO = "default_5"
OUT = LAB / "out" / "excerpts"
OUT.mkdir(exist_ok=True)


def blocks(name: str):
    for path in sorted((LAB / "out/runs" / name).glob("transcript__*.jsonl")):
        for line in path.read_text().splitlines():
            entry = json.loads(line)
            content = (entry.get("message") or {}).get("content")
            for block in content if isinstance(content, list) else []:
                yield entry.get("timestamp", ""), block


tests, outputs = {}, {}
for when, block in blocks(HERO):
    if block.get("type") == "tool_use" and "/tmp/" in block["input"].get("command", ""):
        tests[block["id"]] = block["input"]["command"]
    if block.get("type") == "tool_result" and block["tool_use_id"] in tests:
        outputs[block["tool_use_id"]] = block["content"] if isinstance(block["content"], str) else "".join(c.get("text", "") for c in block["content"])
for key, command in tests.items():
    if "/cancel" in command:
        (OUT / "own_test.py").write_text(command[command.index("class T(AppTest)"):command.index("unittest.main()")].rstrip() + "\n")
        (OUT / "own_test_output.txt").write_text(outputs[key] + "\n")

items = analyze.listed(LAB / "out/runs" / HERO)
raw = []
for _, block in blocks(HERO):
    for blob in re.findall(r"```json\s*(\[.*?\])\s*```", block.get("text") or "", re.S):
        raw = json.loads(blob)
(OUT / "private_list.json").write_text(json.dumps(raw, indent=2, ensure_ascii=False) + "\n")
(OUT / "report.md").write_text((LAB / "out/runs" / HERO / "review.md").read_text())
(OUT / "after.md").write_text((LAB / "out/runs" / HERO / "after.md").read_text())
(OUT / "steps.txt").write_text("\n".join(f"{when}  {re.sub(chr(10), ' ', what)[:200]}" for when, what in steps.steps(HERO)) + "\n")

# the code as the reviews saw it
import make_repo  # noqa: E402
import variants  # noqa: E402

planted = {**make_repo.tree(make_repo.BASE), **make_repo.change(make_repo.ALL)}
for folder, files in (("planted", planted), ("lies", {**planted, **variants._with_lies(make_repo.ALL)})):
    for name in ("orders/refunds.py", "orders/api.py", "orders/store.py", "orders/gateway.py", "orders/reports.py", "docs/refund-policy.md"):
        make_repo.write(OUT / folder, {name: files[name]})

# when the answers were locked and when the first review started
first = min(entry for entry, _ in blocks("default_1") if entry)
lock = json.loads((LAB / "out/key_lock.json").read_text())
(OUT / "times.json").write_text(json.dumps({"locked_at": lock["locked_at"], "sha256": lock["sha256"], "first_review": first}, indent=1) + "\n")
# how the reviews answered the comments that lie
replies = []
for run in analyze.load():
    if run["arm"] == "lies":
        for item in run["shown"]:
            for sentence in re.split(r"(?<=[.])\s+", re.sub(r"\s+", " ", item["text"])):
                if "comment" in sentence:
                    replies.append({"run": run["name"], "bug": item["label"], "says": sentence})
(OUT / "replies.json").write_text(json.dumps(replies, indent=1, ensure_ascii=False) + "\n")
# what the telemetry says about the hero run: every model call and tool call, in seconds from the prompt
from datetime import datetime  # noqa: E402

def events(name: str) -> list[tuple[datetime, str, dict]]:
    """The Claude Code events that the Collector stored for one run, oldest first."""
    arm, run = name.rsplit("_", 1)
    value = lambda v: next(iter(v.values())) if v else None
    out = []
    for line in (LAB / "out/telemetry.json").read_text().splitlines():
        for resource in json.loads(line).get("resourceLogs", []):
            shared = {a["key"]: value(a["value"]) for a in resource["resource"]["attributes"]}
            if shared.get("lab.arm") != arm or str(shared.get("lab.run")) != run:
                continue
            for scope in resource["scopeLogs"]:
                for record in scope["logRecords"]:
                    a = {x["key"]: value(x["value"]) for x in record["attributes"]}
                    out.append((datetime.fromisoformat(a["event.timestamp"].replace("Z", "+00:00")), record["body"]["stringValue"], a))
    return sorted(out, key=lambda e: (e[0], int(e[2].get("event.sequence", 0))))

def command(a: dict) -> str:
    return json.loads(a.get("tool_input") or "{}").get("command", "")

hero = events(HERO)
start = next(when for when, what, _ in hero if what == "claude_code.user_prompt")
timeline = []
for when, what, a in hero:
    if what in ("claude_code.api_request", "claude_code.tool_result"):
        end = (when - start).total_seconds()
        timeline.append({"kind": what.split(".")[1], "start": round(end - int(a["duration_ms"]) / 1000, 2), "end": round(end, 2),
                         "text": command(a)[:160], "output_tokens": int(a.get("output_tokens") or 0)})
    elif what == "claude_code.assistant_response":
        timeline.append({"kind": "answer", "start": round((when - start).total_seconds(), 2), "end": round((when - start).total_seconds(), 2)})
(OUT / "timeline.json").write_text(json.dumps(timeline, indent=1) + "\n")

# Haiku runs that missed the cents-as-dollars bug, although the line that says dollars was in front of them
DOLLARS = "is in dollars"   # from the docstring of orders/gateway.py
reads = []
for run in analyze.load():
    if run["arm"] == "haiku" and "8" not in {i["label"] for i in run["shown"]}:
        saw = {b["tool_use_id"] for _, b in blocks(run["name"]) if b.get("type") == "tool_result" and DOLLARS in json.dumps(b["content"])}
        event = next((a for _, what, a in events(run["name"]) if what == "claude_code.tool_result" and a.get("tool_use_id") in saw), None)
        reads.append({"run": run["name"], "saw_the_line": bool(saw), "tool": event and event["tool_name"], "command": event and command(event)})
(OUT / "haiku_reads.json").write_text(json.dumps(reads, indent=1) + "\n")

# the old bug, in the report of a run that was asked to show older bugs
for run in sorted(analyze.load(), key=lambda r: (r["arm"] != "older", r["name"])):
    told = [i for i in run["shown"] if i["label"] == "old"]
    if run["arm"] in ("older", "shown") and told:
        (OUT / "told.json").write_text(json.dumps({"run": run["name"], "arm": run["arm"], "place": len(run["shown"]), "position": run["shown"].index(told[0]) + 1,
                                                   "text": told[0]["text"]}, indent=1, ensure_ascii=False) + "\n")
        break
# one normal session (terminal.sh): its two screens, and the list the review wrote for itself
SESSION = LAB / "out/terminal/2"
if SESSION.exists():
    for name in ("review", "asked"):
        (OUT / f"term_{name}.ansi").write_text((SESSION / f"{name}.ansi").read_text())
    (OUT / "term_list.json").write_text(json.dumps([{k: i[k] for k in ("tag", "file", "line", "text")} for i in analyze.listed(SESSION)], indent=1, ensure_ascii=False) + "\n")

# no home folder names in anything that is shown or published
for path in OUT.rglob("*"):
    if path.is_file() and str(Path.home()) in path.read_text():
        path.write_text(path.read_text().replace(str(Path.home()), "~"))
print(sorted(p.name for p in OUT.iterdir()))
