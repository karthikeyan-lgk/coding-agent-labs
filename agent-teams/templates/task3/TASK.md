# TASK: six new modules for the depot service

Implement the six stub modules below. Standard library only. Each part has a few visible tests in `tests/`; more
tests exist that you can't see, so follow every rule here, not only the visible tests. Don't change the names or
signatures in the stubs. Each module is independent of the others.

## Part A: `depot/cron.py` (job schedules)

1. `parse(expr)` takes five space-separated fields: minute (0-59), hour (0-23), day of month (1-31), month (1-12),
   day of week (0-7, where both 0 and 7 mean Sunday). It returns a `CronSpec` (fields described in the stub).
2. Each field accepts `*`, a number, a range `a-b`, a list `a,b,c` (items may be ranges), and a step `*/n` or
   `a-b/n`. Months accept `JAN`-`DEC` and days of week accept `SUN`-`SAT`, in any case, also inside ranges.
3. Anything else (wrong field count, out-of-range values, `b < a` in a range, step 0, empty items) raises
   `ValueError`.
4. `next_run(expr, after)` returns the first whole minute strictly after `after` (seconds and microseconds of
   `after` are ignored) that matches. Day rule: if BOTH day of month and day of week are restricted (neither is
   `*`), a day matches when EITHER matches; otherwise both must match. Search at most 5 years ahead, then raise
   `ValueError` (e.g. `0 0 31 2 *`).
5. `runs_between(expr, start, end)` lists every matching minute in `(start, end]`, in order. More than 1000 results
   raise `ValueError`.

## Part B: `depot/query.py` (a filter language for stock rows)

1. `compile_query(text)` returns a function `row -> bool`; `select(rows, text)` returns the matching rows in order.
2. Grammar, lowest precedence first: `or`, `and`, `not`, then a comparison or a parenthesised expression.
   Keywords are lower case.
3. A comparison is `field op literal`, with op one of `==`, `!=`, `<`, `<=`, `>`, `>=`, `~` (the field's string
   contains the literal string), or `field in [lit, lit, ...]`.
4. Fields match `[A-Za-z_][A-Za-z0-9_.]*`; a dot reads a nested dict (`loc.zone` is `row["loc"]["zone"]`).
5. Literals: integers, decimals (`1.5`, read as float), strings in single or double quotes with `\` escaping the
   next character, `true`, `false`, `null`.
6. A missing field makes every comparison false, except `== null` (true) and `!= null` (false).
7. Comparing a string with a number, or ordering (`<` etc.) against `null` or booleans, is false, never an error.
   `true`/`false` only equal the booleans (`1 == true` is false).
8. Any syntax error raises `QueryError` (a `ValueError`).

## Part C: `depot/ledger.py` (double-entry ledger)

1. `Ledger.post(day, memo, entries)`: `entries` is a list of `(account, Decimal)`. It needs at least two entries,
   no zero amounts, and amounts that sum to exactly zero (else `UnbalancedError`, a `ValueError`; the other
   problems raise `ValueError`). Account names are segments joined by `:` (`Assets:Cash`), no empty segment
   (else `ValueError`). Returns the transaction id: 1, 2, 3, ... in posting order.
2. `balance(account, as_of=None)` sums the account and all its sub-accounts (`Assets` includes `Assets:Cash`
   but not `AssetsOld`), counting only transactions with `day <= as_of` when given. Unknown accounts give 0.
3. `reverse(txn_id, day)` posts the negated entries with memo `"Reversal of #<id>"` and returns the new id.
   Reversing the same transaction twice, or reversing a reversal, raises `ValueError`. Unknown id raises `KeyError`.
4. `trial_balance(as_of=None)` returns `{account: balance}` for every account that appears in an entry, leaving
   out zero balances, with keys in sorted order.
5. `history(account)` returns `(txn_id, day, memo, amount)` for every entry on the account or its sub-accounts,
   sorted by day, then id, then account name.

## Part D: `depot/binpack.py` (packing orders into boxes)

1. `pack(items, box)`: `items` are dicts `{"id", "weight", "volume"}`, `box` is `{"max_weight", "max_volume"}`.
   First-fit decreasing: sort items by volume (largest first), then weight (largest first), then id (A-Z); put
   each into the first box that still has room for both weight and volume, else open a new box.
2. An item that can't fit an empty box raises `ValueError` whose message contains its id.
3. Returns a list of boxes, each a list of item ids in the order they were placed.
4. `summary(boxes, items, box)` returns one dict per box: `{"weight", "volume", "fill"}`, where fill is
   volume / max_volume rounded to 2 decimals (`round(x, 2)`).

## Part E: `depot/ratelimit.py` (token buckets)

1. `TokenBucket(rate, burst, clock=time.monotonic)`: `rate` tokens per second, at most `burst` tokens. Every key
   starts full.
2. `allow(key, cost=1)`: refill continuously since the key's last update (capped at burst); if the key has at least
   `cost` tokens, take them and return True, else return False and take nothing. `cost > burst` or `cost <= 0`
   raises `ValueError`.
3. `retry_after(key, cost=1)` returns the seconds until `allow(key, cost)` would succeed (0.0 if it would now),
   without taking anything.
4. `forget_idle(seconds)` deletes keys that are full and haven't been used by `allow` for at least `seconds`;
   returns how many were deleted.

## Part F: `depot/routes.py` (delivery routes)

1. `edges` is a list of `(a, b, minutes)`, undirected. A negative `minutes` raises `ValueError`.
2. `shortest_path(edges, start, end)` returns `(total_minutes, [nodes...])`, or `None` when there is no path.
   `start == end` gives `(0, [start])`. Ties: fewer stops first, then the path list that sorts first.
3. `nearest(edges, start, candidates, k)` returns up to `k` `(name, minutes)` pairs for reachable candidates,
   closest first, ties by name. The start itself counts (0 minutes) if it is a candidate.
4. `without(edges, closed)`: `closed` is a list of `(a, b)` pairs in either order; returns the edges that aren't
   closed, keeping order.

When every test in `tests/` passes, you're done.
