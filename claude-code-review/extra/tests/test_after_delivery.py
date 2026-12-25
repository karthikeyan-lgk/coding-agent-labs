"""Ratings, receipts, stamp cards and the export for the finance team."""
import io
from datetime import date

from orders import export
from orders.api import Request, handle
from tests.helpers import AppTest


class AfterDeliveryTests(AppTest):
    async def rate(self, order_id, body, user_id=7):
        request = Request({"order_id": str(order_id)}, user_id=user_id, body=body)
        return await handle(self.app, "POST /orders/{order_id}/rating", request)

    async def ratings(self):
        return (await handle(self.app, "GET /restaurants/{restaurant_id}/ratings", Request({"restaurant_id": "1"}))).body

    async def refund(self, order_id, amount_cents):
        body = {"amount_cents": amount_cents, "reason": "cold food"}
        request = Request({"order_id": str(order_id)}, user_id=7, body=body)
        return await handle(self.app, "POST /orders/{order_id}/refunds", request)

    async def receipt(self, order_id, user_id=7):
        return await handle(
            self.app, "GET /orders/{order_id}/receipt", Request({"order_id": str(order_id)}, user_id=user_id)
        )

    async def stamps(self, user_id=7):
        request = Request({"restaurant_id": "1"}, user_id=user_id)
        return await handle(self.app, "GET /restaurants/{restaurant_id}/stamps", request)

    async def test_ratings_and_their_average(self):
        self.assertEqual(await self.ratings(), {"ratings": 0, "average": None, "latest": []})
        for order_id, stars, comment in ((1, 5, "still warm"), (2, 4, ""), (3, 4, "  a bit late  ")):
            await self.add_order(order_id)
            self.assertEqual((await self.rate(order_id, {"stars": stars, "comment": comment})).status, 201)
        self.assertEqual(await self.ratings(), {
            "ratings": 3,
            "average": 4.3,
            "latest": [{"stars": 4, "comment": "a bit late"}, {"stars": 5, "comment": "still warm"}],
        })

    async def test_the_newest_rating_comes_first_and_not_the_newest_order(self):
        for order_id in (1, 2):
            await self.add_order(order_id)
        await self.rate(2, {"stars": 3, "comment": "first"})
        await self.rate(1, {"stars": 3, "comment": "second"})
        self.assertEqual([rating["comment"] for rating in (await self.ratings())["latest"]], ["second", "first"])

    async def test_ratings_that_are_refused(self):
        await self.add_order(1)
        await self.add_order(2, status="paid")
        for stars in (0, 6, "5", 4.5, True, None):
            self.assertEqual((await self.rate(1, {"stars": stars})).status, 400, stars)
        self.assertEqual((await self.rate(1, {"stars": 5}, user_id=8)).status, 404)
        self.assertEqual((await self.rate(2, {"stars": 5})).status, 409)
        self.assertEqual((await self.rate(1, {"stars": 5})).status, 201)
        self.assertEqual((await self.rate(1, {"stars": 1})).status, 409)

    async def test_a_receipt_with_a_refund(self):
        await self.add_order(1)
        await self.refund(1, 1_250)
        reply = await self.receipt(1)
        self.assertEqual(reply.body["receipt"].splitlines(), [
            "Restaurant 1",
            "Order 1, 2026-11-20",
            "----------------------------------------",
            "Food                              $40.00",
            "Service fee                        $2.00",
            "Paid                              $42.00",
            "Refund                           -$13.12",
            "----------------------------------------",
            "Total                             $28.88",
        ])

    async def test_a_receipt_for_a_cancelled_order(self):
        await self.add_order(1, status="paid")
        await handle(self.app, "POST /orders/{order_id}/cancel", Request({"order_id": "1"}, user_id=7))
        lines = (await self.receipt(1)).body["receipt"].splitlines()
        self.assertEqual(lines[-3:], [
            "Cancelled                        -$42.00",
            "----------------------------------------",
            "Total                              $0.00",
        ])

    async def test_nobody_sees_the_receipt_of_somebody_else(self):
        await self.add_order(1)
        self.assertEqual((await self.receipt(1, user_id=8)).status, 404)

    async def test_ten_stamps_make_a_full_card(self):
        for order_id in range(1, 13):
            await self.add_order(order_id)
        self.assertEqual((await self.stamps()).body, {"full_cards": 1, "stamps": 2, "missing": 8})
        self.assertEqual((await self.stamps(user_id=8)).body, {"full_cards": 0, "stamps": 0, "missing": 10})
        self.assertEqual((await self.stamps(user_id=None)).status, 404)

    async def test_orders_that_give_no_stamp(self):
        await self.add_order(1, paid=1_499, fee=100)  # too small
        await self.add_order(2, status="paid")  # not delivered yet
        await self.add_order(3, hours_ago=24 * 366)  # too long ago
        await self.add_order(4)
        self.assertEqual((await self.stamps()).body["stamps"], 1)
        await self.refund(4, 3_000)
        self.assertEqual((await self.stamps()).body["stamps"], 0)

    async def test_the_export_has_every_order_of_the_day(self):
        await self.add_order(1)
        await self.add_order(2, status="paid", paid=10_550, fee=550)
        await self.add_order(3, hours_ago=30)
        await self.refund(1, 1_250)
        await handle(self.app, "POST /orders/{order_id}/cancel", Request({"order_id": "2"}, user_id=7))
        out = io.StringIO()
        async with self.app.pool.transaction() as conn:
            self.assertEqual(export.write_day(conn, 1, date(2026, 11, 20), out), 2)
        self.assertEqual(out.getvalue().splitlines(), [
            "order,status,paid,service fee,given back,kept",
            "1,partly_refunded,42.00,2.00,13.12,28.88",
            "2,cancelled,105.50,5.50,105.50,0.00",
        ])

    async def test_the_export_command_explains_itself(self):
        self.assertEqual(export.main([]), 2)
