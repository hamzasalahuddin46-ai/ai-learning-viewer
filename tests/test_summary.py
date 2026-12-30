from learning_viewer.history import History
from learning_viewer.quiz import Quiz
from learning_viewer.summary import summarize, thin


def test_describes_a_run():
    history, quiz = History(), Quiz()
    quiz.add(0, [0, 0], [1, 1], loss=2.0)
    for loss in [2.0] * 90 + [0.5] * 10:
        history.add(loss)
    quiz.add(50, [1, 1], [1, 1], loss=0.4)
    quiz.add(100, [1, 0], [1, 1], loss=0.6)
    s = summarize(history, quiz)
    assert s["steps"] == 100
    assert s["final_loss"] == 0.5
    assert s["quiz"] == {"total": 2, "right": 1, "best": 2, "best_step": 50, "losses": [[0, 2.0], [50, 0.4], [100, 0.6]]}


def test_empty_run():
    s = summarize(History(), Quiz())
    assert s["final_loss"] is None and s["quiz"] is None and s["points"] == []


def test_thin_keeps_the_last_point_and_the_average():
    points = [[i + 1, float(i % 2)] for i in range(2000)]
    small = thin(points, 200)
    assert len(small) <= 200
    assert small[-1][0] == 2000
    assert all(p[1] == 0.5 for p in small)
