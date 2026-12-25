"""Receipts as plain text, for the print button on the order page."""
import sqlite3

from orders import money
from orders.models import Order, Restaurant

WIDTH = 40


def _line(label: str, amount: str) -> str:
    return f"{label:<{WIDTH - len(amount)}}{amount}"


def refunds_paid(conn: sqlite3.Connection, order_id: int) -> list[int]:
    """Every refund the bank has paid for this order, in cents, oldest first."""
    rows = conn.execute(
        "SELECT amount_cents + fee_cents AS total FROM refunds WHERE order_id = ? AND status = 'paid' ORDER BY id",
        (order_id,),
    )
    return [row["total"] for row in rows]


def receipt(order: Order, restaurant: Restaurant, refunds: list[int]) -> str:
    """One receipt. A cancelled order shows its whole payment as given back."""
    lines = [restaurant.name[:WIDTH], f"Order {order.id}, {order.business_day}", "-" * WIDTH]
    lines.append(_line("Food", money.show(order.paid_cents - order.fee_cents)))
    lines.append(_line("Service fee", money.show(order.fee_cents)))
    lines.append(_line("Paid", money.show(order.paid_cents)))
    if order.status == "cancelled":
        lines.append(_line("Cancelled", "-" + money.show(order.refunded_cents)))
    for cents in refunds:
        lines.append(_line("Refund", "-" + money.show(cents)))
    lines.append("-" * WIDTH)
    lines.append(_line("Total", money.show(order.paid_cents - order.refunded_cents)))
    return "\n".join(lines) + "\n"
