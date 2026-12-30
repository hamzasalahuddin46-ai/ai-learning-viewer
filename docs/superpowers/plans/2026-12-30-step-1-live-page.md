# Step 1: Live Page Implementation Plan

> **For agentic workers:** execute task-by-task with superpowers:executing-plans.

**Goal:** Double-click a start file and watch the loss of a handwritten-number model fall live.
**Architecture:** `Viewer` records losses; a background thread serves one HTML page and a JSON snapshot, which the page polls.
**Tech Stack:** Python standard library, plain HTML/JS, PyTorch (demo only), pytest.
**Spec:** `docs/superpowers/specs/2026-12-30-learning-viewer-design.md`

## Global Constraints
- Python 3.9+; the add-on has zero dependencies; the server binds to 127.0.0.1.
- Only step 1 of the spec. No answers view, no advanced view.

## Review Focus
- Loss becomes NaN: the page says so and keeps the graph (task 1).
- Very long runs: memory and page size stay bounded (task 1).
- Port already in use: the next one is used (task 2).
- Script ends or crashes: the page keeps its last result and does not claim success (task 2).
- Python missing, too old, or lacking web certificates: clear message or it just works (task 3).

### Task 1: Recording and wording
**Files:** `learning_viewer/history.py`, `learning_viewer/explain.py`, `tests/test_history.py`, `tests/test_explain.py`
**Produces:** `History(max_points=2000)` with `.add(loss)`, `.points`, `.steps`, `.latest`, `.broken_at`; `explain(history, state) -> {"mood", "title", "text"}`
- [x] Failing tests, implementation, passing tests, commit

### Task 2: Viewer and page
**Files:** `learning_viewer/viewer.py`, `learning_viewer/page.html`, `learning_viewer/__init__.py`, `pyproject.toml`, `tests/test_viewer.py`
**Produces:** `watch(name="My model", port=8765, open_browser=True) -> Viewer`; `Viewer.log(loss)`, `.finish()`, `.wait()`, `.url`
- [x] Failing tests, implementation, passing tests, look at the page, commit

### Task 3: Demo and start files
**Files:** `examples/handwritten_numbers.py`, `scripts/start.sh`, `start-mac.command`, `start-linux.sh`, `start-windows.bat`, `.gitattributes`, `.github/workflows/test.yml`, `README.md`
- [x] Demo accepts `--quick` (short run, no browser, exits by itself) so start files can be tested on all three systems
- [x] Run the start file from a clean copy; commit; push; check all three systems
