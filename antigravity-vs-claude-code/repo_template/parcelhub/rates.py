from __future__ import annotations

BANDS_G = [(1_000, 3.20), (2_000, 4.10), (5_000, 6.40), (10_000, 9.90), (20_000, 14.50), (30_000, 21.00)]
SERVICE_MULTIPLIER = {"standard": 1.0, "express": 1.6, "economy": 0.8}


def price(weight_g: int, service: str = "standard", hops: int = 1) -> float:
    if weight_g <= 0:
        raise ValueError("weight must be positive")
    for limit, base in BANDS_G:
        if weight_g <= limit:
            break
    else:
        raise ValueError("parcel over 30 kg")
    extra_hops = max(0, hops - 1) * 0.45
    return round((base + extra_hops) * SERVICE_MULTIPLIER[service], 2)
