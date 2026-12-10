from decimal import Decimal as D
from depot.orders import Order
def test_cent_off():
    o = Order("US-CA", "USD")
    o.add("ABC-0001", 3, "19.99"); o.add("XYZ-0002", 1, "0.35")
    assert o.subtotal().amount == D("60.32")
    assert o.tax().amount == D("4.37")
    assert o.total().amount == D("64.69")
def test_yen():
    o = Order("JP", "JPY")
    o.add("ABC-0001", 3, 333)
    assert o.total().amount == D("1099")
