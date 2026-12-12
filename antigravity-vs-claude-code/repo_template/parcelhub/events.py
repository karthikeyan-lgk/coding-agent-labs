from __future__ import annotations

from datetime import datetime

KINDS = ("created", "collected", "at_hub", "out_for_delivery", "delivered", "failed_attempt")


def event(kind: str, place: str, at: datetime) -> str:
    if kind not in KINDS:
        raise ValueError(f"unknown event {kind}")
    return f"{at:%Y-%m-%dT%H:%M} {kind} {place}"


def parse(line: str) -> tuple[datetime, str, str]:
    stamp, kind, place = line.split(" ", 2)
    return datetime.strptime(stamp, "%Y-%m-%dT%H:%M"), kind, place
