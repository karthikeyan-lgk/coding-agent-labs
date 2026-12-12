from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Address:
    name: str
    street: str
    city: str
    postcode: str
    country: str = "GB"


@dataclass
class Parcel:
    parcel_id: str
    customer_id: str
    sender: Address
    recipient: Address
    weight_g: int
    dispatched_at: datetime
    service: str = "standard"
    events: list[str] = field(default_factory=list)

    def is_heavy(self) -> bool:
        return self.weight_g > 20_000
