"""Token buckets. See TASK.md, part E."""
import time


class TokenBucket:
    def __init__(self, rate: float, burst: int, clock=time.monotonic):
        pass

    def allow(self, key, cost: int = 1) -> bool:
        raise NotImplementedError

    def retry_after(self, key, cost: int = 1) -> float:
        raise NotImplementedError

    def forget_idle(self, seconds: float) -> int:
        raise NotImplementedError
