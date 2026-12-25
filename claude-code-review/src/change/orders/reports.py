"""Numbers for the finance team."""
import sqlite3
from datetime import date


def daily_sales(conn: sqlite3.Connection, restaurant_id: int, day: date) -> int:
    """What a restaurant earned on one of its business days, after refunds, in cents."""
    row = conn.execute(
        "SELECT COALESCE(SUM(paid_cents - refunded_cents), 0) AS total FROM orders"
        " WHERE restaurant_id = ? AND business_day = ? AND status IN ('delivered', 'partly_refunded')",
        (restaurant_id, day.isoformat()),
    ).fetchone()
    return row["total"]
