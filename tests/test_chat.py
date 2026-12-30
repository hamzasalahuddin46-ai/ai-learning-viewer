import json

import pytest

from learning_viewer import watch
from learning_viewer.chat import LONGEST, MOST_ROUNDS, SHOWN, Chat

from test_replay import saved
from test_viewer import data, get

ASK = ["What is the moon?", "What is a cat?"]


@pytest.fixture
def viewer():
    v = watch("Chat run", port=0, open_browser=False)
    yield v
    v.finish()
    v.close()


def test_page_gets_every_round(viewer):
    viewer.chat(ASK, ["A rock.", "An animal."])
    viewer.log(loss=2.0)
    viewer.chat(ASK, ["Arr, a rock!", "An animal."])
    chat = data(viewer)["chat"]
    assert chat["questions"] == ASK
    assert chat["total"] == 2
    assert chat["rounds"] == [
        {"step": 0, "answers": ["A rock.", "An animal."], "passed": None, "right": None, "changed": 0},
        {"step": 1, "answers": ["Arr, a rock!", "An animal."], "passed": None, "right": None, "changed": 1},
    ]


def test_no_chat_means_no_chat_card(viewer):
    viewer.log(loss=1.0)
    assert data(viewer)["chat"] is None


def test_your_own_check_gives_a_score(viewer):
    viewer.chat(ASK, ["Arr!", "Meow."], check=lambda question, answer: "Arr" in answer)
    newest = data(viewer)["chat"]["rounds"][-1]
    assert newest["passed"] == [True, False]
    assert newest["right"] == 1


def test_a_crashing_check_changes_nothing(viewer):
    viewer.chat(ASK, ["a", "b"])
    with pytest.raises(ZeroDivisionError):
        viewer.chat(ASK, ["c", "d"], check=lambda q, a: 1 / 0)
    assert len(data(viewer)["chat"]["rounds"]) == 1


def test_page_keeps_working_during_a_slow_check(viewer):
    viewer.chat(ASK, ["a", "b"], check=lambda q, a: data(viewer)["state"] == "training")
    assert data(viewer)["chat"]["rounds"][0]["right"] == 2


def test_questions_must_stay_the_same():
    chat = Chat()
    chat.add(0, ASK, ["a", "b"])
    with pytest.raises(ValueError, match="same questions"):
        chat.add(1, ASK[::-1], ["a", "b"])


@pytest.mark.parametrize(
    "questions, answers, error, words",
    [
        ([], [], ValueError, "at least one"),
        (ASK, ["only one"], ValueError, "one answer for each question"),
        ("What?", ["a"], TypeError, "list"),
        (ASK, "ab", TypeError, "list"),
        (ASK, ["a", None], TypeError, "text"),
        (ASK, [[1, 2], [3]], TypeError, "text"),
    ],
)
def test_mistakes_are_explained(questions, answers, error, words):
    with pytest.raises(error, match=words):
        Chat().add(0, questions, answers)


def test_stays_small_but_keeps_the_first_and_latest_answers():
    chat = Chat()
    many = ["Question {}".format(i) for i in range(SHOWN + 5)]
    for step in range(500):
        chat.add(step, many, ["x" * (LONGEST * 2)] * (len(many) - 1) + [str(step)], check=lambda q, a: True)
    assert len(chat.rounds) <= MOST_ROUNDS + 1
    assert chat.rounds[0]["step"] == 0
    assert chat.rounds[-1]["step"] == 499
    assert len(chat.questions) == len(chat.rounds[0]["answers"]) == SHOWN
    assert len(chat.rounds[0]["answers"][0]) <= LONGEST + 1
    assert chat.rounds[-1]["right"] == chat.total == SHOWN + 5
    assert chat.rounds[-1]["changed"] == 1  # counted in full, even when not shown


def test_works_without_any_loss(viewer):
    viewer.chat(ASK, ["a", "b"])
    viewer.chat(ASK, ["c", "b"])
    d = data(viewer)
    assert [r["step"] for r in d["chat"]["rounds"]] == [0, 1]
    assert "quiz" not in (d["explanation"]["title"] + d["explanation"]["text"]).lower()
    viewer.finish()
    d = data(viewer)
    assert d["explanation"]["title"] == "Training finished"
    assert "quiz" not in d["explanation"]["text"]


def test_shared_page_includes_the_chat_safely(viewer):
    nasty = "</script><img src=x onerror=alert(1)>"
    viewer.chat([nasty], [nasty])
    page = get(viewer.url + "replay")
    assert nasty not in page
    assert saved(page)["data"]["chat"]["rounds"][0]["answers"] == [nasty]


def test_page_scripts_are_served(viewer):
    for name in ("player.js", "chat.js"):
        assert get(viewer.url + name)
