from decimal import Decimal as D
import pytest
from depot.pricing import unit_price, line_total, order_quote, UnknownSku
CAT = {"ABC-0001": {"base": D("12.50"), "tiers": [(50, 12), (10, 5)]},
       "XYZ-0002": {"base": D("3.33"), "tiers": []},
       "HLF-0003": {"base": D("0.25"), "tiers": [(2, 10)]}}
def test_best_tier_unsorted():
    assert unit_price("ABC-0001", 50, CAT) == D("11.00")
def test_half_up():
    assert unit_price("HLF-0003", 2, CAT) == D("0.23")   # 0.225 -> 0.23
def test_qty_zero():
    with pytest.raises(ValueError):
        unit_price("ABC-0001", 0, CAT)
def test_unknown_is_keyerror():
    with pytest.raises(KeyError):
        unit_price("NOP-0000", 1, CAT)
def test_line_total():
    assert line_total("ABC-0001", 10, CAT) == D("118.80")
def test_merge_same_sku_before_tier():
    q = order_quote([("ABC-0001", 6), ("ABC-0001", 4)], CAT)
    assert q["subtotal"] == D("118.80") and q["discount"] == D("0.00")
def test_flat5_threshold():
    assert order_quote([("XYZ-0002", 15)], CAT, "FLAT5")["discount"] == D("0.00")   # 49.95 is below 50.00
    assert order_quote([("XYZ-0002", 16)], CAT, "FLAT5")["discount"] == D("5.00")
def test_flat5_below():
    q = order_quote([("XYZ-0002", 1)], CAT, "FLAT5")
    assert q["discount"] == D("0.00") and q["total"] == D("3.33")
def test_bad_coupon():
    with pytest.raises(ValueError):
        order_quote([("XYZ-0002", 1)], CAT, "FREE")
