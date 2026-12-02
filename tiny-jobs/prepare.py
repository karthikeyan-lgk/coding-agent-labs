#!/usr/bin/env python3
"""Make a fresh Django work copy with exactly one planted change, so every run starts from the same place.

usage: prepare.py <typo|failing_test|failing_test_named> <dest>
Source: Django at ca3f31b255de (the copy the graphify lab uses), no .git and the planted file keeps its original mtime,
so the change can't be found with git diff or find -newer (failing_test runs 4-6 found it by mtime before this fix).
  typo          docs/topics/http/middleware.txt: "just like a view." -> "just like a veiw."  (one swapped letter pair)
  failing_test  django/utils/text.py get_text_list: list_[:-1] -> list_[:-2]                (one character)
  failing_test_named  the same bug; the prompt names the failing test module (control arm)
"""
import os, shutil, sys
from pathlib import Path

SRC = Path(os.environ.get("DJANGO_SRC", Path.home() / ".cache/openrouter-free-lab/repos/django"))
PLANTS = {
    "typo": ("docs/topics/http/middleware.txt", "returns a response, just like a view.", "returns a response, just like a veiw."),
    "failing_test_named": ("django/utils/text.py", '_(", ").join(str(i) for i in list_[:-1]),', '_(", ").join(str(i) for i in list_[:-2]),'),
    "failing_test": ("django/utils/text.py", '_(", ").join(str(i) for i in list_[:-1]),', '_(", ").join(str(i) for i in list_[:-2]),'),
}

def main():
    job, dest = sys.argv[1], Path(sys.argv[2])
    path, old, new = PLANTS[job]
    target = (SRC / path).resolve()

    def copy(src, dst):
        """Copy with metadata; the planted file is written changed in the same pass, so its mtime is the original
        one and its ctime sits in normal copy order (no find -newer / ls -c clue)."""
        if Path(src).resolve() != target: return shutil.copy2(src, dst)
        s = Path(src).read_text()
        assert s.count(old) == 1, f"{path}: planted text not found exactly once"
        Path(dst).write_text(s.replace(old, new)); shutil.copystat(src, dst); return dst

    shutil.copytree(SRC, dest, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"), copy_function=copy)
    assert (dest / path).read_text() != (SRC / path).read_text()


if __name__ == "__main__":
    main()
