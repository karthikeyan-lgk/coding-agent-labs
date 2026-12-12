"""Delivery date rules.

A parcel is collected at the depot on its dispatch day if it arrives on a weekday before
CUTOFF_HOUR; otherwise it is collected on the next weekday. It is delivered on the weekday
after collection. There is no weekend delivery.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

CUTOFF_HOUR = 17
SATURDAY, SUNDAY = 5, 6


def next_weekday(d: date) -> date:
    d = d + timedelta(days=1)
    while d.weekday() >= SATURDAY:
        d = d + timedelta(days=1)
    return d


def collection_day(dispatched_at: datetime) -> date:
    d = dispatched_at.date()
    if d.weekday() == SATURDAY:
        return d + timedelta(days=2)
    if d.weekday() == SUNDAY:
        return d
    if dispatched_at.hour > CUTOFF_HOUR:
        return next_weekday(d)
    return d


def delivery_date(dispatched_at: datetime) -> date:
    return next_weekday(collection_day(dispatched_at))
