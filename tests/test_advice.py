"""Warnings must catch real trouble, say what to try, and stay quiet on healthy runs."""

import math
import random

import pytest

from learning_viewer import watch
from learning_viewer.chat import Chat
from learning_viewer.explain import explain, find_rate
from learning_viewer.history import History
from learning_viewer.insights import answers_better, find_insights, find_mixups, find_moments, looping
from learning_viewer.quiz import Quiz

WARNINGS = {"memorizing", "broken", "swinging", "slow", "collapse", "loop", "silent", "unchanged", "slipping"}


def history_of(losses, **options):
    h = History(**options)
    for loss in losses:
        h.add(loss)
    return h


def kinds(history=None, quiz=None, chat=None, metrics=None, rate=None):
    found = find_insights(history or History(), quiz or Quiz(), chat, metrics, rate)
    return [f["kind"] for f in found]


def only(kind, *args, **options):
    found = [f for f in find_insights(*args, **options) if f["kind"] == kind]
    assert len(found) == 1, kind
    return found[0]


# ---- Healthy runs ----


def healthy(seed):
    """A made-up but realistic run: its own start, end, speed, noise and spikes."""
    rng = random.Random(seed)
    start = rng.choice([0.7, 2.3, 4.0, 10.8])
    end = start * rng.uniform(0.02, 0.7)
    count = rng.choice([60, 300, 1200, 5000])
    speed = count * rng.uniform(0.03, 0.3)
    noise = rng.uniform(0.02, 0.25)
    losses = []
    for i in range(count):
        level = end + (start - end) * math.exp(-i / speed)
        loss = level * math.exp(rng.gauss(0, noise))
        if rng.random() < 0.002:
            loss *= 2.5  # one odd batch now and then
        losses.append(loss)
    return losses


