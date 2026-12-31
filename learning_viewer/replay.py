"""Packs one run into a single web page that works anywhere, for sharing."""

import json
from pathlib import Path

HERE = Path(__file__).parent
# A shared page can never contact the internet, whatever ends up inside it.
RULES = "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:"
SCRIPTS = ("chart.js", "player.js", "chat.js", "advanced.js", "page.js")


def _read(name):
    return (HERE / name).read_text(encoding="utf-8")


def _swap(page, old, new):
    before, found, after = page.partition(old)
    assert found, "page.html no longer contains " + old
    return before + new + after


def build_replay(data, examples):
    """Returns the whole page as text, with its data built in."""
    # "<" is written as a code, so no name or example can end the script early.
    saved = json.dumps({"data": data, "examples": examples}).replace("<", "\\u003c")
    page = _read("page.html")
    charset = '<meta charset="utf-8">'
    rules = '<meta http-equiv="Content-Security-Policy" content="{}">'.format(RULES)
    page = _swap(page, charset, charset + "\n" + rules)
    page = _swap(
        page, '<link rel="stylesheet" href="page.css">', "<style>\n" + _read("page.css") + "</style>"
    )
    for name in reversed(SCRIPTS):
        tag = '<script src="{}"></script>'.format(name)
        page = _swap(page, tag, "<script>\n" + _read(name) + "</script>")
    first_script = "<script>\n" + _read(SCRIPTS[0])
    return _swap(page, first_script, "<script>window.SAVED = " + saved + ";</script>\n" + first_script)
