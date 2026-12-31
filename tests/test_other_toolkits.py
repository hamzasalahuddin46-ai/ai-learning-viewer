"""Runs the README's Lightning and Keras examples with the real toolkits, where they are installed."""

import os
import re
from pathlib import Path

import pytest

import learning_viewer

README = (Path(__file__).parent.parent / "README.md").read_text(encoding="utf-8")


def example(word):
    """The README's code block that mentions this word."""
    found = [block for block in re.findall(r"```python\n(.*?)```", README, re.S) if word in block]
    assert len(found) == 1
    return found[0]


@pytest.fixture
def opened(monkeypatch):
    viewers = []

    def watch(*args, **options):
        viewers.append(real(*args, port=0, open_browser=False, save=False, **options))
        return viewers[-1]

    real = learning_viewer.watch
    monkeypatch.setattr(learning_viewer, "watch", watch)
    yield viewers
    for viewer in viewers:
        viewer.close()


def test_lightning(opened, tmp_path):
    lightning = pytest.importorskip("lightning")
    import torch

    class Tiny(lightning.LightningModule):
        def __init__(self):
            super().__init__()
            self.layer = torch.nn.Linear(2, 1)

        def training_step(self, batch, _):
            return self.layer(batch).pow(2).mean()

        def configure_optimizers(self):
            return torch.optim.SGD(self.parameters(), lr=0.1)

    settings = dict(max_epochs=2, accelerator="cpu", logger=False, enable_checkpointing=False,
                    enable_progress_bar=False, default_root_dir=tmp_path)
    exec(example("lightning").replace("trainer = Trainer(", "trainer = Trainer(**settings, "),
         {"settings": settings, "model": Tiny(), "data": torch.utils.data.DataLoader(torch.ones(20, 2), 2)})
    d = opened[0]._snapshot()
    assert (d["steps"], d["state"]) == (20, "finished")
    assert d["points"][-1][1] < d["points"][0][1]


def test_keras(opened, monkeypatch):
    monkeypatch.setitem(os.environ, "KERAS_BACKEND", "torch")
    keras = pytest.importorskip("keras")
    import numpy

    model = keras.Sequential([keras.Input((2,)), keras.layers.Dense(1)])
    model.compile(optimizer="sgd", loss="mse", metrics=["mae"])
    exec(example("keras"), {"model": model, "inputs": numpy.ones((64, 2)), "answers": numpy.zeros((64, 1))})
    d = opened[0]._snapshot()
    assert (d["steps"], d["state"]) == (10, "finished")
    assert "mae" in d["metrics"]
