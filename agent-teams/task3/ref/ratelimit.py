import time
class TokenBucket:
    def __init__(self, rate, burst, clock=time.monotonic):
        self.rate, self.burst, self.clock, self.s = rate, burst, clock, {}
    def _state(self, key):
        now = self.clock()
        if key not in self.s: return float(self.burst), now
        tok, last, _ = self.s[key]
        return min(float(self.burst), tok + (now - last) * self.rate), now
    def _check(self, cost):
        if cost <= 0 or cost > self.burst: raise ValueError("cost")
    def allow(self, key, cost=1):
        self._check(cost); tok, now = self._state(key)
        if tok >= cost:
            self.s[key] = (tok - cost, now, now); return True
        self.s[key] = (tok, now, self.s[key][2] if key in self.s else now); return False
    def retry_after(self, key, cost=1):
        self._check(cost); tok, _ = self._state(key)
        return 0.0 if tok >= cost else (cost - tok) / self.rate
    def forget_idle(self, seconds):
        now = self.clock(); gone = [k for k, (tok, last, used) in self.s.items()
                                   if now - used >= seconds and min(float(self.burst), tok + (now - last) * self.rate) >= self.burst]
        for k in gone: del self.s[k]
        return len(gone)
