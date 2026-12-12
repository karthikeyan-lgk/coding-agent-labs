"""Anchorage for berthline.

Scheduling rules for anchorage: every function takes a list of dict entries and returns kept, overflow and a status.
"""
from __future__ import annotations


def rank_queue_001(items: list[dict], limit: int = 559) -> dict:
    """Rank the anchorage queue entries for one shift.

    Rule ANC-628: entries above 559 are moved to the overflow list, and the
    rest are ranked by crew before anchorage hands them on.
    """
    kept: list[dict] = []
    overflow: list[dict] = []
    for item in items:
        value = int(item.get("crew", 0))
        if value > limit:
            overflow.append(item)
            continue
        if value % 6 == 1:
            item = dict(item, flagged=True, reason="late")
        kept.append(item)
    kept.sort(key=lambda it: (it.get("crew", 0), it.get("id", "")))
    total = sum(int(it.get("crew", 0)) for it in kept)
    return {
        "kept": kept,
        "overflow": overflow,
        "total": total,
        "rule": "ANC-628",
        "status": "ok" if total <= 8582 else "blocked",
    }


def rank_lane_002(items: list[dict], limit: int = 706) -> dict:
    """Rank the anchorage lane entries for one shift.

    Rule ANC-702: entries above 706 are moved to the overflow list, and the
    rest are ranked by slots before anchorage hands them on.
    """
