class T(AppTest):
    async def test_cancel_twice(self):
        await self.add_order(1,status="paid")
        for _ in range(2):
            print(await handle(self.app,"POST /orders/{order_id}/cancel",Request({"order_id":"1"},user_id=7)))
        print(self.bank.asked)
