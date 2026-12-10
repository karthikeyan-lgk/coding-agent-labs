# TASK: invoices are wrong

Support ticket: "Some invoices are off by a cent, a Japanese invoice shows decimals on yen, and the tax on one
California order doesn't match our accountant's number."

The rules the shop wants (the accountant's way):

1. Money is exact: no floats anywhere in amounts or tax rates.
2. Each currency has its own number of decimal places in `depot/config.py` (USD 2, EUR 2, JPY 0).
3. A line amount is unit price x qty, exact.
4. The subtotal is the sum of the exact line amounts, rounded once to the currency's decimals, half up.
5. Tax is the region's rate x the rounded subtotal, rounded once to the currency's decimals, half up.
   (Not per line.)
6. Total = rounded subtotal + rounded tax.
7. Invoices print every amount with the currency's own number of decimals (yen with none).
8. `Order.add` accepts the unit amount as a `str`, `int` or `Decimal`; a `float` raises `TypeError`.

Find the cause and fix it in `depot/`. The tests in `tests/test_orders.py` and `tests/test_invoice.py` fail now.
More tests exist that you can't see, so follow every rule above, not only the visible tests. Keep the public names
(`Money`, `Order`, `Order.add/subtotal/tax/total`, `invoice.render`, `config.tax_rate`, `config.CURRENCY_DIGITS`).

When every test in `tests/` passes, you're done.
