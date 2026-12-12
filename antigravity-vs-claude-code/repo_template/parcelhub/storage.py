from __future__ import annotations

from .models import Parcel


class ParcelStore:
    """In-memory store; the real service swaps this for Postgres."""

    def __init__(self) -> None:
        self._items: dict[str, Parcel] = {}

    def add(self, parcel: Parcel) -> None:
        if parcel.parcel_id in self._items:
            raise KeyError(f"duplicate parcel {parcel.parcel_id}")
        self._items[parcel.parcel_id] = parcel

    def get(self, parcel_id: str) -> Parcel:
        return self._items[parcel_id]

    def for_customer(self, customer_id: str) -> list[Parcel]:
        return [p for p in self._items.values() if p.customer_id == customer_id]

    def __len__(self) -> int:
        return len(self._items)
