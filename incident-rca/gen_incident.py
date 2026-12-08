#!/usr/bin/env python3
"""Generate the incident folder the agent investigates. Fictional shop, generated data, fixed seed.

Usage: python3 gen_incident.py <out dir> [--slice]

What happens in the data (the answer key, never copied into the folder; see answer_key.json):
- 13:58:10 checkout v4.12.0 ships a config change to its inventory client: pool.max_connections 64 -> 8,
  retry.max_attempts 1 -> 4, pool.acquire_timeout_ms 500 -> 2000. Nothing breaks yet: 8 connections are enough
  at the normal checkout rate.
- 14:00 a "flash sale" push notification raises checkout traffic. Each inventory reserve holds a connection for
  about 0.9 s, so 8 connections per instance run out. Waiting requests time out after 2 s and retry up to 4 times,
  which adds more demand. From about 14:02 most checkouts fail with 504.
- The decoy: payments v2.8.3 (13:55) moved the refund batch job to 14:00. From 14:00:30 to about 14:07 the batch
  hits the card provider's rate limit and payments logs thousands of ERROR lines with stack traces. Card charges
  for checkout are not affected; they fall only because fewer checkouts get past inventory.
- Inventory itself stays healthy: its own reserve latency does not change, it just gets fewer requests.

Files written: logs/app.log (JSON lines, all services, about 50 MB), traces/checkout_traces.otlp.json (OTLP JSON,
a 2% sample of checkouts), change_log.txt, postmortem_template.md.
--slice writes the control arm's folder instead: app.log cut to 13:50-14:20, checkout and inventory only, no decoy.
"""
import json, math, random, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

SEED = 20261120
DAY = datetime(2026, 11, 20, tzinfo=timezone.utc)          # Friday
T0, T1 = DAY.replace(hour=13, minute=15), DAY.replace(hour=14, minute=30)
CHANGE = DAY.replace(hour=13, minute=58, second=10)
SALE = DAY.replace(hour=14, minute=0)
REFUND_START, REFUND_END = DAY.replace(hour=14, minute=0, second=30), DAY.replace(hour=14, minute=6, second=52)
INSTANCES = ["checkout-7d9f-1", "checkout-7d9f-2"]
HOLD_S = 0.9                                                # an inventory reserve holds a connection this long

rng = random.Random(SEED)


def ts(t):
    return t.strftime("%Y-%m-%dT%H:%M:%S.") + f"{t.microsecond // 1000:03d}Z"


def hexid(n):
    return "".join(rng.choice("0123456789abcdef") for _ in range(n))


def checkout_rate(t):
    """New checkouts per second per instance."""
    base = 2.0 + 0.3 * math.sin((t - T0).total_seconds() / 900)
    if t >= SALE:
        ramp = min(1.0, (t - SALE).total_seconds() / 120)
        decay = math.exp(-max(0.0, (t - SALE).total_seconds() - 600) / 1500)
        base += 9.0 * ramp * decay
    return base


def pool_size(t):
    return 8 if t >= CHANGE else 64


def poisson(lam):
    if lam > 30:
        return max(0, int(rng.gauss(lam, math.sqrt(lam))))
    l, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= l:
            return k
        k += 1


SKUS = [f"SKU-{i:05d}" for i in range(1, 1800)]
PATHS = ["/api/search", "/api/cart", "/api/cart/items", "/api/products/{id}", "/api/auth/refresh", "/api/recommendations",
         "/static/app.js", "/api/reviews", "/api/wishlist", "/api/session"]


class Out:
    def __init__(self):
        self.lines = []          # (time, json line)

    def log(self, t, service, level, msg, **f):
        rec = {"ts": ts(t), "service": service, "level": level, "msg": msg}
        rec.update(f)
        self.lines.append((t, json.dumps(rec, separators=(",", ":"))))


