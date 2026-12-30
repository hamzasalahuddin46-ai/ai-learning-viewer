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

from .explain import explain
from .history import History
from .insights import find_insights, memorizing_since
from .quiz import Quiz

PAGE = Path(__file__).with_name("page.html")
HOST = "127.0.0.1"  # this computer only: nobody else on the network can connect
PORTS_TO_TRY = 20


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    # On Windows this setting would let two programs share one port.
    allow_reuse_address = os.name != "nt"

    def server_bind(self):
        # The usual version also looks up this computer's network name, which we
        # don't need and which can freeze for many seconds on a Mac.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


def _make_handler(viewer):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            # Stops other websites from reading your results through your browser.
            host = self.headers.get("Host", "").rsplit(":", 1)[0]
            if host not in (HOST, "localhost"):
                self._send(403, "text/plain", b"Forbidden")
            elif self.path == "/":
                self._send(200, "text/html; charset=utf-8", PAGE.read_bytes())
            elif self.path == "/data":
                snapshot = viewer._snapshot()
                self._send(200, "application/json", json.dumps(snapshot).encode("utf-8"))
                viewer._page_has_seen(snapshot["state"])
            elif self.path == "/examples":
                with viewer._lock:
                    examples = json.dumps(viewer._quiz.examples)
                self._send(200, "application/json", examples.encode("utf-8"))
            else:
                self._send(404, "text/plain", b"Not found")

        def _send(self, status, kind, body):
            try:
                self.send_response(status)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
            except ConnectionError:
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

    def __init__(self, name, port, open_browser):
        self.name = str(name)
        self._history = History()
        self._quiz = Quiz()
        self._state = "training"
        self._lock = threading.Lock()
        self._final_result_seen = threading.Event()
        self._started = time.time()
        self._stopped = None
        self._expect_page = open_browser

        self._server = _start_server(_make_handler(self), port)
        self.url = "http://{}:{}/".format(HOST, self._server.server_address[1])
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        atexit.register(self._program_is_closing)

        print("Watch your model learn: {}".format(self.url), flush=True)
        if open_browser:
            _open_browser(self.url)

    def log(self, loss):
        """Sends one result to the page. Call this after each training step."""
        with self._lock:
            self._history.add(loss)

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

    def finish(self):
        """Tells the page that training is complete."""
        self._stop("finished")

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
        atexit.unregister(self._program_is_closing)
        self._server.shutdown()
        self._server.server_close()

    def _stop(self, state):
        with self._lock:
            if self._state == "training":
                self._state = state
                self._stopped = time.time()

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
            memorizing = memorizing_since(self._history, self._quiz)
            has_quiz = bool(self._quiz.rounds)
            return {
                "name": self.name,
                "state": self._state,
                "steps": self._history.steps,
                "latest": self._history.latest,
                "seconds": (self._stopped or time.time()) - self._started,
                "points": list(self._history.points),
                "explanation": explain(self._history, self._state, has_quiz, memorizing),
                "insights": find_insights(self._history, self._quiz),
                "quiz": self._quiz_snapshot(),
            }

    def _quiz_snapshot(self):
        if not self._quiz.rounds:
            return None
        return {
            "total": self._quiz.total,
            "rounds": list(self._quiz.rounds),
            "stories": self._quiz.stories(),
        }


def watch(name="My model", port=8765, open_browser=True):
    """Opens a web page that shows how your model is learning."""
    return Viewer(name, port, open_browser)
