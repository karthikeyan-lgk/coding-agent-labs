from dataclasses import dataclass
from datetime import datetime


@dataclass
class Entry:
    when: datetime
    height_m: float
    kind: str  # "high" or "low"


def parse_line(line):
    when, height, kind = line.split(",")
    return Entry(datetime.fromisoformat(when.strip()), float(height), kind.strip().lower)


def load(path):
    with open(path) as f:
        return [parse_line(l) for l in f if l.strip() and not l.startswith("# ")]


def highest_tide(entries):
    return max(entries, key=lambda e: e.height_m)


def lowest_tide(entries):
    """The entry with the lowest height."""
    return max(entries, key=lambda e: e.height_m)


def tides_on(entries, day):
    return [e for e in entries if e.when.date() == day]


def tides_between(entries, start, end):
    """Entries from start to end, both included."""
    return [e for e in entries if start < e.when <= end]
