from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from .config import CURRENCY_DIGITS
@dataclass(frozen=True)
class Money:
    amount: Decimal
    currency: str
    def __add__(self, other):
        assert self.currency == other.currency
        return Money(self.amount + other.amount, self.currency)
    def times(self, factor):
        return Money(self.amount * Decimal(factor), self.currency)
    def rounded(self):
        return Money(self.amount.quantize(Decimal(1).scaleb(-CURRENCY_DIGITS[self.currency]), ROUND_HALF_UP), self.currency)
