"""Shipping labels: layout, a 3-of-9 style barcode and text/SVG rendering.

Everything for labels lives in this one module for now. print_label() is the public entry point.
"""
from __future__ import annotations

from dataclasses import dataclass

from .models import Address, Parcel
from . import dates, routes


# ---------------------------------------------------------------- glyphs (5x7 dot matrix)
GLYPHS = {
    '0': (
        "..##.",
        ".#.##",
        ".#..#",
        ".#..#",
        ".#..#",
        ".#.##",
        "..##.",
    ),
    '1': (
        "..###",
        ".####",
        "....#",
        "....#",
        "....#",
        "....#",
        "....#",
    ),
    '2': (
        "..##.",
        ".#..#",
        ".#..#",
        "...#.",
        "..#..",
        "..#..",
        ".####",
    ),
    '3': (
        "..##.",
        ".#..#",
        "...##",
        "...##",
        ".#..#",
        ".#.##",
        ".###.",
    ),
    '4': (
        "...#.",
        "...#.",
        "..##.",
        ".#.#.",
        ".####",
        "...#.",
        "...#.",
    ),
    '5': (
        ".####",
        ".#...",
        ".#...",
        ".####",
        "....#",
        ".#.##",
        ".###.",
    ),
    '6': (
        "..##.",
        ".#.##",
        ".#..#",
        ".####",
        ".#..#",
        ".#.##",
        "..##.",
    ),
    '7': (
        ".####",
        "...##",
        "...#.",
        "..#..",
        "..#..",
        "..#..",
        ".#...",
    ),
    '8': (
        ".###.",
        ".#..#",
        ".#..#",
        ".####",
        ".#..#",
        ".#.##",
        "..##.",
    ),
    '9': (
        "..##.",
        ".#.##",
        ".#..#",
        ".####",
        ".#..#",
        ".#.##",
        "..##.",
    ),
    'A': (
        "..#..",
        "..##.",
        ".#.#.",
        ".###.",
        ".#.#.",
        ".#..#",
        "#...#",
    ),
    'B': (
        ".###.",
        ".#..#",
        ".#..#",
        ".####",
        ".#..#",
        ".#..#",
        ".###.",
    ),
    'C': (
        ".###.",
        ".#..#",
        "#....",
        "#....",
        "#....",
        ".#..#",
        ".###.",
    ),
    'D': (
        ".###.",
        ".#.#.",
        ".#..#",
        ".#..#",
        ".#..#",
        ".#.#.",
        ".###.",
    ),
    'E': (
        ".###.",
        ".#...",
        ".#...",
        ".##..",
        ".#...",
        ".#...",
        ".###.",
    ),
    'F': (
        ".####",
        ".#...",
        ".#...",
        ".###.",
        ".#...",
        ".#...",
        ".#...",
    ),
    'G': (
        "..##.",
        ".#..#",
        "#...#",
        "#..##",
        "#...#",
        ".#..#",
        ".####",
    ),
    'H': (
        ".#..#",
        ".#..#",
        ".#..#",
        ".####",
        ".#..#",
        ".#..#",
        ".#..#",
    ),
    'I': (
        "..###",
        "..###",
        "..###",
        "..###",
        "..###",
        "..###",
        "..###",
    ),
    'J': (
        "....#",
        "....#",
        "....#",
        "....#",
        ".#..#",
        ".#..#",
        "..##.",
    ),
    'K': (
        ".#.#.",
        ".#.#.",
        ".##..",
        ".##..",
        ".##..",
        ".#.#.",
        ".#.#.",
    ),
    'L': (
        ".#...",
        ".#...",
        ".#...",
        ".#...",
        ".#...",
        ".#...",
        ".###.",
    ),
    'M': (
        "##..#",
        "##..#",
        "##..#",
        "##.##",
        "#.###",
        "#.###",
        "#.#.#",
    ),
    'N': (
        ".#..#",
        ".#..#",
        ".##.#",
        ".##.#",
        ".#.##",
        ".#.##",
        ".#.##",
    ),
    'O': (
        ".###.",
        ".#..#",
        "#...#",
        "#...#",
        "#...#",
        ".#..#",
        ".###.",
    ),
    'P': (
        ".###.",
        ".#..#",
        ".#..#",
        ".####",
        ".#...",
        ".#...",
        ".#...",
    ),
    'Q': (
        ".###.",
        ".#..#",
        "#...#",
        "#...#",
        "#...#",
        ".####",
        ".....",
    ),
    'R': (
        ".###.",
        ".#..#",
        ".#..#",
        ".###.",
        ".#.##",
        ".#..#",
        ".#..#",
    ),
    'S': (
        "..##.",
        ".#.##",
        ".#...",
        "..##.",
        "....#",
        ".#..#",
        ".###.",
    ),
    'T': (
        "#####",
        "..#..",
        "..#..",
        "..#..",
        "..#..",
        "..#..",
        "..#..",
    ),
    'U': (
        ".#..#",
        ".#..#",
        ".#..#",
        ".#..#",
        ".#..#",
        ".#..#",
        ".###.",
    ),
    'V': (
        "#...#",
        ".#..#",
        ".#.#.",
        ".#.#.",
        ".#.#.",
        "..##.",
        "..#..",
    ),
    'W': (
        "#.#.#",
        "#.#.#",
        "#.#.#",
        "#.#..",
        ".#.#.",
        ".#.#.",
        ".#.#.",
    ),
    'X': (
        ".#..#",
        ".#.#.",
        ".#.#.",
        "..#..",
        ".#.#.",
        ".#.#.",
        "#...#",
    ),
    'Y': (
        "#..#.",
        ".#.#.",
        ".#.#.",
        "..#..",
        "..#..",
        "..#..",
        "..#..",
    ),
    'Z': (
        "#####",
        "...#.",
        "..#..",
        "..#..",
        ".#...",
        "##...",
        "#####",
    ),
    '-': (
        "#####",
        "#####",
        "#####",
        "#####",
        "#####",
        "#####",
        "#####",
    ),
    '.': (
        ".....",
        ".....",
        ".....",
        "..###",
        "..###",
        "..###",
        "..###",
    ),
    ' ': (
        ".....",
        ".....",
        ".....",
        ".....",
        ".....",
        ".....",
        ".....",
    ),
    '/': (
        "...#.",
        "...#.",
        "..#..",
        "..#..",
        "..#..",
        ".#...",
        ".....",
    ),
    ':': (
        "..###",
        ".....",
        ".....",
        ".....",
        ".....",
        ".....",
        "..###",
    ),
    '#': (
        "...#.",
        "...#.",
        "...#.",
        "..##.",
        ".###.",
        ".##..",
        ".#...",
    ),
}


