"""The SQLite connection pool and the schema."""
import asyncio
import sqlite3
from contextlib import asynccontextmanager

# Applied in order, once each. Add new steps at the end and never change an old one.
MIGRATIONS = [
    """CREATE TABLE restaurants (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        tz TEXT NOT NULL
    )""",
    """CREATE TABLE orders (
        id INTEGER PRIMARY KEY,
        customer_id INTEGER NOT NULL,
        restaurant_id INTEGER NOT NULL REFERENCES restaurants(id),
        payment_id TEXT NOT NULL,
        paid_cents INTEGER NOT NULL,
        fee_cents INTEGER NOT NULL,
        refunded_cents INTEGER NOT NULL DEFAULT 0,
        status TEXT NOT NULL,
        business_day TEXT NOT NULL,
        delivered_at TEXT
    )""",
    "CREATE INDEX orders_by_day ON orders (restaurant_id, business_day)",
    "ALTER TABLE restaurants ADD COLUMN daily_refund_limit_cents INTEGER NOT NULL DEFAULT 50000",
    """CREATE TABLE refunds (
        id INTEGER PRIMARY KEY,
        order_id INTEGER NOT NULL REFERENCES orders(id),
        restaurant_id INTEGER NOT NULL REFERENCES restaurants(id),
        amount_cents INTEGER NOT NULL,
        fee_cents INTEGER NOT NULL,
        reason TEXT NOT NULL,
        status TEXT NOT NULL,
        business_day TEXT NOT NULL
    )""",
    "CREATE INDEX refunds_by_day ON refunds (restaurant_id, business_day)",
]


class PoolTimeout(RuntimeError):
    """Every connection is in use and none came back in time."""


def _open(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path, isolation_level=None)  # we write BEGIN and COMMIT ourselves
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def migrate(path: str) -> None:
    """Bring the database file up to the newest schema."""
    conn = _open(path)
    done = conn.execute("PRAGMA user_version").fetchone()[0]
    for number, step in enumerate(MIGRATIONS[done:], start=done + 1):
        conn.execute("BEGIN")
        conn.execute(step)
        conn.execute(f"PRAGMA user_version = {number}")
        conn.execute("COMMIT")
    conn.close()


class Pool:
    """A fixed number of connections, shared by all requests."""

    def __init__(self, path: str, size: int = 5, wait_seconds: float = 3.0):
        self._wait = wait_seconds
        self._free: asyncio.Queue[sqlite3.Connection] = asyncio.Queue()
        for _ in range(size):
            self._free.put_nowait(_open(path))

    async def acquire(self) -> sqlite3.Connection:
        """Take a connection out of the pool. Give it back with release()."""
        try:
            return await asyncio.wait_for(self._free.get(), self._wait)
        except asyncio.TimeoutError:
            raise PoolTimeout("no free database connection") from None

    def release(self, conn: sqlite3.Connection) -> None:
        self._free.put_nowait(conn)

    @asynccontextmanager
    async def transaction(self):
        """One write transaction: commits at the end, rolls back if the block raises."""
        conn = await self.acquire()
        try:
            conn.execute("BEGIN IMMEDIATE")
            try:
                yield conn
            except BaseException:
                conn.execute("ROLLBACK")
                raise
            conn.execute("COMMIT")
        finally:
            self.release(conn)

    def close(self) -> None:
        while not self._free.empty():
            self._free.get_nowait().close()
