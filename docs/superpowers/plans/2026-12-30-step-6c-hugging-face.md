# Step 6c: Hugging Face Setup Implementation Plan

**Goal:** One line, `watch_trainer(trainer)`, fills the whole page for anyone training with Hugging Face's `Trainer`.
**Architecture:** `trainer.py` opens a viewer and adds a small helper (a "callback") that the `Trainer` calls as it works. Transformers is only loaded when this is used, so the viewer still needs nothing but Python.
**Spec:** `docs/superpowers/specs/2026-12-30-chatbot-design.md`

**Decisions**
- `watch_trainer(trainer, questions=None, check=None, ask_every=None, name=None, **options)` returns the viewer. Only `trainer` is needed.
- The `Trainer` normally reports its loss every 500 steps, which would leave short runs blank. So the loss is read from each step directly, without changing the person's own logging settings.
- With `questions`, it answers before training, about 10 times during it, and at the end.
- A question that fails must never stop someone's training: say so once, and carry on.
- Training on several devices: only the main one shows a page, and questions are left out, because asking on one device could freeze the others.

## Review Focus
- Gradient accumulation: several small batches count as one step, with the right loss.
- Asking questions changes nothing about the training itself.
- Models that can't answer questions give a clear message before training starts.
- Calling `train()` twice.

## Tasks
- [x] `trainer.py`, tests against the real toolkit, old and new versions
- [x] Three-system check runs those tests for real, not skipped
- [x] README; try it with the real small chatbot and in the browser