def simulate():
    out = Out()
    spans = []
    # per instance: retry queue of (due_time, order dict)
    queues = {i: [] for i in INSTANCES}
    version = lambda t: "4.12.0" if t >= CHANGE else "4.11.2"
    t = T0
    stats = {"orders": 0, "failed": 0, "after_failed": 0, "after_orders": 0}
    while t < T1:
        sec = (t - T0).total_seconds()
        for inst in INSTANCES:
            demand = []
            for _ in range(poisson(checkout_rate(t))):
                demand.append({"order": f"ord_{hexid(10)}", "trace": hexid(32), "attempt": 1, "start": t + timedelta(milliseconds=rng.randint(0, 999)),
                               "sku": rng.choice(SKUS), "qty": rng.randint(1, 3), "user": f"u_{rng.randint(10000, 99999)}"})
            due = [o for o in queues[inst] if o["due"] <= t]
            queues[inst] = [o for o in queues[inst] if o["due"] > t]
            demand += due
            rng.shuffle(demand)
            cap = int(pool_size(t) / HOLD_S)
            served, waiting = demand[:cap], demand[cap:]
            load = len(demand) / cap
            for o in served:
                at = t + timedelta(milliseconds=rng.randint(0, 999))
                wait_ms = rng.randint(0, 6) if load < 0.8 else rng.randint(40, 1900)
                inv_ms = max(80, int(rng.gauss(HOLD_S * 1000 - 20, 60)))
                pay_ms = max(90, int(rng.gauss(310, 70)))
                out.log(at + timedelta(milliseconds=wait_ms), "inventory", "INFO", "reserve ok", instance=f"inventory-5c2b-{rng.randint(1, 2)}",
                        sku=o["sku"], qty=o["qty"], order_id=o["order"], duration_ms=inv_ms, trace_id=o["trace"])
                card_decline = rng.random() < 0.012
                pay_t = at + timedelta(milliseconds=wait_ms + inv_ms + 5)
                if card_decline:
                    out.log(pay_t, "payments", "WARN", "charge declined", instance="payments-9a1e-1", order_id=o["order"],
                            reason=rng.choice(["insufficient_funds", "do_not_honor", "expired_card"]), duration_ms=pay_ms, trace_id=o["trace"])
                else:
                    out.log(pay_t, "payments", "INFO", "charge ok", instance="payments-9a1e-1", order_id=o["order"], amount_cents=rng.randint(900, 42000),
                            duration_ms=pay_ms, trace_id=o["trace"])
                total = int((pay_t - o["start"]).total_seconds() * 1000) + pay_ms + rng.randint(8, 30)
                status = 402 if card_decline else 200
                out.log(o["start"] + timedelta(milliseconds=total), "checkout", "INFO", "checkout completed", instance=inst, version=version(t),
                        order_id=o["order"], status=status, duration_ms=total, attempts=o["attempt"], trace_id=o["trace"])
                out.log(o["start"] + timedelta(milliseconds=total + 2), "gateway", "INFO", "request", method="POST", path="/api/checkout",
                        status=status, duration_ms=total + rng.randint(2, 9), upstream="checkout", trace_id=o["trace"])
                stats["orders"] += 1
                if t >= SALE:
                    stats["after_orders"] += 1
                if rng.random() < 0.02:
                    spans.append(trace_ok(o, inst, version(t), wait_ms, inv_ms, pay_ms, card_decline))
            for o in waiting:
                at = t + timedelta(milliseconds=rng.randint(0, 999))
                to_ms = 2000 if t >= CHANGE else 500
                out.log(at + timedelta(milliseconds=to_ms), "checkout", "WARN", "inventory client: timed out waiting for connection", instance=inst,
                        version=version(t), order_id=o["order"], attempt=o["attempt"], waited_ms=to_ms, trace_id=o["trace"])
                max_att = 4 if t >= CHANGE else 1
                if o["attempt"] < max_att:
                    o = dict(o, attempt=o["attempt"] + 1, due=at + timedelta(milliseconds=to_ms + 100 * o["attempt"]))
                    queues[inst].append(o)
                else:
                    total = int((at - o["start"]).total_seconds() * 1000) + to_ms + 3
                    out.log(o["start"] + timedelta(milliseconds=total), "checkout", "ERROR", "checkout failed", instance=inst, version=version(t),
                            order_id=o["order"], status=504, error="upstream request timeout", duration_ms=total, attempts=o["attempt"], trace_id=o["trace"])
                    out.log(o["start"] + timedelta(milliseconds=total + 2), "gateway", "INFO", "request", method="POST", path="/api/checkout",
                            status=504, duration_ms=total + rng.randint(2, 9), upstream="checkout", trace_id=o["trace"])
                    stats["orders"] += 1; stats["failed"] += 1
                    if t >= SALE:
                        stats["after_orders"] += 1; stats["after_failed"] += 1
                    if rng.random() < 0.02:
                        spans.append(trace_fail(o, inst, version(t), to_ms, total))
            if int(sec) % 15 == 0:
                busy = min(pool_size(t), int(len(served) * HOLD_S + 0.5))
                out.log(t + timedelta(milliseconds=rng.randint(0, 50)), "checkout", "DEBUG", "inventory client pool", instance=inst, version=version(t),
                        in_use=busy, max=pool_size(t), waiting=len(waiting))
        noise(out, t)
        decoy(out, t)
        t += timedelta(seconds=1)
    return out, spans, stats


