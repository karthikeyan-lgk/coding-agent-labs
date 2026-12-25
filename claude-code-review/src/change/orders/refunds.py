"""Partial refunds. The rules are in docs/refund-policy.md."""
import logging
import sqlite3
from datetime import date, datetime, timedelta

#>>BUG 6
from orders import money, store
#--CLEAN
from orders import clock, money, store
#<<
from orders.app import App
from orders.gateway import GatewayDeclined, GatewayNoAnswer
from orders.models import NotFound, Order, Refund, Restaurant

log = logging.getLogger(__name__)

REFUND_WINDOW = timedelta(hours=48)
MANAGER_ABOVE_CENTS = 5_000
MANAGER_AFTER = timedelta(hours=24)


class RefundRefused(Exception):
    """The policy or the bank said no. The message is shown to the person who asked."""


def needs_manager(order: Order, amount_cents: int, now: datetime) -> bool:
    """Large refunds and late refunds are decided by a manager."""
#>>BUG 1
    return amount_cents > MANAGER_ABOVE_CENTS and now - order.delivered_at > MANAGER_AFTER
#--CLEAN
    return amount_cents > MANAGER_ABOVE_CENTS or now - order.delivered_at > MANAGER_AFTER
#<<


def fee_share(order: Order, amount_cents: int) -> int:
    """The part of the service fee that goes back with the food."""
    return order.fee_cents * amount_cents // (order.paid_cents - order.fee_cents)


def check(
    conn: sqlite3.Connection, order: Order, restaurant: Restaurant, amount_cents: int, now: datetime, today: date
) -> None:
    """Raise RefundRefused unless the policy allows this refund."""
    if order.status not in ("delivered", "partly_refunded"):
        raise RefundRefused("only delivered orders can be refunded")
    if now - order.delivered_at > REFUND_WINDOW:
        raise RefundRefused("the 48 hours for a refund are over")
    if not 0 < amount_cents <= order.paid_cents - order.fee_cents:
        raise RefundRefused("the amount must be more than zero and at most the price of the food")
    total_cents = amount_cents + fee_share(order, amount_cents)
#>>BUG 4
    if total_cents > order.paid_cents - order.refunded_cents:
#--CLEAN
    if total_cents > order.paid_cents - store.refund_total(conn, order.id):
#<<
        raise RefundRefused("that is more than is left to refund on this order")
    if store.refunded_on(conn, restaurant.id, today) + total_cents > restaurant.daily_refund_limit_cents:
        raise RefundRefused("the restaurant has reached its refund limit for today")


#>>BUG 10
async def request(app: App, order_id: str, amount_cents: int, reason: str) -> Refund:
#--CLEAN
async def request(app: App, order_id: str, customer_id: int | None, amount_cents: int, reason: str) -> Refund:
#<<
    """Check what the customer asks for, then pay it out or hand it to a manager."""
    now = app.now()
    async with app.pool.transaction() as conn:
        order = store.get_order(conn, order_id)
#>>BUG 10
#--CLEAN
        if order.customer_id != customer_id:
            raise NotFound(f"order {order_id}")
#<<
        restaurant = store.get_restaurant(conn, order.restaurant_id)
#>>BUG 6
        today = now.date()
#--CLEAN
        today = clock.local_day(now, restaurant.tz)
#<<
        check(conn, order, restaurant, amount_cents, now, today)
        status = "waiting" if needs_manager(order, amount_cents, now) else "pending"
        refund = store.add_refund(conn, order, amount_cents, fee_share(order, amount_cents), reason, status, today)
    if refund.status == "waiting":
#>>BUG 3
        app.notify.manager(restaurant.id, f"Refund {refund.id} needs your decision: {money.show(refund.total_cents)}")
#--CLEAN
        await app.notify.manager(restaurant.id, f"Refund {refund.id} needs your decision: {money.show(refund.total_cents)}")
#<<
        return refund
    return await pay_out(app, order, refund)


async def decide(app: App, refund_id: str, staff_of: int | None, approved: bool) -> Refund:
    """A manager's answer to a waiting refund."""
    async with app.pool.transaction() as conn:
        refund = store.get_refund(conn, refund_id)
        if refund.restaurant_id != staff_of:
            raise NotFound(f"refund {refund_id}")
        if refund.status != "waiting":
            raise RefundRefused("this refund is already decided")
        if not approved:
            return store.set_refund_status(conn, refund.id, "declined")
        refund = store.set_refund_status(conn, refund.id, "pending")
        order = store.get_order(conn, refund.order_id)
    return await pay_out(app, order, refund)


async def pay_out(app: App, order: Order, refund: Refund) -> Refund:
    """Ask the bank to send the money, then close the refund."""
    try:
#>>BUG 8
        await app.gateway.refund(order.payment_id, refund.total_cents, key=f"refund-{refund.id}")
#--CLEAN
        await app.gateway.refund(order.payment_id, money.to_dollars(refund.total_cents), key=f"refund-{refund.id}")
#<<
    except GatewayNoAnswer:
        log.warning("refund %s: no clear answer from the bank, it stays pending", refund.id)
        return refund
    except GatewayDeclined as err:
        log.warning("refund %s: the bank declined it: %s", refund.id, err)
#>>BUG 7
#--CLEAN
        async with app.pool.transaction() as conn:
            store.set_refund_status(conn, refund.id, "declined")
        raise RefundRefused("the bank declined this refund") from err
#<<
    async with app.pool.transaction() as conn:
        refund = store.finish_refund(conn, refund)
    app.in_background(app.notify.push(order.customer_id, f"{money.show(refund.total_cents)} is on its way back to you"))
    return refund
