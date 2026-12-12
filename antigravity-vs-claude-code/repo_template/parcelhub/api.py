"""Request handlers. The HTTP layer (not in this repo) calls handle_request."""
from __future__ import annotations

from datetime import datetime

from . import dates, rates, routes, tracking
from .models import Address, Parcel
from .storage import ParcelStore

STORE = ParcelStore()


def quote(weight_g: int, from_postcode: str, to_postcode: str, service: str = "standard") -> dict:
    path = routes.route(from_postcode, to_postcode)
    return {"price": rates.price(weight_g, service, hops=len(path)), "route": path}


def create(customer_id: str, sender: Address, recipient: Address, weight_g: int, at: datetime,
           service: str = "standard", store: ParcelStore | None = None) -> dict:
    store = STORE if store is None else store
    parcel_id = f"PH{len(store) + 1:06d}"
    parcel = Parcel(parcel_id, customer_id, sender, recipient, weight_g, at, service)
    store.add(parcel)
    return {"parcel_id": parcel_id, "delivery_date": dates.delivery_date(at).isoformat(),
            **quote(weight_g, sender.postcode, recipient.postcode, service)}


def track(parcel_id: str, store: ParcelStore | None = None) -> dict:
    store = STORE if store is None else store
    parcel = store.get(parcel_id)
    return {"parcel_id": parcel_id, "status": tracking.status(parcel), "history": tracking.history(parcel)}


def handle_request(customer_id: str, action: str, payload: dict, now: float | None = None) -> dict:
    """Dispatch one API call. `now` is the request time in Unix seconds (unused for now)."""
    if action == "quote":
        return quote(**payload)
    if action == "create":
        return create(customer_id, **payload)
    if action == "track":
        return track(**payload)
    raise ValueError(f"unknown action {action}")
