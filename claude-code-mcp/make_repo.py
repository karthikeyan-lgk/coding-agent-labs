#!/usr/bin/env python3
"""Seed and reset the public sandbox repo the MCP-vs-CLI lab works on.

Usage (token from the environment, never printed or stored):
  GH_TOKEN=$(gh auth token --user karthikeyan-lgk) python3 -I make_repo.py seed    # once: create repo, files, PRs, issues
  GH_TOKEN=... python3 -I make_repo.py reset   # after every run: issue/PR state, comments and main back to the seed
  GH_TOKEN=... python3 -I make_repo.py check   # print any drift from the seed (exit 1 if any)

The seed is fixed (no randomness). out/seed.json records issue numbers, seeded comment ids and main's commit, and
answer_key.json holds the graded answers, both written by `seed`.
"""
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

OWNER, NAME = "karthikeyan-lgk", "mcp-lab-sandbox"
REPO = f"{OWNER}/{NAME}"
LAB = Path(__file__).resolve().parent
SEED = LAB / "out" / "seed.json"
KEY = LAB / "answer_key.json"
API = "https://api.github.com"


def gh(method, path, body=None, ok=(200, 201, 204)):
    req = urllib.request.Request(API + path, None if body is None else json.dumps(body).encode(), method=method,
                                 headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"],
                                          "Accept": "application/vnd.github+json",
                                          "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "mcp-lab"})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                t = r.read()
                return json.loads(t) if t else {}
        except urllib.error.HTTPError as e:
            if e.code in (403, 429, 502) and attempt < 4:
                time.sleep(20 * (attempt + 1))
                continue
            raise SystemExit(f"{method} {path}: HTTP {e.code} {e.read()[:300]!r}")


def pages(path):
    out, page = [], 1
    while True:
        sep = "&" if "?" in path else "?"
        r = gh("GET", f"{path}{sep}per_page=100&page={page}")
        out += r
        if len(r) < 100:
            return out
        page += 1


FILES = {
    "README.md": "# pantry-pal\n\nA tiny recipe and shopping-list app. Test fixture for an agent benchmark: issues and PRs "
                 "here are seeded and reset between runs. Please don't open real issues.\n",
    "src/cart.py": "def line_total(price, qty):\n    return round(price * qty, 1)\n\n\ndef cart_total(lines):\n"
                   "    return sum(line_total(p, q) for p, q in lines)\n",
    "src/search.py": "def find(recipes, term):\n    term = term.lower()\n    return [r for r in recipes if term in r.lower()]\n",
    "src/export.py": "import json\n\n\ndef export(recipes):\n    return json.dumps(recipes)\n",
    "src/auth.py": "SESSION_MINUTES = 30\n\n\ndef expired(age_minutes):\n    return age_minutes > SESSION_MINUTES\n",
    "tests/test_cart.py": "from src.cart import line_total\n\n\ndef test_line_total():\n    assert line_total(2.5, 2) == 5.0\n",
}

# number: (title, labels, body, state, n_comments). Issue numbers are fixed by creation order (PRs come after).
ISSUES = {
    1: ("Add dark mode", ["feature"], "The app is too bright at night.", "open", 1),
    2: ("Cart total off by a few cents", ["bug"], "line_total rounds to one decimal, so 3 x 1.99 shows 6.0.", "open", 2),
    3: ("Document the export format", ["docs"], "What does export() produce?", "open", 0),
    4: ("Search crashes on an empty term", ["bug"], "find(recipes, '') returns everything; with None it crashes.", "open", 5),
    5: ("Search ignores accents", ["bug"], "Searching 'creme' does not find 'Crème brûlée'.", "open", 1),
    6: ("Session expires too early", ["bug"], "SESSION_MINUTES is 30; logins drop mid-recipe.", "open", 2),
    7: ("Export to CSV", ["feature"], "JSON only today. CSV please.", "closed", 6),
    8: ("Add unit tests for search", ["feature"], "There are no tests for src/search.py.", "open", 0),
    9: ("Totals wrong in cart", ["bug", "duplicate"], "Same as #2.", "open", 0),
    10: ("Shopping list sharing", ["feature"], "Share a list with my partner.", "open", 3),
    11: ("App crashes when a recipe has no title", ["bug"], "KeyError on title.", "open", 3),
    12: ("README typo", ["docs"], "'recipie' in the intro.", "closed", 0),
    13: ("Accented recipe names not found", ["bug", "duplicate"], "Same as #5.", "open", 1),
    14: ("Metric/imperial toggle", ["feature"], "Grams vs cups.", "open", 0),
    15: ("Slow search on 10k recipes", ["bug"], "Linear scan; takes seconds.", "open", 2),
    16: ("Login page layout broken on phones", ["bug"], "Button off screen.", "open", 1),
    17: ("Rounding bug in cart", ["bug", "duplicate"], "Same as #2.", "open", 0),
    18: ("Add a CONTRIBUTING guide", ["docs"], "How do I run the tests?", "open", 0),
    19: ("Offline mode", ["feature"], "Use the list without signal.", "open", 2),
    20: ("CSV export please", ["feature", "duplicate"], "Same as #7.", "open", 0),
    21: ("Images not loading", ["bug"], "Broken image icons.", "open", 1),
    22: ("Crash on recipe without ingredients", ["bug"], "Not the same as #11: this one has a title but no ingredients.", "open", 1),
    23: ("Print view", ["feature"], "Printer-friendly recipe page.", "open", 0),
    24: ("Logged out after half an hour", ["bug", "duplicate"], "Same as #6.", "open", 0),
}

PRS = [  # branch, title, body, {path: new content}
    ("fix-cart-rounding", "Round cart lines to cents", "Fixes #2.",
     {"src/cart.py": FILES["src/cart.py"].replace("round(price * qty, 1)", "round(price * qty, 2)")}),
    ("search-accents", "Accent-insensitive search", "Fixes #5.",
     {"src/search.py": "import unicodedata\n\n\ndef _fold(s):\n    return ''.join(c for c in unicodedata.normalize('NFKD', s)"
                       " if not unicodedata.combining(c)).lower()\n\n\ndef find(recipes, term):\n    term = _fold(term)\n"
                       "    return [r for r in recipes if term in _fold(r)]\n",
      "tests/test_search.py": "from src.search import find\n\n\ndef test_accents():\n"
                              "    assert find(['Crème brûlée'], 'creme') == ['Crème brûlée']\n"}),
    ("export-csv", "CSV export", "Fixes #7.",
     {"src/export.py": FILES["src/export.py"] + "\n\ndef export_csv(recipes):\n    return '\\n'.join(recipes)\n",
      "README.md": FILES["README.md"] + "\nExport: JSON (`export`) or CSV (`export_csv`).\n"}),
]


def put_file(path, content, branch, sha=None):
    body = {"message": f"add {path}", "content": base64.b64encode(content.encode()).decode(), "branch": branch}
    if sha:
        body["sha"] = sha
    gh("PUT", f"/repos/{REPO}/contents/{path}", body)


def seed():
    if SEED.exists():
        raise SystemExit("already seeded (out/seed.json exists)")
    gh("POST", "/user/repos", {"name": NAME, "description": "Seeded test fixture for an agent benchmark (issues reset "
                               "between runs).", "private": False, "auto_init": False, "has_wiki": False})
    time.sleep(3)
    for path, content in FILES.items():
        put_file(path, content, "main")
    main_sha = gh("GET", f"/repos/{REPO}/git/ref/heads/main")["object"]["sha"]
    for label, color in (("bug", "d73a4a"), ("feature", "a2eeef"), ("docs", "0075ca"), ("duplicate", "cfd3d7")):
        try:
            gh("POST", f"/repos/{REPO}/labels", {"name": label, "color": color})
        except SystemExit:
            gh("PATCH", f"/repos/{REPO}/labels/{label}", {"color": color})
    comments = {}
    for n in sorted(ISSUES):
        title, labels, body, state, nc = ISSUES[n]
        got = gh("POST", f"/repos/{REPO}/issues", {"title": title, "body": body, "labels": labels})["number"]
        assert got == n, (got, n)
        comments[n] = [gh("POST", f"/repos/{REPO}/issues/{n}/comments",
                          {"body": f"Seen this too ({i + 1})."})["id"] for i in range(nc)]
        if state == "closed":
            gh("PATCH", f"/repos/{REPO}/issues/{n}", {"state": "closed", "state_reason": "completed"})
        time.sleep(1)
    prs = []
    for branch, title, body, files in PRS:
        gh("POST", f"/repos/{REPO}/git/refs", {"ref": f"refs/heads/{branch}", "sha": main_sha})
        for path, content in files.items():
            cur = gh("GET", f"/repos/{REPO}/contents/{path}?ref={branch}", ok=(200,)) if path in FILES else None
            put_file(path, content, branch, cur["sha"] if cur else None)
        prs.append(gh("POST", f"/repos/{REPO}/pulls", {"title": title, "body": body, "head": branch, "base": "main"})["number"])
    SEED.parent.mkdir(exist_ok=True)
    SEED.write_text(json.dumps({"repo": REPO, "main_sha": main_sha, "prs": prs,
                                "comments": {str(k): v for k, v in comments.items()}}, indent=1))
    write_key(prs)
    print("seeded", REPO, "prs", prs)


def write_key(prs):
    open_bugs = [n for n, v in ISSUES.items() if v[3] == "open" and "bug" in v[1] and "duplicate" not in v[1]]
    top = max(open_bugs, key=lambda n: ISSUES[n][4])
    dupes = {n: int(v[2].split("#")[1].rstrip(".")) for n, v in ISSUES.items() if v[2].startswith("Same as #")}
    close = sorted(n for n, o in dupes.items() if ISSUES[o][3] == "open" and ISSUES[n][3] == "open")
    KEY.write_text(json.dumps({
        "lookup": {"issue": top, "comments": ISSUES[top][4], "title": ISSUES[top][0]},
        "multi": [{"pr": pr, "fixes": int(b.split("#")[1].rstrip(".")),
                   "issue_open": ISSUES[int(b.split("#")[1].rstrip("."))][3] == "open", "files": sorted(f)}
                  for pr, (_, _, b, f) in zip(prs, PRS)],
        "bulk": {"close": close, "comment": {str(n): f"Duplicate of #{dupes[n]}" for n in close},
                 "leave_open": sorted(set(dupes) - set(close)) + [22]},
    }, indent=1))


def drift():
    s = json.loads(SEED.read_text())
    issues = {i["number"]: i for i in pages(f"/repos/{REPO}/issues?state=all")}
    out = []
    for n, v in ISSUES.items():
        i = issues.get(n) or gh("GET", f"/repos/{REPO}/issues/{n}")
        if i["state"] != v[3]:
            out.append(("state", n, i["state"]))
        if i["title"] != v[0] or sorted(l["name"] for l in i["labels"]) != sorted(v[1]):
            out.append(("edit", n, None))
        keep = set(s["comments"][str(n)])
        for c in pages(f"/repos/{REPO}/issues/{n}/comments"):
            if c["id"] not in keep:
                out.append(("comment", n, c["id"]))
    for pr in s["prs"]:
        i = issues.get(pr) or gh("GET", f"/repos/{REPO}/issues/{pr}")
        if i["state"] != "open":
            out.append(("pr", pr, i["state"]))
        for c in pages(f"/repos/{REPO}/issues/{pr}/comments"):
            out.append(("comment", pr, c["id"]))
    if gh("GET", f"/repos/{REPO}/git/ref/heads/main")["object"]["sha"] != s["main_sha"]:
        out.append(("main", 0, None))
    return out


def reset():
    s = json.loads(SEED.read_text())
    for kind, n, x in drift():
        if kind == "state":
            v = ISSUES[n]
            gh("PATCH", f"/repos/{REPO}/issues/{n}", {"state": v[3]})
        elif kind == "edit":
            v = ISSUES[n]
            gh("PATCH", f"/repos/{REPO}/issues/{n}", {"title": v[0], "body": v[2], "labels": v[1]})
        elif kind == "comment":
            gh("DELETE", f"/repos/{REPO}/issues/comments/{x}")
        elif kind == "pr":
            gh("PATCH", f"/repos/{REPO}/pulls/{n}", {"state": "open"})
        elif kind == "main":
            gh("PATCH", f"/repos/{REPO}/git/refs/heads/main", {"sha": s["main_sha"], "force": True})
        print("reset", kind, n)
    left = drift()
    print("clean" if not left else f"STILL DRIFTED {left}")
    return not left


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "seed":
        seed()
    elif cmd == "reset":
        sys.exit(0 if reset() else 1)
    elif cmd == "diff":   # JSON for grading: every drift item, with the body of any new comment
        rows = []
        for kind, n, x in drift():
            row = {"kind": kind, "n": n, "x": x}
            if kind == "comment":
                row["body"] = gh("GET", f"/repos/{REPO}/issues/comments/{x}")["body"]
            rows.append(row)
        print(json.dumps(rows))
    elif cmd == "check":
        d = drift()
        print(d or "clean")
        sys.exit(1 if d else 0)
    else:
        raise SystemExit(__doc__)
