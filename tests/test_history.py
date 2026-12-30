import math

import pytest

from learning_viewer.history import History


def test_remembers_each_loss():
    h = History()
    h.add(2.0)
    h.add(1.0)
    assert h.points == [[1, 2.0], [2, 1.0]]
    assert h.steps == 2
    assert h.latest == 1.0


def test_long_runs_stay_small_and_keep_the_shape():
    h = History(max_points=100)
    for i in range(100_000):
        h.add(100_000 - i)
    assert len(h.points) <= 100
    steps = [p[0] for p in h.points]
    losses = [p[1] for p in h.points]
    assert steps == sorted(steps)
    assert losses == sorted(losses, reverse=True)
    assert h.steps == 100_000
    assert h.steps - steps[-1] < 5_000


@pytest.mark.parametrize("bad", [math.nan, math.inf])
def test_a_broken_loss_is_noted_but_not_drawn(bad):
    h = History()
    h.add(1.0)
    h.add(bad)
    h.add(bad)
    assert h.points == [[1, 1.0]]
    assert h.broken_at == 2
    assert h.latest == 1.0


def test_recovering_from_a_broken_loss_clears_the_alarm():
    h = History()
    h.add(math.nan)
    h.add(1.0)
    assert h.broken_at is None


def test_accepts_tensor_like_numbers():
    class Tensor:
        detached = False

        def detach(self):
            copy = Tensor()
            copy.detached = True
            return copy

        def __float__(self):
            assert self.detached
            return 0.5

    h = History()
    h.add(Tensor())
    assert h.latest == 0.5


def test_says_clearly_when_loss_is_not_a_number():
    with pytest.raises(TypeError, match="loss should be a single number"):
        History().add("hello")


def test_a_step_can_be_given():
    h = History()
    h.add(0.5, step=100)
    h.add(0.6, step=200)
    assert h.points == [[100, 0.5], [200, 0.6]]
    assert h.steps == 200
