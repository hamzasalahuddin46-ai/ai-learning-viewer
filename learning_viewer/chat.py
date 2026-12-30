"""Remembers how a chatbot answers the same questions as it learns."""

import threading

SHOWN = 20  # questions on the page; the counts still cover all of them
LONGEST = 1000  # letters kept from each answer
MOST_ROUNDS = 60


def _texts(values, what):
    if isinstance(values, str):
        raise TypeError("{} should be a list, even if there is only one".format(what))
    values = list(values)
    for value in values:
        if not isinstance(value, str):
            raise TypeError(
                "{} should be text, but one of them is {}. If your model gives you numbers, "
                "decode them first.".format(what, type(value).__name__)
            )
    return values


def _short(text):
    return text if len(text) <= LONGEST else text[:LONGEST] + "…"


class Chat:
    def __init__(self):
        self.questions = []  # what the page shows
        self.rounds = []
        self.total = 0
        self.taken = 0
        self._asked = None  # every question, not only the ones shown
        self._first = None  # the very first answers
        self._keep_every = 1
        self._lock = threading.Lock()

    def add(self, step, questions, answers, check=None):
        questions, answers = _texts(questions, "questions"), _texts(answers, "answers")
        if not questions:
            raise ValueError("a chat needs at least one question")
        if len(questions) != len(answers):
            raise ValueError(
                "a chat needs one answer for each question, but got {} questions and "
                "{} answers".format(len(questions), len(answers))
            )
        if self._asked is not None and questions != self._asked:
            raise ValueError(
                "every chat must use the same questions in the same order, so the page can "
                "show how each answer changes. Pick them once, before training starts."
            )
        passed = None
        if check is not None:
            # Not under the lock: a check can be slow, and the page must keep working.
            passed = [bool(check(q, a)) for q, a in zip(questions, answers)]
        with self._lock:
            self._keep(step, questions, answers, passed)

    def _keep(self, step, questions, answers, passed):
        if self._asked is None:
            self._asked, self._first = questions, answers
            self.questions = [_short(q) for q in questions[:SHOWN]]
            self.total = len(questions)

        # Keep the page small: after many rounds, only keep some of the older ones.
        if self.rounds and (self.taken - 1) % self._keep_every:
            self.rounds.pop()
        self.rounds.append(
            {
                "step": step,
                "answers": [_short(a) for a in answers[:SHOWN]],
                "passed": passed and passed[:SHOWN],
                "right": None if passed is None else sum(passed),
                "changed": sum(a != b for a, b in zip(answers, self._first)),
            }
        )
        self.taken += 1
        if len(self.rounds) > MOST_ROUNDS:
            self.rounds = self.rounds[::2]
            self._keep_every *= 2

    def snapshot(self):
        with self._lock:
            if not self.rounds:
                return None
            return {"questions": self.questions, "total": self.total, "rounds": list(self.rounds)}
