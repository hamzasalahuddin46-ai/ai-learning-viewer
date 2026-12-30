"""Turns pictures from training data into small PNG files the page can show."""

import base64
import math
import struct
import zlib

LARGEST = 64  # dots across; bigger pictures are shrunk


def _shape(value):
    if hasattr(value, "shape"):
        return tuple(value.shape)
    shape = []
    while isinstance(value, (list, tuple)) and value:
        shape.append(len(value))
        value = value[0]
    return tuple(shape)


def _layout(shape):
    """Says where the height, width and colours are, or None if not a picture."""
    if len(shape) == 2:
        return "HW"
    if len(shape) == 3 and shape[0] in (1, 3, 4):
        return "CHW"
    if len(shape) == 3 and shape[2] in (1, 3, 4):
        return "HWC"
    return None


def _pixels(picture):
    """Returns rows of dots, each dot a list of 1 or 3 colour values."""
    if picture is None or isinstance(picture, str):
        return None
    shape = _shape(picture)
    layout = _layout(shape)
    if layout is None:
        return None

    height, width = shape[layout.index("H")], shape[layout.index("W")]
    skip = slice(None, None, max(1, math.ceil(max(height, width) / LARGEST)))
    if hasattr(picture, "tolist"):  # PyTorch or NumPy: shrink before copying
        picture = picture[tuple(slice(None) if axis == "C" else skip for axis in layout)].tolist()
    elif layout == "CHW":
        picture = [[row[skip] for row in channel[skip]] for channel in picture]
    else:
        picture = [row[skip] for row in picture[skip]]

    if layout == "HW":
        return [[[dot] for dot in row] for row in picture]
    if layout == "CHW":
        picture = [list(zip(*rows)) for rows in zip(*picture)]
    return [[list(dot[:3]) if len(dot) >= 3 else [dot[0]] for dot in row] for row in picture]


def _png(pixels, low, high):
    def chunk(kind, data):
        check = zlib.crc32(kind + data)
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", check)

    def brightness(value):
        if not math.isfinite(value):
            return 0
        return max(0, min(255, round((value - low) / (high - low) * 255)))

    colour = 2 if len(pixels[0][0]) == 3 else 0
    lines = b"".join(b"\0" + bytes(brightness(v) for dot in row for v in dot) for row in pixels)
    header = struct.pack(">IIBBBBB", len(pixels[0]), len(pixels), 8, colour, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(lines))
        + chunk(b"IEND", b"")
    )


def to_png(pictures):
    """Returns each picture as text a web page can show, or None if it isn't one."""
    grids = [_pixels(p) for p in pictures]
    values = [v for g in grids if g for row in g for dot in row for v in dot if math.isfinite(v)]
    low, high = (min(values), max(values)) if values else (0, 1)
    if low >= 0:  # the usual ranges: 0 to 1, or 0 to 255
        low, high = 0, 1 if high <= 1 else max(high, 255)
    if low == high:
        high = low + 1
    return [
        g and "data:image/png;base64," + base64.b64encode(_png(g, low, high)).decode("ascii")
        for g in grids
    ]
