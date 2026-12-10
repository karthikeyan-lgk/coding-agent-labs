from depot.query import select
ROWS = [{"sku": "ABC-0001", "qty": 5, "loc": {"zone": "A"}}, {"sku": "XYZ-0002", "qty": 0, "loc": {"zone": "B"}}]
def test_and_or():
    assert select(ROWS, "qty > 0 and loc.zone == 'A' or sku ~ \"XYZ\"") == ROWS
def test_in():
    assert select(ROWS, "loc.zone in ['B', 'C']") == [ROWS[1]]
