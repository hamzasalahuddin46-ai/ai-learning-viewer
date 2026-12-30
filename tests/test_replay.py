import json
import math
import re

from learning_viewer import watch

from test_viewer import get


def saved(page):
    return json.loads(re.search(r"window\.SAVED = (.*?);</script>", page, re.S).group(1))


def finished_run(**options):
    v = watch(options.pop("name", "Shared"), port=0, open_browser=False, **options)
    v.log(loss=2.0)
    v.quiz(guesses=[1], answers=[7], inputs=["hello"])
    v.log(loss=1.0)
    v.finish()
    return v


def test_everything_is_in_one_file(tmp_path):
    v = finished_run(settings={"rate": 1})
    path = v.save_page("run.html")
    v.close()
    page = open(str(path), encoding="utf-8").read()
    assert str(path) == str(tmp_path / "run.html")
    assert "<script src" not in page and "stylesheet" not in page
    data = saved(page)
    assert data["data"]["name"] == "Shared"
    assert data["data"]["settings"] == {"rate": 1}
    assert data["examples"][0]["words"] == "hello"


def test_awkward_words_cannot_break_out():
    nasty = "</script><script>alert(1)</script><!--"
    v = finished_run(name=nasty)
    page = open(str(v.save_page("run.html")), encoding="utf-8").read()
    v.close()
    assert nasty not in page
    assert "alert(1)</script>" not in page
    assert saved(page)["data"]["name"] == nasty


def test_backslashes_survive():
    v = finished_run(name=r"C:\new \1 \g<0>")
    page = open(str(v.save_page("run.html")), encoding="utf-8").read()
    v.close()
    assert saved(page)["data"]["name"] == r"C:\new \1 \g<0>"


def test_other_runs_stay_private():
    finished_run(name="Secret project").close()
    v = finished_run(name="Shared")
    page = open(str(v.save_page("run.html")), encoding="utf-8").read()
    v.close()
    assert "Secret project" not in page


def test_page_offers_the_same_file():
    v = finished_run()
    try:
        assert saved(get(v.url + "replay"))["data"]["steps"] == 2
    finally:
        v.close()
