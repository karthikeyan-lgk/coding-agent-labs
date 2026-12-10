from datetime import date as D
from decimal import Decimal as M
from depot.ledger import Ledger
def test_post_and_balance():
    l = Ledger()
    assert l.post(D(2026, 12, 1), "stock", [("Assets:Stock", M("100")), ("Assets:Cash", M("-100"))]) == 1
    assert l.balance("Assets") == 0 and l.balance("Assets:Cash") == M("-100")
