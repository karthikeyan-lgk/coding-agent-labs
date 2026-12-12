import pytest

from parcelhub.routes import depot_for, route


def test_depot_two_letter_area():
    assert depot_for("LS1 4AP") == "Leeds"


def test_depot_one_letter_area():
    assert depot_for("M4 2BS") == "Manchester"


def test_same_depot_is_one_stop():
    assert route("EH1 1AA", "EH12 9ZZ") == ["Edinburgh"]


def test_route_goes_through_hubs():
    assert route("LS1 4AP", "AB10 1XY") == ["Leeds", "Manchester", "Edinburgh", "Aberdeen"]


def test_unknown_postcode():
    with pytest.raises(KeyError):
        depot_for("ZZ9 9ZZ")
