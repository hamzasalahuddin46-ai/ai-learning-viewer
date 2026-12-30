# AI learning viewer

Watch your AI model learn, live, in plain words. Everything stays on your computer.

![The page after training: a falling loss graph under the words "Training finished"](docs/screenshot.png)

> **Early days.** So far it shows a live loss graph with a plain-word summary. Next up: right
> and wrong examples, and how the model's answers change over time.

## Try the demo

A small model learns to read handwritten numbers while you watch.
You need [Python](https://www.python.org/downloads/) 3.9 or newer.
Download this project (green **Code** button, then **Download ZIP**) and unzip it. Then:

| Your computer | How to start it |
|---|---|
| **Mac** | Open Terminal, type `bash` and a space, drag `start-mac.command` into the window, press Enter |
| **Windows** | Double-click `start-windows.bat` |
| **Linux** | Run `bash start-linux.sh` in the project folder |

The first start downloads PyTorch, a popular AI toolkit, so it can take a few minutes.
A web page then opens by itself. When you are done, press `Ctrl+C` in the window you started it from.

## Use it with your own training code

In this folder, run `python -m pip install -e .` once. Then add two lines:

```python
from learning_viewer import watch

viewer = watch("My first run")      # 1. opens the page

for batch in data:
    loss = train_one_step(batch)    # your code
    viewer.log(loss=loss)           # 2. sends each result

viewer.finish()                     # optional: says "Training finished"
```

The viewer itself needs nothing but Python, and works with any training toolkit.
To keep the page working after training ends, finish with `viewer.wait()`.

## What's in here

| Path | What it does |
|---|---|
| `learning_viewer/history.py` | Remembers the loss at each step |
| `learning_viewer/explain.py` | Turns the numbers into plain words |
| `learning_viewer/viewer.py` | Sends the results to the web page |
| `learning_viewer/page.html` | The web page you see |
| `examples/handwritten_numbers.py` | The demo |
| `tests/` | Automatic checks: `pip install -e ".[test]"`, then `python -m pytest` |
