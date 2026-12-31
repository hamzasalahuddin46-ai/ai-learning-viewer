"""Odd, broken or private input must never stop training, break the page or leak."""

import http.client
import json
import os
import re
import threading
import time
from argparse import Namespace
from collections import OrderedDict
from pathlib import Path

import pytest

import learning_viewer
from learning_viewer import privacy, watch
from learning_viewer.privacy import tidy_settings
from learning_viewer.quiz import Quiz
from learning_viewer.runs import RunStore

from test_replay import saved
from test_viewer import data, get, viewer  # noqa: F401 (viewer is a fixture)

KEY = "hf_" + "a1B2" * 8  # made up


def strict(text):
    """Reads JSON the way a browser does: NaN and Infinity are errors."""

    def refuse(word):
        raise ValueError("a browser cannot read " + word)

    return json.loads(text, parse_constant=refuse)


# ---- Numbers ----


@pytest.mark.parametrize("huge", [1e308, -1e308, 1e200])
def test_huge_losses_do_not_break_the_page(viewer, huge):
    for _ in range(2100):  # enough for points to be averaged together
        viewer.log(loss=huge, extra=huge)
    viewer.quiz(guesses=[1], answers=[1], loss=huge)
    page = strict(get(viewer.url + "data"))
    assert page["explanation"]["mood"] == "broken"
    viewer.finish()
    strict(get(viewer.url + "runs"))


def test_a_float32_sized_loss_is_still_drawn(viewer):
    viewer.log(loss=3e38)
    assert data(viewer)["latest"] == 3e38


# ---- Settings ----


class Scalar:
    """Like a number from NumPy or PyTorch."""

    def __init__(self, value):
        self.value = value
        self.dtype = "float32"

    def item(self):
        return self.value

    def __str__(self):
        return "tensor({})".format(self.value)


def test_numbers_from_other_toolkits_become_plain_numbers():
    assert tidy_settings({"rate": Scalar(0.5)}) == {"rate": 0.5}


@pytest.mark.parametrize(
    "name", ["api_key", "API key", "hf_token", "accessToken", "password", "client-secret", "wandb_api_key"]
)
def test_secret_settings_are_hidden(name):
    assert tidy_settings({name: "something private"}) == {name: "(hidden)"}


@pytest.mark.parametrize("name", ["max tokens", "tokenizer", "keyboard", "monkey", "author", "pad_token"])
def test_ordinary_settings_are_kept(name):
    assert tidy_settings({name: "gpt2"}) == {name: "gpt2"}


def test_a_token_count_is_kept():
    assert tidy_settings({"eos_token": 2, "token": 7}) == {"eos_token": 2, "token": 7}


@pytest.mark.parametrize(
    "value",
    [KEY, "use " + KEY, "sk-" + "a1B2" * 8, "ghp_" + "a1B2" * 9, "AKIA" + "ABCD1234" * 2, "Bearer " + "a1B2" * 8],
)
def test_keys_are_hidden_wherever_they_are(value):
    hidden = tidy_settings({"note": value})["note"]
    assert "(hidden)" in hidden and "a1B2a1B2" not in hidden and "ABCD1234" not in hidden


def test_passwords_in_addresses_are_hidden():
    assert tidy_settings({"db": "https://me:pass123@host/x"}) == {"db": "https://(hidden)@host/x"}


def test_secrets_inside_other_settings_are_hidden():
    text = tidy_settings({"env": {"API_KEY": "abc", "size": 3, "more": [{"password": "xyz"}]}})["env"]
    assert "abc" not in text and "xyz" not in text and "size" in text


@pytest.mark.parametrize(
    "path, shown",
    [
        ("/mnt/secret-client/data.csv", "…/data.csv"),
        (r"D:\Clients\Acme\data.csv", "…/data.csv"),
        ("data/train.csv", "data/train.csv"),
        ("org/model", "org/model"),
        ("/", "/"),
    ],
)
def test_only_the_end_of_a_full_path_is_shown(path, shown):
    assert tidy_settings({"data": path}) == {"data": shown}


def test_the_home_folder_is_never_shown():
    home = str(Path.home())
    v = watch("Run in " + os.path.join(home, "work"), port=0, open_browser=False, settings={"cmd": "x --out=" + home})
    v.log(loss=1.0)
    v.finish()
    page = v.save_page("run.html").read_text(encoding="utf-8")
    run = next(Path("learning_runs").glob("*.json")).read_text(encoding="utf-8")
    v.close()
    assert saved(page)["data"]["settings"] == {"cmd": "x --out=~"}
    if len(home) > 1:
        assert home not in page and json.dumps(home)[1:-1] not in run


# ---- Long or many things ----


def test_long_names_are_cut():
    v = watch("n" * 5000, port=0, open_browser=False, settings={"k" * 5000: 1})
    try:
        v.log(loss=1.0, **{"m" * 5000: 1})
        page = get(v.url + "data")
        assert len(page) < 5000
    finally:
        v.close()


