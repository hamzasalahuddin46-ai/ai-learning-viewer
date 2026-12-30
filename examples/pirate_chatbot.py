"""Demo: a small chatbot learns to talk like a pirate while you watch.

It starts as SmolLM2, a free chatbot by Hugging Face (Apache 2.0 license).
Add --learning-rate 0.0002 to change how big its learning steps are, then compare runs.
Add --quick for a very short run that opens no browser (used for testing).
"""

import argparse
import os
import re
import sys
from pathlib import Path

os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")  # keep the output tidy
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")  # the plain download works on more networks

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from learning_viewer import watch

options = argparse.ArgumentParser(description="Watch a chatbot learn to talk like a pirate.")
options.add_argument("--learning-rate", type=float, default=0.00005, help="how big its learning steps are")
options.add_argument("--quick", action="store_true", help="a very short run, for testing")
options.add_argument("--chatbot", action="store_true", help=argparse.SUPPRESS)  # used by the start files
options = options.parse_args()

QUICK = options.quick
ROUNDS = 1  # how many times it sees every practice answer; more makes it copy them
BATCH = 4  # how many practice answers it looks at in each step
ASK_EVERY = 2  # steps between questions
LONGEST = 45  # the most pieces of words in one answer

MODEL = "HuggingFaceTB/SmolLM2-135M-Instruct"
VERSION = "12fd25f77366fa6b3b4b768ec3050bf629380bac"  # always the same one, so the demo never changes
LESSONS = Path(__file__).with_name("pirate_answers.txt")
IGNORE = -100  # tells PyTorch not to score this piece

# None of these are in the practice answers, so it can't just copy.
QUESTIONS = [
    "What is the moon?",
    "How do I cook rice?",
    "What is a cat?",
    "How can I be happy?",
    "What is a robot?",
    "Why is the sky blue?",
]

PIRATE_WORDS = re.compile(r"\b(arr|matey|ahoy|avast|aye|ye|yer)\b", re.IGNORECASE)


def sounds_like_a_pirate(question, answer):
    return bool(PIRATE_WORDS.search(answer))


def main():
    torch.manual_seed(0)  # makes every run of the demo the same

    print("Getting the chatbot ready. The first time, this downloads about 270 MB...", flush=True)
    try:
        words = AutoTokenizer.from_pretrained(MODEL, revision=VERSION)
        model = AutoModelForCausalLM.from_pretrained(MODEL, revision=VERSION).float()
    except OSError as problem:
        print("Details: {}".format(str(problem).splitlines()[0]))
        sys.exit("Could not download the chatbot. Check your internet connection and try again.")
    optimizer = torch.optim.AdamW(model.parameters(), lr=options.learning_rate)

    def as_chat(question):
        """Writes a question the way this chatbot expects it, as a list of numbers."""
        chat = [{"role": "user", "content": question}]
        text = words.apply_chat_template(chat, tokenize=False, add_generation_prompt=True)
        return words(text, add_special_tokens=False)["input_ids"]

    lessons = []
    for line in LESSONS.read_text(encoding="utf-8").splitlines():
        question, answer = line.split("|")
        asked = as_chat(question)
        reply = words(answer + "<|im_end|>\n", add_special_tokens=False)["input_ids"]
        # It is only scored on its reply, not on the question.
        lessons.append((asked + reply, [IGNORE] * len(asked) + reply))

    def ask(question):
        asked = torch.tensor([as_chat(question)])
        with torch.no_grad():  # just answering, not learning
            reply = model.generate(
                asked,
                attention_mask=torch.ones_like(asked),
                max_new_tokens=8 if QUICK else LONGEST,
                do_sample=False,
                pad_token_id=words.eos_token_id,
            )
        return words.decode(reply[0, asked.shape[1] :], skip_special_tokens=True)

    settings = {
        "learning rate": options.learning_rate,
        "practice answers": len(lessons),
        "answers per step": BATCH,
    }
    viewer = watch("Pirate chatbot", settings=settings, open_browser=not QUICK)  # <- viewer line 1

    def ask_everything():
        model.eval()
        answers = [ask(question) for question in QUESTIONS]
        model.train()
        viewer.chat(questions=QUESTIONS, answers=answers, check=sounds_like_a_pirate)  # <- viewer line 3

    ask_everything()  # before any training, it talks normally

    step = 0
    for _ in range(ROUNDS):
        for batch in torch.randperm(len(lessons)).split(BATCH):
            chosen = [lessons[i] for i in batch]
            longest = max(len(text) for text, _ in chosen)
            texts = torch.tensor([t + [words.eos_token_id] * (longest - len(t)) for t, _ in chosen])
            scored = torch.tensor([s + [IGNORE] * (longest - len(s)) for _, s in chosen])
            real = torch.tensor([[1] * len(t) + [0] * (longest - len(t)) for t, _ in chosen])

            loss = model(input_ids=texts, attention_mask=real, labels=scored).loss
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            viewer.log(loss=loss)  # <- viewer line 2

            step += 1
            if step % ASK_EVERY == 0:
                ask_everything()
            if QUICK and step == 2:
                break

    viewer.finish()
    print("Finished! It learned a new style, not new facts, so don't trust what it says.", flush=True)

    if not QUICK:
        viewer.wait()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped.")
