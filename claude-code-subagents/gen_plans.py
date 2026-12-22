#!/usr/bin/env python3
"""Build the repo the Subagents runs read, then write the prompts and the answer key from its source.

Usage: python3 -I gen_plans.py            # repo in ~/.cache/subagents_lab/repo, prompts/ and answer_key.json here

The repo is "berthline" from ../context_window/make_repo.py (fixed seed), cut to 16 modules of 600 lines, so one
full Read of a module is a known slice of context (about 9K tokens). Every answer is parsed from the generated code.

Jobs:
  small  one lookup: the default limit and rule of one function (one file)
  chat   turn 1: read 12 modules in full and give one row per module (the large read);
         turns 2-11: ten short follow-ups about details the turn-1 table does not hold
"""
import json
import random
import re
import shutil
import subprocess
from pathlib import Path

LAB = Path(__file__).resolve().parent
REPO = Path.home() / ".cache" / "subagents_lab" / "repo"
MODULES = 16
LINES = 600
ORDER = ["berths", "vessels", "pilots", "tugs", "cranes", "tides", "manifests", "customs", "yard", "gates",
         "reefers", "bunkering", "dredging", "weather", "tariffs"]   # the first 12 without a tie on the top limit

DEF = re.compile(r"^def (\w+)\(items: list\[dict\], limit: int = (\d+)\) -> dict:", re.M)


def functions(path: Path) -> list[dict]:
    text = path.read_text()
    starts = [m.start() for m in DEF.finditer(text)] + [len(text)]
    out = []
    for a, b in zip(starts, starts[1:]):
        block = text[a:b]
        m = DEF.match(block)
        rule = re.search(r"Rule ([A-Z]+-\d+):", block)
        key = re.search(r"ranked by (\w+) before", block)
        thr = re.search(r'"status": "(\w+)" if total <= (\d+) else "(\w+)"', block)
        if not (rule and key and thr):
            continue
        out.append({"name": m.group(1), "limit": int(m.group(2)), "rule": rule.group(1), "key": key.group(1),
                    "threshold": int(thr.group(2)), "status": thr.group(3)})
    return out


def main() -> None:
    if REPO.exists():
        shutil.rmtree(REPO)
    REPO.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["python3", "-I", str(LAB.parent / "context_window" / "make_repo.py"), str(REPO),
                    "--modules", str(MODULES), "--lines", str(LINES)], check=True, stdout=subprocess.DEVNULL)
    # the context-window status line and settings are not part of this lab
    shutil.rmtree(REPO / ".claude", ignore_errors=True)
    shutil.rmtree(REPO / ".git", ignore_errors=True)

    src = REPO / "src" / "berthline"
    funcs = {p.stem: functions(p) for p in sorted(src.glob("*.py")) if p.stem != "__init__"}
    if any(len(funcs[m]) != 23 for m in ORDER):
        raise SystemExit("a module did not parse in full")

    def top_untied(m: str) -> bool:
        best = max(f["limit"] for f in funcs[m])
        return sum(f["limit"] == best for f in funcs[m]) == 1
    READ12 = [m for m in ORDER if top_untied(m)][:12]
    rng = random.Random(1222)

    # small job: one function in a module outside the 12
    small_mod = "moorings"
    sf = rng.choice(funcs[small_mod])
    small = (f"What is the default limit of {sf['name']} in src/berthline/{small_mod}.py, and which rule does it "
             f"apply? Answer with the number and the rule ID.")

    # large read: per module, the number of functions and the one with the highest default limit
    table = {}
    for m in READ12:
        top = max(funcs[m], key=lambda f: f["limit"])
        table[m] = {"functions": len(funcs[m]), "top_limit": top["limit"], "top_name": top["name"],
                    "top_rule": top["rule"]}
    big = ("Read these 12 modules in src/berthline/ in full (the whole file, not a search): "
           + ", ".join(f"{m}.py" for m in READ12)
           + ". I will ask about details in them afterwards. For each module give one table row: the number of "
             "functions, and the function with the highest default limit (its name, the limit and its rule ID).")

    # follow-ups: a detail of one function in each of 10 of the 12, never the top-limit function
    follow, keys = [], []
    for m in rng.sample(READ12, 10):
        f = rng.choice([f for f in funcs[m] if f["name"] != table[m]["top_name"]])
        follow.append(f"In {m}.py, what does {f['name']} rank its kept entries by, and above what total "
                      f"does its status change, to what?")
        keys.append({"module": m, "name": f["name"], "key": f["key"], "threshold": f["threshold"], "status": f["status"]})

    (LAB / "prompts").mkdir(exist_ok=True)
    (LAB / "prompts" / "small.txt").write_text("# one lookup in one file\n" + small + "\n")
    (LAB / "prompts" / "chat.txt").write_text("# turn 1: the large read; turns 2-11: follow-ups\n" + big + "\n"
                                              + "\n".join(follow) + "\n")
    key = {"small": {"module": small_mod, **sf}, "table": table, "followups": keys,
           "read12": READ12, "repo": {"modules": MODULES, "lines": LINES}}
    (LAB / "answer_key.json").write_text(json.dumps(key, indent=1) + "\n")
    sizes = {m: (src / f"{m}.py").stat().st_size for m in READ12}
    print(f"repo {REPO}: {len(funcs)} modules; the 12 read: {sum(sizes.values())} bytes "
          f"({min(sizes.values())}-{max(sizes.values())} each)")


if __name__ == "__main__":
    main()
