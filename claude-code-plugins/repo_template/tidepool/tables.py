from dataclasses import dataclass
from datetime import datetime


@dataclass
class Entry:
    when: datetime
    height_m: float
    kind: str  # "high" or "low"


def parse_line(line):
    when, height, kind = line.split(",")
    return Entry(datetime.fromisoformat(when.strip()), float(height), kind.strip())


def load(path):
    with open(path) as f:
        return [parse_line(l) for l in f if l.strip() and not l.startswith("#")]


def highest_tide(entries):
    return max(entries, key=lambda e: e.height_m)


def tides_on(entries, day):
    return [e for e in entries if e.when.date() == day]
