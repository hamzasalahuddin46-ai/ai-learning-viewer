import json
import math

import pytest

from learning_viewer.quiz import Quiz


def story_of(guesses, answer=7):
    quiz = Quiz()
    for i, guess in enumerate(guesses):
        quiz.add(i * 100, [guess], [answer])
    return quiz.stories()[0]


def test_marks_right_and_wrong():
    quiz = Quiz()
    quiz.add(0, [1, 4], [7, 4])
    quiz.add(100, [7, 4], [7, 4])
    assert [r["right"] for r in quiz.rounds] == [1, 2]
    assert [r["step"] for r in quiz.rounds] == [0, 100]
    assert quiz.rounds[0]["guesses"] == ["1", "4"]
    assert [e["answer"] for e in quiz.examples] == ["7", "4"]


def test_scores_become_the_highest_choice():
    quiz = Quiz()
    quiz.add(0, [[0.1, 0.9], [3.0, -1.0]], [1, 0], names=["cat", "dog"])
    assert quiz.rounds[0]["guesses"] == ["dog", "cat"]
    assert quiz.rounds[0]["right"] == 2


def test_accepts_tensor_like_input():
    class Tensor:
        def __init__(self, values):
            self.values = values

        def tolist(self):
            return self.values

    quiz = Quiz()
    quiz.add(0, Tensor([[0.0, 1.0]]), Tensor([1]))
    assert quiz.rounds[0]["right"] == 1


def test_broken_scores_are_not_an_answer():
    quiz = Quiz()
    quiz.add(0, [[math.nan, math.nan], [math.nan, 1.0]], [0, 1])
    assert quiz.rounds[0]["guesses"] == ["?", "?"]
    assert quiz.rounds[0]["right"] == 0


@pytest.mark.parametrize("guesses", [[0.73], [[0.73]]])
def test_a_single_score_is_refused_with_advice(guesses):
    with pytest.raises(TypeError, match="chosen answer"):
        Quiz().add(0, guesses, [1])


def test_different_examples_the_second_time_are_refused():
    quiz = Quiz()
    quiz.add(0, [1, 2], [1, 2])
    with pytest.raises(ValueError, match="same examples"):
        quiz.add(1, [1, 2], [2, 1])
    with pytest.raises(ValueError, match="same examples"):
        quiz.add(1, [1], [1])


def test_counts_must_match():
    with pytest.raises(ValueError, match="one guess for each answer"):
        Quiz().add(0, [1], [1, 2])
    with pytest.raises(ValueError, match="at least one"):
        Quiz().add(0, [], [])


def test_big_quizzes_score_everything_but_show_100():
    quiz = Quiz()
    quiz.add(0, [1] * 500, [1] * 500)
    assert quiz.rounds[0]["right"] == 500
    assert quiz.total == 500
    assert len(quiz.examples) == len(quiz.rounds[0]["guesses"]) == 100


def test_many_quizzes_stay_small_and_keep_first_and_latest():
    quiz = Quiz()
    for i in range(1001):
        quiz.add(i, [i], [7])
    assert len(quiz.rounds) <= 61
    steps = [r["step"] for r in quiz.rounds]
    assert steps[0] == 0 and steps[-1] == 1000
    assert steps == sorted(set(steps))


def test_words_can_be_examples():
    quiz = Quiz()
    quiz.add(0, ["sad"], ["happy"], inputs=["I love it <b>"])
    assert quiz.examples[0]["words"] == "I love it <b>"
    json.dumps(quiz.examples)


def test_pictures_are_drawn_once():
    quiz = Quiz()
    quiz.add(0, [1], [1], inputs=[[[0.0] * 4] * 4])
    first = quiz.examples[0]["picture"]
    assert first.startswith("data:image/png;base64,")
    quiz.add(1, [1], [1], inputs=object())
    assert quiz.examples[0]["picture"] == first


@pytest.mark.parametrize(
    "guesses, expected",
    [
        ([7], "It got this right on its first try."),
        ([1], "Its first guess is 1."),
        ([7, 7, 7], "It has been right every time."),
        ([1, 1, 7, 7], "At first it said 1. It has been right since step 200."),
        ([1, 7, 1, 7], "It went back and forth, but has been right since step 300."),
        ([1, 7, 9], "It used to get this right, but now it says 9."),
        ([9, 9], "It has said 9 every time."),
        ([1, 9], "It has not got this right yet. It now says 9."),
        ([math.nan, 7], "At first it had no clear answer. It has been right since step 100."),
    ],
)
def test_stories(guesses, expected):
    assert story_of(guesses) == expected
