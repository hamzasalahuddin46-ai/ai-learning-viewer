"""Checks the chatbot demo's practice answers, without needing PyTorch."""

import ast
import re
from pathlib import Path

EXAMPLES = Path(__file__).parent.parent / "examples"
LESSONS = [line.split("|") for line in (EXAMPLES / "pirate_answers.txt").read_text(encoding="utf-8").splitlines()]


def from_demo(name):
    """Reads one value from the demo without running it."""
    for node in ast.parse((EXAMPLES / "pirate_chatbot.py").read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and node.targets[0].id == name:
            return node.value


PIRATE_WORDS = re.compile(ast.literal_eval(from_demo("PIRATE_WORDS").args[0]), re.IGNORECASE)


def test_every_line_is_one_question_and_one_answer():
    assert all(len(lesson) == 2 and all(lesson) for lesson in LESSONS)
    questions = [question for question, _ in LESSONS]
    assert len(set(questions)) == len(questions) >= 50


def test_every_practice_answer_sounds_like_a_pirate():
    assert [answer for _, answer in LESSONS if not PIRATE_WORDS.search(answer)] == []


def test_ordinary_words_do_not_count_as_pirate_talk():
    assert not PIRATE_WORDS.search("Carry the barren year, yes, and stay eyed.")


def test_the_questions_on_the_page_are_never_practised():
    asked = ast.literal_eval(from_demo("QUESTIONS"))
    practised = " ".join(" ".join(lesson) for lesson in LESSONS).lower()
    assert not set(asked) & {question for question, _ in LESSONS}
    for word in ("moon", "rice", "cat", "happy", "robot"):
        assert any(word in question.lower() for question in asked)
        assert not re.search(r"\b{}\b".format(word), practised), word
