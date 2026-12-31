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

    def refuse(word):
        raise AssertionError(word + " is not allowed in JSON")

    assert json.loads(raw, parse_constant=refuse)["explanation"]["mood"] == "broken"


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


def test_quiz_reaches_the_page(viewer):
    viewer.quiz(guesses=[1, 4], answers=[7, 4], inputs=[[[0.0] * 4] * 4] * 2)
    viewer.log(loss=1.0)
    viewer.quiz(guesses=[7, 4], answers=[7, 4])
    quiz = data(viewer)["quiz"]
    assert quiz["total"] == 2
    assert [(r["step"], r["right"]) for r in quiz["rounds"]] == [(0, 1), (1, 2)]
    assert quiz["stories"][0].startswith("At first it said 1.")
    examples = json.loads(get(viewer.url + "examples"))
    assert examples[0]["answer"] == "7"
    assert examples[0]["picture"].startswith("data:image/png")


def test_no_quiz_means_no_quiz_section(viewer):
    viewer.log(loss=1.0)
    assert data(viewer)["quiz"] is None


def test_quiz_without_loss_is_not_waiting(viewer):
    viewer.quiz(guesses=[1], answers=[1])
    assert data(viewer)["explanation"]["mood"] == "starting"
    viewer.finish()
    assert data(viewer)["explanation"]["mood"] == "finished"


def test_quizzes_without_loss_are_still_numbered(viewer):
    for guess in (1, 1, 7):
        viewer.quiz(guesses=[guess], answers=[7])
    assert [r["step"] for r in data(viewer)["quiz"]["rounds"]] == [0, 1, 2]


def test_insights_reach_the_page(viewer):
    viewer.quiz(guesses=[9, 9, 1, 1], answers=[4, 4, 1, 1], loss=0.5)
    assert "It mixes up 4 and 9" in [i["title"] for i in data(viewer)["insights"]]


def test_settings_and_metrics_reach_the_page():
    v = watch("x", port=0, open_browser=False, settings={"learning rate": 0.02, "layers": [16, 32], "bad": math.nan})
    try:
        v.log(loss=1.0)
        v.log(loss=0.9, accuracy=0.5)
        d = data(v)
        assert d["settings"] == {"learning rate": 0.02, "layers": "[16, 32]", "bad": "nan"}
        assert d["metrics"] == {"accuracy": [[2, 0.5]]}
    finally:
        v.close()


def test_a_metric_that_is_not_a_number_is_named(viewer):
    with pytest.raises(TypeError, match="accuracy should be a single number"):
        viewer.log(loss=1.0, accuracy="high")


def test_finished_runs_can_be_compared():
    first = watch("first", port=0, open_browser=False, settings={"rate": 1})
    first.log(loss=1.0)
    first.finish()
    first.close()
    second = watch("second", port=0, open_browser=False)
    try:
        runs = json.loads(get(second.url + "runs"))
        assert [(r["name"], r["state"], r["settings"]) for r in runs] == [("first", "finished", {"rate": 1})]
    finally:
        second.close()


def test_saving_can_be_turned_off(tmp_path):
    v = watch("x", port=0, open_browser=False, save=False)
    v.log(loss=1.0)
    v.finish()
    v.close()
    assert list(tmp_path.iterdir()) == []


def test_nothing_is_saved_when_nothing_was_logged(tmp_path):
    v = watch("x", port=0, open_browser=False)
    v.finish()
    v.close()
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("name", ["page.css", "chart.js", "page.js", "advanced.js"])
def test_page_parts_are_served(viewer, name):
    assert name in get(viewer.url)
    assert get(viewer.url + name)
