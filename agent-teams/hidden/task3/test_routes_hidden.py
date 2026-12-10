import pytest
from depot.routes import shortest_path, nearest, without
E = [("depot", "a", 5), ("a", "b", 5), ("depot", "b", 12), ("b", "c", 1), ("x", "y", 1)]
def test_no_path_and_same():
    assert shortest_path(E, "depot", "x") is None
    assert shortest_path(E, "depot", "depot") == (0, ["depot"])
    assert shortest_path(E, "depot", "nowhere") is None
def test_undirected():
    assert shortest_path(E, "c", "depot") == (11, ["c", "b", "a", "depot"])
def test_tie_fewer_stops_then_sorted():
    T = [("s", "m", 5), ("m", "t", 5), ("s", "t", 10), ("s", "k", 5), ("k", "t", 5)]
    assert shortest_path(T, "s", "t") == (10, ["s", "t"])
    U = [("s", "m", 5), ("m", "t", 5), ("s", "k", 5), ("k", "t", 5)]
    assert shortest_path(U, "s", "t") == (10, ["s", "k", "t"])
def test_negative():
    with pytest.raises(ValueError):
        shortest_path([("a", "b", -1)], "a", "b")
def test_nearest():
    assert nearest(E, "depot", ["c", "b", "x", "depot", "a"], 3) == [("depot", 0), ("a", 5), ("b", 10)]
    assert nearest(E, "depot", ["x"], 2) == []
def test_without():
    assert without(E, [("b", "a"), ("x", "y")]) == [("depot", "a", 5), ("depot", "b", 12), ("b", "c", 1)]
    assert shortest_path(without(E, [("a", "b")]), "depot", "c") == (13, ["depot", "b", "c"])
