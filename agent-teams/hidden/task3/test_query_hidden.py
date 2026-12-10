import pytest
from depot.query import compile_query, select, QueryError
R = [{"sku": "ABC-0001", "qty": 5, "price": 1.5, "hold": True, "loc": {"zone": "A"}, "note": None},
     {"sku": "XYZ-0002", "qty": 0, "price": 2, "hold": False, "loc": {"zone": "B"}},
     {"sku": "it's", "qty": "7"}]
def ids(q): return [r["sku"] for r in select(R, q)]
def test_precedence():
    assert ids("qty == 0 or qty == 5 and hold == false") == ["XYZ-0002"]
    assert ids("(qty == 0 or qty == 5) and hold == false") == ["XYZ-0002"]
def test_not():
    assert ids("not qty == 0") == ["ABC-0001", "it's"]
    assert ids("not not hold == true") == ["ABC-0001"]
def test_missing_and_null():
    assert ids("note == null") == ["ABC-0001", "XYZ-0002", "it's"]   # a null value, and two missing fields
    assert ids("note != null") == []
def test_missing_ne_null_is_false():
    assert ids("loc.zone != null") == ["ABC-0001", "XYZ-0002"]
    assert ids("loc.zone != 'Z'") == ["ABC-0001", "XYZ-0002"]
def test_type_mismatch_is_false():
    assert ids("qty > 1") == ["ABC-0001"]
    assert ids("qty == '7'") == ["it's"]
    assert ids("hold == 1") == []
    assert ids("note < 1") == []
def test_float_and_escape():
    assert ids("price >= 1.5 and price < 2") == ["ABC-0001"]
    assert ids("sku == 'it\\'s'") == ["it's"]
    assert ids('sku ~ "\\"x" or sku ~ \'0002\'') == ["XYZ-0002"]
def test_in_mixed():
    assert ids("qty in [0, '7', null]") == ["XYZ-0002", "it's"]
@pytest.mark.parametrize("bad", ["qty >", "qty = 1", "(qty == 1", "qty == 1)", "and qty == 1", "qty in [1,", "qty == 'x", "qty == 1 qty == 2", ""])
def test_syntax_errors(bad):
    with pytest.raises(QueryError):
        compile_query(bad)
def test_query_error_is_value_error():
    assert issubclass(QueryError, ValueError)
