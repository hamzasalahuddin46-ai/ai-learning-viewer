"""Turns the loss history into plain words."""

import math

ENOUGH_POINTS = 10


def _average(values):
    return sum(values) / len(values)


def _spread(values, average):
    return sum((v - average) ** 2 for v in values) / len(values)


def _number(value):
    if 0 < abs(value) < 0.0001:
        return "almost 0"
    if 0 < abs(value) < 0.01:
        return "{:.4f}".format(value).rstrip("0")
    return "{:.2f}".format(value)


def _change(losses, size, back):
    """Compares the latest group of losses with an earlier one."""
    recent, before = losses[-size:], losses[-(back + 1) * size : -back * size]
    now, then = _average(recent), _average(before)

    # How far the loss has moved in total, ignoring single jumpy steps.
    chunk = max(1, len(losses) // 10)
    chunks = [_average(losses[i : i + chunk]) for i in range(0, len(losses), chunk)]
    total = max(chunks) - min(chunks)

    # How big a change could be nothing but random wobble.
    wobble = math.sqrt((_spread(recent, now) + _spread(before, then)) / size)

    if abs(now - then) <= max(0.02 * total, 2 * wobble):
        return "level"
    return "improving" if now < then else "worse"


def _trend(losses):
    """Compares the latest fifth of training with the fifth before it."""
    size = max(3, len(losses) // 5)
    trend = _change(losses, size, back=1)
    if trend == "level" and _change(losses, size, back=2) == "improving":
        return "improving"  # slower than before, but look further back and it shows
    return trend


def _never_moved(losses):
    """True if the latest losses look just like the very first ones."""
    size = len(losses) // 10
    if size < 10:  # too early to judge
        return False
    first, recent = losses[:size], losses[-size:]
    began, now = _average(first), _average(recent)
    wobble = math.sqrt((_spread(first, began) + _spread(recent, now)) / size)
    return began - now <= max(2 * wobble, 0.01 * abs(began))


def start_and_end(losses):
    """The loss at the very start and the very end."""
    start = _average(losses[: max(1, len(losses) // 50)])
    end = _average(losses[-max(1, len(losses) // 10) :])
    return start, end


def _level_since(points):
    """The step from which the loss has stayed about where it is now."""
    size = max(1, len(points) // 20)
    groups = [points[i : i + size] for i in range(0, len(points), size)]
    averages = [_average([loss for _, loss in g]) for g in groups]
    room = 0.05 * (max(averages) - min(averages)) + 1e-12
    room = max(room, 2 * math.sqrt(_spread([p[1] for p in points[-3 * size :]], averages[-1]) / size))
    since = len(groups) - 1
    while since > 0 and abs(averages[since - 1] - averages[-1]) <= room:
        since -= 1
    return groups[since][0][0]


def shooting_up(losses):
    """True if the loss has climbed far above where it began, and stayed there."""
    if len(losses) < 20:
        return False
    size = max(5, len(losses) // 20)
    began = sorted(losses[:size])[size // 2]
    recent = sorted(losses[-size:])
    return began > 0 and recent[size // 4] > 2 * began


def find_rate(settings):
    """The learning rate, if it was given as a setting."""
    for name, value in (settings or {}).items():
        if name.lower().replace("_", " ").replace("-", " ") in ("learning rate", "lr"):
            if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0:
                return value
    return None


def smaller_rate(rate, times=10):
    if rate is None:
        return "a smaller learning rate, such as a {} of yours".format({10: "tenth", 3: "third"}[times])
    return "a smaller learning rate, such as {:.2g} instead of {:g}".format(rate / times, rate)


def bigger_rate(rate, times=3):
    if rate is None:
        return "a bigger learning rate, such as {} times yours".format(times)
    return "a bigger learning rate, such as {:.2g} instead of {:g}".format(rate * times, rate)


def unstick_rate(rate, history):
    """What to try when nothing is learned. Steps that are far too big look a lot like steps too small."""
    losses = [loss for _, loss in history.points]
    began, now = losses[: max(1, len(losses) // 4)], losses[-10:]
    jumped = bool(losses) and max(began) > 1.5 * abs(_average(now))
    if jumped or (rate is not None and rate >= 0.1):
        return smaller_rate(rate)
    return bigger_rate(rate)


BROKE = {
    "nan": 'became "not a number" (NaN)',
    "infinity": "became infinite",
    "huge": "became too big to work with",
}


def _broken(history, rate):
    before = ""
    if history.before_break is not None and history.first_break == history.broken_at:
        before = " The last normal loss was {}.".format(_number(history.before_break))
    return {
        "mood": "broken",
        "title": "Something went wrong",
        "text": "At step {:,} the loss {}, so the model can no longer learn.{} "
        "The usual cause is learning in steps that are too big.".format(
            history.broken_at, BROKE[history.broke_as], before
        ),
        "next": "Start again with {}. If it breaks at the same step again, "
        "look at the examples used there.".format(smaller_rate(rate)),
    }


def explain(history, state, has_quiz=False, memorizing=None, has_chat=False, rate=None, answers_better=None):
    """Returns a mood, a short title, what happened, and what to do next.

    `state` is "training", "finished" or "ended" (stopped without finishing).
    `memorizing` is the step where the quiz was best, if it is getting worse since.
    `answers_better` is what insights.answers_better() returns.
    `rate` is the learning rate, if we know it. "next" is None if there is nothing to do.
    """
    return dict({"next": None}, **_explain(history, state, has_quiz, memorizing, has_chat, rate, answers_better))


def _explain(history, state, has_quiz, memorizing, has_chat, rate, answers_better):
    losses = [loss for _, loss in history.points]

    if history.broken_at is not None:
        return _broken(history, rate)

    if state == "ended":
        return {
            "mood": "ended",
            "title": "Training stopped",
            "text": "The training program closed before saying it was finished. "
            "This is the last thing it sent.",
            "next": "If you didn't stop it yourself, look for an error in the window you started it from.",
        }

    if not losses:
        return _without_losses(state, has_quiz, has_chat)

    if state == "finished":
        return _finished(history, losses, memorizing, has_quiz, answers_better, rate)

    if len(losses) < ENOUGH_POINTS:
        return {
            "mood": "starting",
            "title": "Just getting started",
            "text": "It is too early to tell how the model is doing.",
        }

    if shooting_up(losses):
        start, now = _average(losses[:3]), _average(losses[-3:])
        return {
            "mood": "worse",
            "title": "The loss is shooting up",
            "text": "It began around {} and is now around {}. That usually means the model "
            "learns in steps that are too big.".format(_number(start), _number(now)),
            "next": "Stop, and start again with {}.".format(smaller_rate(rate)),
        }

    if memorizing is not None:
        return {
            "mood": "memorizing",
            "title": "It may be memorizing",
            "text": "It keeps getting better at its practice examples, but since step {:,} it has been "
            "getting worse at ones it hasn't practised.".format(memorizing),
            "next": "Stop here and use the model from around step {:,}, or train on more examples.".format(
                memorizing
            ),
        }

    trend = _trend(losses)
    if trend == "level" and _never_moved(losses):
        trend = "stuck"
    if trend == "improving":
        return {
            "mood": "improving",
            "title": "Your model is learning",
            "text": "The loss is going down, which means its guesses are getting better.",
            "next": "Nothing to fix. Let it keep going.",
        }
    if trend == "level":
        return {
            "mood": "level",
            "title": "Holding steady",
            "text": "The loss has been around {} since step {:,}. That is normal after a while.".format(
                _number(_average(losses[-max(3, len(losses) // 10) :])), _level_since(history.points)
            ),
            "next": "If its answers are good enough, you can stop. If not, try "
            + smaller_rate(rate, 3)
            + ", for the last stretch.",
        }
    if trend == "stuck":
        return {
            "mood": "stuck",
            "title": "Not learning yet",
            "text": "The loss has barely moved in {:,} steps. It is still around {}.".format(
                history.steps, _number(_average(losses[-10:]))
            ),
            "next": "Check that the examples match their answers. If they do, try {}.".format(
                unstick_rate(rate, history)
            ),
        }
    return {
        "mood": "worse",
        "title": "Getting worse for now",
        "text": "The loss is going up. Its lowest was {}, and now it is around {}. "
        "Short bumps are normal.".format(_number(min(losses)), _number(_average(losses[-3:]))),
        "next": "Wait a little. If it keeps climbing, start again with {}.".format(smaller_rate(rate, 3)),
    }


def _without_losses(state, has_quiz, has_chat):
    if state == "finished":
        if not has_quiz and not has_chat:
            return {
                "mood": "ended",
                "title": "Nothing to show",
                "text": "Training finished without sending any results.",
                "next": "Call viewer.log(loss=loss) after each training step.",
            }
        text = "See how it did on the quiz below." if has_quiz else "See how its answers changed below."
        return {"mood": "finished", "title": "Training finished", "text": text}
    if has_quiz or has_chat:
        return {
            "mood": "starting",
            "title": "Taking the quiz" if has_quiz else "Answering questions",
            "text": "The graph will appear when the first loss arrives.",
        }
    return {
        "mood": "waiting",
        "title": "Waiting for the first result",
        "text": "The graph will appear as soon as training begins.",
    }


def _finished(history, losses, memorizing, has_quiz, answers_better, rate):
    start, end = start_and_end(losses)
    went = "The loss went from {} to {}".format(_number(start), _number(end))
    one_answer = answers_better is False
    if memorizing is not None and end < start:
        return {
            "mood": "finished",
            "title": "Training finished",
            "text": "{} on the practice examples, but the {} best around step {:,}.".format(
                went, "quiz was" if has_quiz else "score on other examples was", memorizing
            ),
            "next": "Next time, stop around step {:,}, or train on more examples.".format(memorizing),
        }
    if end < start and not one_answer and (answers_better or not _never_moved(losses)):
        return {
            "mood": "finished",
            "title": "Training finished",
            "text": went + ". Lower means the guesses got better.",
            "next": "Change one setting and run it again. The advanced view shows which run did better.",
        }
    if one_answer:
        text = went + ", but it ended up giving almost the same answer to everything."
    elif end < start:
        text = went + ". That is too small a change to say it learned something."
    else:
        text = "The loss did not go down this time, so the model has not learned much yet."
    rose = end - start > 0.1 * abs(start)
    return {
        "mood": "stuck",
        "title": "Training finished, but it didn't learn much",
        "text": text,
        "next": "Check that the examples match their answers. If they do, try {}.".format(
            smaller_rate(rate) if rose else unstick_rate(rate, history)
        ),
    }
