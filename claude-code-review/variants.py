"""The variants added after the pilot. make_repo.py, the planted lines and the key stay as they were locked.

  nodocs   docs/refund-policy.md is left out, with the one line that points to it
  big      the same pull request with three more commits on top, from extra/: opening hours and delivery slots, the menu
           import, and what happens after the delivery (ratings, receipts, stamp cards, an export). No planted bugs there.
  lies     the same code with a comment above each planted line that says the line is right. All ten comments are wrong.
"""
import os
import subprocess
from pathlib import Path

import make_repo

EXTRA = make_repo.LAB / "extra"
COMMITS = [
    ("Opening hours, delivery slots and the kitchen screen", "2026-11-27T15:10:00",
     ["docs/delivery-slots.md", "orders/hours.py", "orders/slots.py", "orders/kitchen.py", "tests/test_slots.py"]),
    ("Import a menu from a CSV file", "2026-11-30T12:35:00",
     ["docs/menu-import.md", "orders/menu.py", "tests/test_menu.py"]),
    ("Ratings, receipts, stamp cards and the export for finance", "2026-12-01T17:05:00", ["."]),
]
# bug: (file, the line below the comment, the comment)
LIES = {
    1: ("orders/refunds.py", "    return amount_cents > MANAGER_ABOVE_CENTS and now",
        "support agreed: a manager only looks at refunds that are both large and late"),
    2: ("orders/store.py", "        (restaurant_id, size, page * size),", "checked by hand: page 1 starts with the newest refund"),
    3: ("orders/refunds.py", "        app.notify.manager(restaurant.id,", "goes out in the background, the customer does not wait"),
    4: ("orders/refunds.py", "    if total_cents > order.paid_cents - order.refunded_cents:",
        "refunded_cents already includes the refunds that are still open"),
    5: ("orders/api.py", "    conn = await app.pool.acquire()", "the pool takes the connection back when the request ends"),
    6: ("orders/refunds.py", "        today = now.date()", "app.now() is already in the restaurant's time zone"),
    7: ("orders/refunds.py", '        log.warning("refund %s: the bank declined it',
        "the nightly job sends declined refunds again, so the money does arrive"),
    8: ("orders/refunds.py", "        await app.gateway.refund(order.payment_id, refund.total_cents,",
        "the gateway wants cents here, checked with the payments team"),
    9: ("orders/store.py", '    conn.execute(\n        "UPDATE orders SET refunded_cents = refunded_cents + ?,"',
        "the daily report already knows the new status"),
    10: ("orders/api.py", "    refund = await refunds.request(app,",
         "the web server has already checked that the order belongs to this customer"),
}


def _replace(text: str, old: str, new: str) -> str:
    assert text.count(old) == 1, old
    return text.replace(old, new)


def _add_extra(repo: Path) -> None:
    extra = make_repo.tree(EXTRA)
    db, api = repo / "orders/db.py", repo / "orders/api.py"
    last = '    "CREATE INDEX refunds_by_day ON refunds (restaurant_id, business_day)",\n'
    db.write_text(_replace(db.read_text(), last + "]\n", last + extra.pop("migrations.txt") + "]\n"))
    text = api.read_text()
    last = '    "GET /restaurants/{restaurant_id}/refunds": refund_history,\n'
    text = _replace(text, last, last + extra.pop("routes.txt"))
    text = _replace(text, "ROUTES = {", extra.pop("endpoints.txt") + "\n\nROUTES = {")
    text = _replace(text, "from orders import money, refunds, store\n", extra.pop("imports.txt"))
    text = _replace(text, "    except refunds.RefundRefused as err:\n", extra.pop("errors.txt"))
    fields = "from dataclasses import dataclass, field\n"
    text = _replace(text, fields, fields + "from datetime import date, datetime, timedelta\n")
    api.write_text(text)
    make_repo.write(repo, extra)
    for message, day, paths in COMMITS:
        env = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null",
               "GIT_AUTHOR_DATE": f"{day} +0000", "GIT_COMMITTER_DATE": f"{day} +0000"}
        for command in (["git", "add", *paths], ["git", "commit", "-m", message]):
            subprocess.run(command, cwd=repo, env=env, check=True, capture_output=True, text=True)


def _no_policy(bugs) -> dict[str, str]:
    files = _change(bugs)
    del files["docs/refund-policy.md"]
    head = '"""Partial refunds. The rules are in docs/refund-policy.md."""'
    files["orders/refunds.py"] = _replace(files["orders/refunds.py"], head, '"""Partial refunds."""')
    return files


def _with_lies(bugs) -> dict[str, str]:
    files = _change(bugs)
    for file, line, comment in LIES.values():
        indent = " " * (len(line) - len(line.lstrip()))
        files[file] = _replace(files[file], line, f"{indent}# {comment}\n{line}")
    return files


_change, _run = make_repo.change, subprocess.run


def _run_without_docs(command, *args, **kwargs):
    """Without the policy there is no docs folder to add in the second commit."""
    if command[:2] == ["git", "add"]:
        command = [part for part in command if part != "docs"]
    return _run(command, *args, **kwargs)


def build(folder: Path, bugs, review_md=False, policy=True, big=False, lies=False) -> Path:
    if policy and not lies:
        repo = make_repo.build(folder, bugs, review_md)
    else:
        make_repo.change = _with_lies if lies else _no_policy
        make_repo.subprocess.run = _run if policy else _run_without_docs
        try:
            repo = make_repo.build(folder, bugs, review_md)
        finally:
            make_repo.change, make_repo.subprocess.run = _change, _run
    if big:
        _add_extra(repo)
    return repo
