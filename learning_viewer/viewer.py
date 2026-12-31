"""Collects results from the training code and shows them on a web page."""

import atexit
import json
import os
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socketserver import TCPServer

from .chat import Chat
from .explain import explain, find_rate
from .history import History, read_number
from .insights import (
    answers_better,
    find_insights,
    find_mixups,
    find_moments,
    held_back_losses,
    memorizing_since,
)
from .privacy import LONGEST_NAME, cut, tidy_name, tidy_settings
from .quiz import Quiz
from .replay import build_replay
from .runs import FOLDER, RunStore, new_id
from .summary import summarize

PAGE_FILES = {
    "/": ("page.html", "text/html; charset=utf-8"),
    "/page.css": ("page.css", "text/css; charset=utf-8"),
    "/chart.js": ("chart.js", "text/javascript; charset=utf-8"),
    "/player.js": ("player.js", "text/javascript; charset=utf-8"),
    "/chat.js": ("chat.js", "text/javascript; charset=utf-8"),
    "/page.js": ("page.js", "text/javascript; charset=utf-8"),
    "/advanced.js": ("advanced.js", "text/javascript; charset=utf-8"),
}
SAVE_EVERY = 10  # seconds
HOST = "127.0.0.1"  # this computer only: nobody else on the network can connect
PORTS_TO_TRY = 20
MOST_METRICS = 40
# The browser refuses anything that isn't one of our own files.
RULES = (
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src data:; connect-src 'self'; "
    "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    # On Windows this setting would let two programs share one port.
    allow_reuse_address = os.name != "nt"

    def server_bind(self):
        # The usual version also looks up this computer's network name, which we
        # don't need and which can freeze for many seconds on a Mac.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def handle_error(self, request, client_address):
        # Mostly pages that were closed halfway. The usual version prints a long
        # error in the middle of someone's training output.
        pass


def _make_handler(viewer):
    class Handler(BaseHTTPRequestHandler):
        timeout = 30  # seconds before giving up on a silent connection

        def do_GET(self):
            try:
                self._answer()
            except Exception as problem:  # the page asks again in a moment
                viewer._page_problem(problem)
                self._send(500, "text/plain", b"Something went wrong")

        def _answer(self):
            # Stops other websites from reading your results through your browser.
            host = self.headers.get("Host", "").rsplit(":", 1)[0]
            if host not in (HOST, "localhost"):
                self._send(403, "text/plain", b"Forbidden")
            elif self.path in PAGE_FILES:
                name, kind = PAGE_FILES[self.path]
                self._send(200, kind, Path(__file__).with_name(name).read_bytes())
            elif self.path == "/data":
                snapshot = viewer._snapshot()
                self._send(200, "application/json", json.dumps(snapshot).encode("utf-8"))
                viewer._page_has_seen(snapshot["state"])
            elif self.path == "/examples":
                with viewer._lock:
                    examples = json.dumps(viewer._quiz.examples)
                self._send(200, "application/json", examples.encode("utf-8"))
            elif self.path == "/runs":
                runs = viewer._store.others(viewer._id) if viewer._store else []
                self._send(200, "application/json", json.dumps(runs).encode("utf-8"))
            elif self.path == "/replay":
                self._send(200, "text/html; charset=utf-8", viewer._replay().encode("utf-8"), rules=None)
            else:
                self._send(404, "text/plain", b"Not found")

        def _send(self, status, kind, body, rules=RULES):
            try:
                self.send_response(status)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                if rules:  # a shared page brings its own
                    self.send_header("Content-Security-Policy", rules)
                self.end_headers()
                self.wfile.write(body)
            except OSError:
                pass  # the page was closed

        def log_message(self, *args):
            pass  # keep the training output tidy

    return Handler


def _start_server(handler, port):
    if port:
        for candidate in range(port, min(port + PORTS_TO_TRY, 65536)):
            try:
                return _Server((HOST, candidate), handler)
            except OSError:
                continue
    return _Server((HOST, 0), handler)  # let the computer pick a free one


def _open_browser(url):
    has_screen = os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")
    if sys.platform.startswith("linux") and not has_screen:
        return
    threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()


class Viewer:
    """Create one with `watch(...)`, then call `log(...)` as training runs."""

    def __init__(self, name, port, open_browser, settings, save):
        self.name = tidy_name(name)
        self._settings = tidy_settings(settings)
        self._store = RunStore(FOLDER) if save else None
        self._closing = threading.Event()
        self._lock = threading.Lock()
        self._saving = threading.Lock()  # one save at a time, so the newest is always last
        self._told = set()  # notes already printed
        self._final_result_seen = threading.Event()
        self._expect_page = open_browser
        self._begin()

        self._server = _start_server(_make_handler(self), port)
        self.url = "http://{}:{}/".format(HOST, self._server.server_address[1])
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        self._start_saving()
        atexit.register(self._program_is_closing)

        print("Watch your model learn: {}".format(self.url), flush=True)
        if open_browser:
            _open_browser(self.url)

    def _begin(self):
        """Sets everything to the start of a new run."""
        self._id = new_id()
        self._history = History()
        self._metrics = {}
        self._quiz = Quiz()
        self._chat = Chat()
        self._state = "training"
        self._started = time.time()
        self._stopped = None

    def _start_saving(self):
        if self._store:
            threading.Thread(target=self._save_now_and_then, args=(self._id,), daemon=True).start()

    def _restart(self):
        """Begins a new run on the same page. The last one stays saved."""
        self._stop("ended")
        with self._lock:
            self._begin()
            self._final_result_seen.clear()
        self._start_saving()

    def log(self, loss, **metrics):
        """Sends one result to the page. Call this after each training step.

        Add any other numbers you like by name, such as accuracy=0.9.
        They appear in the advanced view.
        """
        metrics = {name: read_number(value, name) for name, value in metrics.items()}
        with self._lock:
            self._history.add(loss)
        self._note(metrics)

    def _note(self, metrics):
        """Adds extra numbers at the current step, for the advanced view."""
        too_many = False
        with self._lock:
            for name, value in metrics.items():
                name = cut(name, LONGEST_NAME)
                if name not in self._metrics:
                    if len(self._metrics) == MOST_METRICS:
                        too_many = True
                        continue
                    self._metrics[name] = History(max_points=400)
                self._metrics[name].add(value, step=self._history.steps)
        if too_many:
            self._tell("The page shows the first {} extra numbers. The rest are left out.".format(MOST_METRICS))

    def _tell(self, note):
        """Prints a note, but only the first time."""
        if note not in self._told:
            self._told.add(note)
            print("Note: " + note, flush=True)

    def _page_problem(self, problem):
        self._tell("the page had a problem ({}). Training carries on.".format(type(problem).__name__))

    def quiz(self, guesses, answers, inputs=None, names=None, loss=None):
        """Shows how the model answers the same examples as it learns.

        Call this every so often, with the same examples in the same order.

        guesses: the model's answer for each example, or its scores for every choice
        answers: the correct answers
        inputs:  the examples themselves, as pictures or text
        names:   words to show instead of numbers, such as ["cat", "dog"]
        loss:    the loss on these examples; helps spot memorizing sooner
        """
        with self._lock:
            # Without any losses to count, number the quizzes instead.
            step = self._history.steps or self._quiz.taken
            self._quiz.add(step, guesses, answers, inputs, names, loss)
        if getattr(guesses, "requires_grad", False) is True:
            self._tell(
                "your quiz runs as if the model were training, which is slower and can change its answers. "
                "Before the quiz call model.eval(), put it inside `with torch.no_grad():`, "
                "and call model.train() after."
            )

    def chat(self, questions, answers, check=None):
        """Shows how a chatbot answers the same questions as it learns.

        Call this every so often, with the same questions in the same order.

        questions: what you asked, as a list of text
        answers:   what the model said to each one, as text
        check:     optional, your own rule for a good answer: a function that gets the
                   question and the answer, and returns True or False
        """
        with self._lock:
            # Without any losses to count, number the rounds instead.
            step = self._history.steps or self._chat.taken
        self._chat.add(step, questions, answers, check)

    def finish(self):
        """Tells the page that training is complete."""
        self._stop("finished")

    def save_page(self, path="my-run.html"):
        """Saves this run as one web page you can send to anyone.

        It includes your quiz examples, chat answers and settings, but none of your other runs.
        """
        path = Path(path).absolute()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self._replay(), encoding="utf-8")
        print("Saved a page you can share: {}".format(path), flush=True)
        return path

    def wait(self):
        """Keeps the page working until you press Ctrl+C."""
        print("Press Ctrl+C here when you are done looking at the page.", flush=True)
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print()

    def close(self):
        """Turns the page off."""
        self._stop("ended")
        atexit.unregister(self._program_is_closing)
        self._closing.set()
        self._server.shutdown()
        self._server.server_close()

    def _stop(self, state):
        with self._lock:
            if self._state != "training":
                return
            self._state = state
            self._stopped = time.time()
        self._save()

    def _save_now_and_then(self, run):
        while not self._closing.wait(SAVE_EVERY) and self._state == "training" and self._id == run:
            self._save()

    def _save(self):
        if self._store and (self._history.steps or self._quiz.rounds or self._chat.rounds):
            with self._saving:
                with self._lock:
                    summary = self._summary()
                self._store.save(summary)

    def _summary(self):
        """The short version of this run, used for comparing it with others."""
        about = {
            "id": self._id,
            "name": self.name,
            "state": self._state,
            "started": self._started,
            "seconds": (self._stopped or time.time()) - self._started,
            "settings": self._settings,
        }
        return dict(about, **summarize(self._history, self._quiz))

    def _program_is_closing(self):
        self._stop("ended")
        if self._expect_page:
            # Give the page a moment to collect the last result.
            self._final_result_seen.wait(timeout=3)

    def _page_has_seen(self, state):
        if state != "training":
            self._final_result_seen.set()
        self._expect_page = True

    def _snapshot(self):
        with self._lock:
            memorizing = memorizing_since(self._history, self._quiz, held_back_losses(self._metrics))
            rate, chat = find_rate(self._settings), self._chat.snapshot()
            better = answers_better(self._history, self._quiz, chat)
            has_quiz, has_chat = bool(self._quiz.rounds), bool(self._chat.rounds)
            return {
                "run": self._summary(),
                "settings": self._settings,
                "metrics": {name: list(h.points) for name, h in self._metrics.items()},
                "name": self.name,
                "state": self._state,
                "steps": self._history.steps,
                "latest": self._history.latest,
                "seconds": (self._stopped or time.time()) - self._started,
                "points": list(self._history.points),
                "explanation": explain(self._history, self._state, has_quiz, memorizing, has_chat, rate, better),
                "insights": find_insights(self._history, self._quiz, chat, self._metrics, rate),
                "moments": find_moments(self._history, self._quiz, chat, memorizing),
                "quiz": self._quiz_snapshot(),
                "chat": chat,
            }

    def _replay(self):
        snapshot = self._snapshot()
        with self._lock:
            examples = list(self._quiz.examples)
        return build_replay(snapshot, examples)

    def _quiz_snapshot(self):
        if not self._quiz.rounds:
            return None
        return {
            "total": self._quiz.total,
            "rounds": list(self._quiz.rounds),
            "stories": self._quiz.stories(),
            "mixups": find_mixups(self._quiz),
        }


def watch(name="My model", port=8765, open_browser=True, settings=None, save=True):
    """Opens a web page that shows how your model is learning.

    settings: what you chose for this run, such as {"learning rate": 0.02}
    save:     keeps a small summary in the learning_runs folder, for comparing runs
    """
    return Viewer(name, port, open_browser, settings, save)
