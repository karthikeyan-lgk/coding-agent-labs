import pytest
from depot.ratelimit import TokenBucket
class Clock:
    def __init__(self): self.t = 100.0
    def __call__(self): return self.t
def test_keys_independent_and_cost():
    c = Clock(); b = TokenBucket(rate=2, burst=4, clock=c)
    assert b.allow("a", 4) and not b.allow("a") and b.allow("b", 3)
def test_failed_allow_takes_nothing():
    c = Clock(); b = TokenBucket(rate=1, burst=3, clock=c)
    assert b.allow("k", 2) and not b.allow("k", 2) and b.allow("k", 1) and not b.allow("k", 1)
def test_cap_at_burst():
    c = Clock(); b = TokenBucket(rate=10, burst=2, clock=c)
    b.allow("k", 2); c.t += 100
    assert b.allow("k", 2) and not b.allow("k")
def test_retry_after():
    c = Clock(); b = TokenBucket(rate=0.5, burst=2, clock=c)
    assert b.retry_after("k", 2) == 0.0
    b.allow("k", 2)
    assert b.retry_after("k") == pytest.approx(2.0) and b.retry_after("k", 2) == pytest.approx(4.0)
    c.t += 1
    assert b.retry_after("k") == pytest.approx(1.0)
    assert not b.allow("k")
def test_bad_cost():
    b = TokenBucket(rate=1, burst=2, clock=Clock())
    for bad in (0, -1, 3):
        with pytest.raises(ValueError):
            b.allow("k", bad)
        with pytest.raises(ValueError):
            b.retry_after("k", bad)
def test_forget_idle():
    c = Clock(); b = TokenBucket(rate=1, burst=2, clock=c)
    b.allow("full"); b.allow("busy", 2)
    c.t += 10; b.allow("busy", 1)
    c.t += 5
    assert b.forget_idle(10) == 1
    assert b.forget_idle(10) == 0
