"""Looks for patterns worth pointing out, and describes them in plain words."""

from collections import Counter
from math import sqrt

from .quiz import NO_ANSWER

GROUP = 3  # how many quizzes are averaged, so one lucky quiz can't fool us


def _average(values):
    return sum(values) / len(values)


def memorizing_since(history, quiz):
    """Returns the step where the quiz was best, if the model seems to be memorizing.

    The sign to look for: it keeps improving on the examples it practises with,
    while getting worse on the quiz. Returns None if that is not happening.
    """
    rounds = quiz.rounds
    if len(rounds) < 2 * GROUP or not history.points:
        return None

    # Turn every quiz into a "how bad" number, where lower is better.
    has_loss = all(r["loss"] is not None for r in rounds)
    if has_loss:
        bad = [r["loss"] for r in rounds]
    else:
        bad = [1 - r["right"] / quiz.total for r in rounds]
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

    step = rounds[best + GROUP // 2]["step"]
    reach = max(1, history.steps // 20)
    then = [loss for at, loss in history.points if abs(at - step) <= reach]
    now = [loss for at, loss in history.points if at > history.steps - 2 * reach]
    if not then or not now or _average(now) >= _average(then):
        return None
    return step


def _progress(quiz):
    first, last = quiz.rounds[0]["right"], quiz.rounds[-1]["right"]
    if len(quiz.rounds) < 2 or first == last:
        return None
    return {
        "kind": "progress",
        "title": "It knows more than when it started" if last > first else "It knows less than when it started",
        "text": "Its score went from {:,} to {:,} out of {:,}.".format(first, last, quiz.total),
    }


def _mixup(mistakes):
    pairs = Counter(tuple(sorted(m)) for m in mistakes if NO_ANSWER not in m)
    if not pairs:
        return None
    (one, other), count = pairs.most_common(1)[0]
    if count < 2 or count < 0.2 * len(mistakes):
        return None
    return {
        "kind": "mixup",
        "title": "It mixes up {} and {}".format(one, other),
        "text": "That is {:,} of its {:,} mistakes in the latest quiz.".format(count, len(mistakes)),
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
    }


def find_insights(history, quiz):
    """Returns a short list of findings, most important first."""
    if not quiz.rounds:
        return []
    found = []
    best_step = memorizing_since(history, quiz)
    if best_step is not None:
        found.append(
            {
                "kind": "memorizing",
                "title": "It may be memorizing instead of learning",
                "text": "Like a student who learns the answers by heart, it does well on practice, "
                "but its mistakes on the quiz are getting worse. The quiz was best around step {:,}. Training on more "
                "examples, or stopping sooner, usually helps.".format(best_step),
            }
        )
    mistakes = [(a, g) for a, g in zip(quiz.answers, quiz.latest) if a != g]
    found += [_progress(quiz), _mixup(mistakes), _hardest(quiz.answers, mistakes)]
    return [f for f in found if f]
