import json
import os
import time

from learning_viewer.runs import RunStore


def summary(id="20260101-000000-aaaa", **changes):
    return dict({"id": id, "name": "Test", "started": 1.0, "state": "finished", "points": [[1, 2.0]]}, **changes)


def test_saves_and_finds_other_runs(tmp_path):
    store = RunStore(tmp_path / "runs")
    store.save(summary())
    store.save(summary("20260102-000000-bbbb"))
    assert [r["id"] for r in store.others("20260102-000000-bbbb")] == ["20260101-000000-aaaa"]


def test_newest_first(tmp_path):
    store = RunStore(tmp_path)
    for day in (1, 3, 2):
        store.save(summary("2026010{}-000000-aaaa".format(day), started=day))
    assert [r["started"] for r in store.others("x")] == [3, 2, 1]


def test_no_folder_means_no_runs(tmp_path):
    assert RunStore(tmp_path / "missing").others("x") == []


def test_damaged_files_are_skipped(tmp_path):
    store = RunStore(tmp_path)
    store.save(summary())
    (tmp_path / "broken.json").write_text("{oops")
    (tmp_path / "list.json").write_text("[1]")
    (tmp_path / "other.json").write_text(json.dumps({"hello": 1}))
    assert len(store.others("x")) == 1


def test_saved_runs_stay_out_of_git(tmp_path):
    RunStore(tmp_path / "runs").save(summary())
    assert (tmp_path / "runs" / ".gitignore").read_text() == "*\n"


def test_a_run_that_was_killed_is_not_still_training(tmp_path):
    store = RunStore(tmp_path)
    store.save(summary(state="training"))
    assert store.others("x")[0]["state"] == "training"
    old = time.time() - 600
    os.utime(str(tmp_path / "20260101-000000-aaaa.json"), (old, old))
    assert RunStore(tmp_path).others("x")[0]["state"] == "ended"


def test_a_folder_that_cannot_be_written_does_not_stop_training(tmp_path, capsys):
    blocker = tmp_path / "file"
    blocker.write_text("in the way")
    store = RunStore(blocker)
    store.save(summary())
    store.save(summary())
    assert capsys.readouterr().out.count("could not be saved") == 1
