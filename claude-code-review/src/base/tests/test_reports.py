from datetime import date

from orders import reports
from tests.helpers import AppTest


class ReportTests(AppTest):
    async def test_daily_sales_counts_delivered_orders(self):
        await self.add_order(1)
        await self.add_order(2, paid=1_800, fee=100)
        await self.add_order(3, status="paid")
        async with self.app.pool.transaction() as conn:
            self.assertEqual(reports.daily_sales(conn, 1, date(2026, 11, 20)), 6_000)