def noise(out, t):
    """Everything else the shop logs in a second: gateway traffic, search, cart, auth, jobs."""
    for _ in range(poisson(2)):
        at = t + timedelta(milliseconds=rng.randint(0, 999))
        p = rng.choice(PATHS).replace("{id}", str(rng.randint(1000, 99999)))
        svc = p.split("/")[2] if p.startswith("/api/") else "static"
        st = 200 if rng.random() > 0.004 else rng.choice([400, 401, 404, 429])
        out.log(at, "gateway", "INFO", "request", method="GET" if "cart/items" not in p else "POST", path=p, status=st,
                duration_ms=max(2, int(rng.gauss(45, 25))), upstream=svc, client_ip=f"10.{rng.randint(0, 255)}.{rng.randint(0, 255)}.{rng.randint(1, 254)}",
                user_agent=rng.choice(["Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X)", "Mozilla/5.0 (Windows NT 10.0; Win64; x64)", "okhttp/4.12.0", "ShopApp/7.3.1 Android"]),
                trace_id=hexid(32))
        if svc in ("search", "cart", "auth", "recommendations") and rng.random() < 0.7:
            out.log(at + timedelta(milliseconds=rng.randint(1, 40)), svc, "INFO", rng.choice(["handled", "query ok", "cache hit", "cache miss"]),
                    instance=f"{svc}-{hexid(4)}-{rng.randint(1, 3)}", duration_ms=max(1, int(rng.gauss(30, 15))), trace_id=hexid(32))
    if rng.random() < 0.05:
        out.log(t, rng.choice(["search", "cart", "auth", "inventory", "payments", "checkout"]), "INFO", "gc pause", pause_ms=rng.randint(3, 40))
    if rng.random() < 0.01:
        out.log(t, "auth", "WARN", "token refresh failed", reason="expired refresh token", user=f"u_{rng.randint(10000, 99999)}")
    if (t - T0).total_seconds() % 30 == 0:
        for s in ["checkout", "inventory", "payments", "cart", "search", "auth"]:
            out.log(t, s, "INFO", "health ok", uptime_s=int((t - T0).total_seconds()) + 86400)


STACK = ("ProviderRateLimitError: 429 Too Many Requests\\n  at CardProviderClient.refund (provider/client.go:212)\\n"
         "  at RefundWorker.process (jobs/refunds.go:88)\\n  at BatchRunner.run (jobs/runner.go:51)")