def test_too_many_metrics_are_left_out_once(viewer, capsys):
    for _ in range(3):
        viewer.log(loss=1.0, **{"m{}".format(i): i for i in range(200)})
    assert len(data(viewer)["metrics"]) == 40
    assert capsys.readouterr().out.count("first 40") == 1


def test_long_answers_are_cut_but_still_scored_in_full():
    quiz = Quiz()
    quiz.add(1, guesses=["a" * 5000 + "x", "a" * 5000], answers=["a" * 5000 + "y", "a" * 5000])
    shown = quiz.rounds[0]["guesses"]
    assert quiz.rounds[0]["right"] == 1
    assert all(len(g) < 400 for g in shown)
    assert shown[0] != quiz.examples[0]["answer"] and shown[1] == quiz.examples[1]["answer"]


def test_too_few_inputs_is_explained():
    with pytest.raises(ValueError, match="one input for each answer"):
        Quiz().add(1, guesses=[1, 2], answers=[1, 2], inputs=["only one"])


# ---- Saved runs ----

GOOD = {
    "id": "20260101-000000-aaaa", "name": "Good", "started": 5.0, "state": "finished", "seconds": 3.0,
    "steps": 2, "points": [[1, 2.0], [2, 1.0]], "final_loss": 1.0, "lowest_loss": 1.0, "settings": {"rate": 0.1},
    "quiz": {"total": 2, "right": 1, "best": 1, "best_step": 1, "losses": [[1, 0.5]]},
}  # fmt: skip


@pytest.mark.parametrize(
    "change",
    [
        {"points": ["x"]}, {"points": [[1]]}, {"points": [[1, float("nan")]]}, {"points": [[1, 10**400]]},
        {"settings": [1]}, {"settings": {"a": {"b": 1}}}, {"settings": {"a": float("inf")}},
        {"quiz": "good"}, {"quiz": {"total": 1}}, {"quiz": {**GOOD["quiz"], "losses": "x"}},
        {"steps": "many"}, {"steps": None}, {"seconds": float("nan")}, {"started": float("inf")},
        {"started": True}, {"final_loss": "low"}, {"state": "<b>"}, {"extra": {"deep": [1]}},
    ],
)  # fmt: skip
def test_a_damaged_run_never_spoils_the_others(tmp_path, change):
    (tmp_path / "good.json").write_text(json.dumps(GOOD))
    (tmp_path / "zbad.json").write_text(json.dumps(dict(GOOD, id="bad", **change)))
    runs = strict(json.dumps(RunStore(tmp_path).others("x")))
    assert GOOD in runs
    for run in runs:
        assert set(run) == set(GOOD)
        assert all(len(p) == 2 and isinstance(p[1], (int, float)) for p in run["points"])
        assert isinstance(run["settings"], dict) and isinstance(run["steps"], int)


def test_nested_nonsense_and_wrong_letters_are_skipped(tmp_path):
    (tmp_path / "deep.json").write_text("[" * 200000)
    (tmp_path / "bytes.json").write_bytes(b"\xff\xfe\x00")
    (tmp_path / "folder.json").mkdir()
    assert RunStore(tmp_path).others("x") == []


def test_a_giant_file_is_not_read(tmp_path):
    (tmp_path / "giant.json").write_text(json.dumps(dict(GOOD, junk="x" * 3_000_000)))
    assert RunStore(tmp_path).others("x") == []


def test_one_failed_save_does_not_stop_later_ones(tmp_path, monkeypatch, capsys):
    store = RunStore(tmp_path)
    real, calls = os.replace, []

    def busy_once(*args):
        calls.append(1)
        if len(calls) == 1:
            raise PermissionError("in use")  # Windows says this while a virus scanner looks
        return real(*args)

    monkeypatch.setattr(os, "replace", busy_once)
    store.save(GOOD)
    store.save(GOOD)
    assert len(store.others("x")) == 1


def test_an_old_save_never_replaces_the_final_one(viewer, monkeypatch):
    """The regular save can be halfway when training finishes."""
    viewer.log(loss=1.0)
    real, order = viewer._store.save, []

    def slow_at_first(summary):
        if summary["state"] == "training":
            time.sleep(0.3)
        order.append(summary["state"])
        real(summary)

    monkeypatch.setattr(viewer._store, "save", slow_at_first)
    regular = threading.Thread(target=viewer._save)
    regular.start()
    time.sleep(0.1)
    viewer.finish()
    regular.join()
    assert order == ["training", "finished"]


# ---- The web server ----


def test_the_page_may_only_load_its_own_files(viewer):
    port = viewer._server.server_address[1]
    link = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    link.request("GET", "/")
    headers = link.getresponse().headers
    link.close()
    assert "default-src 'none'" in headers["Content-Security-Policy"]
    assert "unsafe-inline" not in headers["Content-Security-Policy"]
    assert headers["X-Content-Type-Options"] == "nosniff"


def test_a_shared_page_cannot_use_the_internet(viewer):
    viewer.log(loss=1.0)
    page = get(viewer.url + "replay")
    policy = page.index('http-equiv="Content-Security-Policy"')
    assert policy < page.index("<script>") and "default-src 'none'" in page[policy : policy + 200]


