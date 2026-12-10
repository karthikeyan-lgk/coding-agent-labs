"""Plain-text invoices."""
from .orders import Order


def fmt(amount, currency: str) -> str:
    return f"{amount:.2f} {currency}"


def render(order: Order) -> str:
    out = []
    for line in order.lines:
        out.append(f"{line.sku} x{line.qty}  {fmt(line.unit.amount * line.qty, order.currency)}")
    out.append(f"Subtotal  {fmt(order.subtotal().amount, order.currency)}")
    out.append(f"Tax  {fmt(order.tax().amount, order.currency)}")
    out.append(f"Total  {fmt(order.total().amount, order.currency)}")
    return "\n".join(out)
