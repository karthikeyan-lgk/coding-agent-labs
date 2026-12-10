import pytest
from depot.binpack import pack, summary
BOX = {"max_weight": 10, "max_volume": 100}
def test_weight_limit_opens_box():
    items = [{"id": "h1", "weight": 6, "volume": 10}, {"id": "h2", "weight": 6, "volume": 10}]
    assert pack(items, BOX) == [["h1"], ["h2"]]
def test_tie_order():
    items = [{"id": "z", "weight": 2, "volume": 50}, {"id": "y", "weight": 3, "volume": 50}, {"id": "x", "weight": 3, "volume": 50}]
    assert pack(items, BOX) == [["x", "y"], ["z"]]
def test_too_big():
    with pytest.raises(ValueError, match="huge"):
        pack([{"id": "huge", "weight": 1, "volume": 101}], BOX)
    with pytest.raises(ValueError, match="lead"):
        pack([{"id": "lead", "weight": 11, "volume": 1}], BOX)
def test_first_fit_not_best_fit():
    items = [{"id": "a", "weight": 1, "volume": 60}, {"id": "b", "weight": 1, "volume": 50}, {"id": "c", "weight": 1, "volume": 40}, {"id": "d", "weight": 1, "volume": 10}]
    assert pack(items, BOX) == [["a", "c"], ["b", "d"]]
def test_summary():
    items = [{"id": "a", "weight": 1.5, "volume": 33}, {"id": "b", "weight": 2, "volume": 34}]
    boxes = pack(items, BOX)
    assert summary(boxes, items, BOX) == [{"weight": 3.5, "volume": 67, "fill": 0.67}]
def test_empty():
    assert pack([], BOX) == []
