"""A ready-made app for the tests: a temporary database, a pretend bank and a pretend messenger."""
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

from orders import clock, db
from orders.app import App
from orders.gateway import Gateway
from orders.notify import Notifier

NOON = datetime(2026, 11, 20, 17, 0, tzinfo=timezone.utc)  # noon in New York


class Bank:
    """Says yes to everything and remembers what it was asked."""

    def __init__(self):
        self.asked = []

    async def post(self, path, body):
        self.asked.append(body)
        return {"status": "ok", "reference": f"ref-{len(self.asked)}"}


class Messages:
    def __init__(self):
        self.sent = []

    async def send(self, channel, recipient_id, text):
        self.sent.append((channel, recipient_id, text))


class AppTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = f"{folder.name}/orders.db"
        db.migrate(path)
        self.bank, self.messages, self.time = Bank(), Messages(), NOON
        self.app = App(db.Pool(path), Gateway(self.bank.post), Notifier(self.messages.send), now=lambda: self.time)
        self.addCleanup(self.app.pool.close)
        await self.add_restaurant(1)

    async def add_restaurant(self, restaurant_id, tz="America/New_York"):
        async with self.app.pool.transaction() as conn:
            conn.execute(
                "INSERT INTO restaurants (id, name, tz) VALUES (?, ?, ?)",
                (restaurant_id, f"Restaurant {restaurant_id}", tz),
            )

    async def add_order(self, order_id, status="delivered", paid=4_200, fee=200, restaurant_id=1, hours_ago=1):
        """An order of $40.00 plus a $2.00 service fee, delivered an hour ago, unless told otherwise."""
        delivered = None if status == "paid" else self.time - timedelta(hours=hours_ago)
        day = clock.local_day(delivered or self.time, "America/New_York")
        async with self.app.pool.transaction() as conn:
            conn.execute(
                "INSERT INTO orders (id, customer_id, restaurant_id, payment_id, paid_cents, fee_cents, status,"
                " business_day, delivered_at) VALUES (?, 7, ?, ?, ?, ?, ?, ?, ?)",
                (order_id, restaurant_id, f"pay-{order_id}", paid, fee, status, day.isoformat(),
                 delivered and delivered.isoformat()),
            )
