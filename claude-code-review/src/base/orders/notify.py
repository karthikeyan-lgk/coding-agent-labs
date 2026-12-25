"""Messages to customers and managers."""


class Notifier:
    def __init__(self, send):
        self._send = send  # async function: (channel, recipient_id, text)

    async def email(self, customer_id: int, text: str) -> None:
        await self._send("email", customer_id, text)

    async def push(self, customer_id: int, text: str) -> None:
        await self._send("push", customer_id, text)

    async def manager(self, restaurant_id: int, text: str) -> None:
        await self._send("manager", restaurant_id, text)