def test_healthy_runs_rarely_get_a_warning():
    alarms, bad_moods = 0, 0
    for seed in range(300):
        h = History()
        alarmed = scared = False
        losses = healthy(seed)
        for i, loss in enumerate(losses):
            h.add(loss)
            if i and i % (len(losses) // 6) == 0:  # look several times, as a person would
                alarmed |= bool(WARNINGS.intersection(kinds(h)))
                scared |= explain(h, "training")["title"] in ("The loss is shooting up", "Not learning yet")
        alarms += alarmed
        bad_moods += scared
    assert alarms <= 3 and bad_moods <= 3, (alarms, bad_moods)


# ---- Trouble with the loss ----


@pytest.mark.parametrize("bad, words", [(math.nan, "NaN"), (math.inf, "infinite"), (1e200, "too big")])
def test_a_broken_loss_names_the_step_the_cause_and_a_fix(bad, words):
    e = explain(history_of([2.0, 1.5, bad, bad]), "training", rate=0.02)
    assert e["mood"] == "broken"
    assert "step 3" in e["text"] and words in e["text"] and "1.50" in e["text"]
    assert "0.002 instead of 0.02" in e["next"]


def test_a_loss_that_recovers_is_still_mentioned():
    h = history_of([2.0, 1.5, math.nan, math.inf, 1.4])
    assert explain(h, "training")["mood"] != "broken"
    found = only("broken", h, Quiz())
    assert "step 3" in found["text"] and "2 times" in found["text"] and found["next"]


def test_a_broken_metric_is_named():
    metrics = {"grad_norm": history_of([1.0, math.nan])}
    found = only("broken", history_of([1.0, 1.0]), Quiz(), metrics=metrics)
    assert "grad norm" in found["title"] and "step 2" in found["text"]


def test_a_loss_shooting_up_is_noticed():
    rng = random.Random(1)
    losses = [2.0 * math.exp(i / 30 + rng.gauss(0, 0.2)) for i in range(100)]
    e = explain(history_of(losses), "training", rate=0.5)
    assert e["title"] == "The loss is shooting up" and "0.05 instead of 0.5" in e["next"]


def test_big_swings_are_noticed():
    rng = random.Random(2)
    h = history_of([2.3] * 5 + [rng.choice([0.6, 5.0]) + rng.random() for _ in range(200)])
    found = only("swinging", h, Quiz(), rate=0.3)
    assert "jumped between" in found["text"] and "0.1 instead of 0.3" in found["next"]


def test_very_slow_learning_is_noticed():
    h = history_of([2.3 - 0.00002 * i for i in range(2000)])
    found = only("slow", h, Quiz(), rate=1e-5)
    assert "2,000 steps" in found["text"] and "3e-05 instead of 1e-05" in found["next"]


def test_a_plateau_says_since_when():
    e = explain(history_of([2.0 - 0.01 * i for i in range(150)] + [0.5] * 450), "training")
    assert e["mood"] == "level"
    step = int(e["text"].split("since step ")[1].split(".")[0].replace(",", ""))
    assert 120 <= step <= 210


@pytest.mark.parametrize("name", ["learning rate", "learning_rate", "LR"])
def test_finds_the_learning_rate(name):
    assert find_rate({name: 0.1}) == 0.1


@pytest.mark.parametrize("settings", [None, {}, {"lr": "fast"}, {"lr": 0}, {"lr": True}])
def test_no_learning_rate_still_gives_advice(settings):
    e = explain(history_of([1.0, math.nan]), "training", rate=find_rate(settings))
    assert "a tenth of yours" in e["next"]


def test_every_warning_says_what_to_try():
    stuck, rng = [1.0] * 200, random.Random(0)
    worse = [2.0 - i / 200 for i in range(200)] + [1.0 + i / 300 for i in range(100)]
    for losses in (stuck, worse, [1.0, math.nan], [2.0 + i * rng.random() for i in range(100)]):
        e = explain(history_of(losses), "training")
        assert e["mood"] in ("stuck", "worse", "broken") and e["next"].endswith(".")


# ---- Memorizing without a quiz ----


def test_a_logged_validation_loss_is_enough_to_spot_memorizing():
    h, held = History(), History()
    for i in range(400):
        h.add(2.0 * math.exp(-i / 80) + 0.01)
        if i % 20 == 19:
            held.add(1.0 + 0.6 * abs(i - 160) / 160, step=h.steps)
    found = only("memorizing", h, Quiz(), metrics={"eval_loss": held})
    assert "other examples" in found["text"] and "quiz" not in found["text"] + found["next"]
    assert "memorizing" not in kinds(h, metrics={"grad_norm": held})


# ---- The quiz ----


def quizzes(*rounds, answers):
    quiz = Quiz()
    for i, guesses in enumerate(rounds):
        quiz.add(i * 50, guesses, answers)
    return quiz


TEN = [i % 10 for i in range(50)]


def test_one_answer_for_everything_is_noticed():
    quiz = quizzes([5] * 50, [5] * 50, [5] * 49 + [1], answers=TEN)
    found = find_insights(History(), quiz)
    assert [f["kind"] for f in found if f["kind"] != "progress"] == ["collapse"]
    assert "said 5 for 49 of 50" in found[0]["text"] and "only 5" in found[0]["text"]


def test_one_answer_before_training_is_normal():
    assert "collapse" not in kinds(quiz=quizzes([5] * 50, answers=TEN))
    assert "collapse" not in kinds(quiz=quizzes([5] * 50, TEN, TEN, answers=TEN))


def test_one_answer_is_fine_when_it_is_mostly_right():
    answers = [1] * 45 + [0] * 5
    assert "collapse" not in kinds(quiz=quizzes([1] * 50, [1] * 50, [1] * 50, answers=answers))


def test_scores_that_are_not_numbers_are_noticed():
    quiz = quizzes([[0.1, 0.9]] * 3 + [[math.nan, math.nan]], answers=[1, 1, 1, 1])
    assert "1 of 4" in only("broken", History(), quiz)["text"]


def test_mix_ups_are_counted_for_the_table():
    mix = find_mixups(quizzes([9, 9, 4, 1], answers=[4, 4, 9, 1]))
    assert mix["pairs"] == [["4", "9", 3]]
    assert mix["labels"] == ["1", "4", "9"]
    assert mix["table"] == [[1, 0, 0], [0, 0, 2], [0, 1, 0]]


def test_too_many_answers_for_a_table():
    assert find_mixups(quizzes(list(range(50)), answers=list(range(50))))["table"] is None


def test_turning_points():
    wrong = [0] * 50
    mostly = TEN[:40] + [77] * 10
    worse = [77] * 30 + TEN[30:]
    quiz = quizzes(wrong, wrong, mostly, TEN, worse, answers=TEN)
    assert find_moments(History(), quiz)["quiz"] == [
        {"step": 100, "kind": "good", "text": "36 answers turned right"},
        {"step": 200, "kind": "bad", "text": "30 answers slipped back"},
    ]


def test_small_changes_are_not_turning_points():
    quiz = quizzes(TEN, TEN[:-1] + [0], TEN, answers=TEN)
    assert find_moments(History(), quiz) == {"quiz": [], "chat": []}


# ---- The chat ----

ASK = ["What is the moon?", "What is a cat?", "Why?"]


def chats(*rounds, check=None):
    chat = Chat()
    for i, answers in enumerate(rounds):
        chat.add(i * 10, ASK, answers, check)
    return chat.snapshot()


@pytest.mark.parametrize(
    "text, words",
    [
        ("A cat, a cat, a cat, a cat, a cat, a cat, a cat,", "a cat,"),
        ("The moon is bright. " + "It is very far away. " * 6, None),
        ("no " * 20, "no"),
        ("ha" * 40, None),
        ("月亮" * 20, None),
    ],
)
def test_loops_are_found(text, words):
    found = looping(text)
    assert found and (words is None or found == words)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "Yes.",
        "No, no, no!",
        "A cat is a small animal with whiskers. It sleeps a lot, and it likes to chase mice at night.",
        "Mix the rice and the water, then cook the rice until the water is gone, then rest the rice.",
        "1. Wash the rice. 2. Boil the water. 3. Add the rice. 4. Wait for ten minutes. 5. Eat.",
        "Buffalo buffalo Buffalo buffalo buffalo buffalo are words.",
        "https://example.com/a/very/long/address/without/any/spaces/that/goes/on/and/on",
        "月亮是地球的卫星，它绕着地球转，也反射太阳的光，所以晚上看起来很亮。",
    ],
)
def test_normal_answers_are_not_loops(text):
    assert looping(text) is None