# ---------------------------------------------------------------- barcode table
# Each symbol is 9 elements (bar, space, bar, ...); 1 = wide, 0 = narrow. Exactly 3 are wide.
BARCODE = {
    '0': "000110001",
    '1': "110100000",
    '2': "100001100",
    '3': "000011010",
    '4': "101000001",
    '5': "110001000",
    '6': "011000100",
    '7': "010000101",
    '8': "001010100",
    '9': "010100010",
    'A': "000011001",
    'B': "100001001",
    'C': "000110010",
    'D': "000001101",
    'E': "000011100",
    'F': "010001010",
    'G': "100000101",
    'H': "001011000",
    'I': "000110100",
    'J': "010000110",
    'K': "100010100",
    'L': "001000101",
    'M': "100100001",
    'N': "000001011",
    'O': "000100101",
    'P': "001110000",
    'Q': "011000010",
    'R': "000010101",
    'S': "011000001",
    'T': "001001001",
    'U': "101000010",
    'V': "010100100",
    'W': "100100010",
    'X': "000000111",
    'Y': "001100010",
    'Z': "001010010",
    '-': "010100001",
    '.': "110010000",
    ' ': "000100110",
    '/': "001101000",
    ':': "000001110",
    '#': "110000010",
    '*': "100001010",
}
BARCODE_ALPHABET = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ-. /:#'



# ---------------------------------------------------------------- page layout
LABEL_W = 96          # dots
LABEL_H = 64
MARGIN = 2
NARROW = 1            # barcode narrow element, dots
WIDE = 3
QUIET = 4             # quiet zone either side of the barcode
BARCODE_H = 12
GLYPH_W, GLYPH_H = 5, 7
GLYPH_GAP = 1
LINE_GAP = 2
SERVICE_BADGE = {"standard": "STD", "express": "EXP", "economy": "ECO"}


@dataclass
class Box:
    x: int
    y: int
    w: int
    h: int

    def contains(self, x: int, y: int) -> bool:
        return self.x <= x < self.x + self.w and self.y <= y < self.y + self.h

    def inset(self, n: int) -> "Box":
        return Box(self.x + n, self.y + n, max(0, self.w - 2 * n), max(0, self.h - 2 * n))


@dataclass
class Layout:
    header: Box
    sender: Box
    recipient: Box
    route: Box
    barcode: Box
    footer: Box


