# Step 6a: Chat View Implementation Plan

**Goal:** `viewer.chat(questions, answers, check=None)` shows how a chatbot's answers to the same questions change as it trains.
**Architecture:** `chat.py` remembers the questions and each round of answers. The page gets a chat card; the slider and play button move into `player.js`, shared with the quiz.
**Spec:** `docs/superpowers/specs/2026-12-30-chatbot-design.md`

**Decisions**
- `check(question, answer)` returns true or false. Without it, the page only counts how many answers changed and never calls them better.
- At most 20 questions shown, 1,000 characters per answer, 60 rounds. The first round is always kept.
- The page reloads when a different run appears at the same address, so old questions never mix with new answers.

## Review Focus
- Answers containing HTML are shown as text, live and in a shared file.
- Empty answers say so. Very long answers do not break the layout.
- Questions that change between rounds give a clear error.
- Chat without any loss still works, as does chat and a quiz together.
- A check that crashes leaves the earlier rounds untouched.

## Tasks
- [x] `chat.py`, `Viewer.chat`, explanations; tests
- [x] `player.js`, `chat.js`, chat card, styles
- [x] README; browser check on computer and phone sizes, including a shared file
