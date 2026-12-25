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
    daily_refund_limit_cents: int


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


@dataclass(frozen=True)
class Refund:
    id: int
    order_id: int
    restaurant_id: int
    amount_cents: int  # food
    fee_cents: int  # the part of the service fee that goes back with it
    reason: str
    status: str  # waiting (for a manager), pending (at the bank), paid, declined
    business_day: str

    @property
    def total_cents(self) -> int:
        return self.amount_cents + self.fee_cents