def decoy(out, t):
    if t == REFUND_START - timedelta(seconds=30):
        out.log(t, "payments", "INFO", "refund batch started", job="refund-batch", batch_id="rb_20261120_1400", items=14120)
    if REFUND_START <= t < REFUND_END:
        for _ in range(poisson(31)):
            out.log(t + timedelta(milliseconds=rng.randint(0, 999)), "payments", "ERROR", "refund failed", job="refund-batch", instance="payments-9a1e-2",
                    refund_id=f"rf_{hexid(10)}", provider="cardco", http_status=429, retry_in_ms=rng.choice([500, 1000, 2000]), stack=STACK)
        if rng.random() < 0.2:
            out.log(t, "payments", "ERROR", "provider circuit breaker open", job="refund-batch", provider="cardco", failures_1m=rng.randint(1200, 1900))
    if t == REFUND_END:
        out.log(t, "payments", "INFO", "refund batch finished", job="refund-batch", batch_id="rb_20261120_1400", ok=1921, failed=12199,
                note="failed items requeued for 02:00")


def attr(k, v):
    if isinstance(v, bool):
        return {"key": k, "value": {"boolValue": v}}
    if isinstance(v, int):
        return {"key": k, "value": {"intValue": str(v)}}
    return {"key": k, "value": {"stringValue": str(v)}}


def span(trace, sid, parent, name, start, dur_ms, kind, attrs, error=None):
    s = {"traceId": trace, "spanId": sid, "name": name, "kind": kind,
         "startTimeUnixNano": str(int(start.timestamp() * 1e9)), "endTimeUnixNano": str(int((start + timedelta(milliseconds=dur_ms)).timestamp() * 1e9)),
         "attributes": [attr(k, v) for k, v in attrs.items()], "status": {"code": 2, "message": error} if error else {}}
    if parent:
        s["parentSpanId"] = parent
    return s


def trace_ok(o, inst, ver, wait_ms, inv_ms, pay_ms, declined):
    tr, root, acq, cli, inv, pay = o["trace"], hexid(16), hexid(16), hexid(16), hexid(16), hexid(16)
    st = o["start"]
    total = wait_ms + inv_ms + pay_ms + 20
    return {
        ("checkout", inst, ver): [
            span(tr, root, None, "POST /api/checkout", st, total, 2, {"http.request.method": "POST", "http.route": "/api/checkout", "http.response.status_code": 402 if declined else 200, "app.order_id": o["order"], "app.attempts": o["attempt"]}),
            span(tr, acq, root, "inventory-client pool.acquire", st + timedelta(milliseconds=2), max(1, wait_ms), 1, {"pool.max_connections": 64 if ver == "4.11.2" else 8}),
            span(tr, cli, root, "POST inventory /reserve", st + timedelta(milliseconds=wait_ms + 3), inv_ms + 4, 3, {"server.address": "inventory", "http.response.status_code": 200}),
            span(tr, hexid(16), root, "POST payments /charge", st + timedelta(milliseconds=wait_ms + inv_ms + 8), pay_ms + 4, 3, {"server.address": "payments", "http.response.status_code": 402 if declined else 200}),
        ],
        ("inventory", "inventory-5c2b-1", "3.4.0"): [
            span(tr, inv, cli, "POST /reserve", st + timedelta(milliseconds=wait_ms + 4), inv_ms, 2, {"http.route": "/reserve", "http.response.status_code": 200, "app.sku": o["sku"]})],
        ("payments", "payments-9a1e-1", "2.8.3"): [
            span(tr, pay, None, "POST /charge", st + timedelta(milliseconds=wait_ms + inv_ms + 10), pay_ms, 2, {"http.route": "/charge", "http.response.status_code": 402 if declined else 200})],
    }


def trace_fail(o, inst, ver, to_ms, total):
    tr, root = o["trace"], hexid(16)
    st = o["start"]
    spans_ = [span(tr, root, None, "POST /api/checkout", st, total, 2, {"http.request.method": "POST", "http.route": "/api/checkout", "http.response.status_code": 504, "app.order_id": o["order"], "app.attempts": o["attempt"]}, "upstream request timeout")]
    off = 2
    for a in range(1, o["attempt"] + 1):
        spans_.append(span(tr, hexid(16), root, "inventory-client pool.acquire", st + timedelta(milliseconds=off), to_ms, 1,
                           {"pool.max_connections": 8, "retry.attempt": a}, "timed out waiting for connection"))
        off += to_ms + 100 * a
    return {("checkout", inst, ver): spans_}


