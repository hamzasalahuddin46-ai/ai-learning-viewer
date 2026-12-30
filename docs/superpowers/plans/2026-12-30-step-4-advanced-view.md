# Step 4: Advanced View Implementation Plan

**Goal:** An Advanced button that adds detailed metrics, settings, practice against quiz, and comparison with earlier runs. The simple view stays as it is.
**Architecture:** `summary.py` condenses a run. `runs.py` saves summaries as small JSON files in `learning_runs/` and reads earlier ones. The page is split into HTML, CSS and scripts, with one shared chart.
**Spec:** `docs/superpowers/specs/2026-12-30-learning-viewer-design.md`

**Decisions**
- `watch(..., settings={...}, save=True)`; `log(loss, **metrics)`.
- Runs are saved in the folder training was started from. That folder ignores itself in git.
- At most three earlier runs on the graph at once, so colours stay easy to tell apart.
- The loss used for comparing is the average of the last tenth, not one jumpy step.

## Review Focus
- Disk full or read-only folder: training carries on, with one printed note.
- Damaged or foreign files in the folder: skipped.
- Killed programs: shown as stopped, not as still training.
- Metrics logged only now and then: drawn at the right step.
- Quizzes of different sizes: never declared better or worse than each other.

## Tasks
- [x] `history.py` step argument; `summary.py`; `runs.py`; tests
- [x] `viewer.py`: settings, metrics, saving, `/runs`; tests
- [x] Page split, shared chart, advanced view
- [x] Demo `--learning-rate`; README; browser check; three systems
