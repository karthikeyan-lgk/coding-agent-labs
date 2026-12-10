from depot.routes import shortest_path
E = [("depot", "a", 5), ("a", "b", 5), ("depot", "b", 12)]
def test_shortest():
    assert shortest_path(E, "depot", "b") == (10, ["depot", "a", "b"])
