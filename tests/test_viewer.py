import json
import math
import subprocess
import sys
import urllib.error
import urllib.request

import pytest

from learning_viewer import watch


@pytest.fixture
def viewer():
    v = watch("Test run", port=0, open_browser=False)
    yield v
    v.finish()
    v.close()


def get(url, **headers):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(urllib.request.Request(url, headers=headers), timeout=5) as r:
        return r.read().decode("utf-8")


def data(viewer):
    return json.loads(get(viewer.url + "data"))


def test_serves_the_page(viewer):
    assert "<!doctype html>" in get(viewer.url).lower()


def test_page_data_follows_the_training(viewer):
    viewer.log(loss=2.0)
    viewer.log(loss=1.0)
    d = data(viewer)
    assert d["name"] == "Test run"
    assert d["state"] == "training"
    assert d["points"] == [[1, 2.0], [2, 1.0]]
    assert d["steps"] == 2
    viewer.finish()
    assert data(viewer)["state"] == "finished"


def test_nan_still_gives_valid_json(viewer):
    viewer.log(loss=math.nan)
    raw = get(viewer.url + "data")
    assert "NaN" not in raw
    assert json.loads(raw)["explanation"]["mood"] == "broken"


def test_two_viewers_get_different_ports():
    a = watch("a", port=18765, open_browser=False)
    b = watch("b", port=18765, open_browser=False)
    try:
        assert a.url != b.url
        assert data(a)["name"] == "a"
        assert data(b)["name"] == "b"
    finally:
        a.close()
        b.close()


def test_other_websites_cannot_read_the_data(viewer):
    with pytest.raises(urllib.error.HTTPError) as e:
        get(viewer.url + "data", Host="evil.example")
    assert e.value.code == 403


def test_unknown_address_is_404(viewer):
    with pytest.raises(urllib.error.HTTPError) as e:
        get(viewer.url + "../secret")
    assert e.value.code == 404


def test_a_script_that_never_calls_finish_still_exits():
    code = (
        "from learning_viewer import watch\n"
        "v = watch('x', port=0, open_browser=False)\n"
        "v.log(loss=1.0)\n"
    )
    done = subprocess.run([sys.executable, "-c", code], timeout=20, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert "http://127.0.0.1:" in done.stdout


def test_starting_never_looks_up_the_computers_name(monkeypatch):
    # That lookup can freeze for many seconds on a Mac.
    def slow_lookup(*args):
        raise AssertionError("looked up the computer's name")

    monkeypatch.setattr("socket.getfqdn", slow_lookup)
    watch("x", port=0, open_browser=False).close()
