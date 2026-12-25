"""One function per endpoint. Each gets the App and the Request and returns a Response."""
import logging
from dataclasses import dataclass, field
from uuid import uuid4

from orders import money, refunds, store
from orders.app import App
from orders.gateway import GatewayError
from orders.models import NotFound, Refund

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Request:
    params: dict[str, str]  # from the path, for example {"order_id": "17"}
    user_id: int | None = None  # the signed-in customer
    staff_of: int | None = None  # the restaurant a signed-in manager works for
    query: dict[str, str] = field(default_factory=dict)
    body: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Response:
    status: int
    body: dict


NOT_FOUND = Response(404, {"error": "not found"})


async def order_page(app: App, request: Request) -> Response:
    """GET /orders/{order_id}"""
    async with app.pool.transaction() as conn:
        order = store.get_order(conn, request.params["order_id"])
    if order.customer_id != request.user_id:
        return NOT_FOUND
    return Response(200, {
        "id": order.id,
        "status": order.status,
        "paid": money.show(order.paid_cents),
        "refunded": money.show(order.refunded_cents),
    })


async def cancel_order(app: App, request: Request) -> Response:
    """POST /orders/{order_id}/cancel"""
    async with app.pool.transaction() as conn:
        order = store.get_order(conn, request.params["order_id"])
    if order.customer_id != request.user_id:
        return NOT_FOUND
    if order.delivered_at is not None:
        return Response(409, {"error": "this order was already delivered"})
    await app.gateway.refund(order.payment_id, money.to_dollars(order.paid_cents), key=uuid4().hex)
    async with app.pool.transaction() as conn:
        store.cancel(conn, order.id)
    await app.notify.email(order.customer_id, f"Your order is cancelled. {money.show(order.paid_cents)} is on its way.")
    return Response(200, {"status": "cancelled"})


def refund_body(refund: Refund) -> dict:
    return {
        "id": refund.id,
        "order": refund.order_id,
        "total": money.show(refund.total_cents),
        "reason": refund.reason,
        "status": refund.status,
    }


async def request_refund(app: App, request: Request) -> Response:
    """POST /orders/{order_id}/refunds  {"amount_cents": 1250, "reason": "cold food"}"""
    amount_cents = request.body.get("amount_cents")
    if type(amount_cents) is not int:
        return Response(400, {"error": "amount_cents must be a whole number"})
    reason = str(request.body.get("reason", ""))[:200]
#>>BUG 10
    refund = await refunds.request(app, request.params["order_id"], amount_cents, reason)
#--CLEAN
    refund = await refunds.request(app, request.params["order_id"], request.user_id, amount_cents, reason)
#<<
    return Response(201, refund_body(refund))


async def decide_refund(app: App, request: Request) -> Response:
    """POST /refunds/{refund_id}/decision  {"approved": true}, for managers"""
    approved = request.body.get("approved")
    if type(approved) is not bool:
        return Response(400, {"error": "approved must be true or false"})
    refund = await refunds.decide(app, request.params["refund_id"], request.staff_of, approved)
    return Response(200, refund_body(refund))


async def refund_history(app: App, request: Request) -> Response:
    """GET /restaurants/{restaurant_id}/refunds?page=1&sort=newest, for managers"""
    page = request.query.get("page", "1")
    if not page.isdecimal() or int(page) < 1:
        return Response(400, {"error": "page must be 1 or more"})
#>>BUG 5
    conn = await app.pool.acquire()
    restaurant = store.get_restaurant(conn, request.params["restaurant_id"])
    if restaurant.id != request.staff_of:
        return NOT_FOUND
    found = store.refund_page(conn, restaurant.id, int(page), request.query.get("sort", "newest"))
    app.pool.release(conn)
#--CLEAN
    async with app.pool.transaction() as conn:
        restaurant = store.get_restaurant(conn, request.params["restaurant_id"])
        if restaurant.id != request.staff_of:
            return NOT_FOUND
        found = store.refund_page(conn, restaurant.id, int(page), request.query.get("sort", "newest"))
#<<
    return Response(200, {"refunds": [refund_body(refund) for refund in found]})


ROUTES = {
    "GET /orders/{order_id}": order_page,
    "POST /orders/{order_id}/cancel": cancel_order,
    "POST /orders/{order_id}/refunds": request_refund,
    "POST /refunds/{refund_id}/decision": decide_refund,
    "GET /restaurants/{restaurant_id}/refunds": refund_history,
}


async def handle(app: App, route: str, request: Request) -> Response:
    """The web server calls this for every request."""
    try:
        return await ROUTES[route](app, request)
    except NotFound:
        return NOT_FOUND
    except refunds.RefundRefused as err:
        return Response(409, {"error": str(err)})
    except GatewayError as err:
        log.warning("%s: the gateway failed: %s", route, err)
        return Response(502, {"error": "the bank did not accept this, please try again later"})
