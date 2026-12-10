from depot.orders import Order
from depot.invoice import render
def test_yen_has_no_decimals():
    o = Order("JP", "JPY"); o.add("ABC-0001", 3, 333)
    assert render(o).splitlines()[-1] == "Total  1099 JPY"
