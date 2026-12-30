# Step 3: Explanations Implementation Plan

**Goal:** The page explains what is going on: mix-ups, hard answers, being stuck, and memorising instead of learning.
**Architecture:** `insights.py` reads the loss history and quiz, and returns short plain-word findings. The page lists them in a "What's going on" card. Memorising also changes the headline.
**Spec:** `docs/superpowers/specs/2026-12-30-learning-viewer-design.md`

**Decisions**
- Memorising means: practice loss keeps falling while the quiz gets worse. `quiz(..., loss=...)` is optional and gives the earliest warning; without it, a clear drop in the quiz score is used.
- Say "may be". This is a strong hint, not proof.
- `--memorize` runs the demo on only 300 pictures, so the warning can be seen for real.

## Review Focus
- A healthy run must not trigger the memorising warning (checked on several real runs).
- Bigger quizzes: findings use every example, not just the 100 shown.
- Free-text answers, where every answer is unique: no silly mix-ups.
- The headline and the card must never contradict each other.

## Tasks
- [x] `quiz.py`: keep `loss` per round; full latest guesses and answers
- [x] `insights.py`: `memorizing_since(history, rounds, total) -> int | None`, `find_insights(history, quiz) -> list`
- [x] `explain.py`: "stuck" and "memorizing" moods
- [x] Page card, demo flag, README; check on real runs, in a browser, and on all three systems
