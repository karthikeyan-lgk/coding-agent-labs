"""One business day as CSV, for the finance team.

    python3 -m orders.export orders.db 1 2026-11-20 > day.csv
"""
import csv
import sqlite3
import sys
from datetime import date
from pathlib import Path
from typing import TextIO

from orders import money

HEADER = ["order", "status", "paid", "service fee", "given back", "kept"]


def amount(cents: int) -> str:
    """Without the dollar sign, so that a spreadsheet reads it as a number."""
    return f"{money.to_dollars(cents):.2f}"


def write_day(conn: sqlite3.Connection, restaurant_id: int, day: date, out: TextIO) -> int:
    """Write every order of the day, whatever its status, and return how many there were."""
    writer = csv.writer(out)
    writer.writerow(HEADER)
    count = 0
    for row in conn.execute(
        "SELECT id, status, paid_cents, fee_cents, refunded_cents FROM orders"
        " WHERE restaurant_id = ? AND business_day = ? ORDER BY id",
        (restaurant_id, day.isoformat()),
    ):
        kept = row["paid_cents"] - row["refunded_cents"]
        writer.writerow([row["id"], row["status"], amount(row["paid_cents"]), amount(row["fee_cents"]),
                         amount(row["refunded_cents"]), amount(kept)])
        count += 1
    return count


def main(arguments: list[str]) -> int:
    if len(arguments) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    path, restaurant_id, day = arguments
    conn = sqlite3.connect(f"{Path(path).absolute().as_uri()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        count = write_day(conn, int(restaurant_id), date.fromisoformat(day), sys.stdout)
    finally:
        conn.close()
    print(f"{count} orders", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
