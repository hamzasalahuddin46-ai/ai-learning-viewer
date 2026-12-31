# Progress

Work is done in four passes, so it can stop and carry on at any time.

**To carry on:** read this file, run `git status` and `git diff`, take the next unticked item,
tick it here when its tests pass, and run `python -m pytest` before stopping.

**Rules for every pass**
- Two lines to set up. Works offline. Nothing required beyond Python 3.9.
- Every message says what happened, the evidence, and one thing to try.
- `watch`, `watch_trainer`, `log`, `quiz`, `chat`, `save_page`, `finish`, `wait` and both demos keep working.
- Nothing goes on `main` until Mac, Windows and Linux pass. A cancelled check is not a pass.
- Look at the page in a real browser after changing it. The Python tests can't see it.

**Starting point (31 December 2026, `e902aa1`):** 134 tests passed.
**After pass 1:** all tests pass on Python 3.9 and 3.13. New ones are in `tests/test_hardening.py`.
**After passes 2 to 4:** new tests are in `tests/test_advice.py` and `tests/test_other_toolkits.py`.

## Top 10 improvements, best value first

| | Improvement | Impact | Effort | Pass |
|---|---|---|---|---|
| 1 | Keep passwords, keys and private folders out of saved runs and shared pages | High | Low | 1 |
| 2 | One damaged saved run, or one huge number, must not break the page | High | Low | 1 |
| 3 | Every warning gives its evidence and one next step | High | Medium | 2 |
| 4 | Say exactly when the loss broke, even if it recovers later | High | Low | 2 |
| 5 | Spot a learning rate that is too high, or a model that gives one answer to everything | High | Medium | 2 |
| 6 | Spot a chatbot that repeats itself, says nothing, or hasn't changed | High | Low | 2 |
| 7 | Mark turning points and warnings on the time slider, with keyboard controls | High | Medium | 3 |
| 8 | Show how much better or worse each earlier run was | Medium | Low | 3 |
| 9 | Copy-and-paste patterns for PyTorch, Lightning and Keras | Medium | Medium | 4 |
| 10 | Point out common mistakes, such as forgetting `model.eval()` | Medium | Medium | 4 |

## Pass 1: Reliability and security

- [x] Hide passwords, keys, logins in addresses, and full folder paths in settings (`privacy.py`)
- [x] Shared pages cannot contact the internet; the live page only loads its own files
- [x] Huge numbers no longer break the page
- [x] Damaged, giant or odd files in `learning_runs/` are cleaned or skipped
- [x] One failed save no longer stops later saves, and an old save can't replace the final one
- [x] Browser problems no longer print errors into the training output
- [x] Limits on long names, long answers and the number of extra metrics
- [x] `close()` saves the run and can be called twice; `save_page()` creates missing folders
- [x] Checked and already fine: port fallback, `Ctrl+C`, logging from several threads, and speed
      (about 0.01 ms per `log()`, with the page open)
- [x] Tests in `tests/test_hardening.py`

## Pass 2: Plain-English advice (`explain.py`, `insights.py`, `quiz.py`, `chat.py`)

- [x] One shape for every warning: headline, evidence, next step
- [x] NaN and infinity: exact step, likely cause, next step; keep the note after it recovers, and cover metrics too
- [x] Learning rate too high (swings, blowing up) and too low (barely moving)
- [x] Plateau after real progress, told apart from normal slowing down
- [x] One answer for everything (collapse), and the top mix-ups
- [x] Chatbot loops, empty answers, and answers that haven't changed
- [x] Turning points: when each answer became right, or slipped back
- [x] Measure false alarms on many healthy made-up runs, not only on broken ones

## Pass 3: The page and shared replays

- [x] Status banner shows the next step
- [x] Markers on the time slider for turning points and warnings
- [x] Keyboard: left and right arrows to step, space to play or pause
- [x] Mix-ups in plain words, with the full table in Advanced
- [x] Before and now for the chatbot at any step (already there)
- [x] Compare runs: best run highlighted, exact differences, changed settings
- [x] Check light, dark, phone, and keyboard-only use in a browser

## Pass 4: Other toolkits, guide and full test run

- [x] Harden `watch_trainer`: evaluation steps, uneven logging, several devices
- [x] Optional helpers or patterns for PyTorch, Lightning and Keras, loaded only when used
      (README examples, run by `tests/test_other_toolkits.py` when Lightning or Keras is installed)
- [x] Friendly notes for common mistakes: wrong quiz lengths, forgetting `model.eval()`, odd metric types
- [x] README: new warnings, what is hidden from shared pages, new patterns
- [x] Full run on Mac, Windows and Linux (`70328ff`, all three passed)

## Known limits

- Forgetting `model.eval()` is only noticed when the quiz also runs without `torch.no_grad()`.
- Training on two devices was tried by hand on one computer, not on real graphics cards.
- GitHub's checks skip the Lightning and Keras tests, because those toolkits aren't installed there.
