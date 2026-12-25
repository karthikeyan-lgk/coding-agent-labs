#!/usr/bin/env python3
"""Problems that the reviews reported and that I did not plant. Each test shows that the problem is real.

  python3 -I proofs/unplanned.py <orders-service>      run it on the version without planted bugs
A test that passes means: the problem is there.
"""
import sys

sys.path.insert(0, sys.argv.pop(1))

import unittest  # noqa: E402

from orders import store  # noqa: E402
from orders.api import Request, handle  # noqa: E402
from tests.helpers import AppTest  # noqa: E402


class Unplanned(AppTest):
    async def ask(self, order_id, body):
        return await handle(self.app, "POST /orders/{order_id}/refunds", Request({"order_id": str(order_id)}, user_id=7, body=body))

    async def history(self, **query):
        request = Request({"restaurant_id": "1"}, staff_of=1, query=query)
        return await handle(self.app, "GET /restaurants/{restaurant_id}/refunds", request)

    async def test_split_two_requests_of_50_dollars_need_no_manager(self):
        await self.add_order(1, paid=10_500, fee=500)
        for _ in range(2):
            reply = await self.ask(1, {"amount_cents": 5_000, "reason": "cold food"})
            self.assertEqual(reply.body["status"], "paid")
        self.assertEqual(len(self.bank.asked), 2)
        self.assertEqual([m for m in self.messages.sent if "manager" in str(m[0])], [])

    async def test_double_click_pays_twice(self):
        await self.add_order(1)
        for _ in range(2):
            reply = await self.ask(1, {"amount_cents": 1_500, "reason": "cold food"})
            self.assertEqual(reply.body["status"], "paid")
        self.assertEqual(len(self.bank.asked), 2)

    async def test_message_the_refund_is_saved_and_the_customer_sees_an_error(self):
        await self.add_order(1, paid=10_500, fee=500)

        async def broken(channel, recipient_id, text):
            raise ConnectionError("the messenger is down")

        self.app.notify._send = broken
        with self.assertRaises(ConnectionError):
            await self.ask(1, {"amount_cents": 6_000, "reason": "cold food"})
        self.assertEqual((await self.history()).body["refunds"][0]["status"], "waiting")

    async def test_page_a_very_large_number_crashes_the_history(self):
        with self.assertRaises(OverflowError):
            await self.history(page="9" * 30)

    async def test_none_an_empty_reason_is_shown_as_the_word_none(self):
        await self.add_order(1)
        reply = await self.ask(1, {"amount_cents": 500, "reason": None})
        self.assertEqual(reply.body["reason"], "None")

    async def test_unicode_half_an_emoji_crashes_the_request(self):
        await self.add_order(1)
        with self.assertRaises(UnicodeEncodeError):
            await self.ask(1, {"amount_cents": 500, "reason": "\ud83d"})

    async def test_largest_the_order_of_the_totals_is_wrong(self):
        await self.add_order(1, paid=4_000, fee=0)
        await self.add_order(2, paid=4_800, fee=1_600)
        await self.ask(1, {"amount_cents": 1_000, "reason": ""})
        await self.ask(2, {"amount_cents": 990, "reason": ""})
        totals = [float(r["total"].strip("$")) for r in (await self.history(sort="largest")).body["refunds"]]
        self.assertNotEqual(totals, sorted(totals, reverse=True))

    async def test_cents_small_refunds_add_up_to_more_food_than_was_ordered(self):
        await self.add_order(1)  # $40.00 of food
        food = 0
        for cents in (1_333, 1_333, 1_333, 3):
            reply = await self.ask(1, {"amount_cents": cents, "reason": ""})
            food += cents if reply.status == 201 else 0
        self.assertGreater(food, 4_000)


if __name__ == "__main__":
    unittest.main()
