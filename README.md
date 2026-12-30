# AI learning viewer

Created by [Hamza Salahuddin](https://github.com/hamzasalahuddin46-ai)

Watch your AI model learn, live, in plain words. Everything stays on your computer.

![The page during training: a quiz of handwritten numbers with mistakes outlined in red, beside a falling loss graph](docs/screenshot.png)

- **See its answers, not just numbers.** Which examples it gets right, and which it gets wrong.
- **Go back in time.** Drag a slider to watch wrong answers turn into right ones.
- **Plain words.** "At first it said 1. It has been right since step 200."

> **Early days.** Next up: fuller explanations, then an advanced view for comparing runs.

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

### Show its answers too

Pick some examples once, before training. Then quiz the model on them every so often:

```python
if step % 50 == 0:
    with torch.no_grad():
        guesses = model(quiz_pictures)
    viewer.quiz(guesses=guesses, answers=quiz_answers, inputs=quiz_pictures)
```

- Always use the **same examples in the same order**. That is how the page can show an answer changing.
- Use examples the model does not train on, or the score will look better than it is.
- If your model has dropout or batch norm, call `model.eval()` before the quiz and `model.train()` after.
- `inputs` can be pictures or text. Add `names=["cat", "dog"]` to show words instead of numbers.
- The page shows the first 100 examples. Bigger quizzes are still scored in full.

The viewer itself needs nothing but Python, and works with any training toolkit.
To keep the page working after training ends, finish with `viewer.wait()`.

## What's in here

| Path | What it does |
|---|---|
| `learning_viewer/history.py` | Remembers the loss at each step |
| `learning_viewer/quiz.py` | Remembers how each answer changes |
| `learning_viewer/picture.py` | Turns training pictures into ones a web page can show |
| `learning_viewer/explain.py` | Turns the numbers into plain words |
| `learning_viewer/viewer.py` | Sends the results to the web page |
| `learning_viewer/page.html` | The web page you see |
| `examples/handwritten_numbers.py` | The demo |
| `tests/` | Automatic checks: `pip install -e ".[test]"`, then `python -m pytest` |

## License

[MIT](LICENSE): free to use, change and share.
