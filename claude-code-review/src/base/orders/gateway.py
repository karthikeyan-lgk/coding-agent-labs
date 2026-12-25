"""Client for the payment gateway."""
from decimal import Decimal


class GatewayError(Exception):
    """The gateway did not do what we asked."""


class GatewayDeclined(GatewayError):
    """The bank said no. No money moved."""


class GatewayNoAnswer(GatewayError):
    """No clear answer, after the retries in the transport. The money may or may not have moved."""


class Gateway:
    def __init__(self, post):
        # async function: (path, body) -> reply. It retries with the same body and raises GatewayNoAnswer in the end.
        self._post = post

    async def refund(self, payment_id: str, amount: Decimal, key: str) -> str:
        """Send money back to the card that paid, and return the gateway's reference.

        `amount` is in dollars, for example Decimal("12.50").
        The gateway pays out once per `key`, however often it is asked.
        """
        body = {"payment": payment_id, "amount": str(amount), "key": key}
        reply = await self._post("/refunds", body)
        if reply["status"] != "ok":
            raise GatewayDeclined(reply.get("reason", "declined"))
        return reply["reference"]
