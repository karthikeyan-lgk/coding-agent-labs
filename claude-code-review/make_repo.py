#!/usr/bin/env python3
"""Builds the small service and the pull request that gets reviewed.

  python3 -I make_repo.py <folder> [--bugs all|none|1,4,7] [--review-md]

<folder>/orders-service   a git clone. `main` is the service; `partial-refunds` is the change and is checked out.
<folder>/origin.git       its `origin`

The change lives once in src/change, with both versions of every planted line between markers:

  #>>BUG n
  the planted lines
  #--CLEAN
  the correct lines
  #<<

Bug 9 has no marker: with it, the change simply does not touch orders/reports.py. The markers never reach the repo.
"""
import argparse
import os
import re
import subprocess
from pathlib import Path

LAB = Path(__file__).resolve().parent
BASE, CHANGE = LAB / "src" / "base", LAB / "src" / "change"
ALL = tuple(range(1, 11))
BLOCK = re.compile(r"#>>BUG (\d+)\n(.*?)#--CLEAN\n(.*?)#<<\n", re.S)


def tree(root: Path) -> dict[str, str]:
    return {str(p.relative_to(root)): p.read_text() for p in sorted(root.rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts}


def change(bugs) -> dict[str, str]:
    """The files the pull request adds or replaces, with the given bugs planted."""
    files = {}
    for name, text in tree(CHANGE).items():
        text = BLOCK.sub(lambda m: m[2] if int(m[1]) in bugs else m[3], text)
        assert "#>>" not in text and "#--CLEAN" not in text and "#<<" not in text, name
        files[name] = text
    if 9 in bugs:
        del files["orders/reports.py"]
    return files


def write(root: Path, files: dict[str, str]) -> None:
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)


def build(folder: Path, bugs, review_md: bool = False) -> Path:
    repo, origin = folder / "orders-service", folder / "origin.git"
    repo.mkdir(parents=True)
    env = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null"}

    def git(*args, at=repo, day=None):
        e = dict(env)
        if day:
            e["GIT_AUTHOR_DATE"] = e["GIT_COMMITTER_DATE"] = f"{day} +0000"
        subprocess.run(["git", *args], cwd=at, env=e, check=True, capture_output=True, text=True)

    def commit(message, day, *paths):
        git("add", *(paths or (".",)))
        git("commit", "-m", message, day=day)

    git("init", "-b", "main")
    git("config", "user.name", "Mira Shah")
    git("config", "user.email", "mira@example.com")
    base = tree(BASE)
    write(repo, base)
    commit("Orders service: order page and cancellations", "2026-11-03T10:12:00")
    if review_md:
        write(repo, {"REVIEW.md": (LAB / "REVIEW.md").read_text()})
        commit("Add our review rules", "2026-11-16T09:30:00")
    subprocess.run(["git", "clone", "--bare", str(repo), str(origin)], env=env, check=True, capture_output=True)
    git("remote", "add", "origin", str(origin))
    git("fetch", "origin")
    git("remote", "set-head", "origin", "main")
    git("branch", "--set-upstream-to=origin/main", "main")

    git("checkout", "-b", "partial-refunds")
    write(repo, change(bugs))
    commit("Refunds: schema and store", "2026-11-24T14:05:00", "orders/db.py", "orders/models.py", "orders/store.py")
    commit("Refund part of an order, following the policy", "2026-11-25T16:40:00", "docs",
           "orders/refunds.py", *([] if 9 in bugs else ["orders/reports.py"]))
    commit("Refund endpoints and tests", "2026-11-26T11:20:00")
    return repo


def parse(text: str):
    return ALL if text == "all" else () if text == "none" else tuple(int(n) for n in text.split(","))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", type=Path)
    ap.add_argument("--bugs", default="all", type=parse)
    ap.add_argument("--review-md", action="store_true")
    a = ap.parse_args()
    print(build(a.folder, a.bugs, a.review_md))
