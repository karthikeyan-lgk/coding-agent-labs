#!/usr/bin/env python3
"""Is the price list in my_month.py right? Compares it with the cost that Claude Code itself reports for every request through
OpenTelemetry (`claude_code.api_request`, attribute `cost_usd`), in the telemetry our labs saved.

  python3 -I check_prices.py      ->  out/price_check.json

Telemetry from before December doesn't say how long a cache write lives (5 minutes or 1 hour), so there both prices are tried.
"""
import importlib.util, json
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("my_month", HERE / "my_month.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
plain = lambda v: next(iter(v.values())) if isinstance(v, dict) and v else v


def requests(node):
    if isinstance(node, list):
        for item in node: yield from requests(item)
    elif isinstance(node, dict):
        a = node.get("attributes")
        if isinstance(a, list) and a and "key" in a[0]:
            d = {x["key"]: plain(x.get("value")) for x in a}
            if "cost_usd" in d and "input_tokens" in d: yield d
        for item in node.values():
            if isinstance(item, (dict, list)): yield from requests(item)


seen, other = {}, 0
for path in sorted(HERE.parent.glob("*/out/telemetry.json")):
    for d in (d for line in path.open() if "cost_usd" in line for d in requests(json.loads(line))):
        seen[d.get("request_id") or (d.get("event.timestamp"), d["input_tokens"], d["output_tokens"], d["cost_usd"])] = (path.parts[-3], d)

same, wrong, example = 0, [], None
for lab, d in seen.values():
    model = next((k for k in m.PRICES if str(d["model"]).startswith(k)), None)
    if not model: other += 1; continue
    n = lambda key: int(d.get(key) or 0)
    write, hour = n("cache_creation_tokens"), n("cache_creation_1h_tokens")
    splits = [(write - hour, hour)] if "cache_creation_1h_tokens" in d else [(write, 0), (0, write)]
    mine = [sum(m.cost(model, n("input_tokens"), a, b, n("cache_read_tokens"), n("output_tokens"))) for a, b in splits]
    real = float(d["cost_usd"])
    if any(abs(x - real) < 2e-6 for x in mine):
        same += 1
        if lab == "mcp_vs_cli" and hour and n("cache_read_tokens") and (example is None or n("cache_read_tokens") > example["cache_read_tokens"]):
            example = {"lab": lab, "model": model, "input_tokens": n("input_tokens"), "cache_creation_tokens": write,
                       "cache_read_tokens": n("cache_read_tokens"), "output_tokens": n("output_tokens"), "cost_usd": real, "cache_ttl": "1h"}
    else:
        wrong.append({"lab": lab, "model": model, "reported_usd": real, "our_usd": [round(x, 6) for x in mine]})
out = {"requests": same + len(wrong), "same": same, "different": wrong, "models_without_a_price_here": other, "example": example}
(HERE / "out/price_check.json").write_text(json.dumps(out, indent=1) + "\n")
print(json.dumps(out, indent=1))
