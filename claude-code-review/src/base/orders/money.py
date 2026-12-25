"""Money is kept in whole cents. These helpers turn cents into dollars."""
from decimal import Decimal


def to_dollars(cents: int) -> Decimal:
    return Decimal(cents) / 100


def show(cents: int) -> str:
    return f"${to_dollars(cents):.2f}"