def test_chat_trouble_is_noticed():
    chat = chats(["a", "b", "c"], ["so " * 30, "", "fine"])
    assert kinds(chat=chat) == ["loop", "silent"]
    assert "What is the moon?" in only("loop", History(), Quiz(), chat)["text"]


def test_the_same_answer_to_every_question_is_noticed():
    assert kinds(chat=chats(["a", "b", "c"], ["Arr."] * 3)) == ["collapse"]


def test_answers_that_never_change_are_noticed_but_not_too_soon():
    same = ["a", "b", "c"]
    assert kinds(chat=chats(same, same, same)) == []
    assert kinds(chat=chats(same, same, same, same)) == ["unchanged"]


def test_a_check_shows_progress_and_turning_points():
    def check(question, answer):
        return "Arr" in answer

    chat = chats(["a", "b", "c"], ["a", "b", "c"], ["Arr a", "Arr b", "c"], check=check)
    assert only("progress", History(), Quiz(), chat)["text"] == "It went from 0 to 2 out of 3."
    assert find_moments(History(), Quiz(), chat)["chat"] == [
        {"step": 20, "kind": "good", "text": "2 answers turned right"}
    ]


# ---- Through the viewer ----


@pytest.fixture
def viewer():
    v = watch("Advice", port=0, open_browser=False, save=False, settings={"lr": 0.5})
    yield v
    v.close()


