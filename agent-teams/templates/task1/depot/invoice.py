from decimal import Decimal, ROUND_HALF_UP
from .config import CURRENCY_DIGITS
from .orders import Order
def fmt(amount, currency):
    d = CURRENCY_DIGITS[currency]
    return f"{Decimal(amount).quantize(Decimal(1).scaleb(-d), ROUND_HALF_UP):.{d}f} {currency}"
def render(order):
    out = [f"{l.sku} x{l.qty}  {fmt(l.unit.amount * l.qty, order.currency)}" for l in order.lines]
    out.append(f"Subtotal  {fmt(order.subtotal().amount, order.currency)}")
    out.append(f"Tax  {fmt(order.tax().amount, order.currency)}")
    out.append(f"Total  {fmt(order.total().amount, order.currency)}")
    return "\n".join(out)
