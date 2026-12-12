"""Writes repo_template/parcelhub/labels.py: one long label-printer module (the T3 refactor target).

Glyphs are 5x7 dot-matrix bitmaps drawn from PIL's built-in font; the barcode table is a fixed
pseudo-random 3-of-9 style code. Run once; the output is committed.
"""
import random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ-. /:#"
font = ImageFont.load_default(size=11)


def glyph(ch):
    img = Image.new("L", (12, 14), 0)
    ImageDraw.Draw(img).text((1, 0), ch, fill=255, font=font)
    box = img.getbbox()
    if not box:
        return ["....."] * 7
    img = img.crop(box).resize((5, 7), Image.Resampling.BOX)
    return ["".join("#" if img.getpixel((x, y)) > 90 else "." for x in range(5)) for y in range(7)]


rng = random.Random(39)
patterns, seen = {}, set()
for ch in CHARS + "*":
    while True:
        p = [0] * 9
        for i in rng.sample(range(9), 3):
            p[i] = 1
        key = "".join(map(str, p))
        if key not in seen:
            seen.add(key)
            patterns[ch] = key
            break

out = ['"""Shipping labels: layout, a 3-of-9 style barcode and text/SVG rendering.', "",
       "Everything for labels lives in this one module for now. print_label() is the public entry point.",
       '"""', "from __future__ import annotations", "", "from dataclasses import dataclass", "",
       "from .models import Address, Parcel", "from . import dates, routes", "", "",
       "# ---------------------------------------------------------------- glyphs (5x7 dot matrix)", "GLYPHS = {"]
for ch in CHARS:
    out.append(f"    {ch!r}: (")
    out += [f'        "{row}",' for row in glyph(ch)]
    out.append("    ),")
out += ["}", "", "", "# ---------------------------------------------------------------- barcode table",
        "# Each symbol is 9 elements (bar, space, bar, ...); 1 = wide, 0 = narrow. Exactly 3 are wide.", "BARCODE = {"]
out += [f"    {ch!r}: \"{p}\"," for ch, p in patterns.items()]
out += ["}", "BARCODE_ALPHABET = " + repr(CHARS), ""]
Path(__file__).resolve().parent.parent.joinpath("repo_template/parcelhub/labels.py").write_text(
    "\n".join(out) + "\n" + Path(__file__).with_name("labels_logic.py.txt").read_text())
