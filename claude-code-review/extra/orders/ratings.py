"""Ratings. A customer can rate a delivered order once, with 1 to 5 stars."""
import sqlite3

from orders.models import Order


class RatingRefused(Exception):
    """This order cannot be rated. The message is shown to the customer."""


def rate(conn: sqlite3.Connection, order: Order, stars: int, comment: str) -> None:
    if order.delivered_at is None:
        raise RatingRefused("you can rate an order after it is delivered")
    if conn.execute("SELECT 1 FROM ratings WHERE order_id = ?", (order.id,)).fetchone():
        raise RatingRefused("you have already rated this order")
    conn.execute(
        "INSERT INTO ratings (order_id, restaurant_id, stars, comment) VALUES (?, ?, ?, ?)",
        (order.id, order.restaurant_id, stars, comment),
    )


def summary(conn: sqlite3.Connection, restaurant_id: int) -> dict:
    """How many customers rated the restaurant, and the average with one decimal. No ratings, no average."""
    row = conn.execute(
        "SELECT COUNT(*) AS ratings, AVG(stars) AS average FROM ratings WHERE restaurant_id = ?", (restaurant_id,)
    ).fetchone()
    average = round(row["average"], 1) if row["ratings"] else None
    return {"ratings": row["ratings"], "average": average}


def latest(conn: sqlite3.Connection, restaurant_id: int, limit: int = 10) -> list[dict]:
    """The newest ratings that have a comment. Order numbers stay private."""
    rows = conn.execute(
        "SELECT stars, comment FROM ratings WHERE restaurant_id = ? AND comment != '' ORDER BY id DESC LIMIT ?",
        (restaurant_id, limit),
    )
    return [dict(row) for row in rows]
