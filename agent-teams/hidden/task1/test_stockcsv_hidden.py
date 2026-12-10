from depot.stockcsv import parse_stock, low_stock
def test_bad_header():
    assert parse_stock("sku,qty\nABC-0001,1,A1\n") == ([], [(1, "bad header")])
def test_header_spaces_and_blank_lines():
    rows, errs = parse_stock("\n sku , qty , location \n\nABC-0001 , 3 , A1\n")
    assert rows == [{"sku": "ABC-0001", "qty": 3, "location": "A1"}] and errs == []
def test_error_kinds_and_line_numbers():
    text = "sku,qty,location\nABC-0001,x,A1\nABC-0001,-1,A1\nABC-0001,2,\nABC-0001,1\n\nABC-0001,1,A1\nABC-0001,9,A1\nabc-0001,1,A1\n"
    rows, errs = parse_stock(text)
    assert errs == [(2, "bad qty"), (3, "bad qty"), (4, "no location"), (5, "wrong field count"), (8, "duplicate"), (9, "bad sku")]
    assert rows == [{"sku": "ABC-0001", "qty": 1, "location": "A1"}]
def test_first_problem_only():
    _, errs = parse_stock("sku,qty,location\nbad,x,\n")
    assert errs == [(2, "bad sku")]
def test_zero_qty_ok_and_low_order():
    rows, _ = parse_stock("sku,qty,location\nBBB-0001,0,A\nAAA-0001,0,A\nCCC-0001,3,A\nDDD-0001,9,A\n")
    assert low_stock(rows, 4) == ["AAA-0001", "BBB-0001", "CCC-0001"]
