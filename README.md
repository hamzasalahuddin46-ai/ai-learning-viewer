<div align="center">

<img src="docs/banner.svg" alt="AI learning viewer: watch your AI model learn, live, in plain words" width="100%">

**Add two lines to your training code. Everything stays on your computer.**

![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue)
[![MIT license](https://img.shields.io/badge/license-MIT-green)](LICENSE)

[Try the demo](#try-the-demo) · [Install](#install) · [Use it in your code](#use-it-with-your-own-training-code) · [Report a bug](https://github.com/hamzasalahuddin46-ai/ai-learning-viewer/issues)

<img src="https://raw.githubusercontent.com/hamzasalahuddin46-ai/ai-learning-viewer/main/docs/demo.gif" alt="A model learning to read handwritten numbers: mistakes outlined in red disappear as the loss graph falls" width="820">

</div>

## Why use it

- 👀 **See its answers:** which examples it gets right and wrong
- ⏪ **Go back in time:** drag a slider, or jump to the moment it all clicked
- 💬 **Plain words:** "At first it said 1. It has been right since step 200."
- 🚨 **Warnings that help:** "It mixes up 4 and 9. Train on more examples of them."
- 🤖 **Chatbots too:** its answers before training and now ([try it](#watch-a-chatbot-become-a-pirate))
- 📊 **Advanced view:** extra metrics, your settings, and earlier runs
- 📤 **Share a run:** one file anyone can play, with nothing to install

## Try the demo

A small model learns to read handwritten numbers while you watch.
You need [Python](https://www.python.org/downloads/) 3.9 or newer.
Download this project (green **Code** button, then **Download ZIP**) and unzip it. Then:

- **Mac:** open Terminal, type `bash` and a space, drag `start-mac.command` into the window, press Enter
- **Windows:** double-click `start-windows.bat`
- **Linux:** run `bash start-linux.sh` in the project folder

The first start downloads PyTorch, a popular AI toolkit, so it can take a few minutes.
A web page then opens by itself. When you are done, press `Ctrl+C` in the window you started it from.

### Watch a chatbot become a pirate

Add `--chatbot` to the end of the start command. A small free chatbot learns to talk like a pirate:

<img src="https://raw.githubusercontent.com/hamzasalahuddin46-ai/ai-learning-viewer/main/docs/pirate.gif" alt="Asked what a cat is, the chatbot goes from a dictionary answer to: Arr, a cat be a furry little animal with whiskers, matey!" width="560">

It learns a style, not facts, so some answers will be wrong.
The first time, it downloads about 270 MB. It needs about 4 GB of free memory.

On Windows, open the project folder, type `cmd` in the address bar and press Enter.
Then run `start-windows.bat --chatbot`.

### See what going wrong looks like

Add `--memorize` to the end of the start command. The model then practises on only 300 pictures,
learns them by heart, and gets worse at new ones. The viewer notices and tells you.

### Compare two runs

Press **Advanced** at the top of the page. Then run the demo again with `--learning-rate 0.1`
at the end of the start command, and see which run did better on the quiz.

![The advanced view: a table of which numbers get mixed up, and three training runs on one graph with their scores and settings](https://raw.githubusercontent.com/hamzasalahuddin46-ai/ai-learning-viewer/main/docs/advanced.png)

## Install

It needs Python 3.9 or newer, and nothing else.

**Mac and Linux**

```
python3 -m pip install https://github.com/hamzasalahuddin46-ai/ai-learning-viewer/archive/refs/heads/main.zip
```

**Windows**

```
python -m pip install https://github.com/hamzasalahuddin46-ai/ai-learning-viewer/archive/refs/heads/main.zip
```

## Use it with your own training code

After installing, add two lines:

```python
from learning_viewer import watch

viewer = watch("My first run")      # 1. opens the page

for batch in data:
    loss = train_one_step(batch)    # your code
    viewer.log(loss=loss)           # 2. sends each result

viewer.finish()                     # optional: says "Training finished"
```

### Using Hugging Face?

If you train with its `Trainer`, or TRL's `SFTTrainer`, one line does it all. Put it before `trainer.train()`:

```python
from learning_viewer import watch_trainer

watch_trainer(trainer)
```

To see your chatbot's answers change too, give it some questions:

```python
watch_trainer(trainer, questions=["What is the moon?", "What is a cat?"])
```

<details>
<summary><b>More about the Hugging Face line</b></summary>

- It asks your questions before training, about 10 times along the way, and at the end.
  Use `ask_every=100` to choose how many steps apart.
- Answering takes time, so ask fewer questions if training slows down. It doesn't change what your model learns.
- Add `check=` to use your own rule for a good answer, as in "Training a chatbot?" below.
- When you train on several devices, the page shows everything except the questions.

</details>

<details>
<summary><b>Show its answers too</b></summary>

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

</details>

<details>
<summary><b>Training a chatbot?</b></summary>

Ask it the same questions every so often, and the page shows each answer before training and now:

```python
questions = ["What is the moon?", "How do I cook rice?"]    # pick them once

if step % 50 == 0:
    answers = [ask(model, question) for question in questions]    # your code, giving text
    viewer.chat(questions=questions, answers=answers)
```

- Ask once before training starts, so there is a "before" to compare with.
- The page counts how many answers changed. It can't tell whether they got better, so read them.
- If you have your own rule for a good answer, add `check=lambda question, answer: "Arr" in answer`
  and the page shows how many pass.
- Answering takes time, so ask less often if training slows down.

</details>

<details>
<summary><b>Fill in the advanced view</b></summary>

```python
viewer = watch("My first run", settings={"learning rate": 0.02, "batch size": 64})

viewer.log(loss=loss, accuracy=accuracy)    # add any other numbers by name
```

Do you test on examples it doesn't train on? Log that as `val_loss`, and the viewer can spot memorizing
even without a quiz.

Each run leaves a small summary in a `learning_runs` folder where you started it, so your next run
can be compared with it. Settings that look like passwords or keys are hidden, and folder names are shortened.
It can't catch everything, so it is still best to leave secrets out.
Delete the folder whenever you like, or use `watch(..., save=False)` to save nothing.

</details>

<details>
<summary><b>Using Lightning or Keras?</b></summary>

**Lightning**

```python
from lightning import Trainer
from lightning.pytorch.callbacks import LambdaCallback
from learning_viewer import watch

viewer = watch("My first run")
show = LambdaCallback(
    on_train_batch_end=lambda trainer, module, outputs, batch, index: viewer.log(loss=outputs["loss"]),
    on_train_end=lambda trainer, module: viewer.finish(),
)
trainer = Trainer(callbacks=[show])
trainer.fit(model, data)
```

**Keras**

```python
import keras
from learning_viewer import watch

viewer = watch("My first run")
show = keras.callbacks.LambdaCallback(
    on_train_batch_end=lambda batch, logs: viewer.log(**logs),
    on_train_end=lambda logs: viewer.finish(),
)
model.fit(inputs, answers, epochs=5, callbacks=[show])
```

Keras sends an average that starts again each epoch, so small jumps between epochs are normal.

</details>

<details>
<summary><b>What it warns you about</b></summary>

Each warning says what happened, the evidence, and one thing to try.

- The loss broke, is shooting up, is swinging a lot, or has barely moved
- It may be memorizing instead of learning
- It gives almost the same answer to everything, or keeps mixing up two answers
- A chatbot repeats itself, says nothing, or hasn't changed since the start

These are good guesses, not proof. If you add `settings={"learning rate": 0.02}`, the advice can suggest a number to try.

</details>

<details>
<summary><b>Move through time with the keyboard</b></summary>

Press the left and right arrow keys to move one quiz at a time. Once you have used the slider, space plays or pauses.
The buttons under the slider jump to the big moments.

</details>

<details>
<summary><b>Share a run</b></summary>

Press **Save to share** at the top of the page, or add this at the end of your code:

```python
viewer.save_page("my-run.html")
```

You get one file that opens in any browser, even offline. It contains your quiz examples, chat
answers and settings, so check you're happy to share those.
Secrets are only hidden in settings, not in quiz examples or chat answers. Your other runs are never included.

</details>

The viewer itself needs nothing but Python, and works with any training toolkit.
To keep the page working after training ends, finish with `viewer.wait()`.

## Feedback

This is a new project, so expect some bugs. Please report them.

Found a bug or want a feature? [Open an issue](https://github.com/hamzasalahuddin46-ai/ai-learning-viewer/issues).
If this helped you, a star helps other people find it.

<details>
<summary><b>What's in each file</b></summary>

| Path | What it does |
|---|---|
| `learning_viewer/history.py` | Remembers the loss at each step |
| `learning_viewer/insights.py` | Spots patterns, such as mix-ups and memorizing |
| `learning_viewer/quiz.py` | Remembers how each answer changes |
| `learning_viewer/picture.py` | Turns training pictures into ones a web page can show |
| `learning_viewer/explain.py` | Turns the numbers into plain words |
| `learning_viewer/runs.py`, `summary.py` | Save each run so you can compare them |
| `learning_viewer/trainer.py` | The one-line setup for Hugging Face |
| `learning_viewer/chat.py` | Remembers how a chatbot's answers change |
| `learning_viewer/replay.py` | Packs a run into one file for sharing |
| `learning_viewer/viewer.py` | Sends the results to the web page |
| `learning_viewer/page.html`, `.css`, `.js` | The web page you see |
| `learning_viewer/chart.js`, `advanced.js` | The graphs and the advanced view |
| `examples/handwritten_numbers.py` | The numbers demo |
| `examples/pirate_chatbot.py`, `pirate_answers.txt` | The chatbot demo, and what it practises on |
| `tests/` | Automatic checks: `pip install -e ".[test]"`, then `python -m pytest` |

</details>

## License

[MIT](LICENSE): free to use, change and share.

Created by [Hamza Salahuddin](https://github.com/hamzasalahuddin46-ai)
