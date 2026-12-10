from depot.binpack import pack
BOX = {"max_weight": 10, "max_volume": 100}
def test_ffd():
    items = [{"id": "a", "weight": 1, "volume": 30}, {"id": "b", "weight": 1, "volume": 80}, {"id": "c", "weight": 1, "volume": 20}]
    assert pack(items, BOX) == [["b", "c"], ["a"]]
