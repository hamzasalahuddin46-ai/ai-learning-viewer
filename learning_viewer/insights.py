"""Looks for patterns worth pointing out, and describes them in plain words."""

from collections import Counter
from math import sqrt

from .explain import BROKE, _number, bigger_rate, shooting_up, smaller_rate, unstick_rate
from .quiz import NO_ANSWER

GROUP = 3  # how many quizzes are averaged, so one lucky quiz can't fool us


def _average(values):
    return sum(values) / len(values)


def memorizing_since(history, quiz, held_back=None):
    """Returns the step where the quiz was best, if the model seems to be memorizing.

    The sign to look for: it keeps improving on the examples it practises with,
    while getting worse on others. Returns None if that is not happening.
    Without a quiz, `held_back` can give the loss on other examples, as [step, loss] pairs.
    """
    rounds = quiz.rounds
    if rounds:
        steps = [r["step"] for r in rounds]
        # Turn every quiz into a "how bad" number, where lower is better.
        has_loss = all(r["loss"] is not None for r in rounds)
        bad = [r["loss"] if has_loss else 1 - r["right"] / quiz.total for r in rounds]
    else:
        has_loss = True
        steps, bad = [p[0] for p in held_back or []], [p[1] for p in held_back or []]
    if len(bad) < 2 * GROUP or not history.points:
        return None

    groups = [_average(bad[i : i + GROUP]) for i in range(len(bad) - GROUP + 1)]
    best = min(range(len(groups)), key=groups.__getitem__)
    low = groups[best]

    if has_loss:
        enough = max(0.25 * abs(low), 0.05 * (groups[0] - low))
    else:
        # More than luck could explain in a quiz of this size.
        enough = max(0.03, 2 * sqrt(2 * low * (1 - low) / quiz.total))
    if min(bad[-GROUP:]) <= low + enough:
        return None

    step = steps[best + GROUP // 2]
    reach = max(1, history.steps // 20)
    then = [loss for at, loss in history.points if abs(at - step) <= reach]
    now = [loss for at, loss in history.points if at > history.steps - 2 * reach]
    if not then or not now or _average(now) >= _average(then):
        return None
    return step


HELD_BACK = ("eval loss", "val loss", "valid loss", "validation loss", "test loss")


def held_back_losses(metrics):
    """The loss on examples kept apart from training, if someone logs it."""
    for name, history in metrics.items():
        if name.lower().replace("_", " ").replace("/", " ") in HELD_BACK:
            return history.points
    return None


def _progress(quiz):
    first, last = quiz.rounds[0]["right"], quiz.rounds[-1]["right"]
    if len(quiz.rounds) < 2 or first == last:
        return None
    return {
        "kind": "progress" if last > first else "slipping",
        "title": "It knows more than when it started" if last > first else "It knows less than when it started",
        "text": "Its score went from {:,} to {:,} out of {:,}.".format(first, last, quiz.total),
        "next": None if last > first else "Go back to the settings that worked, and change one thing at a time.",
    }


def _pairs(mistakes):
    """How often each two answers are mixed up, in either direction."""
    return Counter(tuple(sorted(m)) for m in mistakes if NO_ANSWER not in m)


def _mixup(mistakes):
    pairs = _pairs(mistakes)
    if not pairs:
        return None
    (one, other), count = pairs.most_common(1)[0]
    if count < 2 or count < 0.2 * len(mistakes):
        return None
    return {
        "kind": "mixup",
        "title": "It mixes up {} and {}".format(one, other),
        "text": "That is {:,} of its {:,} mistakes in the latest quiz.".format(count, len(mistakes)),
        "next": "Train on more examples of {} and {}, and check that theirs have the right answers.".format(
            one, other
        ),
    }


def _hardest(answers, mistakes):
    asked = Counter(answers)
    wrong = Counter(answer for answer, _ in mistakes)
    # Only answers that came up a few times, and only if others go better.
    common = [a for a in wrong if asked[a] >= 3 and wrong[a] >= 2]
    if not common or len(asked) < 2:
        return None
    hardest = max(common, key=lambda a: (wrong[a] / asked[a], wrong[a]))
    if wrong[hardest] / asked[hardest] < 1.5 * len(mistakes) / len(answers):
        return None
    return {
        "kind": "hardest",
        "title": "It finds {} hardest".format(hardest),
        "text": "It got {:,} of {:,} right in the latest quiz.".format(
            asked[hardest] - wrong[hardest], asked[hardest]
        ),
        "next": "Give it more examples of {} to practise on.".format(hardest),
    }


def _mostly(guesses):
    """The most common guess, and how much of the quiz it was used for."""
    guess, count = Counter(guesses).most_common(1)[0]
    return guess, count, count / len(guesses)


def _collapse(history, quiz, rate):
    """One answer for nearly everything, twice in a row. Before training, that is normal."""
    if len(quiz.rounds) < 3 or quiz.total < 10:
        return None
    guess, count, share = _mostly(quiz.latest)
    earlier, _, earlier_share = _mostly(quiz.rounds[-2]["guesses"])
    right = quiz.answers.count(guess)
    if guess == NO_ANSWER or share < 0.9 or earlier_share < 0.9 or right / quiz.total > 0.6:
        return None
    return {
        "kind": "collapse",
        "title": "It gives almost the same answer to everything",
        "text": "It said {} for {:,} of {:,} examples in the latest quiz, but that is right for only {:,}.".format(
            guess, count, quiz.total, right
        ),
        "next": "Check that it practises on a similar number of examples of each answer. If it does, try {}.".format(
            unstick_rate(rate, history)
        ),
    }


def answers_better(history, quiz, chat):
    """True if its answers clearly improved, False if it gives one answer to everything, or None."""
    if quiz.rounds and _collapse(history, quiz, None):
        return False
    scores = [(quiz.rounds, quiz.total)] if quiz.rounds else []
    if chat and chat["rounds"]:
        scores.append((chat["rounds"], chat["total"]))
    for rounds, total in scores:
        first, last = rounds[0]["right"], rounds[-1]["right"]
        if first is not None and last is not None and last - first >= max(1, 0.1 * total):
            return True
    return None


def _unanswered(quiz, rate):
    count = quiz.latest.count(NO_ANSWER)
    if not count or NO_ANSWER in quiz.answers:
        return None
    return {
        "kind": "broken",
        "title": "It has no clear answer to some examples",
        "text": 'For {:,} of {:,} examples, its scores were "not a number" (NaN).'.format(count, quiz.total),
        "next": "The model has broken. Start again with {}.".format(smaller_rate(rate)),
    }


# ---- The loss and other numbers ----


def _recovered(history, rate):
    if history.first_break is None or history.broken_at is not None:
        return None
    times = "once" if history.breaks == 1 else "{:,} times".format(history.breaks)
    return {
        "kind": "broken",
        "title": "The loss broke, then recovered",
        "text": "At step {:,} the loss {}. That has happened {} so far.".format(
            history.first_break, BROKE[history.broke_as], times
        ),
        "next": "Look at the examples around that step. If they are fine, try {}.".format(smaller_rate(rate, 3)),
    }


def _broken_metric(metrics):
    for name, history in metrics.items():
        if history.broken_at is not None:
            return {
                "kind": "broken",
                "title": "{} is no longer a number".format(name.replace("_", " ")),
                "text": "It {} at step {:,}, so its graph stops there.".format(
                    BROKE[history.broke_as], history.first_break
                ),
                "next": "Check how it is worked out. Dividing by zero is a common cause.",
            }
    return None


def _swinging(history, rate):
    """Big swings without much progress. Late, tiny losses can wobble a lot and be fine."""
    points = history.points
    if len(points) < 40 or history.broken_at is not None:
        return None
    recent = [loss for _, loss in points[len(points) // 2 :]]
    began = _average([loss for _, loss in points[: max(3, len(points) // 20)]])
    level = _average(recent)
    if began <= 0 or level < 0.4 * began or shooting_up([loss for _, loss in points]):
        return None
    jumps = [abs(b - a) for a, b in zip(recent, recent[1:])]
    if _average(jumps) < 0.5 * level:
        return None
    return {
        "kind": "swinging",
        "title": "The loss is swinging a lot",
        "text": "Since step {:,} it has jumped between {} and {}.".format(
            points[len(points) // 2][0], _number(min(recent)), _number(max(recent))
        ),
        "next": "Try {}, or more examples in each step.".format(smaller_rate(rate, 3)),
    }


def _slow(history, rate):
    """Moving the right way, but hardly."""
    points = history.points
    if history.steps < 500 or len(points) < 100 or history.broken_at is not None:
        return None
    losses = [loss for _, loss in points]
    size = len(losses) // 10
    tenths = [_average(losses[i * size : (i + 1) * size]) for i in range(10)]
    dropped = tenths[0] - tenths[-1]
    steady = sum(b < a for a, b in zip(tenths, tenths[1:])) >= 8
    if not steady or tenths[0] <= 0 or not 0 < dropped < 0.03 * tenths[0]:
        return None
    return {
        "kind": "slow",
        "title": "It is learning very slowly",
        "text": "In {:,} steps, the loss has only gone from {:.3f} to {:.3f}.".format(
            history.steps, tenths[0], tenths[-1]
        ),
        "next": "Try {}.".format(bigger_rate(rate)),
    }


# ---- The chat ----


def looping(text):
    """The words a text keeps repeating, or None if it doesn't go round in circles."""
    words = text.split()
    joiner = " "
    if len(text) > 25 * max(1, len(words)):  # no spaces, as in Chinese or "hahahaha"
        words, joiner = list(text), ""
    for size in range(1, 9):
        run = longest = end = 0
        for i in range(size, len(words)):
            run = run + 1 if words[i] == words[i - size] else 0
            if run > longest:
                longest, end = run, i
        # At least four times in a row, filling at least half of the answer.
        if longest >= 3 * size and longest + size >= max(8, len(words) / 2):
            return joiner.join(words[end - size + 1 : end + 1])
    return None


def _short(text, longest=40):
    return text if len(text) <= longest else text[:longest].rstrip() + "…"


def _chat_findings(chat, rate):
    if not chat or not chat["rounds"]:
        return []
    first, latest = chat["rounds"][0], chat["rounds"][-1]
    answers, questions = [a.strip() for a in latest["answers"]], chat["questions"]
    count, found = len(answers), []

    loops = [(q, words) for q, words in zip(questions, map(looping, answers)) if words]
    if loops:
        found.append(
            {
                "kind": "loop",
                "title": "It is repeating itself",
                "text": '{:,} of its {:,} latest answers go round in circles, such as "{}" for "{}".'.format(
                    len(loops), count, _short(loops[0][1]), _short(loops[0][0])
                ),
                "next": "This can pass by itself early on. If it stays, try {}.".format(smaller_rate(rate, 3)),
            }
        )
    silent = [q for q, a in zip(questions, answers) if not a]
    if silent:
        found.append(
            {
                "kind": "silent",
                "title": "It says nothing to some questions",
                "text": '{:,} of its {:,} latest answers are empty, such as the one for "{}".'.format(
                    len(silent), count, _short(silent[0])
                ),
                "next": "Check that you turn only its new words into text, "
                "and that none of the practice answers are empty.",
            }
        )
    if count >= 3 and answers[0] and len(set(answers)) == 1:
        found.append(
            {
                "kind": "collapse",
                "title": "It gives the same answer to every question",
                "text": 'All {:,} latest answers are "{}".'.format(count, _short(answers[0])),
                "next": "Practise on more varied answers, or try {}.".format(smaller_rate(rate, 3)),
            }
        )
    if len(chat["rounds"]) >= 4 and latest["step"] > first["step"] and not latest["changed"]:
        found.append(
            {
                "kind": "unchanged",
                "title": "Its answers haven't changed yet",
                "text": "After {:,} steps, all {:,} answers are the same as the first time.".format(
                    latest["step"], chat["total"]
                ),
                "next": "Check that you ask the same model you are training. If you do, try {}.".format(
                    bigger_rate(rate)
                ),
            }
        )
    if first["right"] is not None and latest["right"] is not None and first["right"] != latest["right"]:
        better = latest["right"] > first["right"]
        found.append(
            {
                "kind": "progress" if better else "slipping",
                "title": "More answers pass your check" if better else "Fewer answers pass your check",
                "text": "It went from {:,} to {:,} out of {:,}.".format(
                    first["right"], latest["right"], chat["total"]
                ),
            }
        )
    return found


def _memorizing(step, has_quiz):
    return {
        "kind": "memorizing",
        "title": "It may be memorizing instead of learning",
        "text": "Like a student who learns the answers by heart, it does well on practice, but its mistakes "
        "on {} are getting worse. It was best around step {:,}.".format(
            "the quiz" if has_quiz else "other examples", step
        ),
        "next": "Train on more examples, or stop around step {:,}.".format(step),
    }


GENTLE = ("progress", "slipping", "mixup", "hardest")  # worth knowing, but nothing is broken


def find_insights(history, quiz, chat=None, metrics=None, rate=None):
    """Returns a short list of findings, most important first.

    Each has a title, the evidence as "text", and one thing to try as "next" (or None).
    `chat` is what Chat.snapshot() returns, and `metrics` the other numbers by name.
    """
    metrics = metrics or {}
    found = [_recovered(history, rate), _broken_metric(metrics)]
    best_step = memorizing_since(history, quiz, held_back_losses(metrics))
    if best_step is not None:
        found.append(_memorizing(best_step, bool(quiz.rounds)))
    found += [_swinging(history, rate), _slow(history, rate)]
    if quiz.rounds:
        mistakes = [(a, g) for a, g in zip(quiz.answers, quiz.latest) if a != g]
        collapse = _collapse(history, quiz, rate)
        found += [_unanswered(quiz, rate), collapse]
        if not collapse:  # then every other pattern is only a side effect
            found += [_progress(quiz), _mixup(mistakes), _hardest(quiz.answers, mistakes)]
    found += _chat_findings(chat, rate)
    found = [dict({"next": None}, **f) for f in found if f]
    return sorted(found, key=lambda f: f["kind"] in GENTLE)  # warnings first


# ---- For the page ----

MOST_LABELS = 12  # a bigger table is too wide to read


def find_mixups(quiz):
    """The answers that get mixed up most, and a table of every answer against every guess."""
    mistakes = [(a, g) for a, g in zip(quiz.answers, quiz.latest) if a != g]
    pairs = [[one, other, count] for (one, other), count in _pairs(mistakes).most_common(5)]
    labels = sorted(set(quiz.answers) | set(quiz.latest), key=lambda a: (not a.isdecimal(), len(a) if a.isdecimal() else 0, a))
    if len(labels) > MOST_LABELS or len(labels) < 2 or max(map(len, labels)) > 30:
        return {"pairs": [[_short(a), _short(b), n] for a, b, n in pairs], "labels": None, "table": None}
    counts = Counter(zip(quiz.answers, quiz.latest))
    return {"pairs": pairs, "labels": labels, "table": [[counts[a, g] for g in labels] for a in labels]}


def _turns(rounds, is_right, count):
    """The rounds where many answers became right, or many slipped back."""
    enough, turns = max(2, count / 10), []
    for before, after in zip(rounds, rounds[1:]):
        was, now = is_right(before), is_right(after)
        gained = sum(b and not a for a, b in zip(was, now))
        lost = sum(a and not b for a, b in zip(was, now))
        turns.append((after["step"], gained, lost))
    found = []
    best = max(turns, key=lambda t: t[1] - t[2], default=None)
    worst = max(turns, key=lambda t: t[2] - t[1], default=None)
    if best and best[1] - best[2] >= enough:
        found.append({"step": best[0], "kind": "good", "text": "{:,} answers turned right".format(best[1])})
    if worst and worst[2] - worst[1] >= enough:
        found.append({"step": worst[0], "kind": "bad", "text": "{:,} answers slipped back".format(worst[2])})
    return found


def find_moments(history, quiz, chat=None, memorizing=None):
    """Moments worth jumping to, for the sliders of the quiz and of the chat."""
    moments = {"quiz": [], "chat": []}
    if quiz.rounds:
        answers = [e["answer"] for e in quiz.examples]
        moments["quiz"] = _turns(
            quiz.rounds, lambda r: [g == a for g, a in zip(r["guesses"], answers)], len(answers)
        )
    if chat and chat["rounds"] and all(r["passed"] is not None for r in chat["rounds"]):
        moments["chat"] = _turns(chat["rounds"], lambda r: r["passed"], len(chat["questions"]))
    if memorizing is not None:
        moments["quiz"].append({"step": memorizing, "kind": "bad", "text": "memorizing may start here"})
    if history.first_break is not None:
        for name in moments:
            moments[name].append({"step": history.first_break, "kind": "bad", "text": "the loss broke"})
    return {name: sorted(found, key=lambda m: m["step"]) for name, found in moments.items()}
