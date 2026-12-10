from decimal import Decimal as D
import pytest
from depot.pricing import unit_price, order_quote, UnknownSku
CAT = {"ABC-0001": {"base": D("12.50"), "tiers": [(50, 12), (10, 5)]},
       "XYZ-0002": {"base": D("3.33"), "tiers": []}}
def test_tier():
    assert unit_price("ABC-0001", 9, CAT) == D("12.50")
    assert unit_price("ABC-0001", 10, CAT) == D("11.88")
def test_unknown():
    with pytest.raises(UnknownSku):
        unit_price("NOP-0000", 1, CAT)
def test_quote_coupon():
    q = order_quote([("ABC-0001", 4), ("XYZ-0002", 3)], CAT, "PCT10")
    assert q == {"subtotal": D("59.99"), "discount": D("6.00"), "total": D("53.99")}
