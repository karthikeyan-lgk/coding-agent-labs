"""Stamp cards: one stamp for an order, and ten stamps make a full card. See docs/stamp-cards.md."""
import sqlite3
from datetime import datetime, timedelta

STAMPS_ON_A_CARD = 10
MIN_PAID_CENTS = 1_500
KEPT_FOR = timedelta(days=365)


def card(conn: sqlite3.Connection, customer_id: int, restaurant_id: int, now: datetime) -> dict:
    """The stamps of one customer at one restaurant. Money that went back to the customer does not count as paid."""
    row = conn.execute(
        "SELECT COUNT(*) AS stamps FROM orders WHERE customer_id = ? AND restaurant_id = ?"
        " AND delivered_at >= ? AND paid_cents - refunded_cents >= ?",
        (customer_id, restaurant_id, (now - KEPT_FOR).isoformat(), MIN_PAID_CENTS),
    ).fetchone()
    full_cards, stamps = divmod(row["stamps"], STAMPS_ON_A_CARD)
    return {"full_cards": full_cards, "stamps": stamps, "missing": STAMPS_ON_A_CARD - stamps}
