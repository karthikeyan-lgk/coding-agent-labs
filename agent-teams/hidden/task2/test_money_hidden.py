from decimal import Decimal as D
import pytest
from depot.orders import Order
from depot.invoice import render
from depot import config
def test_float_rejected():
    with pytest.raises(TypeError):
        Order("DE", "EUR").add("A", 1, 1.5)
def test_rates_are_decimal():
    assert isinstance(config.tax_rate("US-CA"), D)
def test_tax_once_on_subtotal():
    o = Order("US-CA", "USD")
    for _ in range(3): o.add("A", 1, "0.07")
    assert o.subtotal().amount == D("0.21") and o.tax().amount == D("0.02")   # 0.015225 -> 0.02 ; per line would be 0.03
def test_half_up_not_bankers():
    o = Order("DE", "EUR"); o.add("A", 1, "0.125"); o.add("B", 1, "0.000")
    assert o.subtotal().amount == D("0.13")
def test_yen_tax_rounding():
    o = Order("JP", "JPY"); o.add("A", 1, 105)
    assert o.tax().amount == D("11") and o.total().amount == D("116")    # 10.5 -> 11
def test_int_and_decimal_inputs():
    o = Order("DE", "EUR"); o.add("A", 2, 10); o.add("B", 1, D("0.10"))
    assert o.total().amount == D("23.92")   # 20.10 + 3.819 -> 3.82
def test_invoice_eur_format():
    o = Order("DE", "EUR"); o.add("A", 2, 10); o.add("B", 1, D("0.10"))
    assert render(o).splitlines() == ["A x2  20.00 EUR", "B x1  0.10 EUR", "Subtotal  20.10 EUR", "Tax  3.82 EUR", "Total  23.92 EUR"]
def test_invoice_yen_lines():
    o = Order("JP", "JPY"); o.add("A", 1, 105)
    assert render(o).splitlines() == ["A x1  105 JPY", "Subtotal  105 JPY", "Tax  11 JPY", "Total  116 JPY"]
