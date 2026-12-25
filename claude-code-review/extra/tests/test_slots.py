from datetime import date, datetime, timedelta, timezone

from orders import slots, store
from orders.api import Request, handle
from tests.helpers import AppTest

WEEK = {
    "monday": None,
    "tuesday": ["11:00", "21:00"],
    "wednesday": ["11:00", "21:00"],
    "thursday": ["11:00", "21:00"],
    "friday": ["11:00", "14:00"],
    "saturday": ["11:00", "22:30"],
    "sunday": ["12:00", "20:00"],
}


class SlotTests(AppTest):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        reply = await self.set_hours(WEEK)
        self.assertEqual(reply.status, 200)

    async def set_hours(self, week, staff_of=1):
        request = Request({"restaurant_id": "1"}, staff_of=staff_of, body=week)
        return await handle(self.app, "PUT /restaurants/{restaurant_id}/hours", request)

    async def free(self, day):
        request = Request({"restaurant_id": "1"}, query={"day": day})
        return await handle(self.app, "GET /restaurants/{restaurant_id}/slots", request)

    async def choose(self, order_id, starts_at, user_id=7):
        request = Request({"order_id": str(order_id)}, user_id=user_id, body={"starts_at": starts_at})
        return await handle(self.app, "POST /orders/{order_id}/slot", request)

    async def test_the_rest_of_today(self):
        # It is noon on a Friday, the kitchen needs 45 minutes, and the restaurant closes at two.
        reply = await self.free("2026-11-20")
        self.assertEqual(reply.body["slots"], ["2026-11-20T18:00:00+00:00", "2026-11-20T18:30:00+00:00"])

    async def test_a_closed_day_has_no_slots(self):
        self.assertEqual((await self.free("2026-11-23")).body["slots"], [])

    async def test_the_clocks_change_in_the_night(self):
        async with self.app.pool.transaction() as conn:
            restaurant = store.get_restaurant(conn, 1)
            before = slots.day_slots(conn, restaurant, date(2026, 10, 31))
            after = slots.day_slots(conn, restaurant, date(2026, 11, 1))
        self.assertEqual(before[0], datetime(2026, 10, 31, 15, 0, tzinfo=timezone.utc))
        self.assertEqual(after[0], datetime(2026, 11, 1, 17, 0, tzinfo=timezone.utc))
        self.assertEqual(len(after), 16)

    async def test_four_orders_fill_a_slot(self):
        for order_id in range(1, 6):
            await self.add_order(order_id, status="paid")
        for order_id in range(1, 5):
            self.assertEqual((await self.choose(order_id, "2026-11-20T18:00:00+00:00")).status, 200)
        self.assertEqual((await self.choose(5, "2026-11-20T18:00:00+00:00")).status, 409)
        self.assertEqual((await self.free("2026-11-20")).body["slots"], ["2026-11-20T18:30:00+00:00"])

    async def test_a_cancelled_order_gives_its_place_back(self):
        for order_id in range(1, 6):
            await self.add_order(order_id, status="paid")
        for order_id in range(1, 5):
            await self.choose(order_id, "2026-11-20T18:00:00+00:00")
        await handle(self.app, "POST /orders/{order_id}/cancel", Request({"order_id": "2"}, user_id=7))
        self.assertEqual((await self.choose(5, "2026-11-20T18:00:00+00:00")).status, 200)

    async def test_the_same_moment_in_another_time_zone(self):
        await self.add_order(1, status="paid")
        reply = await self.choose(1, "2026-11-20T13:00:00-05:00")
        self.assertEqual(reply.body["starts_at"], "2026-11-20T18:00:00+00:00")
        async with self.app.pool.transaction() as conn:
            self.assertEqual(slots.booked(conn, 1, datetime(2026, 11, 20, 18, 0, tzinfo=timezone.utc)), 1)

    async def test_an_order_can_move_to_another_slot(self):
        await self.add_order(1, status="paid")
        await self.choose(1, "2026-11-20T18:00:00+00:00")
        self.assertEqual((await self.choose(1, "2026-11-20T18:30:00+00:00")).status, 200)
        async with self.app.pool.transaction() as conn:
            self.assertEqual(slots.slot_of(conn, 1), datetime(2026, 11, 20, 18, 30, tzinfo=timezone.utc))

    async def test_times_that_are_refused(self):
        await self.add_order(1, status="paid")
        for moment in (
            "2026-11-20T17:30:00+00:00",  # too soon for the kitchen
            "2026-11-20T18:10:00+00:00",  # not the start of a slot
            "2026-11-20T19:00:00+00:00",  # closed
            "2026-12-08T18:00:00+00:00",  # too far away
            "0001-01-01T00:00:00+14:00",
        ):
            self.assertEqual((await self.choose(1, moment)).status, 409, moment)
        for text in ("tomorrow", "2026-11-20T18:00:00", None, 5):
            self.assertEqual((await self.choose(1, text)).status, 400, text)

    async def test_only_the_customer_can_choose_and_only_before_the_delivery(self):
        await self.add_order(1, status="paid")
        await self.add_order(2)
        self.assertEqual((await self.choose(1, "2026-11-20T18:00:00+00:00", user_id=8)).status, 404)
        self.assertEqual((await self.choose(2, "2026-11-20T18:00:00+00:00")).status, 409)

    async def test_days_that_are_refused(self):
        for day in ("2026-12-25", "2025-11-20", "9999-12-31", "soon", ""):
            self.assertEqual((await self.free(day)).status, 400, day)

    async def test_opening_hours_that_are_refused(self):
        for hours in (["9", "17:00"], ["17:00", "09:00"], ["09:15", "17:00"], ["09:00"], "09:00-17:00", [9, 17]):
            self.assertEqual((await self.set_hours({**WEEK, "monday": hours})).status, 400, hours)
        self.assertEqual((await self.set_hours({"monday": None})).status, 400)
        self.assertEqual((await self.set_hours(WEEK, staff_of=2)).status, 404)
        reply = await handle(self.app, "GET /restaurants/{restaurant_id}/hours", Request({"restaurant_id": "1"}))
        self.assertEqual(reply.body, WEEK)

    async def test_the_kitchen_screen(self):
        for order_id in (1, 2, 3):
            await self.add_order(order_id, status="paid")
        await self.add_order(4)
        await self.choose(1, "2026-11-20T18:30:00+00:00")
        await self.choose(2, "2026-11-20T18:00:00+00:00")
        self.time += timedelta(minutes=20)
        request = Request({"restaurant_id": "1"}, staff_of=1)
        reply = await handle(self.app, "GET /restaurants/{restaurant_id}/kitchen", request)
        self.assertEqual(reply.body["orders"], [
            {"order": 3, "deliver": "as soon as possible", "start_now": True},
            {"order": 2, "deliver": "Fri 13:00", "start_now": True},
            {"order": 1, "deliver": "Fri 13:30", "start_now": False},
        ])
        request = Request({"restaurant_id": "1"}, staff_of=2)
        self.assertEqual((await handle(self.app, "GET /restaurants/{restaurant_id}/kitchen", request)).status, 404)
