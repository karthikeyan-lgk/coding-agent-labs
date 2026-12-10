from depot.ratelimit import TokenBucket
class Clock:
    t = 0.0
    def __call__(self): return self.t
def test_burst_then_refill():
    c = Clock(); b = TokenBucket(rate=1, burst=2, clock=c)
    assert b.allow("k") and b.allow("k") and not b.allow("k")
    c.t = 1.0
    assert b.allow("k")
