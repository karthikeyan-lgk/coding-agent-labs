from dataclasses import dataclass, field
from decimal import Decimal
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
    def add(self, sku, qty, unit_amount):
        if isinstance(unit_amount, float): raise TypeError("float")
        self.lines.append(Line(sku, qty, Money(Decimal(unit_amount), self.currency)))
    def subtotal(self):
        t = Money(Decimal(0), self.currency)
        for l in self.lines: t = t + l.unit.times(l.qty)
        return t.rounded()
    def tax(self):
        return self.subtotal().times(tax_rate(self.region)).rounded()
    def total(self):
        return self.subtotal() + self.tax()