def test_a_problem_on_the_page_stays_out_of_the_training_output(viewer, monkeypatch, capfd):
    def broken():
        raise RuntimeError("oops")

    monkeypatch.setattr(viewer, "_snapshot", broken)
    link = http.client.HTTPConnection("127.0.0.1", viewer._server.server_address[1], timeout=5)
    link.request("GET", "/data")
    assert link.getresponse().status == 500
    link.close()
    monkeypatch.undo()
    assert "Traceback" not in capfd.readouterr().err
    assert data(viewer)["state"] == "training"


def test_a_page_that_hangs_up_is_ignored(viewer, monkeypatch, capfd):
    try:
        raise ConnectionResetError()
    except ConnectionResetError:
        viewer._server.handle_error(None, ("127.0.0.1", 1))
    assert capfd.readouterr().err == ""


# ---- Ending ----


def test_closing_saves_the_run_and_can_be_repeated():
    v = watch("Closed early", port=0, open_browser=False)
    v.log(loss=1.0)
    v.close()
    v.close()
    run = json.loads(next(Path("learning_runs").glob("*.json")).read_text(encoding="utf-8"))
    assert run["state"] == "ended"


def test_a_page_can_be_saved_into_a_new_folder(viewer):
    viewer.log(loss=1.0)
    assert viewer.save_page("results/today/run.html").exists()


def test_logging_from_many_threads_counts_every_step(viewer):
    stop = threading.Event()

    def look():
        while not stop.is_set():
            strict(get(viewer.url + "data"))

    looker = threading.Thread(target=look)
    looker.start()
    workers = [threading.Thread(target=lambda: [viewer.log(loss=1.0, a=1) for _ in range(500)]) for _ in range(4)]
    for w in workers:
        w.start()
    for w in workers:
        w.join()
    stop.set()
    looker.join()
    assert data(viewer)["steps"] == 2000


def test_the_page_never_uses_styles_or_scripts_its_rules_would_block():
    """The browser would silently ignore them. Once, that made the graph's line vanish."""
    folder = Path(learning_viewer.__file__).parent
    html = (folder / "page.html").read_text(encoding="utf-8")
    assert not re.search(r"\sstyle=|\son\w+=|<style|<script>|https?://", html)
    for script in folder.glob("*.js"):
        text = script.read_text(encoding="utf-8")
        assert not re.search(r"""\bstyle: |setAttribute\(["'](style|on)|innerHTML|insertAdjacentHTML|\beval\(""", text)


# ---- More ways a secret or an ordinary setting can look ----


@pytest.mark.parametrize(
    "settings",
    [
        {"password": 12345678},
        {"cmd": "train.py --password 12345678 --lr 0.1"},
        {"cmd": "train.py --api-key=12345678"},
        {"argv": ["train.py", "--api-key", "12345678", "--lr", "0.1"]},
        {"args": Namespace(token="12345678x", lr=0.1)},
        {"args": Namespace(wandb_key="12345678")},
        {"args": Namespace(password="my 12345678 horse")},
        {"wandb_key": "12345678"},
        {"openai_key": "12345678"},
        {"db_pass": "12345678"},
    ],
)
def test_no_secret_gets_through(settings):
    text = str(tidy_settings(settings))
    assert "12345678" not in text and "(hidden)" in text
    assert "horse" not in text


@pytest.mark.parametrize(
    "value",
    [r"\s*\d+", "sk-learn-gradient-boosting", "hf_model_name_or_path", "https://huggingface.co/org/model", "a: b = c"],
)
def test_ordinary_words_are_left_alone(value):
    assert tidy_settings({"note": value}) == {"note": value}


@pytest.mark.parametrize("name", ["label_key", "sort_key", "forward_pass", "key"])
def test_ordinary_names_are_left_alone(name):
    assert tidy_settings({name: "text"}) == {name: "text"}


class Silent:
    def __str__(self):
        raise RuntimeError("no")


STRANGE = [dict, OrderedDict, Namespace(items=100, item=3), Silent(), [10**5000], [Silent()], {"a": Silent()}, 10**5000]


@pytest.mark.parametrize("value", STRANGE, ids=range(len(STRANGE)))
def test_strange_settings_never_stop_training(value):
    json.dumps(tidy_settings({"x": value}), allow_nan=False)


def test_a_setting_that_contains_itself():
    loop = {}
    loop["again"] = loop
    assert "…" in tidy_settings({"loop": loop})["loop"]


def test_windows_home_folders_are_hidden(monkeypatch):
    monkeypatch.setattr(privacy, "_home", lambda: r"C:\Users\alice")
    for value in (Namespace(out=r"C:\Users\alice\runs"), r"--out=c:\users\Alice\runs", "--out=C:/Users/alice/x"):
        assert "alice" not in str(tidy_settings({"a": value})).lower()


@pytest.mark.parametrize("text", ["a" * 10**6, "/a" * 10**6, "a=" * 10**6, "--a " * 10**6, "://a" * 10**6], ids=range(5))
def test_very_long_settings_are_quick(text):
    began = time.perf_counter()
    tidy_settings({"x": text})
    assert time.perf_counter() - began < 2
