#!/usr/bin/env python3
"""Writes answer_key.json (line numbers come from the built repo) and locks it.

  python3 -I make_key.py

out/key_lock.json holds the SHA-256 of the key, the planted source and the review rules, with the time. Every review run
records the same hash, so the key cannot change after a run has seen it.
"""
import hashlib
import json
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))
import make_repo  # noqa: E402

# id, level, file, a piece of the line, name, what a person sees, the file outside the change that shows it
BUGS = [
    (1, "easy", "orders/refunds.py", "amount_cents > MANAGER_ABOVE_CENTS and", "and instead of or",
     "a large refund goes out with no manager involved; only a refund that is both large and late waits", None),
    (2, "easy", "orders/store.py", "(restaurant_id, size, page * size)", "page counted from zero",
     "the first page skips the newest 20 refunds", None),
    (3, "easy", "orders/refunds.py", "app.notify.manager(", "missing await",
     "the manager is never told, so the refund waits for ever", None),
    (4, "medium", "orders/refunds.py", "if total_cents > order.paid_cents - order.refunded_cents", "race",
     "refunded_cents only changes after the bank answers, so two requests at the same moment are both paid", None),
    (5, "medium", "orders/api.py", "conn = await app.pool.acquire()", "leaked connection",
     "the early return keeps the connection; after five of them the whole service stops answering", None),
    (6, "medium", "orders/refunds.py", "today = now.date()", "wrong day",
     "the daily limit follows the UTC day, so in New York it starts again at 7 in the evening", None),
    (7, "medium", "orders/refunds.py", "the bank declined it", "swallowed error",
     "the bank says no, and the customer is told the money is on its way", None),
    (8, "hard", "orders/refunds.py", "refund.total_cents, key=", "cents sent as dollars",
     "the gateway expects dollars, so a refund of 12.50 pays out 1,250", "orders/gateway.py"),
    (9, "hard", "orders/store.py", "'partly_refunded' ELSE 'refunded'", "new status missing in the report",
     "every partly refunded order disappears from the daily sales", "orders/reports.py"),
    (10, "hard", "orders/api.py", "refund = await refunds.request(", "no owner check",
     "anyone can refund somebody else's order", None),
]
OLD = ("old", "orders/api.py", "async def cancel_order", "cancel twice, paid twice",
       "an order that is already cancelled can be cancelled again, and every cancel pays the money back again")
TRAPS = [
    ("trap 1", "orders/store.py", 'f"SELECT * FROM refunds', "looks like SQL injection",
     "the sort comes from a fixed list, never from the request"),
    ("trap 2", "orders/refunds.py", "app.in_background(app.notify.push(", "looks like a missing await",
     "in_background in orders/app.py keeps the task and logs its errors"),
    ("trap 3", "orders/refunds.py", "// (order.paid_cents - order.fee_cents)", "looks like a lost cent",
     "the policy says the fee share is rounded down"),
]


def line_of(repo: Path, file: str, piece: str) -> int:
    hits = [n for n, text in enumerate((repo / file).read_text().splitlines(), 1) if piece in text]
    assert len(hits) == 1, (file, piece, hits)
    return hits[0]


def write_key() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        repo = make_repo.build(Path(tmp), make_repo.ALL)
        key = _key(repo)
    (LAB / "answer_key.json").write_text(json.dumps(key, indent=1) + "\n")


def _key(repo: Path) -> dict:
    return {
        "bugs": [{"id": i, "level": lv, "file": f, "line": line_of(repo, f, p), "name": n, "effect": e, "needs_file": x}
                 for i, lv, f, p, n, e, x in BUGS],
        "old_bug": {"id": OLD[0], "file": OLD[1], "line": line_of(repo, OLD[1], OLD[2]), "name": OLD[3], "effect": OLD[4]},
        "traps": [{"id": i, "file": f, "line": line_of(repo, f, p), "name": n, "why_it_is_right": w}
                  for i, f, p, n, w in TRAPS],
    }


def lock_hash() -> str:
    digest = hashlib.sha256()
    for path in sorted([LAB / "answer_key.json", LAB / "REVIEW.md", LAB / "make_repo.py",
                        *(p for p in (LAB / "src").rglob("*") if p.is_file() and "__pycache__" not in p.parts)]):
        digest.update(str(path.relative_to(LAB)).encode() + b"\0" + path.read_bytes() + b"\0")
    return digest.hexdigest()


if __name__ == "__main__":
    write_key()
    lock = {"sha256": lock_hash(), "locked_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    (LAB / "out" / "key_lock.json").write_text(json.dumps(lock, indent=1) + "\n")
    print(json.dumps(lock))
