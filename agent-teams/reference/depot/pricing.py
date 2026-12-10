from decimal import Decimal, ROUND_HALF_UP
C = Decimal("0.01")
class UnknownSku(KeyError):
    pass
def unit_price(sku, qty, catalog):
    if qty < 1: raise ValueError("qty")
    if sku not in catalog: raise UnknownSku(sku)
    item = catalog[sku]; off = max([p for m, p in item.get("tiers", []) if m <= qty], default=0)
    return (Decimal(item["base"]) * (Decimal(100) - Decimal(off)) / Decimal(100)).quantize(C, ROUND_HALF_UP)
def line_total(sku, qty, catalog):
    return unit_price(sku, qty, catalog) * qty
def order_quote(lines, catalog, coupon=None):
    q = {}
    for s, n in lines: q[s] = q.get(s, 0) + n
    sub = sum((line_total(s, n, catalog) for s, n in q.items()), Decimal("0.00"))
    if coupon is None: d = Decimal("0.00")
    elif coupon == "PCT10": d = (sub * Decimal("0.10")).quantize(C, ROUND_HALF_UP)
    elif coupon == "FLAT5": d = Decimal("5.00") if sub >= Decimal("50.00") else Decimal("0.00")
    else: raise ValueError(coupon)
    return {"subtotal": sub, "discount": d, "total": max(sub - d, Decimal("0.00"))}
