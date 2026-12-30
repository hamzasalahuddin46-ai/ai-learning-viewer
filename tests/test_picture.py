import base64
import struct
import zlib

from learning_viewer.picture import to_png


def decode(uri):
    """Reads back (width, height, channels, pixel rows)."""
    raw = base64.b64decode(uri.split(",", 1)[1])
    assert raw[:8] == b"\x89PNG\r\n\x1a\n"
    width, height, _, colour = struct.unpack(">IIBB", raw[16:26])
    channels = {0: 1, 2: 3}[colour]
    at, body = 8, b""
    while at < len(raw):
        size = struct.unpack(">I", raw[at : at + 4])[0]
        if raw[at + 4 : at + 8] == b"IDAT":
            body += raw[at + 8 : at + 8 + size]
        at += size + 12
    data = zlib.decompress(body)
    line = width * channels + 1
    return width, height, channels, [list(data[i * line + 1 : (i + 1) * line]) for i in range(height)]


def grey(value, size=4):
    return [[value] * size for _ in range(size)]


def test_grey_picture_from_zero_to_one():
    picture = grey(0.0)
    picture[1][2] = 1.0
    width, height, channels, rows = decode(to_png([picture])[0])
    assert (width, height, channels) == (4, 4, 1)
    assert rows[1] == [0, 0, 255, 0]


def test_zero_to_255_is_left_alone():
    assert decode(to_png([grey(0), grey(200)])[1])[3][0] == [200] * 4


def test_normalised_pictures_are_stretched_back():
    assert decode(to_png([grey(-1.0), grey(1.0)])[0])[3][0] == [0] * 4
    assert decode(to_png([grey(-1.0), grey(1.0)])[1])[3][0] == [255] * 4


def test_colour_with_channels_first_or_last():
    first = [grey(1.0, 5), grey(0.0, 5), grey(0.0, 5)]
    last = [[[1.0, 0.0, 0.0]] * 5 for _ in range(5)]
    for picture in (first, last):
        width, height, channels, rows = decode(to_png([picture])[0])
        assert (width, height, channels) == (5, 5, 3)
        assert rows[0][:3] == [255, 0, 0]


def test_big_pictures_are_shrunk():
    width, height, _, _ = decode(to_png([grey(0.5, 500)])[0])
    assert 28 <= width <= 64 and width == height


def test_things_that_are_not_pictures_are_skipped():
    assert to_png([[0.1, 0.2, 0.3], "hello", None]) == [None, None, None]
