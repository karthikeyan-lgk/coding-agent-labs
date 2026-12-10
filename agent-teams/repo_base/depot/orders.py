"""Orders: lines, tax and the total."""
from dataclasses import dataclass, field

from .config import tax_rate
from .money import Money


@dataclass
class Line:
    sku: str
    qty: int
    unit: Money


@dataclass
class Order:
    region: str
    currency: str
    lines: list = field(default_factory=list)

    def add(self, sku: str, qty: int, unit_amount) -> None:
        self.lines.append(Line(sku, qty, Money(unit_amount, self.currency)))

    def subtotal(self) -> Money:
        total = Money(0.0, self.currency)
        for line in self.lines:
            total = total + line.unit.times(line.qty)
        return total

    def tax(self) -> Money:
        rate = tax_rate(self.region)
        total = Money(0.0, self.currency)
        for line in self.lines:
            total = total + line.unit.times(line.qty).times(rate)
        return total

    def total(self) -> Money:
        return (self.subtotal() + self.tax()).rounded()
