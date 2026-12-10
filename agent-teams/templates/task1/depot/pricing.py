"""Prices for an order. See TASK.md, part A."""
from decimal import Decimal


class UnknownSku(KeyError):
    pass


def unit_price(sku: str, qty: int, catalog: dict) -> Decimal:
    raise NotImplementedError


def line_total(sku: str, qty: int, catalog: dict) -> Decimal:
    raise NotImplementedError


def order_quote(lines: list, catalog: dict, coupon: str | None = None) -> dict:
    raise NotImplementedError
