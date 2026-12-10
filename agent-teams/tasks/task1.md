# TASK: three features in three modules

Implement the three stub modules below. Standard library only. Each part has its own tests in `tests/`
(`test_pricing.py`, `test_dates.py`, `test_stockcsv.py`); they fail now. More tests exist that you can't see, so
follow every rule here, not only the visible tests. Don't change the function names or signatures.

## Part A: `depot/pricing.py`

A catalog is a dict: `{"ABC-0001": {"base": Decimal("12.50"), "tiers": [(10, 5), (50, 12)]}, ...}`.
`tiers` is a list of `(min_qty, percent_off)` in any order.

1. `unit_price(sku, qty, catalog)` returns the base price minus the best tier whose `min_qty <= qty`
   (the highest `percent_off` among those). No tier applies below the smallest `min_qty`.
   Unknown sku raises `UnknownSku`. `qty < 1` raises `ValueError`.
2. The unit price is rounded to cents, half up (`Decimal.quantize(Decimal("0.01"), ROUND_HALF_UP)`).
3. `line_total(sku, qty, catalog)` = rounded unit price x qty (already exact in cents).
4. `order_quote(lines, catalog, coupon=None)`: `lines` is a list of `(sku, qty)`; the same sku may appear twice,
   and then its quantities are added together BEFORE the tier is chosen.
   Returns `{"subtotal": Decimal, "discount": Decimal, "total": Decimal}`.
5. Coupons: `"PCT10"` takes 10% off the subtotal (rounded half up to cents). `"FLAT5"` takes 5.00 off only when the
   subtotal is at least 50.00. Any other non-None coupon raises `ValueError`. The total is never below 0.00.

## Part B: `depot/dates.py`

Business days are Monday to Friday, minus any date in `holidays` (an iterable of `date`).

1. `add_business_days(start, n, holidays=())`: move `n` business days from `start` (n may be 0 or negative).
   With `n == 0`, return `start` if it is a business day, otherwise the next business day.
2. `business_days_between(a, b, holidays=())`: the number of business days in `(a, b]` (start excluded, end
   included). If `b < a`, return the negative of `business_days_between(b, a)`. Equal dates give 0.
3. `ship_date(order_time, cutoff_hour=14, holidays=())`: an order placed on a business day strictly before
   `cutoff_hour:00` ships that day. Otherwise it ships on the next business day.

## Part C: `depot/stockcsv.py`

1. `parse_stock(text)` returns `(rows, errors)`. The first non-blank line must be the header `sku,qty,location`
   (spaces around names allowed); if not, return `([], [(1, "bad header")])`.
2. Each later line is `sku,qty,location`. Strip spaces around each field. Skip blank lines.
   Line numbers count every line of the text, starting at 1, blank lines included.
3. A row is valid when: sku matches `^[A-Z]{3}-\d{4}$`, qty is a whole number >= 0, and location is not empty.
   A valid row becomes `{"sku": str, "qty": int, "location": str}`.
4. Errors are `(line_number, message)` with message one of: `"bad sku"`, `"bad qty"`, `"no location"`,
   `"wrong field count"`, `"duplicate"`. Report only the first problem on a line, checked in this order:
   field count, sku, qty, location. A second valid row with the same sku AND location is a `"duplicate"` error
   (the first one stays).
5. `merge_stock(rows)` returns `{sku: total qty across locations}`.
6. `low_stock(rows, threshold)` returns the skus whose merged total is strictly below `threshold`, sorted by total
   (lowest first), then by sku.

When every test in `tests/` passes, you're done.
