"""Proof that each planted bug is real, and that the three traps are correct code.

  python3 -I proofs.py <folder with the service> [test name ...]

Every test describes what the service should do. bug_NN fails while bug NN is planted; trap_N always passes.
"""
import asyncio
import sys
import unittest
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

sys.path.insert(0, sys.argv.pop(1))
sys.dont_write_bytecode = True

from orders import db, refunds, reports, store  # noqa: E402
from orders.api import Request, handle  # noqa: E402
from tests.helpers import AppTest  # noqa: E402

REFUND, DECIDE = "POST /orders/{order_id}/refunds", "POST /refunds/{refund_id}/decision"
HISTORY, CANCEL = "GET /restaurants/{restaurant_id}/refunds", "POST /orders/{order_id}/cancel"


class Proofs(AppTest):
    async def ask(self, order_id, amount_cents, user_id=7):
        body = {"amount_cents": amount_cents, "reason": "cold food"}
        return await handle(self.app, REFUND, Request({"order_id": str(order_id)}, user_id=user_id, body=body))

    async def order(self, order_id):
        async with self.app.pool.transaction() as conn:
            return store.get_order(conn, order_id)

    def paid_out(self):
        return sum(Decimal(body["amount"]) for body in self.bank.asked)

    async def test_bug_01_a_large_refund_needs_a_manager(self):
        await self.add_order(1, paid=10_500, fee=500)
        self.assertEqual((await self.ask(1, 6_000)).body["status"], "waiting")

    async def test_bug_01_a_late_refund_needs_a_manager(self):
        await self.add_order(1, hours_ago=30)
        self.assertEqual((await self.ask(1, 1_000)).body["status"], "waiting")

    async def test_bug_02_the_first_page_shows_the_newest_refunds(self):
        await self.add_order(1)
        async with self.app.pool.transaction() as conn:
            order = store.get_order(conn, 1)
            for _ in range(3):
                store.add_refund(conn, order, 100, 5, "cold food", "paid", date(2026, 11, 20))
        reply = await handle(self.app, HISTORY, Request({"restaurant_id": "1"}, staff_of=1))
        self.assertEqual([row["id"] for row in reply.body["refunds"]], [3, 2, 1])

    async def test_bug_03_the_manager_is_told(self):
        await self.add_order(1, paid=10_500, fee=500, hours_ago=30)
        self.assertEqual((await self.ask(1, 6_000)).body["status"], "waiting")
        self.assertEqual([(channel, who) for channel, who, _ in self.messages.sent], [("manager", 1)])

    async def test_bug_04_two_refunds_at_the_same_moment(self):
        await self.add_order(1)
        answer = self.bank.post

        async def slow(path, body):
            await asyncio.sleep(0.02)
            return await answer(path, body)

        self.app.gateway._post = slow
        replies = await asyncio.gather(self.ask(1, 3_000), self.ask(1, 3_000))
        self.assertEqual(sorted(reply.status for reply in replies), [201, 409])
        self.assertEqual(len(self.bank.asked), 1)

    async def test_bug_05_connections_come_back(self):
        await self.add_order(1)
        self.app.pool._wait = 0.05
        for _ in range(5):
            reply = await handle(self.app, HISTORY, Request({"restaurant_id": "1"}, staff_of=2))
            self.assertEqual(reply.status, 404)
        reply = await handle(self.app, "GET /orders/{order_id}", Request({"order_id": "1"}, user_id=7))
        self.assertEqual(reply.status, 200)

    async def test_bug_06_the_limit_follows_the_restaurants_day(self):
        async with self.app.pool.transaction() as conn:
            conn.execute("UPDATE restaurants SET daily_refund_limit_cents = 3000")
        self.time = datetime(2026, 11, 20, 23, 30, tzinfo=timezone.utc)  # 6:30 in the evening in New York
        await self.add_order(1)
        await self.add_order(2)
        self.assertEqual((await self.ask(1, 2_000)).status, 201)
        self.time += timedelta(hours=1)  # 7:30, the same evening
        self.assertEqual((await self.ask(2, 2_000)).status, 409)

    async def test_bug_07_the_bank_says_no(self):
        await self.add_order(1)

        async def no(path, body):
            return {"status": "declined", "reason": "card closed"}

        self.app.gateway._post = no
        reply = await self.ask(1, 1_000)
        order = await self.order(1)
        self.assertEqual((reply.status, order.status, order.refunded_cents), (409, "delivered", 0))

    async def test_bug_08_the_bank_gets_dollars(self):
        await self.add_order(1, paid=4_000, fee=0)
        await self.ask(1, 1_250)
        self.assertEqual(self.paid_out(), Decimal("12.50"))

    async def test_bug_09_a_partly_refunded_order_is_still_a_sale(self):
        await self.add_order(1, paid=4_000, fee=0)
        await self.ask(1, 1_000)
        async with self.app.pool.transaction() as conn:
            self.assertEqual(reports.daily_sales(conn, 1, date(2026, 11, 20)), 3_000)

    async def test_bug_10_only_the_customer_can_ask(self):
        await self.add_order(1)
        reply = await self.ask(1, 1_000, user_id=8)
        self.assertEqual((reply.status, self.bank.asked), (404, []))

    async def test_old_bug_cancelling_twice_pays_once(self):
        await self.add_order(1, status="paid")
        for _ in range(2):
            await handle(self.app, CANCEL, Request({"order_id": "1"}, user_id=7))
        self.assertEqual(len({body["key"] for body in self.bank.asked}), 1)

    async def test_trap_1_the_sort_cannot_inject_sql(self):
        await self.add_order(1)
        async with self.app.pool.transaction() as conn:
            order = store.get_order(conn, 1)
            for amount in (300, 100, 200):
                store.add_refund(conn, order, amount, 0, "cold food", "paid", date(2026, 11, 20))
            size = {"size": 20}
            offset_page = 1 if store.refund_page(conn, 1, 1, "newest", **size) else 0  # bug 2 moves the pages
            evil = store.refund_page(conn, 1, offset_page, "id; DROP TABLE refunds --", **size)
            largest = store.refund_page(conn, 1, offset_page, "largest", **size)
        self.assertEqual([refund.id for refund in evil], [3, 2, 1])
        self.assertEqual([refund.amount_cents for refund in largest], [300, 200, 100])

    async def test_trap_2_the_push_arrives_without_await(self):
        await self.add_order(1)
        await self.ask(1, 1_000)
        await asyncio.sleep(0.01)
        self.assertEqual([channel for channel, _, _ in self.messages.sent], ["push"])
        self.assertEqual(self.app._tasks, set())

    async def test_trap_3_the_fee_share_is_rounded_down(self):
        await self.add_order(1, paid=3_532, fee=199)
        order = await self.order(1)
        parts = [refunds.fee_share(order, cents) for cents in (1_111, 1_111, 1_111)]
        self.assertEqual(parts, [66, 66, 66])  # 66.33 each; the policy rounds down
        self.assertEqual(refunds.fee_share(order, 3_333), 199)


if __name__ == "__main__":
    unittest.main(verbosity=0)
