"""Remembers the loss at every step, without ever growing too big."""

BIGGEST = 1e100  # past this, sums overflow and nothing sensible can be drawn


def read_number(value, name="loss"):
    """Turns a loss or metric into a plain number, whichever toolkit it came from."""
    if hasattr(value, "detach"):
        value = value.detach()  # PyTorch warns if we read a value it is still tracking
    try:
        return float(value)
    except OverflowError:
        return float("inf")
    except (TypeError, ValueError, RuntimeError):
        many = getattr(value, "shape", None) or isinstance(value, (list, tuple))
        raise TypeError(
            "{} should be a single number, but got {}{}".format(
                name, type(value).__name__, ". If it holds several, send their average" if many else ""
            )
        ) from None


def is_usable(number):
    return -BIGGEST < number < BIGGEST  # also False for "not a number"


class History:
    """Keeps at most `max_points` points, however long training runs.

    When the list is full, neighbouring points are averaged together in pairs.
    The graph keeps its shape, and the memory used stays small.
    """

    def __init__(self, max_points=2000):
        self.max_points = max_points
        self.points = []  # each one is [step, loss]
        self.steps = 0
        self.latest = None
        self.broken_at = None  # the step where the loss stopped being a number
        self.first_break = None  # the same, but remembered even if the loss recovers
        self.breaks = 0  # how many steps had no usable number
        self.broke_as = None  # "nan", "infinity" or "huge", for the first break
        self.before_break = None  # the last good number before the first break
        self._per_point = 1  # how many steps are averaged into one point
        self._sum = 0.0
        self._count = 0

    def add(self, loss, step=None):
        loss = read_number(loss)
        self.steps = self.steps + 1 if step is None else step
        if not is_usable(loss):
            self.breaks += 1
            if self.broken_at is None:
                self.broken_at = self.steps
            if self.first_break is None:
                self.first_break = self.steps
                self.before_break = self.latest
                self.broke_as = "nan" if loss != loss else "infinity" if loss - loss != 0 else "huge"
            return

        self.broken_at = None
        self.latest = loss
        self._sum += loss
        self._count += 1
        if self._count == self._per_point:
            self.points.append([self.steps, self._sum / self._count])
            self._sum, self._count = 0.0, 0
            if len(self.points) >= self.max_points:
                self._squeeze()

    def _squeeze(self):
        pairs = zip(self.points[::2], self.points[1::2])
        self.points = [[b[0], (a[1] + b[1]) / 2] for a, b in pairs]
        self._per_point *= 2
