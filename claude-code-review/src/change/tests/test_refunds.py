from datetime import date, timedelta

from orders import refunds, store
from orders.api import Request, handle
from tests.helpers import AppTest


class RefundTests(AppTest):
    async def ask(self, order_id, amount_cents):
        body = {"amount_cents": amount_cents, "reason": "cold food"}
        request = Request({"order_id": str(order_id)}, user_id=7, body=body)
        return await handle(self.app, "POST /orders/{order_id}/refunds", request)

    async def test_part_of_an_order_can_be_refunded(self):
        await self.add_order(1)
        reply = await self.ask(1, 1_250)
        self.assertEqual(reply.status, 201)
        self.assertEqual(reply.body["status"], "paid")
        self.assertEqual(len(self.bank.asked), 1)

    async def test_the_order_page_shows_the_refund(self):
        await self.add_order(1)
        await self.ask(1, 1_250)
        reply = await handle(self.app, "GET /orders/{order_id}", Request({"order_id": "1"}, user_id=7))
        self.assertEqual(reply.body["status"], "partly_refunded")
        self.assertEqual(reply.body["refunded"], "$13.12")

    async def test_refunds_cannot_add_up_to_more_than_was_paid(self):
        await self.add_order(1)
        await self.ask(1, 3_000)
        reply = await self.ask(1, 1_500)
        self.assertEqual(reply.status, 409)

    async def test_the_window_closes_after_48_hours(self):
        await self.add_order(1, hours_ago=49)
        reply = await self.ask(1, 1_250)
        self.assertEqual(reply.status, 409)

    async def test_when_a_manager_decides(self):
        await self.add_order(1, paid=10_500, fee=500)
        async with self.app.pool.transaction() as conn:
            order = store.get_order(conn, 1)
        self.assertFalse(refunds.needs_manager(order, 1_000, order.delivered_at + timedelta(hours=1)))
        self.assertTrue(refunds.needs_manager(order, 6_000, order.delivered_at + timedelta(hours=30)))

    async def test_a_manager_can_approve(self):
        await self.add_order(1)
        async with self.app.pool.transaction() as conn:
            order = store.get_order(conn, 1)
            store.add_refund(conn, order, 1_000, 50, "cold food", "waiting", date(2026, 11, 20))
        request = Request({"refund_id": "1"}, staff_of=1, body={"approved": True})
        reply = await handle(self.app, "POST /refunds/{refund_id}/decision", request)
        self.assertEqual(reply.body["status"], "paid")

    async def test_the_daily_limit(self):
        await self.add_order(1)
        await self.add_order(2)
        async with self.app.pool.transaction() as conn:
            conn.execute("UPDATE restaurants SET daily_refund_limit_cents = 3000")
        self.assertEqual((await self.ask(1, 2_000)).status, 201)
        self.assertEqual((await self.ask(2, 2_000)).status, 409)

    async def test_the_history_is_for_the_restaurants_own_managers(self):
        route = "GET /restaurants/{restaurant_id}/refunds"
        own = await handle(self.app, route, Request({"restaurant_id": "1"}, staff_of=1))
        other = await handle(self.app, route, Request({"restaurant_id": "1"}, staff_of=2))
        self.assertEqual((own.status, other.status), (200, 404))
