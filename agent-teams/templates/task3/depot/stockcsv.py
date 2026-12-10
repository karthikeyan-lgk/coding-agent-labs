import re
SKU = re.compile(r"^[A-Z]{3}-\d{4}$")
def parse_stock(text):
    lines = text.split("\n"); rows, errs, seen, header = [], [], set(), False
    for i, raw in enumerate(lines, 1):
        if not raw.strip(): continue
        f = [x.strip() for x in raw.split(",")]
        if not header:
            if f != ["sku", "qty", "location"]: return [], [(1, "bad header")]
            header = True; continue
        if len(f) != 3: errs.append((i, "wrong field count")); continue
        s, q, loc = f
        if not SKU.match(s): errs.append((i, "bad sku")); continue
        if not q.isdigit(): errs.append((i, "bad qty")); continue
        if not loc: errs.append((i, "no location")); continue
        if (s, loc) in seen: errs.append((i, "duplicate")); continue
        seen.add((s, loc)); rows.append({"sku": s, "qty": int(q), "location": loc})
    return rows, errs
def merge_stock(rows):
    t = {}
    for r in rows: t[r["sku"]] = t.get(r["sku"], 0) + r["qty"]
    return t
def low_stock(rows, threshold):
    t = merge_stock(rows); return [s for s, n in sorted(t.items(), key=lambda kv: (kv[1], kv[0])) if n < threshold]
