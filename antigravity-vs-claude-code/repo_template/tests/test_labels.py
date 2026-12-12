from datetime import datetime

from parcelhub.labels import encode, print_label, wrap
from parcelhub.models import Address, Parcel


def parcel():
    return Parcel("PH000042", "acme", Address("Acme Ltd", "1 Mill Lane", "Leeds", "LS1 4AP"),
                  Address("J Rao", "22 Rose St", "Edinburgh", "EH2 2PR"), 2300, datetime(2026, 12, 11, 10, 0))


def test_label_size():
    rows = print_label(parcel()).split("\n")
    assert len(rows) == 64
    assert max(len(r) for r in rows) == 96


def test_svg_header():
    assert print_label(parcel(), "svg").startswith("<svg")


def test_wrap_respects_width():
    assert all(len(line) <= 5 for line in wrap("Edinburgh Waverley Station", 30))


def test_barcode_has_start_and_stop():
    assert len(encode("PH1")) == 6 * 10 - 1  # start, P, H, 1, checksum, stop
