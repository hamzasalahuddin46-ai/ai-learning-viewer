"""Saves a small summary of each run, so later runs can be compared with it."""

import json
import os
import time
import uuid
from pathlib import Path

FOLDER = "learning_runs"
MOST_SHOWN = 50
SILENT_FOR = 60  # seconds without a save before a run counts as stopped
NEEDED = {"id": str, "name": str, "started": (int, float), "state": str, "points": list}


def new_id():
    return time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]


class RunStore:
    def __init__(self, folder):
        # Fixed now, in case the training code changes folder later.
        self.folder = Path(folder).absolute()
        self._gave_up = False
        self._read = {}  # files already read, so they are only read once

    def save(self, summary):
        """Saving must never stop someone's training, so problems are only noted."""
        if self._gave_up:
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
        except OSError as problem:
            self._gave_up = True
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
                self._read[path] = (changed, json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return None
        run = self._read[path][1]
        if not isinstance(run, dict):
            return None
        if not all(isinstance(run.get(key), kind) for key, kind in NEEDED.items()):
            return None
        if run["state"] == "training" and time.time() - changed > SILENT_FOR:
            return dict(run, state="ended")
        return run
