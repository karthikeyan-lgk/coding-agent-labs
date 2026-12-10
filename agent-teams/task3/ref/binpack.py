def pack(items, box):
    order = sorted(items, key=lambda it: (-it["volume"], -it["weight"], it["id"])); boxes = []
    for it in order:
        if it["weight"] > box["max_weight"] or it["volume"] > box["max_volume"]: raise ValueError(f"item {it['id']} does not fit")
        for b in boxes:
            if b["w"] + it["weight"] <= box["max_weight"] and b["v"] + it["volume"] <= box["max_volume"]:
                b["ids"].append(it["id"]); b["w"] += it["weight"]; b["v"] += it["volume"]; break
        else:
            boxes.append({"ids": [it["id"]], "w": it["weight"], "v": it["volume"]})
    return [b["ids"] for b in boxes]
def summary(boxes, items, box):
    by = {it["id"]: it for it in items}; out = []
    for ids in boxes:
        w = sum(by[i]["weight"] for i in ids); v = sum(by[i]["volume"] for i in ids)
        out.append({"weight": w, "volume": v, "fill": round(v / box["max_volume"], 2)})
    return out
