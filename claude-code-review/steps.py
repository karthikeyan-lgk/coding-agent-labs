#!/usr/bin/env python3
"""What a review did, step by step:  python3 -I steps.py default_2 [width]"""
import json
import re
import sys
from pathlib import Path

RUNS = Path(__file__).resolve().parent / "out" / "runs"


def steps(name: str) -> list[tuple[str, str]]:
    """(time, command) of every tool call, in order, each once."""
    seen = {}
    for path in sorted((RUNS / name).glob("transcript__*.jsonl")):
        for line in path.read_text().splitlines():
            entry = json.loads(line)
            content = (entry.get("message") or {}).get("content")
            if entry.get("type") != "assistant" or not isinstance(content, list):
                continue
            for block in content:
                if block["type"] == "tool_use":
                    what = block["input"].get("command") or f"{block['name']} {block['input'].get('file_path') or block['input']}"
                    seen.setdefault(block["id"], (entry.get("timestamp", "")[11:19], what))
    return sorted(seen.values())


if __name__ == "__main__":
    width = int(sys.argv[2]) if len(sys.argv) > 2 else 110
    for when, what in steps(sys.argv[1]):
        print(when, re.sub(r"\s+", " ", what)[:width])
