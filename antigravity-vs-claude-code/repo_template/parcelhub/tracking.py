from __future__ import annotations

from . import events
from .models import Parcel


def status(parcel: Parcel) -> str:
    if not parcel.events:
        return "created"
    _, kind, _ = events.parse(parcel.events[-1])
    return kind


def history(parcel: Parcel) -> list[tuple[str, str]]:
    out = []
    for line in parcel.events:
        at, kind, place = events.parse(line)
        out.append((f"{at:%d %b %H:%M}", f"{kind.replace('_', ' ')} at {place}"))
    return out