def otlp(traces):
    by_res = {}
    for t in traces:
        for res, ss in t.items():
            by_res.setdefault(res, []).extend(ss)
    rs = []
    for (svc, inst, ver), ss in sorted(by_res.items()):
        rs.append({"resource": {"attributes": [attr("service.name", svc), attr("service.instance.id", inst), attr("service.version", ver),
                                               attr("deployment.environment.name", "prod")]},
                   "scopeSpans": [{"scope": {"name": "shop-instrumentation"}, "spans": ss}]})
    return {"resourceSpans": rs}


CHANGE_LOG = """# Change log, Friday 2026-11-20 (UTC). Deploys and config pushes, from the deploy bot.
08:12  search      v9.3.1      deploy     ranking: boost in-stock items
08:40  cart        v5.0.7      deploy     fix: cart badge count after remove
09:05  infra       -           config     node pool web-b: 6 -> 8 nodes
09:31  auth        v3.2.0      deploy     refresh tokens: 14 d -> 30 d
10:02  gateway     v1.19.4     config     rate limit /api/search 300 -> 400 rps per client
10:45  recommend   v2.1.0      deploy     new model "rec-2026-11-b"
11:20  inventory   v3.4.0      deploy     reserve: log sku and qty; no behaviour change
11:58  feature     -           flag       checkout.gift_message = on (10%)
12:30  notify      v4.4.2      deploy     push templates for the flash sale
13:05  feature     -           flag       checkout.gift_message = on (100%)
13:22  search      v9.3.2      deploy     fix: typo tolerance for 2-letter words
13:40  cart        v5.0.8      config     cart TTL 7 d -> 10 d
13:55  payments    v2.8.3      deploy     refund batch job: schedule moved from 02:00 to 14:00
13:58  checkout    v4.12.0     deploy     inventory client config: pool.max_connections 64 -> 8, retry.max_attempts 1 -> 4,
                                          pool.acquire_timeout_ms 500 -> 2000 (align with platform defaults); log format v2
14:00  notify      -           campaign   flash sale push sent to 1.2 M users
14:12  search      -           job        nightly reindex started early (manual)
14:20  infra       -           config     log retention 14 d -> 30 d
"""

TEMPLATE = """# Postmortem: <title>

## Summary
<two or three sentences>

## Impact
<who and what was affected, from when to when, how many requests failed>

## Timeline (UTC)
| Time | Event | Evidence |
|---|---|---|

## Root cause
<the change or condition that caused the incident, and the mechanism>

## Trigger
<what made it start at that moment>

## What was not the cause
<suspects you ruled out, and why>

## Evidence
<file and line, or file and a quoted log line, for every claim above>

## Action items
-
"""


def main():
    out_dir = Path(sys.argv[1])
    slice_ = "--slice" in sys.argv
    out, spans, stats = simulate()
    out.lines.sort(key=lambda x: x[0])
    (out_dir / "logs").mkdir(parents=True, exist_ok=True)
    lo, hi = DAY.replace(hour=13, minute=50), DAY.replace(hour=14, minute=20)
    with open(out_dir / "logs" / "app.log", "w") as f:
        for t, line in out.lines:
            if slice_:
                if not (lo <= t < hi):
                    continue
                if '"service":"checkout"' not in line and '"service":"inventory"' not in line:
                    continue
            f.write(line + "\n")
    if not slice_:
        (out_dir / "traces").mkdir(exist_ok=True)
        (out_dir / "traces" / "checkout_traces.otlp.json").write_text(json.dumps(otlp(spans), separators=(",", ":")))
    (out_dir / "change_log.txt").write_text(CHANGE_LOG)
    (out_dir / "postmortem_template.md").write_text(TEMPLATE)
    print(json.dumps({"lines": len(out.lines), "traces": len(spans), **stats,
                      "app_log_bytes": (out_dir / "logs" / "app.log").stat().st_size}))


if __name__ == "__main__":
    main()
