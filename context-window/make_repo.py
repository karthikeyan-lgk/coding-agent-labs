#!/usr/bin/env python3
"""Build the demo repo the context-window runs read: "berthline", a harbour berth-scheduling service.

Usage: python3 make_repo.py <dest-dir> [--modules 32] [--lines 1400]

The code is generated (fixed seed), so no private or third-party code ends up on screen and every run reads
exactly the same bytes. Each module is long on purpose: one full Read of it is a big, known slice of the
context window. docs/berth_events.log is the single big file for the "one big read" run.

The repo gets a project .claude/settings.json with limit_meter.py as the status line and read-only tools
allowed (plus writing HANDOFF.md), so sessions never stop at a permission prompt.
"""
import argparse
import json
import random
import subprocess
from pathlib import Path

LAB = Path(__file__).resolve().parent

AREAS = ["berths", "vessels", "pilots", "tugs", "cranes", "tides", "manifests", "customs", "yard", "gates",
         "reefers", "bunkering", "moorings", "dredging", "weather", "tariffs", "invoices", "crews", "permits",
         "inspections", "lashing", "stowage", "rail", "trucks", "anchorage", "locks", "buoys", "radio",
         "waste", "security", "slots", "audit", "alerts", "reports", "tracking", "quays"]
VERBS = ["assign", "release", "score", "check", "plan", "merge", "split", "delay", "price", "rank", "flag", "settle"]
NOUNS = ["window", "slot", "call", "draft", "shift", "queue", "hold", "notice", "lane", "batch", "quota", "gap"]

FUNC = '''

def {name}(items: list[dict], limit: int = {limit}) -> dict:
    """{doc}

    Rule {rule}: entries above {limit} are moved to the overflow list, and the
    rest are ranked by {key} before {area} hands them on.
    """
    kept: list[dict] = []
    overflow: list[dict] = []
    for item in items:
        value = int(item.get("{key}", 0))
        if value > limit:
            overflow.append(item)
            continue
        if value % {mod} == {rem}:
            item = dict(item, flagged=True, reason="{reason}")
        kept.append(item)
    kept.sort(key=lambda it: (it.get("{key}", 0), it.get("id", "")))
    total = sum(int(it.get("{key}", 0)) for it in kept)
    return {{
        "kept": kept,
        "overflow": overflow,
        "total": total,
        "rule": "{rule}",
        "status": "{status_ok}" if total <= {cap} else "{status_bad}",
    }}
'''


def module(area: str, rng: random.Random, lines: int) -> str:
    out = [f'"""{area.title()} for berthline.\n\nScheduling rules for {area}: every function takes a list of '
           f'dict entries and returns kept, overflow and a status.\n"""\nfrom __future__ import annotations\n']
    i = 0
    while sum(s.count("\n") for s in out) < lines:
        i += 1
        verb, noun = rng.choice(VERBS), rng.choice(NOUNS)
        out.append(FUNC.format(
            name=f"{verb}_{noun}_{i:03d}", limit=rng.randint(40, 900), area=area,
            doc=f"{verb.title()} the {area} {noun} entries for one shift.", rule=f"{area[:3].upper()}-{rng.randint(100, 999)}",
            key=rng.choice(["minutes", "tonnes", "metres", "slots", "crew", "draft_cm"]), mod=rng.randint(3, 11),
            rem=rng.randint(0, 2), reason=rng.choice(["late", "oversize", "no-pilot", "tide", "hold", "manual"]),
            cap=rng.randint(1000, 20000), status_ok=rng.choice(["ok", "clear", "green"]),
            status_bad=rng.choice(["over", "blocked", "amber", "red"])))
    return "".join(out)


def big_log(rng: random.Random, lines: int) -> str:
    rows = []
    for n in range(lines):
        berth = f"B{rng.randint(1, 24):02d}"
        kind = rng.choices(["ARRIVE", "DEPART", "DELAY", "SHIFT", "HOLD"], [30, 30, 15, 15, 10])[0]
        rows.append(f"2026-11-{1 + n // 400:02d}T{(n * 7) % 24:02d}:{(n * 13) % 60:02d}:00 {berth} {kind:<6} "
                    f"vessel=V{rng.randint(1000, 9999)} tug={rng.randint(0, 3)} draft_cm={rng.randint(600, 1600)} "
                    f"note={rng.choice(['ok', 'wind', 'tide', 'pilot late', 'crane down', 'customs'])}")
    return "\n".join(rows) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("dest")
    ap.add_argument("--modules", type=int, default=32)
    ap.add_argument("--lines", type=int, default=1400)
    ap.add_argument("--log-lines", type=int, default=1900)
    a = ap.parse_args()
    rng = random.Random(1211)
    dest = Path(a.dest)
    pkg = dest / "src" / "berthline"
    pkg.mkdir(parents=True, exist_ok=True)
    (pkg / "__init__.py").write_text('"""berthline: harbour berth scheduling (generated demo code)."""\n')
    for area in AREAS[: a.modules]:
        (pkg / f"{area}.py").write_text(module(area, rng, a.lines))
    (dest / "docs").mkdir(exist_ok=True)
    (dest / "docs" / "berth_events.log").write_text(big_log(rng, a.log_lines))
    (dest / "README.md").write_text("# berthline\n\nHarbour berth scheduling. One module per area under src/berthline/.\n")
    (dest / ".claude").mkdir(exist_ok=True)
    settings = {
        "statusLine": {"type": "command", "command": f"python3 {LAB / 'limit_meter.py'}"},
        "permissions": {"allow": ["Read", "Grep", "Glob", "Write(HANDOFF.md)", "Edit(HANDOFF.md)"]},
    }
    (dest / ".claude" / "settings.json").write_text(json.dumps(settings, indent=2) + "\n")
    subprocess.run(["git", "init", "-q"], cwd=dest, check=True)
    subprocess.run(["git", "add", "-A"], cwd=dest, check=True)
    subprocess.run(["git", "-c", "user.name=lab", "-c", "user.email=lab@example.invalid", "commit", "-qm", "berthline"],
                   cwd=dest, check=True)


if __name__ == "__main__":
    main()
