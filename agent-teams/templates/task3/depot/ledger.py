"""Double-entry ledger. See TASK.md, part C."""
from datetime import date
from decimal import Decimal


class UnbalancedError(ValueError):
    pass


class Ledger:
    def __init__(self):
        pass

    def post(self, day: date, memo: str, entries: list) -> int:
        raise NotImplementedError

    def balance(self, account: str, as_of: date | None = None) -> Decimal:
        raise NotImplementedError

    def reverse(self, txn_id: int, day: date) -> int:
        raise NotImplementedError

    def trial_balance(self, as_of: date | None = None) -> dict:
        raise NotImplementedError

    def history(self, account: str) -> list:
        raise NotImplementedError
