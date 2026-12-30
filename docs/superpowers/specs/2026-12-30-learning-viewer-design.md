# AI learning viewer: design

## Why
Training tools show numbers to people who already understand them. This one shows
*how a model's answers change as it learns*, in plain words, to coders of every level.
It should be useful and pleasant enough that people star it.

## Goals
- Setup takes a couple of lines. No account; nothing leaves the computer.
- Simple view by default, readable at a glance. Advanced view later.
- One start file each for Mac, Windows and Linux. No commands to memorise.

## Anti-goals
- Slowing down, or crashing, someone's training.
- Unexplained jargon on the simple view.
- Tying the add-on itself to PyTorch (only the demo uses it).

## Approaches considered
- **Python add-on serving a local page (chosen):** works with anyone's training code.
- TensorBoard plug-in: locks us into its look.
- Website-only demo: cannot watch people's own code.

## Steps, each one run by the owner before the next starts
1. Live page, loss graph, handwritten-number demo, start files. **(this plan)**
2. Right and wrong examples, and how answers change.
3. Fuller plain-word explanations (for example, memorising instead of learning).
4. Advanced view: detailed metrics, settings, run comparison.
5. Launch: README animation, published package, shareable replay.
6. Chatbot fine-tuning.

## Builder's calls
- Python 3.9+, so the Python that ships with Apple's developer tools works.
- The add-on uses only the standard library. The page is one HTML file.
- The server listens on this computer only.
