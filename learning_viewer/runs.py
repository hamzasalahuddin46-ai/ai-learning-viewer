"""Saves a small summary of each run, so later runs can be compared with it."""

import json
import os
import time
import uuid
from pathlib import Path

from .privacy import tidy_name, tidy_settings

FOLDER = "learning_runs"
MOST_SHOWN = 50
SILENT_FOR = 60  # seconds without a save before a run counts as stopped
BIGGEST_FILE = 2_000_000  # bytes; real ones are about a hundred times smaller
STATES = ("training", "finished", "ended")
TRIES = 3  # failed saves in a row before giving up


def new_id():
    return time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and -1e300 < value < 1e300


def _are_points(values):
    return isinstance(values, list) and all(
        isinstance(p, list) and len(p) == 2 and _is_number(p[0]) and _is_number(p[1]) for p in values
    )


def _clean(run):
    """Returns only what the page expects from a saved run, or None if it is damaged.

    Files can be edited, cut short or written by another version. One bad file
    must not spoil the comparison with all the others.
    """
    if not isinstance(run, dict) or run.get("state") not in STATES:
        return None
    if not isinstance(run.get("id"), str) or not isinstance(run.get("name"), str):
        return None
    if not _is_number(run.get("started")) or not _are_points(run.get("points")):
        return None

    def number(name, otherwise):
        return run[name] if _is_number(run.get(name)) else otherwise

    quiz = run.get("quiz")
    counts = ("total", "right", "best", "best_step")
    if not (
        isinstance(quiz, dict)
        and all(_is_number(quiz.get(name)) for name in counts)
        and _are_points(quiz.get("losses"))
    ):
        quiz = None
    settings = run.get("settings")
    return {
        "id": run["id"],
        "name": tidy_name(run["name"]),
        "state": run["state"],
        "started": run["started"],
        "seconds": number("seconds", 0),
        "settings": tidy_settings(settings if isinstance(settings, dict) else {}),
        "steps": int(number("steps", 0)),
        "points": run["points"],
        "final_loss": number("final_loss", None),
        "lowest_loss": number("lowest_loss", None),
        "quiz": quiz and {name: quiz[name] for name in counts + ("losses",)},
    }


class RunStore:
    def __init__(self, folder):
        # Fixed now, in case the training code changes folder later.
        self.folder = Path(folder).absolute()
        self._failures = 0  # in a row
        self._read = {}  # files already read, so they are only read once

    def save(self, summary):
        """Saving must never stop someone's training, so problems are only noted."""
        if self._failures == TRIES:
            return
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            ignore = self.folder / ".gitignore"
            if not ignore.exists():
                ignore.write_text("*\n")
            # Write to the side first, so a crash can't leave half a file.
            unfinished = self.folder / (summary["id"] + ".tmp")
            unfinished.write_text(json.dumps(summary), encoding="utf-8")
            os.replace(str(unfinished), str(self.folder / (summary["id"] + ".json")))
            self._failures = 0
        except OSError as problem:
            self._failures += 1
            if self._failures > 1:
                return  # already said so
            print("Note: this run could not be saved for comparing later ({}).".format(problem))

    def others(self, own_id):
        """The most recent saved runs, newest first, without the current one."""
        try:
            paths = sorted(self.folder.glob("*.json"), reverse=True)
        except OSError:
            return []
        runs = []
        for path in paths:
            if path.stem == own_id:
                continue
            run = self._load(path)
            if run:
                runs.append(run)
            if len(runs) == MOST_SHOWN:
                break
        return sorted(runs, key=lambda r: r["started"], reverse=True)

    def _load(self, path):
        try:
            changed = path.stat().st_mtime
            if self._read.get(path, (None,))[0] != changed:
                self._read[path] = (changed, None)  # stays this way if it can't be read
                if path.stat().st_size <= BIGGEST_FILE:
                    self._read[path] = (changed, _clean(json.loads(path.read_text(encoding="utf-8"))))
        except (OSError, ValueError, RecursionError):
            return None
        run = self._read[path][1]
        if run and run["state"] == "training" and time.time() - changed > SILENT_FOR:
            return dict(run, state="ended")
        return run
