import random

from learning_viewer.explain import explain
from learning_viewer.history import History
from learning_viewer.insights import find_insights, memorizing_since
from learning_viewer.quiz import Quiz


def run(train, quiz_losses=None, rights=None, total=100):
    """Builds a run with one quiz every 10 steps."""
    history, quiz = History(), Quiz()
    count = len(quiz_losses or rights)
    for i in range(count):
        for step in range(10):
            history.add(train((i * 10 + step) / (count * 10)))
        right = rights[i] if rights else total // 2
        quiz.add(
            history.steps,
            [1] * right + [0] * (total - right),
            [1] * total,
            loss=quiz_losses[i] if quiz_losses else None,
        )
    return history, quiz


def falling(t):
    return 2.0 * (1 - t) + 0.01


def flat(t):
    return 1.0


U_SHAPE = [2.0, 1.5, 1.0, 0.7, 0.5, 0.5, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]


def since(run):
    history, quiz = run
    return memorizing_since(history, quiz)


def titles(history, quiz):
    return [i["title"] for i in find_insights(history, quiz)]


def test_quiz_loss_rising_while_practice_improves_is_memorizing():
    step = since(run(falling, U_SHAPE))
    assert 40 <= step <= 80


def test_both_getting_better_is_not_memorizing():
    assert since(run(falling, [2.0 - i * 0.1 for i in range(12)])) is None


def test_both_getting_worse_is_not_memorizing():
    assert since(run(lambda t: 1 + t, U_SHAPE)) is None


def test_small_wobbles_are_not_memorizing():
    rng = random.Random(0)
    for _ in range(50):
        losses = [2.0, 1.0, 0.5] + [0.3 + rng.uniform(-0.04, 0.04) for _ in range(20)]
        assert since(run(falling, losses)) is None


def test_falling_quiz_score_is_enough_without_a_loss():
    assert since(run(falling, rights=[10, 50, 80, 90, 90, 90, 80, 75, 70, 70, 70])) is not None
    assert since(run(falling, rights=[10, 50, 80, 90, 91, 90, 89, 90, 88, 89, 90])) is None


def test_too_few_quizzes_to_say():
    assert since(run(falling, [1.0, 0.5, 2.0])) is None


def quiz_with(pairs, repeat_first=None):
    quiz = Quiz()
    answers = [a for a, _ in pairs]
    if repeat_first:
        quiz.add(0, [repeat_first] * len(pairs), answers)
    quiz.add(100, [g for _, g in pairs], answers)
    return quiz


def test_mix_ups_count_both_directions():
    quiz = quiz_with([(4, 9), (4, 9), (9, 4)] + [(1, 1)] * 20)
    found = [i for i in find_insights(History(), quiz) if i["kind"] == "mixup"][0]
    assert found["title"] == "It mixes up 4 and 9"
    assert found["text"] == "That is 3 of its 3 mistakes in the latest quiz."


def test_one_mistake_is_not_a_pattern():
    assert not [t for t in titles(History(), quiz_with([(4, 9)] + [(1, 1)] * 20)) if "mixes" in t]


def test_mix_ups_look_beyond_the_100_shown():
    quiz = quiz_with([(1, 1)] * 200 + [(4, 9)] * 5)
    assert "It mixes up 4 and 9" in titles(History(), quiz)


def test_hardest_answer():
    quiz = quiz_with([(8, 3), (8, 5), (8, 8), (8, 8)] + [(1, 1)] * 10 + [(2, 2)] * 10)
    found = [i for i in find_insights(History(), quiz) if i["kind"] == "hardest"][0]
    assert found["title"] == "It finds 8 hardest"
    assert found["text"] == "It got 2 of 4 right in the latest quiz."


def test_unique_text_answers_give_no_silly_patterns():
    quiz = quiz_with([("a", "x"), ("b", "y"), ("c", "z"), ("d", "w")])
    assert not [i for i in find_insights(History(), quiz) if i["kind"] in ("mixup", "hardest")]


def test_unclear_answers_are_not_a_mix_up():
    nan = float("nan")
    quiz = quiz_with([(4, nan), (4, nan), (4, nan), (1, 1)])
    assert not [i for i in find_insights(History(), quiz) if i["kind"] == "mixup"]


def test_progress_since_the_first_quiz():
    quiz = quiz_with([(1, 1)] * 8 + [(2, 3)] * 2, repeat_first=2)
    found = [i for i in find_insights(History(), quiz) if i["kind"] == "progress"][0]
    assert found["text"] == "Its score went from 2 to 8 out of 10."


def test_no_quiz_no_insights():
    assert find_insights(History(), Quiz()) == []


def test_memorizing_changes_the_headline():
    history, quiz = run(falling, U_SHAPE)
    step = memorizing_since(history, quiz)
    assert explain(history, "training", True, step)["mood"] == "memorizing"
    done = explain(history, "finished", True, step)
    assert done["mood"] == "finished"
    assert "quiz was best around step {}".format(step) in done["text"]
    assert find_insights(history, quiz)[0]["kind"] == "memorizing"


def test_never_improving_is_stuck():
    history, _ = run(flat, U_SHAPE)
    assert explain(history, "training")["mood"] == "stuck"
