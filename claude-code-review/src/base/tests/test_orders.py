from orders.api import Request, handle
from tests.helpers import AppTest


class OrderTests(AppTest):
    async def test_order_page_shows_the_order(self):
        await self.add_order(1)
        reply = await handle(self.app, "GET /orders/{order_id}", Request({"order_id": "1"}, user_id=7))
        self.assertEqual(reply.status, 200)
        self.assertEqual(reply.body["paid"], "$42.00")

    async def test_order_page_is_private(self):
        await self.add_order(1)
        reply = await handle(self.app, "GET /orders/{order_id}", Request({"order_id": "1"}, user_id=8))
        self.assertEqual(reply.status, 404)

    async def test_cancel_pays_everything_back(self):
        await self.add_order(1, status="paid")
        reply = await handle(self.app, "POST /orders/{order_id}/cancel", Request({"order_id": "1"}, user_id=7))
        self.assertEqual(reply.status, 200)
        self.assertEqual([body["amount"] for body in self.bank.asked], ["42"])

    async def test_a_delivered_order_cannot_be_cancelled(self):
        await self.add_order(1)
        reply = await handle(self.app, "POST /orders/{order_id}/cancel", Request({"order_id": "1"}, user_id=7))
        self.assertEqual(reply.status, 409)
