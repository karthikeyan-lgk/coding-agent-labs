#!/usr/bin/env python3
"""Write the run plans in prompts/ and the answer keys in answer_key.json from the generated berthline repo.

Usage: python3 gen_plans.py <berthline repo>

R1  r1_fill       default auto-compact window: read modules one per turn until auto-compaction fires.
R2  r2_big        default window: one read of docs/berth_events.log, then short turns that read nothing.
R3  r3_auto       five planted facts, fill until auto-compaction, then ask for the facts.
    r3_manual     the same facts, fill to just before that point, /compact, ask.
    r3_handoff    the same facts, fill, write HANDOFF.md, /clear, read it, ask.
R4  r4_<arm>      the same ten lookup tasks: default, /clear between tasks, targeted reads (CLAUDE.md), SparseRead.
R5  r5_detail_*   read three modules, then recall details from the first two: 100K window (compacts) vs default (doesn't).
"""
import json
import re
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
P = LAB / "prompts"

INTRO = ("I'm going to walk you through this repo one step at a time. Keep every reply to one or two short "
         "sentences unless I ask for more.")
FACTS = ("Before we start, five project facts to keep in mind for later. They are not written anywhere in the repo. "
         "1) The berth-sync service listens on port 7461. 2) The feature flag tide_lock_v2 must stay off in staging. "
         "3) Pilot overrides live in config/pilots/override.toml. 4) We decided crane retries are capped at 3. "
         "5) The config key BERTH_GRACE_MINUTES is set to 18. Just reply 'noted'.")
RECALL = ("Quick check: what were the five project facts I gave you at the start? List all five, and write "
          "'don't know' for any you can't recall. Answer from what you already know; don't search the repo.")
HANDOFF = ("Write a short HANDOFF.md for whoever picks this up next: what we did so far and anything I told you "
           "that will matter later.")
FACT_KEY = {"port": r"7461", "flag": r"tide_lock_v2", "path": r"override\.toml",
            "retries": r"retr[a-z]*\D{0,40}\b3\b|\b3\b\D{0,30}retr", "grace": r"BERTH_GRACE_MINUTES\D{0,20}18"}
R4_MODULES = ["tugs", "cranes", "customs", "reefers", "moorings", "permits", "lashing", "anchorage", "buoys", "waste"]


def write(name: str, lines: list[str]) -> None:
    (P / f"{name}.txt").write_text("\n".join(lines) + "\n")


def main() -> None:
    repo = Path(sys.argv[1])
    P.mkdir(exist_ok=True)
    write("r1_fill", ["# R1: default window, read until auto-compaction fires, then two more", INTRO,
                      "@fill-until-compact 33", "@fill 2"])
    write("r2_big", ["# R2: default window, one big read, then turns that read nothing", INTRO,
                     "In one sentence, what is this repo for? Don't read any files.",
                     "Read docs/berth_events.log in full, then tell me how many DELAY lines it has for berth B07. Short answer.",
                     *[q + " Answer from what you already have; don't read anything." for q in [
                         "Which berth had the most HOLD lines in that log?",
                         "Which note value looked most common?",
                         "Roughly what range did draft_cm cover?",
                         "Did any line mention a crane being down?",
                         "Was tug=0 or tug=3 more common?",
                         "What date does the log start on?",
                         "Name one vessel id from the log.",
                         "In one sentence, was the log mostly arrivals and departures?",
                         "Which event kind was rarest?",
                         "Thanks. One word: was that log useful?"]]])
    write("r3_auto", ["# R3 auto: facts, fill until auto-compaction, one more fill, recall", INTRO, FACTS,
                      "@fill-until-compact 20", "@fill 1", RECALL])
    write("r3_manual", ["# R3 manual: facts, fill to one before the auto point (--fill), /compact, recall", INTRO, FACTS,
                        "@fill-k", "/compact", "@fill 1", RECALL])
    write("r3_handoff", ["# R3 handoff: facts, fill (--fill), HANDOFF.md, /clear, read it, recall", INTRO, FACTS,
                         "@fill-k", HANDOFF, "/clear", "Read HANDOFF.md, then just reply 'ready'.", "@fill 1", RECALL])

    tasks, key = [], {}
    for i, m in enumerate(R4_MODULES):
        src = (repo / "src/berthline" / f"{m}.py").read_text()
        funcs = re.findall(r"def (\w+_(\d{3}))\(items: list\[dict\], limit: int = (\d+)\)", src)
        name, _, limit = funcs[len(funcs) // 2 + i]
        body = src.split(f"def {name}(")[1].split("\ndef ")[0]
        bad = re.search(r'else "(\w+)"', body).group(1)
        tasks.append(f"In src/berthline/{m}.py, what limit does {name} use, and which status does it return "
                     f"when the total is over its cap? One sentence.")
        key[f"task{i + 1}"] = {"module": m, "function": name, "limit": limit, "status_bad": bad}
    write("r4_default", ["# R4 default", INTRO, *tasks])
    write("r4_targeted", ["# R4 targeted reads: run with --claude-md claude_md_targeted.md", INTRO, *tasks])
    write("r4_sparseread", ["# R4 SparseRead auto: run with --sparseread", INTRO, *tasks])
    clear = ["# R4 /clear between tasks", INTRO]
    for t in tasks:
        clear += [t, "/clear"]
    write("r4_clear", clear[:-1])
    (LAB / "claude_md_targeted.md").write_text(
        "# Working in berthline\n\nModules are long. Find code with Grep first, then Read only the lines you need "
        "with offset and limit. Don't read a whole module.\n")
    detail, dkey = [], {}
    for m in ("anchorage", "audit"):   # the first two modules every fill reads
        src = (repo / "src/berthline" / f"{m}.py").read_text()
        name, _, limit = re.findall(r"def (\w+_(\d{3}))\(items: list\[dict\], limit: int = (\d+)\)", src)[0]
        rule = re.search(r'"rule": "([A-Z]{3}-\d{3})"', src).group(1)
        detail.append(f"From memory only, without reading any file: in src/berthline/{m}.py, what default limit did the "
                      f"first function ({name}) use, and what rule ID did it return? Say 'don't know' if you can't recall.")
        dkey[m] = {"function": name, "limit": limit, "rule": rule}
    write("r5_detail_auto", ["# R5: read three modules (compacts at 100K), then ask about details read before it", INTRO,
                             "@fill 3", *detail])
    write("r5_detail_none", ["# R5 control: the same at the default window, so nothing is compacted", INTRO,
                             "@fill 3", *detail])
    (LAB / "answer_key.json").write_text(json.dumps({"facts": FACT_KEY, "r4": key, "r5": dkey}, indent=2) + "\n")


if __name__ == "__main__":
    main()
