# AI learning viewer

Created by [Hamza Salahuddin](https://github.com/hamzasalahuddin46-ai)

Watch your AI model learn, live, in plain words. Everything stays on your computer.

![The page during training: a quiz of handwritten numbers with mistakes outlined in red, beside a falling loss graph](docs/screenshot.png)

- **See its answers, not just numbers.** Which examples it gets right, and which it gets wrong.
- **Go back in time.** Drag a slider to watch wrong answers turn into right ones.
- **Plain words.** "At first it said 1. It has been right since step 200."

- **It tells you what's going on.** "It mixes up 4 and 9." "It may be memorizing instead of learning."

- **An advanced view when you want it.** Extra metrics, your settings, and earlier runs side by side.

> **Early days.** Next up: easy install, then support for fine-tuning chatbots.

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

### See what going wrong looks like

Add `--memorize` to the end of the start command. The model then practises on only 300 pictures,
learns them by heart, and gets worse at new ones. The viewer notices and tells you.

### Compare two runs

Press **Advanced** at the top of the page. Then run the demo again with `--learning-rate 0.1`
at the end of the start command, and see which run did better on the quiz.

![The advanced view: three training runs on one graph, with a table of their scores and settings](docs/advanced.png)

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
    viewer.quiz(guesses=guesses, answers=quiz_answers, inputs=quiz_pictures,
                loss=loss_function(guesses, quiz_answers))
```

- Always use the **same examples in the same order**. That is how the page can show an answer changing.
- Use examples the model does not train on, or the score will look better than it is.
- `loss` is optional, but the viewer needs it to spot memorizing early.
- If your model has dropout or batch norm, call `model.eval()` before the quiz and `model.train()` after.
- `inputs` can be pictures or text. Add `names=["cat", "dog"]` to show words instead of numbers.
- The page shows the first 100 examples. Bigger quizzes are still scored in full.

### Fill in the advanced view

```python
viewer = watch("My first run", settings={"learning rate": 0.02, "batch size": 64})

viewer.log(loss=loss, accuracy=accuracy)    # add any other numbers by name
```

Each run leaves a small summary in a `learning_runs` folder where you started it, so your next run
can be compared with it. The summary holds the settings, so don't put passwords in there.
Delete the folder whenever you like, or use `watch(..., save=False)` to save nothing.

The viewer itself needs nothing but Python, and works with any training toolkit.
To keep the page working after training ends, finish with `viewer.wait()`.

## What's in here

| Path | What it does |
|---|---|
| `learning_viewer/history.py` | Remembers the loss at each step |
| `learning_viewer/insights.py` | Spots patterns, such as mix-ups and memorizing |
| `learning_viewer/quiz.py` | Remembers how each answer changes |
| `learning_viewer/picture.py` | Turns training pictures into ones a web page can show |
| `learning_viewer/explain.py` | Turns the numbers into plain words |
| `learning_viewer/runs.py`, `summary.py` | Save each run so you can compare them |
| `learning_viewer/viewer.py` | Sends the results to the web page |
| `learning_viewer/page.html`, `.css`, `.js` | The web page you see |
| `learning_viewer/chart.js`, `advanced.js` | The graphs and the advanced view |
| `examples/handwritten_numbers.py` | The demo |
| `tests/` | Automatic checks: `pip install -e ".[test]"`, then `python -m pytest` |

## License

[MIT](LICENSE): free to use, change and share.
