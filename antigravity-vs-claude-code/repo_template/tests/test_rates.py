import pytest

from parcelhub.rates import price


def test_small_standard():
    assert price(800) == 3.20


def test_express_with_hops():
    assert price(4_000, "express", hops=3) == round((6.40 + 0.90) * 1.6, 2)


def test_too_heavy():
    with pytest.raises(ValueError):
        price(31_000)
