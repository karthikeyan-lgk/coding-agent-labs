"""Delivery slots of 30 minutes. See docs/delivery-slots.md."""
import sqlite3
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from orders import clock
from orders.models import Order, Restaurant

SLOT = timedelta(minutes=30)
NOTICE = timedelta(minutes=45)  # the kitchen needs this long before a slot starts
AHEAD = timedelta(days=14)  # nobody can choose a time later than this
ORDERS_PER_SLOT = 4


class SlotRefused(Exception):
    """This order cannot have this slot. The message is shown to the customer."""


def day_slots(conn: sqlite3.Connection, restaurant: Restaurant, day: date) -> list[datetime]:
    """All slots of one business day, as UTC start times. Empty when the restaurant is closed that day."""
    hours = conn.execute(
        "SELECT opens, closes FROM opening_hours WHERE restaurant_id = ? AND weekday = ?",
        (restaurant.id, day.weekday()),
    ).fetchone()
    if hours is None:
        return []
    zone = ZoneInfo(restaurant.tz)
    start = datetime.combine(day, time.fromisoformat(hours["opens"]), zone).astimezone(timezone.utc)
    closes = datetime.combine(day, time.fromisoformat(hours["closes"]), zone).astimezone(timezone.utc)
    slots = []
    while start + SLOT <= closes:
        slots.append(start)
        start += SLOT
    return slots


def booked(conn: sqlite3.Connection, restaurant_id: int, starts_at: datetime) -> int:
    """How many orders hold this slot. Cancelled orders give their place back."""
    row = conn.execute(
        "SELECT COUNT(*) AS orders FROM slot_bookings JOIN orders ON orders.id = slot_bookings.order_id"
        " WHERE slot_bookings.restaurant_id = ? AND slot_bookings.starts_at = ? AND orders.status != 'cancelled'",
        (restaurant_id, starts_at.isoformat()),
    ).fetchone()
    return row["orders"]


def slot_of(conn: sqlite3.Connection, order_id: int) -> datetime | None:
    row = conn.execute("SELECT starts_at FROM slot_bookings WHERE order_id = ?", (order_id,)).fetchone()
    return datetime.fromisoformat(row["starts_at"]) if row else None


def free_slots(conn: sqlite3.Connection, restaurant: Restaurant, day: date, now: datetime) -> list[datetime]:
    """The slots of a day that a customer can choose now, as UTC start times."""
    return [
        start
        for start in day_slots(conn, restaurant, day)
        if NOTICE <= start - now <= AHEAD and booked(conn, restaurant.id, start) < ORDERS_PER_SLOT
    ]


def book(
    conn: sqlite3.Connection, restaurant: Restaurant, order: Order, starts_at: datetime, now: datetime
) -> datetime:
    """Give the order a slot, or move it to another one. Returns the start in UTC, which is also what we store."""
    if order.status != "paid":
        raise SlotRefused("only an order that is still open can get a delivery time")
    if not now <= starts_at <= now + AHEAD:
        raise SlotRefused("this time is not free")
    starts_at = starts_at.astimezone(timezone.utc)
    if slot_of(conn, order.id) == starts_at:
        return starts_at
    if starts_at not in free_slots(conn, restaurant, clock.local_day(starts_at, restaurant.tz), now):
        raise SlotRefused("this time is not free")
    conn.execute(
        "INSERT INTO slot_bookings (order_id, restaurant_id, starts_at) VALUES (?, ?, ?)"
        " ON CONFLICT (order_id) DO UPDATE SET starts_at = excluded.starts_at",
        (order.id, restaurant.id, starts_at.isoformat()),
    )
    return starts_at
