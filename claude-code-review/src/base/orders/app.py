"""What every endpoint needs: the database, the payment gateway, messages and a clock."""
import asyncio
import logging
from collections.abc import Callable, Coroutine
from dataclasses import dataclass, field
from datetime import datetime

from orders import clock
from orders.db import Pool
from orders.gateway import Gateway
from orders.notify import Notifier

log = logging.getLogger(__name__)


@dataclass
class App:
    pool: Pool
    gateway: Gateway
    notify: Notifier
    now: Callable[[], datetime] = clock.utc_now
    _tasks: set[asyncio.Task] = field(default_factory=set)

    def in_background(self, work: Coroutine) -> None:
        """Start something the customer should not wait for. It is kept until it ends, and errors are logged."""
        task = asyncio.create_task(work)
        self._tasks.add(task)
        task.add_done_callback(self._ended)

    def _ended(self, task: asyncio.Task) -> None:
        self._tasks.discard(task)
        if not task.cancelled() and task.exception():
            log.error("background work failed", exc_info=task.exception())
