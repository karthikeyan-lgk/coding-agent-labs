# Menu import

A manager sends a CSV file and it replaces the whole menu. The columns are `name`, `price`, `category` and `available`,
in this order.

| Column | What we accept |
|---|---|
| name | any text, but each name only once (capitals do not matter) |
| price | dollars like `12.50` or `12`, up to `9999.99` |
| category | any text. An empty one becomes `Other` |
| available | `yes` or `no`. A dish with `no` is shown as sold out |

If one line is wrong we change nothing, and the answer lists the first 20 problems with their line numbers. A menu can
have 500 dishes.
