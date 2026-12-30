import math

from learning_viewer.explain import explain
from learning_viewer.history import History


def mood(losses, state="training"):
    h = History()
    for loss in losses:
        h.add(loss)
    return explain(h, state)["mood"]


def falling(n=200):
    return [2.0 - 1.5 * i / n for i in range(n)]


def test_before_anything_arrives():
    assert mood([]) == "waiting"


def test_too_early_to_tell():
    assert mood([2.0, 1.9]) == "starting"


def test_falling_loss_is_improving():
    assert mood(falling()) == "improving"


def test_flat_after_falling_has_levelled_off():
    assert mood(falling() + [0.5] * 800) == "level"


def test_rising_loss_is_worse():
    assert mood(falling() + [0.5 + i / 200 for i in range(200)]) == "worse"


def test_never_moving_is_stuck():
    assert mood([1.0] * 100) == "stuck"


def test_too_early_to_call_it_stuck():
    assert mood([1.0] * 60) == "level"


def test_negative_losses_work_too():
    assert mood([-x for x in reversed(falling())]) == "improving"


def test_nan_is_broken_even_after_the_program_ends():
    assert mood([1.0, math.nan]) == "broken"
    assert mood([1.0, math.nan], "finished") == "broken"


def test_finished_reports_the_overall_change():
    h = History()
    for loss in [2.0] * 50 + [0.5] * 50:
        h.add(loss)
    result = explain(h, "finished")
    assert result["mood"] == "finished"
    assert "2.00 to 0.50" in result["text"]


def test_finished_does_not_praise_a_run_that_got_worse():
    h = History()
    for loss in [0.5] * 50 + [2.0] * 50:
        h.add(loss)
    assert "did not go down" in explain(h, "finished")["text"]


def test_stopping_without_finishing_does_not_claim_success():
    assert mood(falling(), "ended") == "ended"


def test_random_wobble_is_not_mistaken_for_progress():
    import random

    rng = random.Random(1)
    moods = [mood([1.0 + rng.uniform(-0.2, 0.2) for _ in range(300)]) for _ in range(40)]
    assert moods.count("stuck") + moods.count("level") >= 34


def test_tiny_losses_are_written_plainly():
    for last, words in [(0.0006, "to 0.0006."), (0.00000001, "to almost 0.")]:
        h = History()
        for loss in [2.0] * 50 + [last] * 50:
            h.add(loss)
        assert words in explain(h, "finished")["text"]


def test_slow_progress_still_counts_as_improving():
    import random

    rng = random.Random(3)
    losses = [2.0 / (1 + i / 40) + rng.uniform(-0.15, 0.15) for i in range(400)]
    assert mood(losses) == "improving"
