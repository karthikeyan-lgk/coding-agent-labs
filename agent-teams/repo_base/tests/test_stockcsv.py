from depot.stockcsv import parse_stock, merge_stock, low_stock
TEXT = "sku,qty,location\nABC-0001,5,A1\nABC-0001,7,B2\nbad,1,A1\nXYZ-0002,2,A1\n"
def test_parse():
    rows, errs = parse_stock(TEXT)
    assert len(rows) == 3 and errs == [(4, "bad sku")]
def test_merge():
    rows, _ = parse_stock(TEXT)
    assert merge_stock(rows) == {"ABC-0001": 12, "XYZ-0002": 2}
def test_low():
    rows, _ = parse_stock(TEXT)
    assert low_stock(rows, 5) == ["XYZ-0002"]
