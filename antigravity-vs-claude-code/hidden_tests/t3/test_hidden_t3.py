"""Hidden tests for T3 (never shown to the agents). Module layout as stated in prompts/t3.txt."""
import importlib
import json
from pathlib import Path

import pytest

import parcelhub
from parcels import PARCELS

HERE = Path(__file__).parent
GOLDEN = json.loads((HERE / "golden.json").read_text())
PKG = Path(parcelhub.__file__).parent

PUBLIC = ["BARCODE", "BARCODE_ALPHABET", "BARCODE_H", "Box", "Canvas", "GLYPHS", "GLYPH_GAP", "GLYPH_H", "GLYPH_W",
          "LABEL_H", "LABEL_W", "LINE_GAP", "Layout", "MARGIN", "NARROW", "QUIET", "SERVICE_BADGE", "WIDE",
          "address_lines", "barcode_modules", "barcode_width", "checksum", "clean_text", "encode", "fit_lines",
          "footer_text", "header_text", "make_layout", "max_chars", "print_label", "render", "route_text",
          "scale_modules", "text_width", "wrap"]

PLACES = {
    "layout": ["LABEL_W", "LABEL_H", "MARGIN", "NARROW", "WIDE", "QUIET", "BARCODE_H", "GLYPH_W", "GLYPH_H",
               "GLYPH_GAP", "LINE_GAP", "SERVICE_BADGE", "Box", "Layout", "make_layout"],
    "barcode": ["BARCODE", "BARCODE_ALPHABET", "checksum", "encode", "barcode_width", "barcode_modules",
                "scale_modules"],
    "render": ["GLYPHS", "clean_text", "text_width", "max_chars", "wrap", "fit_lines", "address_lines", "Canvas",
               "header_text", "route_text", "footer_text", "render", "print_label"],
}


@pytest.mark.parametrize("i", range(len(PARCELS)))
@pytest.mark.parametrize("fmt", ["text", "svg"])
def test_output_unchanged(i, fmt):
    from parcelhub.labels import print_label
    assert print_label(PARCELS[i], fmt) == GOLDEN[i][fmt]



def test_old_module_deleted():
    assert not (PKG / "labels.py").exists()


def test_is_package():
    assert (PKG / "labels" / "__init__.py").exists()


@pytest.mark.parametrize("module,names", PLACES.items())
def test_names_in_their_modules(module, names):
    mod = importlib.import_module(f"parcelhub.labels.{module}")
    missing = [n for n in names if n not in vars(mod)]
    assert not missing
    # functions and classes must be defined there, not just imported
    moved = [n for n in names if callable(vars(mod)[n]) and getattr(vars(mod)[n], "__module__", None) != mod.__name__]
    assert not moved


def test_package_reexports_everything():
    import parcelhub.labels as labels
    missing = [n for n in PUBLIC if not hasattr(labels, n)]
    assert not missing


def test_print_label_import():
    from parcelhub.labels import print_label  # noqa: F401
