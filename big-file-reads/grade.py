#!/usr/bin/env python3
"""Grade every answers file against answer_key.json, blind to the arm.

Each out/answers/<file>_<arm><n>.md is given a random id, graded by rules that only see its text and the key, and
the arm is joined back after grading. Scores per question: 1 right, 0.5 partly right, 0 wrong or missing.
  PDF q1  93.1-style rate: exact value 1.
  PDF q2  supplier and pallet count: both 1, one 0.5.
  PDF q3  % change: within 0.1 point 1; both raw figures quoted but a wrong % 0.5.
  CSV q1  revenue: within 0.5% 1, within 2% 0.5.
  CSV q2  top three SKUs: all three 1, two 0.5.
  CSV q3  order date and status: both 1, one 0.5.
Writes out/grades.json. A human pass reads every 0.5 and 0 before anything goes on screen.

Usage: python3 -I grade.py [--key ~/.cache/big_file_reads/answer_key.json]
"""
import argparse, json, random, re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ap = argparse.ArgumentParser(); ap.add_argument("--key", default=str(Path.home() / ".cache/big_file_reads/answer_key.json"))
key = json.loads(Path(ap.parse_args().key).read_text())


def nums(t):
    return [float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*\.?\d*", t)]


def lines(text):
    ls = [l for l in text.splitlines() if l.strip()]
    out = {}
    for q in (1, 2, 3):
        hit = [l for l in ls if re.match(rf"^\s*(\*\*)?{q}[.)]", l)]
        out[q] = hit[0] if hit else ""
    if not any(out.values()) and len(ls) >= 3:
        out = {1: ls[0], 2: ls[1], 3: ls[2]}
    return out


def grade_pdf(t):
    k = key["pdf"]; L = lines(t); s = {}
    s[1] = 1.0 if k["q1"]["answer"] in nums(L[1]) else 0.0
    sup = k["q2"]["answer"]["supplier"].lower() in L[2].lower(); pal = k["q2"]["answer"]["pallets"] in nums(L[2])
    s[2] = 1.0 if sup and pal else 0.5 if sup or pal else 0.0
    n3 = nums(L[3])
    if any(abs(x - k["q3"]["answer"]) <= 0.1 for x in n3):
        s[3] = 1.0
    else:
        s[3] = 0.5 if k["q3"]["from"] in n3 and k["q3"]["to"] in n3 else 0.0
    return s


def grade_csv(t):
    k = key["csv"]; L = lines(t); s = {}
    want = k["q1"]["answer"]; best = min((abs(x - want) / want for x in nums(L[1]) if x > 1000), default=1)
    s[1] = 1.0 if best <= 0.005 else 0.5 if best <= 0.02 else 0.0
    got = sum(sku in L[2] for sku in k["q2"]["answer"])
    s[2] = 1.0 if got == 3 else 0.5 if got == 2 else 0.0
    d = k["q3"]["answer"]["order_date"] in L[3]; st = k["q3"]["answer"]["status"] in L[3].lower()
    s[3] = 1.0 if d and st else 0.5 if d or st else 0.0
    return s


files = sorted((HERE / "out/answers").glob("*.md"))
rnd = random.Random(); order = files[:]; rnd.shuffle(order)
blind = {f"x{i:02d}": f for i, f in enumerate(order)}
graded = {}
for bid, f in blind.items():              # the grader sees only the blind id, the file type and the text
    kind = f.name.split("_")[0]
    graded[bid] = (grade_pdf if kind == "pdf" else grade_csv)(f.read_text())
res = {}
for bid, f in blind.items():               # join the arm back afterwards
    s = graded[bid]; res[f.stem] = {"q1": s[1], "q2": s[2], "q3": s[3], "score": sum(s.values())}
(HERE / "out/grades.json").write_text(json.dumps(dict(sorted(res.items())), indent=1))
for name, g in sorted(res.items()):
    print(f"{name:8s} {g['q1']:.1f} {g['q2']:.1f} {g['q3']:.1f}  = {g['score']:.1f}/3")
