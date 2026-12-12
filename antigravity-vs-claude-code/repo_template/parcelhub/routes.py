from __future__ import annotations

DEPOTS = {
    "AB": "Aberdeen", "B": "Birmingham", "BS": "Bristol", "CF": "Cardiff", "EH": "Edinburgh",
    "G": "Glasgow", "L": "Liverpool", "LS": "Leeds", "M": "Manchester", "N": "London North",
    "NE": "Newcastle", "S": "Sheffield", "SE": "London South", "SW": "London West",
}

HUBS = {"Aberdeen": "Edinburgh", "Glasgow": "Edinburgh", "Cardiff": "Bristol", "Liverpool": "Manchester",
        "Leeds": "Manchester", "Sheffield": "Manchester", "Newcastle": "Edinburgh"}


def area(postcode: str) -> str:
    head = postcode.strip().upper().split(" ")[0]
    letters = ""
    for ch in head:
        if ch.isalpha():
            letters += ch
        else:
            break
    return letters


def depot_for(postcode: str) -> str:
    code = area(postcode)
    if code in DEPOTS:
        return DEPOTS[code]
    if code[:1] in DEPOTS:
        return DEPOTS[code[:1]]
    raise KeyError(f"no depot for postcode {postcode!r}")


def route(from_postcode: str, to_postcode: str) -> list[str]:
    a, b = depot_for(from_postcode), depot_for(to_postcode)
    if a == b:
        return [a]
    path = [a]
    if a in HUBS:
        path.append(HUBS[a])
    hub_b = HUBS.get(b)
    if hub_b and hub_b != path[-1]:
        path.append(hub_b)
    path.append(b)
    out: list[str] = []
    for stop in path:
        if not out or out[-1] != stop:
            out.append(stop)
    return out
