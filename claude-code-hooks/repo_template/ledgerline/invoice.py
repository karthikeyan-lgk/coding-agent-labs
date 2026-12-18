"""Invoice totals for a small shop: line items, a tax rate, totals in paise."""


def subtotal(items):
    """items: list of (unit_price_paise, qty)."""
    return sum(price * qty for price, qty in items)


def total(items, tax_rate=0.18):
    """Subtotal plus tax, rounded half up to the nearest paisa."""
    sub = subtotal(items)
    return int(sub * (1 + tax_rate) + 0.5)
