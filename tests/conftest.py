import pytest


@pytest.fixture(autouse=True)
def own_folder(tmp_path, monkeypatch):
    """Runs every test in an empty folder, so saved runs never pile up."""
    monkeypatch.chdir(tmp_path)
