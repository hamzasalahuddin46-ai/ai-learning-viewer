"""Remembers how the model answers the same questions as it learns."""

import math

from .history import is_usable, read_number
from .picture import to_png

SHOWN = 100  # examples on the page; bigger quizzes are still scored in full
MOST_ROUNDS = 60
LONGEST = 300  # letters kept from each answer
NO_ANSWER = "?"  # shown when the model's scores are broken


def _to_list(values):
    return values.tolist() if hasattr(values, "tolist") else list(values)


def _label(value, names):
    """The words to show for one answer."""
    if hasattr(value, "tolist"):
        value = value.tolist()
    if isinstance(value, float):
        if math.isnan(value):
            return NO_ANSWER
        if not value.is_integer():
            raise TypeError(
                "each guess should be the chosen answer, or a list of scores with one for "
                "each possible answer, but got {}".format(value)
            )
        value = int(value)
    if names is not None and isinstance(value, int) and 0 <= value < len(names):
        value = names[value]
    return str(value)


def _choice(guess, names):
    """Turns a list of scores into the answer with the highest score."""
    if hasattr(guess, "tolist"):
        guess = guess.tolist()
    if isinstance(guess, (list, tuple)):
        if len(guess) == 1:
            guess = guess[0]
        elif any(math.isnan(score) for score in guess):
            return NO_ANSWER
        else:
            guess = max(range(len(guess)), key=guess.__getitem__)
    return _label(guess, names)


def _shown(guess, answer):
    """A guess short enough for the page, which still looks wrong if it was wrong."""
    if len(guess) <= LONGEST:
        return guess
    short = guess[:LONGEST] + "…"
    if guess != answer and answer[:LONGEST] == guess[:LONGEST]:
        short += " (ends differently)"
    return short


class Quiz:
    def __init__(self):
        self.examples = []  # what the page shows: picture or words, and the answer
        self.rounds = []  # each quiz: step, how many right, and the guesses
        self.total = 0
        self.answers = None  # every example, not only the ones shown
        self.latest = None  # the newest guesses, for every example
        self.taken = 0
        self.best = None  # the step and score of the best quiz
        self._keep_every = 1
        self._memory = []  # for each example, what its story needs

    def add(self, step, guesses, answers, inputs=None, names=None, loss=None):
        loss = None if loss is None else read_number(loss, "loss")
        if loss is not None and not is_usable(loss):
            loss = None
        answers = [_label(a, names) for a in _to_list(answers)]
        guesses = [_choice(g, names) for g in _to_list(guesses)]
        if not answers:
            raise ValueError("a quiz needs at least one example")
        if len(guesses) != len(answers):
            raise ValueError(
                "a quiz needs one guess for each answer, but got {} guesses and {} answers".format(
                    len(guesses), len(answers)
                )
            )
        if self.answers is None:
            self._begin(answers, inputs)
        elif answers != self.answers:
            raise ValueError(
                "every quiz must use the same examples in the same order, so the page can "
                "show how each answer changes. Pick them once, before training starts."
            )

        self.latest = guesses
        for memory, guess, answer in zip(self._memory, guesses, answers):
            self._remember(memory, step, _shown(guess, answer), guess == answer)

        # Keep the page small: after many quizzes, only keep some of the older ones.
        if self.rounds and (self.taken - 1) % self._keep_every:
            self.rounds.pop()
        self.rounds.append(
            {
                "step": step,
                "loss": loss,
                "right": sum(g == a for g, a in zip(guesses, answers)),
                "guesses": [_shown(g, a) for g, a in zip(guesses[:SHOWN], answers)],
            }
        )
        right = self.rounds[-1]["right"]
        if self.best is None or right > self.best[1]:
            self.best = (step, right)
        self.taken += 1
        if len(self.rounds) > MOST_ROUNDS:
            self.rounds = self.rounds[::2]
            self._keep_every *= 2

    def _begin(self, answers, inputs):
        shown = min(len(answers), SHOWN)
        if inputs is not None and len(inputs) < shown:
            raise ValueError(
                "a quiz needs one input for each answer, but got {} inputs and {} answers".format(
                    len(inputs), len(answers)
                )
            )
        inputs = [None] * shown if inputs is None else [inputs[i] for i in range(shown)]
        self.examples = [
            {"answer": _shown(answer, answer), "picture": picture, "words": self._words(value)}
            for answer, picture, value in zip(answers, to_png(inputs), inputs)
        ]
        self._memory = [{} for _ in range(shown)]
        self.answers = answers
        self.total = len(answers)

    @staticmethod
    def _words(value):
        return value[:300] if isinstance(value, str) else None

    @staticmethod
    def _remember(memory, step, guess, right):
        if not memory:
            memory.update(first=guess, tries=0, was_right=False, was_wrong=False, slipped=False)
            memory.update(same=True, right_since=None)
        memory["tries"] += 1
        memory["same"] = memory["same"] and guess == memory["first"]
        memory["now"] = guess
        if right:
            if memory["right_since"] is None:
                memory["right_since"] = step
            memory["was_right"] = True
        else:
            if memory["was_right"]:
                memory["slipped"] = True
            memory["right_since"] = None
            memory["was_wrong"] = True

    def stories(self):
        """One plain sentence or two about each example."""
        return [self._story(memory) for memory in self._memory]

    @staticmethod
    def _story(m):
        right = m["right_since"] is not None
        unclear = m["now"] == NO_ANSWER
        since = "has been right since step {:,}.".format(m["right_since"]) if right else ""
        if m["tries"] == 1:
            if right:
                return "It got this right on its first try."
            return "It has no clear answer yet." if unclear else "Its first guess is {}.".format(m["now"])
        if right and not m["was_wrong"]:
            return "It has been right every time."
        if right and m["slipped"]:
            return "It went back and forth, but " + since
        if right:
            first = m["first"]
            began = "had no clear answer" if first == NO_ANSWER else "said {}".format(first)
            return "At first it {}. It {}".format(began, since)
        now = "it has no clear answer" if unclear else "it says {}".format(m["now"])
        if m["was_right"]:
            return "It used to get this right, but now {}.".format(now)
        if m["same"] and not unclear:
            return "It has said {} every time.".format(m["now"])
        return "It has not got this right yet. " + (
            "It has no clear answer." if unclear else "It now says {}.".format(m["now"])
        )
