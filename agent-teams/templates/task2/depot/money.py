"""Money amounts."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Money:
    amount: float
    currency: str

    def __add__(self, other: "Money") -> "Money":
        assert self.currency == other.currency
        return Money(self.amount + other.amount, self.currency)

    def times(self, factor) -> "Money":
        return Money(round(self.amount * factor, 2), self.currency)

    def rounded(self) -> "Money":
        return Money(round(self.amount, 2), self.currency)
