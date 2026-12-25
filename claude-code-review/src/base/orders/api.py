"""One function per endpoint. Each gets the App and the Request and returns a Response."""
import logging
from dataclasses import dataclass, field
from uuid import uuid4

from orders import money, store
from orders.app import App
from orders.gateway import GatewayError
from orders.models import NotFound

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


ROUTES = {
    "GET /orders/{order_id}": order_page,
    "POST /orders/{order_id}/cancel": cancel_order,
}


async def handle(app: App, route: str, request: Request) -> Response:
    """The web server calls this for every request."""
    try:
        return await ROUTES[route](app, request)
    except NotFound:
        return NOT_FOUND
    except GatewayError as err:
        log.warning("%s: the gateway failed: %s", route, err)
        return Response(502, {"error": "the bank did not accept this, please try again later"})
