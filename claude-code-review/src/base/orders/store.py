"""Database reads and writes. Every function takes an open connection; the caller owns the transaction."""
import sqlite3
from datetime import datetime

from orders.models import NotFound, Order, Restaurant


def get_restaurant(conn: sqlite3.Connection, restaurant_id: int | str) -> Restaurant:
    row = conn.execute("SELECT * FROM restaurants WHERE id = ?", (restaurant_id,)).fetchone()
    if row is None:
        raise NotFound(f"restaurant {restaurant_id}")
    return Restaurant(**dict(row))


def get_order(conn: sqlite3.Connection, order_id: int | str) -> Order:
    row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if row is None:
        raise NotFound(f"order {order_id}")
    values = dict(row)
    if values["delivered_at"]:
        values["delivered_at"] = datetime.fromisoformat(values["delivered_at"])
    return Order(**values)


def cancel(conn: sqlite3.Connection, order_id: int) -> None:
    """Close the order. The whole payment counts as given back."""
    conn.execute(
        "UPDATE orders SET status = 'cancelled', refunded_cents = paid_cents WHERE id = ?",
        (order_id,),
    )
