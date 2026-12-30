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


def explain(history, state, has_quiz=False, memorizing=None, has_chat=False):
    """Returns a mood, a short title and a sentence for the page.

    `state` is "training", "finished" or "ended" (stopped without finishing).
    `memorizing` is the step where the quiz was best, if it has got worse since.
    """
    losses = [loss for _, loss in history.points]

    if history.broken_at is not None:
        return {
            "mood": "broken",
            "title": "Something went wrong",
            "text": "At step {:,} the loss stopped being a normal number, so the model can no "
            "longer learn. The usual cause is learning in steps that are too big. "
            "Try a smaller learning rate.".format(history.broken_at),
        }

    if state == "ended":
        return {
            "mood": "ended",
            "title": "Training stopped",
            "text": "The training program closed before saying it was finished. "
            "This is the last thing it sent.",
        }

    if not losses and has_quiz:
        if state == "finished":
            text = "See how it did on the quiz below."
            return {"mood": "finished", "title": "Training finished", "text": text}
        return {
            "mood": "starting",
            "title": "Taking the quiz",
            "text": "The graph will appear when the first loss arrives.",
        }

    if not losses and has_chat:
        if state == "finished":
            text = "See how its answers changed below."
            return {"mood": "finished", "title": "Training finished", "text": text}
        return {
            "mood": "starting",
            "title": "Answering questions",
            "text": "The graph will appear when the first loss arrives.",
        }

    if not losses:
        if state == "finished":
            return {
                "mood": "ended",
                "title": "Nothing to show",
                "text": "Training finished without sending any results.",
            }
        return {
            "mood": "waiting",
            "title": "Waiting for the first result",
            "text": "The graph will appear as soon as training begins.",
        }

    if state == "finished":
        start, end = start_and_end(losses)
        if memorizing is not None and end < start:
            text = (
                "The loss went from {} to {} on the practice examples, but the quiz was best "
                "around step {:,}.".format(_number(start), _number(end), memorizing)
            )
        elif end < start:
            text = "The loss went from {} to {}. Lower means the guesses got better.".format(
                _number(start), _number(end)
            )
        else:
            text = "The loss did not go down this time, so the model has not learned much yet."
        return {"mood": "finished", "title": "Training finished", "text": text}

    if len(losses) < ENOUGH_POINTS:
        return {
            "mood": "starting",
            "title": "Just getting started",
            "text": "It is too early to tell how the model is doing.",
        }

    if memorizing is not None:
        return {
            "mood": "memorizing",
            "title": "It may be memorizing",
            "text": "It keeps getting better at its practice examples, but its quiz mistakes are getting worse.",
        }

    trend = _trend(losses)
    if trend == "level" and _never_moved(losses):
        trend = "stuck"
    return {
        "improving": {
            "mood": "improving",
            "title": "Your model is learning",
            "text": "The loss is going down, which means its guesses are getting better.",
        },
        "level": {
            "mood": "level",
            "title": "Holding steady",
            "text": "The loss has stopped moving much, which is normal after a while.",
        },
        "stuck": {
            "mood": "stuck",
            "title": "Not learning yet",
            "text": "The loss has barely moved since the start. If this goes on, try a different "
            "learning rate, or check that the examples match their answers.",
        },
        "worse": {
            "mood": "worse",
            "title": "Getting worse for now",
            "text": "The loss is going up. Short bumps are normal. If it keeps climbing, "
            "try a smaller learning rate.",
        },
    }[trend]