def make_layout(width: int = LABEL_W, height: int = LABEL_H) -> Layout:
    inner = Box(MARGIN, MARGIN, width - 2 * MARGIN, height - 2 * MARGIN)
    header_h = GLYPH_H + 2
    footer_h = GLYPH_H + 2
    barcode_h = BARCODE_H + 2
    middle_h = inner.h - header_h - footer_h - barcode_h
    half = inner.w // 2
    top = inner.y + header_h
    return Layout(
        header=Box(inner.x, inner.y, inner.w, header_h),
        sender=Box(inner.x, top, half, middle_h // 2),
        recipient=Box(inner.x + half, top, inner.w - half, middle_h),
        route=Box(inner.x, top + middle_h // 2, half, middle_h - middle_h // 2),
        barcode=Box(inner.x, top + middle_h, inner.w, barcode_h),
        footer=Box(inner.x, inner.y + inner.h - footer_h, inner.w, footer_h),
    )


# ---------------------------------------------------------------- text
def clean_text(text: str) -> str:
    out = []
    for ch in text.upper():
        if ch in GLYPHS:
            out.append(ch)
        elif ch in ",;":
            out.append(" ")
        elif ch in "'\"":
            continue
        else:
            out.append("-")
    return " ".join("".join(out).split())


def text_width(text: str) -> int:
    if not text:
        return 0
    return len(text) * (GLYPH_W + GLYPH_GAP) - GLYPH_GAP


def max_chars(width: int) -> int:
    return max(0, (width + GLYPH_GAP) // (GLYPH_W + GLYPH_GAP))


def wrap(text: str, width: int) -> list[str]:
    limit = max_chars(width)
    if limit == 0:
        return []
    lines: list[str] = []
    current = ""
    for word in clean_text(text).split(" "):
        while len(word) > limit:
            if current:
                lines.append(current)
                current = ""
            lines.append(word[:limit])
            word = word[limit:]
        candidate = f"{current} {word}" if current else word
        if len(candidate) <= limit:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def fit_lines(lines: list[str], height: int) -> list[str]:
    rows = max(0, (height + LINE_GAP) // (GLYPH_H + LINE_GAP))
    if len(lines) <= rows:
        return lines
    kept = lines[:rows]
    if kept:
        last = kept[-1]
        kept[-1] = (last[:-1] + ".") if len(last) > 1 else "."
    return kept


def address_lines(addr: Address) -> list[str]:
    parts = [addr.name, addr.street, addr.city, addr.postcode]
    if addr.country and addr.country != "GB":
        parts.append(addr.country)
    return [p for p in parts if p and p.strip()]


# ---------------------------------------------------------------- barcode
def checksum(data: str) -> str:
    total = 0
    for ch in data:
        total += BARCODE_ALPHABET.index(ch)
    return BARCODE_ALPHABET[total % len(BARCODE_ALPHABET)]


def encode(data: str) -> list[int]:
    """Return element widths in dots, starting with a bar, including start/stop and checksum."""
    data = clean_text(data).replace(" ", "")
    for ch in data:
        if ch not in BARCODE:
            raise ValueError(f"cannot encode {ch!r}")
    symbols = "*" + data + checksum(data) + "*"
    widths: list[int] = []
    for i, ch in enumerate(symbols):
        for bit in BARCODE[ch]:
            widths.append(WIDE if bit == "1" else NARROW)
        if i != len(symbols) - 1:
            widths.append(NARROW)  # inter-character gap (a space)
    return widths


def barcode_width(data: str) -> int:
    return sum(encode(data)) + 2 * QUIET


def barcode_modules(data: str) -> list[int]:
    """1 for a bar dot, 0 for a space dot, quiet zones included."""
    modules = [0] * QUIET
    bar = True
    for w in encode(data):
        modules += [1 if bar else 0] * w
        bar = not bar
    modules += [0] * QUIET
    return modules


def scale_modules(modules: list[int], width: int) -> list[int]:
    if len(modules) <= width:
        pad = width - len(modules)
        return [0] * (pad // 2) + modules + [0] * (pad - pad // 2)
    step = len(modules) / width
    return [modules[int(i * step)] for i in range(width)]


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height
        self.dots = [[0] * width for _ in range(height)]

    def set(self, x: int, y: int, value: int = 1) -> None:
        if 0 <= x < self.width and 0 <= y < self.height:
            self.dots[y][x] = value

    def hline(self, x: int, y: int, length: int) -> None:
        for i in range(length):
            self.set(x + i, y)

    def vline(self, x: int, y: int, length: int) -> None:
        for i in range(length):
            self.set(x, y + i)

    def rect(self, box: Box) -> None:
        self.hline(box.x, box.y, box.w)
        self.hline(box.x, box.y + box.h - 1, box.w)
        self.vline(box.x, box.y, box.h)
        self.vline(box.x + box.w - 1, box.y, box.h)

    def fill(self, box: Box) -> None:
        for y in range(box.y, box.y + box.h):
            for x in range(box.x, box.x + box.w):
                self.set(x, y)

    def invert(self, box: Box) -> None:
        for y in range(box.y, box.y + box.h):
            for x in range(box.x, box.x + box.w):
                if 0 <= x < self.width and 0 <= y < self.height:
                    self.dots[y][x] ^= 1

    def glyph(self, ch: str, x: int, y: int) -> None:
        rows = GLYPHS.get(ch, GLYPHS["-"])
        for dy, row in enumerate(rows):
            for dx, cell in enumerate(row):
                if cell == "#":
                    self.set(x + dx, y + dy)

    def text(self, text: str, x: int, y: int) -> None:
        for i, ch in enumerate(text):
            self.glyph(ch, x + i * (GLYPH_W + GLYPH_GAP), y)

    def text_block(self, lines: list[str], box: Box) -> None:
        y = box.y
        for line in fit_lines(lines, box.h):
            self.text(line, box.x, y)
            y += GLYPH_H + LINE_GAP

    def barcode(self, data: str, box: Box) -> None:
        cols = scale_modules(barcode_modules(data), box.w)
        for dx, on in enumerate(cols):
            if on:
                self.vline(box.x + dx, box.y, box.h)

    def to_text(self, on: str = "#", off: str = " ") -> str:
        return "\n".join("".join(on if c else off for c in row).rstrip() for row in self.dots)

    def to_svg(self, dot: int = 4) -> str:
        parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.width * dot}" '
                 f'height="{self.height * dot}" viewBox="0 0 {self.width} {self.height}">',
                 f'<rect width="{self.width}" height="{self.height}" fill="white"/>']
        for y, row in enumerate(self.dots):
            x = 0
            while x < self.width:
                if row[x]:
                    start = x
                    while x < self.width and row[x]:
                        x += 1
                    parts.append(f'<rect x="{start}" y="{y}" width="{x - start}" height="1" fill="black"/>')
                else:
                    x += 1
        parts.append("</svg>")
        return "\n".join(parts)


# ---------------------------------------------------------------- label content
def header_text(parcel: Parcel) -> str:
    badge = SERVICE_BADGE.get(parcel.service, parcel.service[:3].upper())
    return f"{badge} {parcel.parcel_id}"


def route_text(parcel: Parcel) -> list[str]:
    try:
        stops = routes.route(parcel.sender.postcode, parcel.recipient.postcode)
    except KeyError:
        return ["ROUTE ?"]
    return [clean_text(s)[:3] for s in stops]


def footer_text(parcel: Parcel) -> str:
    due = dates.delivery_date(parcel.dispatched_at)
    kg = parcel.weight_g / 1000
    heavy = " HEAVY" if parcel.is_heavy() else ""
    return f"DUE {due:%d.%m} {kg:.1f}KG{heavy}"


def render(parcel: Parcel, width: int = LABEL_W, height: int = LABEL_H) -> Canvas:
    layout = make_layout(width, height)
    canvas = Canvas(width, height)
    canvas.rect(Box(0, 0, width, height))
    canvas.text(clean_text(header_text(parcel)), layout.header.x + 1, layout.header.y + 1)
    canvas.invert(layout.header)
    sender_lines = ["FROM"] + [l for a in address_lines(parcel.sender) for l in wrap(a, layout.sender.w)]
    canvas.text_block(sender_lines, layout.sender)
    recipient_lines = ["TO"] + [l for a in address_lines(parcel.recipient) for l in wrap(a, layout.recipient.w - 2)]
    canvas.text_block(recipient_lines, layout.recipient.inset(1))
    canvas.rect(layout.recipient)
    canvas.text_block([" ".join(route_text(parcel))], layout.route)
    canvas.barcode(parcel.parcel_id, layout.barcode.inset(1))
    canvas.text(clean_text(footer_text(parcel)), layout.footer.x + 1, layout.footer.y + 1)
    return canvas


def print_label(parcel: Parcel, fmt: str = "text") -> str:
    """Render a shipping label as dot-matrix text ("text") or as SVG ("svg")."""
    canvas = render(parcel)
    if fmt == "text":
        return canvas.to_text()
    if fmt == "svg":
        return canvas.to_svg()
    raise ValueError(f"unknown format {fmt}")
