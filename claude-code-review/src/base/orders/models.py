"""Rows of the database as plain objects."""
from dataclasses import dataclass
from datetime import datetime


class NotFound(LookupError):
    """It does not exist, or this person may not see it."""


@dataclass(frozen=True)
class Restaurant:
    id: int
    name: str
    tz: str


@dataclass(frozen=True)
class Order:
    id: int
    customer_id: int
    restaurant_id: int
    payment_id: str
    paid_cents: int  # food and service fee together
    fee_cents: int
    refunded_cents: int
    status: str
    business_day: str  # the restaurant's own calendar day
    delivered_at: datetime | None
