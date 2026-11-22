# Task: next run times for a cron expression, with time zones

Write `cron_next.py` in this folder with one public function:

```python
def next_runs(expr: str, start: datetime, n: int, tz: str = "UTC") -> list[datetime]
```

It returns the next `n` times (strictly after `start`) at which the 5-field cron expression `expr` fires in the
time zone `tz` (an IANA name such as `"Europe/London"`; use the standard library's `zoneinfo`).

- `start` must be timezone-aware (any zone); a naive `start` raises `ValueError`.
- An unknown `tz` raises `ValueError`.
- The returned datetimes are timezone-aware, in `tz` (`tzinfo=ZoneInfo(tz)`), with seconds and microseconds 0,
  in increasing order. `n = 0` returns `[]`.
- The expression is matched against the **local wall-clock time** in `tz`.

## Daylight saving
- A local time that doesn't exist (the clock jumps forward over it) never fires. Nothing is moved to another time.
- A local time that happens twice (the clock goes back) fires only once, at its **first** occurrence.

## The expression
Five fields separated by single spaces: minute (0-59), hour (0-23), day of month (1-31), month (1-12),
day of week (0-6, Sunday = 0; 7 also means Sunday).

Each field may be:
- `*` (every value)
- a number: `5`
- a range: `1-5`
- a list: `1,15,30` (list items may themselves be ranges, steps, or the special forms below)
- a step: `*/15`, `10-50/20`, or `5/10` (start at 5, then every 10 up to the field's maximum)
- month names `JAN`-`DEC` and day names `SUN`-`SAT`, case-insensitive, also inside ranges (`MON-FRI`)

Special forms:
- Day of month `L`: the last day of the month (e.g. 28 or 29 February, 30 April).
- Day of week `<d>L`: the last `<d>` of the month, where `<d>` is a day number or name: `5L` and `FRIL` both mean
  the last Friday.
- Day of week `<d>#<k>` with `k` from 1 to 5: the k-th `<d>` of the month (`MON#2` = second Monday). If the month has
  no k-th such day, it doesn't fire that month.
- `L` and `#` are only allowed in those fields, can't be part of a range or a step, but can be list items
  (`1,15,L`, `MON#1,FRIL`).

Standard cron rule for the two day fields: if BOTH day of month and day of week are restricted (neither is `*`),
the job runs when EITHER matches. If only one is restricted, only that one must match.

## Errors
Raise `ValueError` for: wrong field count, values out of range, a range whose start is after its end, a step of 0,
unknown names, `L` or `#` where they aren't allowed or malformed (`#0`, `#6`), a naive `start`, an unknown `tz`,
and an expression that can **never** fire (for example `0 0 30 2 *`).

## Done means
`python -m pytest -q` passes in this folder (the tests in `test_visible.py` are examples; your code will also be
checked against tests you can't see, each of which must finish in under 2 seconds), including for expressions that
fire very rarely (some fire only once in decades).
