# Step 2: Answers Implementation Plan

**Goal:** See which examples the model gets right and wrong, and how each answer changes.
**Architecture:** The training code gives the model the same quiz every so often. `Quiz` keeps each round's answers; the page shows every example, a slider through time, and one example's story.
**Spec:** `docs/superpowers/specs/2026-12-30-learning-viewer-design.md`

**Decision:** a separate `Viewer.quiz(...)`, not extra arguments to `log(...)`. Training batches are different every step, so only repeated questions can show an answer changing.

## Review Focus
- Different examples passed the second time (a shuffled loader): clear error, not a false story.
- Scores that are NaN, or single-number outputs: never shown as a confident answer.
- Colour, channel-last, normalised and large pictures: all drawn, quickly.
- Hundreds of quizzes: page stays small, and stories stay true.
- Quizzes without any loss: the page does not say "waiting".

## Tasks
- [x] `picture.py`: `to_png(pictures) -> list[str | None]` (data URIs), standard library only
- [x] `quiz.py`: `Quiz.add(step, guesses, answers, inputs=None, names=None)`, `.rounds`, `.examples`, `.stories()`
- [x] `viewer.py`: `Viewer.quiz(guesses, answers, inputs=None, names=None)`; `/examples` address
- [x] `page.html`: score, slider, all/right/wrong, one example's story
- [x] Demo and README; check in a browser and on all three systems
