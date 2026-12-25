"""The list on the kitchen screen."""
import sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo

from orders import slots
from orders.models import Restaurant


def open_orders(conn: sqlite3.Connection, restaurant: Restaurant, now: datetime) -> list[dict]:
    """Every order that still has to go out. Orders without a delivery time come first, then the earliest time."""
    rows = conn.execute(
        "SELECT orders.id, slot_bookings.starts_at FROM orders"
        " LEFT JOIN slot_bookings ON slot_bookings.order_id = orders.id"
        " WHERE orders.restaurant_id = ? AND orders.status = 'paid'"
        " ORDER BY slot_bookings.starts_at IS NOT NULL, slot_bookings.starts_at, orders.id",
        (restaurant.id,),
    ).fetchall()
    zone = ZoneInfo(restaurant.tz)
    screen = []
    for row in rows:
        if row["starts_at"] is None:
            screen.append({"order": row["id"], "deliver": "as soon as possible", "start_now": True})
            continue
        starts_at = datetime.fromisoformat(row["starts_at"])
        screen.append({
            "order": row["id"],
            "deliver": f"{starts_at.astimezone(zone):%a %H:%M}",
            "start_now": now >= starts_at - slots.NOTICE,
        })
    return screen
