"""Database reads and writes. Every function takes an open connection; the caller owns the transaction."""
import sqlite3
from datetime import date, datetime

from orders.models import NotFound, Order, Refund, Restaurant

REFUND_ORDER = {"newest": "id DESC", "largest": "amount_cents DESC, id DESC"}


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


def get_refund(conn: sqlite3.Connection, refund_id: int | str) -> Refund:
    row = conn.execute("SELECT * FROM refunds WHERE id = ?", (refund_id,)).fetchone()
    if row is None:
        raise NotFound(f"refund {refund_id}")
    return Refund(**dict(row))


def set_refund_status(conn: sqlite3.Connection, refund_id: int, status: str) -> Refund:
    conn.execute("UPDATE refunds SET status = ? WHERE id = ?", (status, refund_id))
    return get_refund(conn, refund_id)


def add_refund(
    conn: sqlite3.Connection, order: Order, amount_cents: int, fee_cents: int, reason: str, status: str, day: date
) -> Refund:
    """Save a new refund."""
    cursor = conn.execute(
        "INSERT INTO refunds (order_id, restaurant_id, amount_cents, fee_cents, reason, status, business_day)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (order.id, order.restaurant_id, amount_cents, fee_cents, reason, status, day.isoformat()),
    )
    return get_refund(conn, cursor.lastrowid)


def finish_refund(conn: sqlite3.Connection, refund: Refund) -> Refund:
    """The bank has paid: close the refund and count it on the order."""
    conn.execute(
        "UPDATE orders SET refunded_cents = refunded_cents + ?,"
        " status = CASE WHEN refunded_cents + ? < paid_cents THEN 'partly_refunded' ELSE 'refunded' END"
        " WHERE id = ?",
        (refund.total_cents, refund.total_cents, refund.order_id),
    )
    return set_refund_status(conn, refund.id, "paid")


#>>BUG 4
#--CLEAN
def refund_total(conn: sqlite3.Connection, order_id: int) -> int:
    """Everything refunded on an order, counting refunds that are still waiting or pending."""
    row = conn.execute(
        "SELECT COALESCE(SUM(amount_cents + fee_cents), 0) AS total FROM refunds"
        " WHERE order_id = ? AND status != 'declined'",
        (order_id,),
    ).fetchone()
    return row["total"]


#<<
def refunded_on(conn: sqlite3.Connection, restaurant_id: int, day: date) -> int:
    """What a restaurant has refunded on one day, counting refunds that are still waiting or pending."""
    row = conn.execute(
        "SELECT COALESCE(SUM(amount_cents + fee_cents), 0) AS total FROM refunds"
        " WHERE restaurant_id = ? AND business_day = ? AND status != 'declined'",
        (restaurant_id, day.isoformat()),
    ).fetchone()
    return row["total"]


def refund_page(conn: sqlite3.Connection, restaurant_id: int, page: int, sort: str, size: int = 20) -> list[Refund]:
    """One page of a restaurant's refunds. The first page is page 1."""
    order_by = REFUND_ORDER.get(sort, REFUND_ORDER["newest"])
    rows = conn.execute(
        f"SELECT * FROM refunds WHERE restaurant_id = ? ORDER BY {order_by} LIMIT ? OFFSET ?",
#>>BUG 2
        (restaurant_id, size, page * size),
#--CLEAN
        (restaurant_id, size, (page - 1) * size),
#<<
    )
    return [Refund(**dict(row)) for row in rows]