def test_the_page_gets_the_advice(viewer):
    viewer.log(loss=1.0)
    viewer.log(loss=math.nan)
    viewer.quiz(guesses=[1, 2], answers=[1, 1])
    d = viewer._snapshot()
    assert "0.05 instead of 0.5" in d["explanation"]["next"]
    assert d["moments"]["quiz"] == [{"step": 2, "kind": "bad", "text": "the loss broke"}]
    assert d["quiz"]["mixups"]["table"] == [[1, 1], [0, 0]]


def test_a_quiz_taken_in_training_mode_gets_one_note(viewer, capsys):
    class Scores(list):
        requires_grad = True

    for _ in range(2):
        viewer.quiz(guesses=Scores([[0.1, 0.9]]), answers=[1])
    assert capsys.readouterr().out.count("model.eval()") == 1


def test_a_list_of_losses_is_explained(viewer):
    with pytest.raises(TypeError, match="average"):
        viewer.log(loss=[1.0, 2.0])


def test_warnings_come_before_good_news():
    quiz = quizzes([0] * 50, TEN, answers=TEN)
    assert kinds(quiz=quiz, chat=chats(["a", "b", "c"], ["", "b", "c"])) == ["silent", "progress"]


@pytest.mark.parametrize(
    "losses, rate, size",
    [
        ([2.3] * 200, 3, "smaller"),
        ([9.0] * 5 + [2.3] * 200, None, "smaller"),  # it jumped at the start, so its steps were too big
        ([2.3] * 200, 0.0001, "bigger"),
    ],
)
def test_the_banner_and_the_findings_never_disagree(losses, rate, size):
    h = history_of(losses)
    e = explain(h, "training", rate=rate)
    quiz = quizzes([5] * 50, [5] * 50, [5] * 50, answers=TEN)
    assert size + " learning rate" in e["next"]
    assert size + " learning rate" in only("collapse", h, quiz, rate=rate)["next"]


# ---- When training ends ----


def ending(losses, quiz=None, chat=None, rate=None):
    h, quiz = history_of(losses), quiz or Quiz()
    better = answers_better(h, quiz, chat)
    return explain(h, "finished", bool(quiz.rounds), rate=rate, answers_better=better)


def test_a_run_that_gives_one_answer_is_not_praised():
    quiz = quizzes([5] * 50, [7] * 50, [7] * 50, answers=TEN)
    e = ending([2.45] * 100 + [2.32] * 100, quiz, rate=3)
    assert e["mood"] == "stuck" and "didn't learn much" in e["title"]
    assert "same answer to everything" in e["text"] and "0.3 instead of 3" in e["next"]
    assert "progress" not in kinds(history_of([2.4] * 9), quizzes([6] * 50, [0] * 49 + [1], [0] * 49 + [1], answers=TEN))


def test_a_loss_that_barely_moved_is_not_praised():
    rng = random.Random(5)
    e = ending([2.3 + rng.gauss(0, 0.1) - 0.00001 * i for i in range(400)])
    assert e["mood"] == "stuck" and "better" not in e["text"]


def test_better_answers_outweigh_a_loss_that_barely_moved():
    losses = [2.301] * 200 + [2.3] * 200
    assert ending(losses)["mood"] == "stuck"
    assert ending(losses, quizzes([0] * 50, TEN, answers=TEN))["mood"] == "finished"
    chat = chats(["a", "b", "c"], ["Arr", "Arr", "Arr"], check=lambda q, a: a == "Arr")
    assert ending(losses, chat=chat)["mood"] == "finished"


def test_a_loss_that_rose_suggests_smaller_steps():
    assert "0.001 instead of 0.01" in ending([0.5] * 50 + [2.0] * 50, rate=0.01)["next"]


def test_healthy_runs_end_well():
    sad = [seed for seed in range(300) if ending(healthy(seed))["mood"] != "finished"]
    assert len(sad) <= 3, sad
