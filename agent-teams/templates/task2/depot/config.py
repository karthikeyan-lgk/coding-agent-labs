"""Shop settings: currencies and tax rates."""

_SETTINGS = """
currency.USD = 2
currency.EUR = 2
currency.JPY = 0
tax.US-CA = 0.0725
tax.DE = 0.19
tax.JP = 0.10
"""


def _load():
    cur, tax = {}, {}
    for line in _SETTINGS.strip().splitlines():
        key, value = (p.strip() for p in line.split("="))
        kind, name = key.split(".", 1)
        if kind == "currency":
            cur[name] = int(value)
        else:
            tax[name] = float(value)
    return cur, tax


CURRENCY_DIGITS, TAX_RATES = _load()


def tax_rate(region: str):
    return TAX_RATES[region]
