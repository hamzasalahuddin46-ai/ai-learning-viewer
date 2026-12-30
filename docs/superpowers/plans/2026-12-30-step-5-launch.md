# Step 5: Launch Implementation Plan

**Goal:** Someone landing on the project sees it move, installs it in one line, and can share a finished run as one file.
**Architecture:** `replay.py` packs the page, its styles and scripts, and one run's data into a single HTML file. The page reads that data instead of asking the training program.
**Spec:** `docs/superpowers/specs/2026-12-30-learning-viewer-design.md`

**Decisions**
- Two ways to save: a "Save to share" link on the page, and `viewer.save_page("run.html")`.
- A shared file holds this run only: earlier runs on the same computer stay private.
- A play button replays the quiz; the loss graph marks the matching moment.
- Publishing to PyPI needs the owner's account, so the release workflow is prepared and installing works straight from GitHub meanwhile.

## Review Focus
- Names or examples containing `</script>` cannot break or run code in the shared file.
- The shared file works with no internet and no training program.
- Saving during training shows that moment, and does not claim the program crashed.

## Tasks
- [x] `replay.py`, `Viewer.save_page(path)`, `/replay`; tests
- [x] Page: saved mode, play button, graph marker
- [x] README animation, install line, package details, release workflow
- [x] Install from a built package in a clean place; browser check; three systems
