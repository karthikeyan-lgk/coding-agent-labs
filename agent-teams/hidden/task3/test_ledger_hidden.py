from datetime import date as D
from decimal import Decimal as M
import pytest
from depot.ledger import Ledger, UnbalancedError
def book():
    l = Ledger()
    l.post(D(2026, 12, 2), "sale", [("Assets:Cash", M("50.00")), ("Income:Sales", M("-50.00"))])
    l.post(D(2026, 12, 1), "rent", [("Expenses:Rent", M("20")), ("Assets:Cash", M("-20"))])
    l.post(D(2026, 12, 3), "old", [("AssetsOld", M("5")), ("Assets:Cash:Petty", M("-5"))])
    return l
def test_errors():
    l = Ledger()
    with pytest.raises(UnbalancedError):
        l.post(D(2026, 1, 1), "x", [("A", M("1")), ("B", M("-2"))])
    assert issubclass(UnbalancedError, ValueError)
    for bad in ([("A", M("1"))], [("A", M("0")), ("B", M("0"))], [("A::B", M("1")), ("B", M("-1"))], [("", M("1")), ("B", M("-1"))]):
        with pytest.raises(ValueError):
            l.post(D(2026, 1, 1), "x", bad)
def test_subaccounts_not_prefix():
    l = book()
    assert l.balance("Assets") == M("25.00")
    assert l.balance("Assets:Cash") == M("25.00")
    assert l.balance("AssetsOld") == M("5") and l.balance("Nope") == 0
def test_as_of():
    l = book()
    assert l.balance("Assets:Cash", as_of=D(2026, 12, 1)) == M("-20")
def test_reverse():
    l = book()
    assert l.reverse(1, D(2026, 12, 4)) == 4
    assert l.balance("Income") == 0
    with pytest.raises(ValueError):
        l.reverse(1, D(2026, 12, 5))
    with pytest.raises(ValueError):
        l.reverse(4, D(2026, 12, 5))
    with pytest.raises(KeyError):
        l.reverse(99, D(2026, 12, 5))
    assert l.history("Income")[-1] == (4, D(2026, 12, 4), "Reversal of #1", M("50.00"))
def test_trial_balance():
    l = book(); l.reverse(1, D(2026, 12, 4))
    tb = l.trial_balance()
    assert tb == {"Assets:Cash": M("-20"), "Assets:Cash:Petty": M("-5"), "AssetsOld": M("5"), "Expenses:Rent": M("20")}
    assert list(tb) == sorted(tb)
    assert l.trial_balance(as_of=D(2026, 12, 2))["Income:Sales"] == M("-50.00")
def test_history_order():
    l = book()
    assert [h[0] for h in l.history("Assets")] == [2, 1, 3]
