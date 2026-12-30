"""Demo: a small AI model learns to read handwritten numbers while you watch.

Add --learning-rate 0.1 to change how big its learning steps are, then compare runs.
Add --memorize to let it practise on only 300 pictures, and see what goes wrong.
Add --quick for a very short run that opens no browser (used for testing).
"""

import argparse
import gzip
import hashlib
import ssl
import sys
import time
import urllib.request
import warnings
from pathlib import Path

# PyTorch mentions an optional extra (NumPy) that this demo does not need.
warnings.filterwarnings("ignore", message="Failed to initialize NumPy")

import certifi
import torch
from torch import nn

from learning_viewer import watch

options = argparse.ArgumentParser(description="Watch a model learn handwritten numbers.")
options.add_argument("--learning-rate", type=float, default=0.02, help="how big its learning steps are")
options.add_argument("--memorize", action="store_true", help="practise on only 300 pictures")
options.add_argument("--quick", action="store_true", help="a very short run, for testing")
options = options.parse_args()

QUICK = options.quick
ROUNDS = 3  # how many times the model sees all 60,000 pictures
BATCH = 64  # how many pictures it looks at in each step
QUIZ_EVERY = 50  # steps between quizzes
PAUSE = 0 if QUICK else 0.01  # seconds; slows the demo down so there is time to watch

# MNIST: 70,000 pictures of handwritten numbers, each 28 by 28 dots.
DATA = Path(__file__).with_name("data")
SOURCES = [
    "https://storage.googleapis.com/cvdf-datasets/mnist/",
    "https://ossci-datasets.s3.amazonaws.com/mnist/",
]
# Fingerprints that prove each file downloaded correctly.
FILES = {
    "train-images-idx3-ubyte.gz": "440fcabf73cc546fa21475e81ea370265605f56be210a4024d2ca8f203523609",
    "train-labels-idx1-ubyte.gz": "3552534a0a558bbed6aed32b30c495cca23d567ec52cac8be1a0730e8010255c",
    "t10k-images-idx3-ubyte.gz": "8d422c7b0a1c1c79245a5bcf07fe86e33eeafee792b84584aec276f5a2dbc4e6",
    "t10k-labels-idx1-ubyte.gz": "f7ae60f92e00ec6debd23a6088c31dbd2371eca3ffa0defaefb259924204aec6",
}


def fetch(name):
    """Returns one data file, downloading it the first time."""
    saved = DATA / name
    if saved.exists() and hashlib.sha256(saved.read_bytes()).hexdigest() == FILES[name]:
        return gzip.decompress(saved.read_bytes())

    secure = ssl.create_default_context()
    secure.load_verify_locations(certifi.where())  # Python on a Mac can lack these
    for source in SOURCES:
        try:
            with urllib.request.urlopen(source + name, timeout=60, context=secure) as reply:
                content = reply.read()
        except OSError:
            continue
        if hashlib.sha256(content).hexdigest() == FILES[name]:
            DATA.mkdir(exist_ok=True)
            saved.write_bytes(content)
            return gzip.decompress(content)
    sys.exit("Could not download the pictures. Check your internet connection and try again.")


def load(kind):
    """Returns the pictures and the correct answers."""
    # Each file begins with a few bytes of description, which we skip.
    pictures = torch.frombuffer(bytearray(fetch(kind + "-images-idx3-ubyte.gz")[16:]), dtype=torch.uint8)
    answers = torch.frombuffer(bytearray(fetch(kind + "-labels-idx1-ubyte.gz")[8:]), dtype=torch.uint8)
    return pictures.view(-1, 1, 28, 28).float() / 255, answers.long()


def main():
    torch.manual_seed(0)  # makes every run of the demo the same

    print("Getting the pictures ready...", flush=True)
    pictures, answers = load("train")
    test_pictures, test_answers = load("t10k")
    rounds = 1 if QUICK else ROUNDS
    if options.memorize:
        pictures, answers = pictures[:300], answers[:300]
        rounds = 600  # far fewer pictures, so it sees each one far more often

    # The model. The first half looks for shapes, the second half picks a number.
    model = nn.Sequential(
        nn.Conv2d(1, 16, 5, stride=2), nn.ReLU(),
        nn.Conv2d(16, 32, 5, stride=2), nn.ReLU(),
        nn.Flatten(),
        nn.Linear(32 * 4 * 4, 64), nn.ReLU(),
        nn.Linear(64, 10),
    )
    how_wrong = nn.CrossEntropyLoss()
    optimizer = torch.optim.SGD(model.parameters(), lr=options.learning_rate, momentum=0.5)

    settings = {
        "learning rate": options.learning_rate,
        "pictures": len(pictures),
        "pictures per step": BATCH,
    }
    # <- viewer line 1
    viewer = watch("Handwritten numbers", settings=settings, open_browser=not QUICK)

    # The same 100 pictures every time, spread evenly across the 10,000 exam
    # pictures so the score is fair. The model never trains on these.
    quiz_pictures, quiz_answers = test_pictures[::100], test_answers[::100]

    def take_quiz():
        with torch.no_grad():  # just answering, not learning
            guesses = model(quiz_pictures)
        # <- viewer line 3
        viewer.quiz(
            guesses=guesses,
            answers=quiz_answers,
            inputs=quiz_pictures,
            loss=how_wrong(guesses, quiz_answers),
        )

    take_quiz()  # before any training, it can only guess

    step = 0
    for _ in range(rounds):
        for batch in torch.randperm(len(pictures)).split(BATCH):
            guesses = model(pictures[batch])
            loss = how_wrong(guesses, answers[batch])
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()

            correct = (guesses.argmax(1) == answers[batch]).float().mean()
            viewer.log(loss=loss, practice_score=correct)  # <- viewer line 2
            time.sleep(PAUSE)

            step += 1
            if step % QUIZ_EVERY == 0:
                take_quiz()
            if QUICK and step == 100:
                break

    take_quiz()
    viewer.finish()

    # An exam: pictures the model has never seen.
    with torch.no_grad():
        right = (model(test_pictures).argmax(1) == test_answers).float().mean().item()
    print("Finished! It reads {:.1%} of brand new numbers correctly.".format(right), flush=True)

    if not QUICK:
        viewer.wait()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped.")
