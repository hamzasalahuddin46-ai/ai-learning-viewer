"""Watch your AI model learn, live, in plain words."""

from .trainer import watch_trainer
from .viewer import Viewer, watch

__all__ = ["Viewer", "watch", "watch_trainer"]
