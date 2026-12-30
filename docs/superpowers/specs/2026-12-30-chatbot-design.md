# Step 6: Chatbots (draft, waiting for the owner's yes)

## Why
Loss says little about a chatbot. What people want to know is: "is it answering better?"
Show the same questions answered again and again during training, so anyone can see it.

## What people see
- A list of questions. Picking one shows its answer before training and now, side by side.
- The same slider and play button move through every answer in between.
- No right or wrong marks by default: a free answer rarely has one correct wording.
  People can pass their own check (a function returning true or false) to get a score.
- Loss graph, explanations, comparison and sharing keep working as they do now.

## The demo
- Teaches a small open chatbot to talk like a pirate. A change of style is obvious to everyone,
  and a model this small can learn it. Teaching it new facts would not be honest: it is too small.
- Model: SmolLM2-135M-Instruct (Apache 2.0). Training examples are our own, kept in this project.
- Quiz questions are never in the training examples.

## Measured here, on 4 processor cores and no graphics card
Same-sized model with random weights: about 1.6 seconds per step of 4 short examples,
about 2 seconds to answer 4 questions, 3.6 GB of memory.

Then a throwaway test with the real model (a 269 MB download) and 20 training examples:
pirate talk appeared on unseen questions after 5 steps. 40 steps, with five rounds of
4 questions, took 72 seconds.

It also memorized. By step 40 it described the moon and a cat with lines copied from the
training answers about the sun and a dog. So the demo should use more examples, stop early,
and say plainly that the style improves while the facts can get worse.

## Order
1. **Chat view:** `viewer.chat(questions, answers, check=None)`
2. **Pirate demo:** `--chatbot` on the start files, with its own install
3. **One line for Hugging Face:** a callback for its `Trainer`, which much fine-tuning code uses

## Approaches considered
- **A separate `chat(...)` line (chosen):** clear, and works with any toolkit.
- Reusing `quiz(...)`: it needs a correct answer to compare with, which chat rarely has.
- Hugging Face only: simplest to use, but shuts out everyone else.

## Anti-goals
- Claiming an answer is "better" when we only know that it changed.
- Slowing training: answering questions takes time, so how often is the user's choice.
