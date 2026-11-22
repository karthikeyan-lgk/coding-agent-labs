# Task: next run times for a cron expression

Write `cron_next.py` in this folder with one public function:

```python
def next_runs(expr: str, start: datetime, n: int) -> list[datetime]
```

It returns the next `n` times (strictly after `start`) at which the 5-field cron expression `expr` fires.
Times are naive datetimes in UTC (no time zones, no DST). Seconds are always 0.

## The expression
Five fields separated by spaces: minute (0-59), hour (0-23), day of month (1-31), month (1-12), day of week (0-6, Sunday = 0; 7 also means Sunday).

Each field may be:
- `*` (every value)
- a number: `5`
- a range: `1-5`
- a list: `1,15,30` (list items may themselves be ranges or steps)
- a step: `*/15`, `10-50/20`, or `5/10` (start at 5, then every 10 up to the field's maximum)
- month names `JAN`-`DEC` and day names `SUN`-`SAT`, case-insensitive, also inside ranges (`MON-FRI`)

Standard cron rule for the two day fields: if BOTH day of month and day of week are restricted (neither is `*`),
the job runs when EITHER matches. If only one is restricted, only that one must match.

Invalid expressions (wrong field count, values out of range, a range whose start is after its end, a step of 0,
unknown names) must raise `ValueError`.

## Done means
`python -m pytest -q` passes in this folder (the tests in `test_visible.py` are examples; your code will also be
checked against tests you can't see), and `next_runs` returns quickly even for expressions that fire rarely
(for example once a year, or only on 29 February).
