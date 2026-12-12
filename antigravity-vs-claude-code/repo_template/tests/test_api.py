from datetime import datetime

from parcelhub import api
from parcelhub.models import Address
from parcelhub.storage import ParcelStore


def test_quote_and_create():
    store = ParcelStore()
    a = Address("Acme Ltd", "1 Mill Lane", "Leeds", "LS1 4AP")
    b = Address("J Rao", "22 Rose St", "Edinburgh", "EH2 2PR")
    out = api.create("acme", a, b, 2300, datetime(2026, 12, 8, 10, 0), store=store)
    assert out["parcel_id"] == "PH000001"
    assert out["delivery_date"] == "2026-12-09"
    assert out["route"] == ["Leeds", "Manchester", "Edinburgh"]


def test_handle_request_quote():
    out = api.handle_request("acme", "quote", {"weight_g": 900, "from_postcode": "M1 1AA", "to_postcode": "M2 2BB"})
    assert out["price"] == 3.20
