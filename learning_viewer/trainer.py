"""Connects the viewer to Hugging Face's Trainer with one line."""

from .chat import _texts
from .viewer import watch

ROUNDS = 10  # how many times to ask the questions during training, if nobody says
LONGEST_ANSWER = 60  # in pieces of words


def watch_trainer(trainer, questions=None, check=None, ask_every=None, name=None, **options):
    """Shows a Hugging Face Trainer's progress. Call this once, before trainer.train().

    trainer:   your Trainer, or one built on it, such as TRL's SFTTrainer
    questions: optional, a list of questions to ask your chatbot as it learns
    check:     optional, your own rule for a good answer: a function that gets the
               question and the answer, and returns True or False
    ask_every: how many steps between questions; about 10 times in total if left out
    name:      what to call this run; the model's name if left out

    Any other options go to watch(), such as save=False or open_browser=False.
    Returns the viewer. When training on several devices, only the main one gets it.
    """
    if not hasattr(trainer, "training_step") or not hasattr(trainer, "add_callback"):
        raise TypeError(
            "watch_trainer needs your Hugging Face Trainer, but got {}".format(type(trainer).__name__)
        )
    tokenizer = None
    if questions:
        questions = _texts(questions, "questions")
        tokenizer = _find_tokenizer(trainer)
    if not trainer.is_world_process_zero():
        return None
    if questions and trainer.args.world_size > 1:
        print("Questions are left out when training on several devices.", flush=True)
        questions = None

    # Running a notebook cell again should replace the old page, not add a second one.
    earlier = getattr(trainer, "_learning_viewer", None)
    if earlier:
        earlier.disconnect()

    viewer = watch(name or _model_name(trainer), settings=_settings(trainer), **options)
    trainer._learning_viewer = _make_helper(trainer, viewer, questions, tokenizer, check, ask_every)
    return viewer


def _find_tokenizer(trainer):
    if not getattr(trainer.model, "can_generate", lambda: False)():
        raise ValueError(
            "this model can't answer questions, because it doesn't write text. "
            "Leave out `questions` and the page will show everything else."
        )
    found = getattr(trainer, "processing_class", None) or getattr(trainer, "tokenizer", None)
    found = getattr(found, "tokenizer", found)
    if not hasattr(found, "decode"):
        raise ValueError(
            "to ask questions, give your Trainer the tokenizer too: Trainer(..., processing_class=tokenizer)"
        )
    return found


def _model_name(trainer):
    path = str(getattr(getattr(trainer.model, "config", None), "_name_or_path", "") or "")
    return path.replace("\\", "/").rstrip("/").split("/")[-1] or "My model"


def _settings(trainer):
    args = trainer.args
    settings = {
        "learning rate": args.learning_rate,
        "batch size": args.per_device_train_batch_size * args.gradient_accumulation_steps,
    }
    if args.max_steps > 0:
        settings["steps"] = args.max_steps
    else:
        settings["rounds through the data"] = args.num_train_epochs
    return settings


def _make_helper(trainer, viewer, questions, tokenizer, check, ask_every):
    # Loaded here, so the viewer itself never needs it.
    from transformers import TrainerCallback

    class Helper(TrainerCallback):
        """The Trainer calls these as it works."""

        def __init__(self):
            self.losses = []  # one for each small batch in the current step
            self.questions = questions
            self.asked_at = None
            self.used = False
            self.original = trainer.training_step

            def training_step(*args, **kwargs):
                loss = self.original(*args, **kwargs)
                self.losses.append(loss)
                return loss

            trainer.training_step = training_step
            trainer.add_callback(self)

        def disconnect(self):
            trainer.remove_callback(self)
            trainer.training_step = self.original
            viewer.close()

        def safely(self, send):
            """A problem with the page is never worth losing someone's training over."""
            try:
                send()
            except Exception as problem:
                viewer._page_problem(problem)

        def on_train_begin(self, args, state, control, **kwargs):
            if self.used:  # train() was called again
                viewer._restart()
            self.used = True
            self.losses = []
            self.asked_at = None
            self.every = ask_every or max(1, state.max_steps // ROUNDS)
            self.ask(state.global_step)

        def on_step_end(self, args, state, control, **kwargs):
            if self.losses:
                losses, self.losses = self.losses, []
                self.safely(lambda: viewer.log(loss=sum(float(loss) for loss in losses)))
            if state.global_step % self.every == 0:
                self.ask(state.global_step)

        def on_log(self, args, state, control, logs=None, **kwargs):
            numbers = {
                key.replace("_", " "): value
                for key, value in (logs or {}).items()
                if key in ("learning_rate", "grad_norm") or str(key).startswith("eval_")
                if isinstance(value, (int, float)) and not key.endswith(("runtime", "_per_second"))
            }
            self.safely(lambda: viewer._note(numbers))

        def on_train_end(self, args, state, control, **kwargs):
            if self.asked_at != state.global_step:
                self.ask(state.global_step)
            viewer.finish()

        def ask(self, step):
            if not self.questions:
                return
            self.asked_at = step
            try:
                answers = _answers(trainer, tokenizer, self.questions)
                viewer.chat(questions=self.questions, answers=answers, check=check)
            except Exception as problem:  # never worth losing someone's training over
                self.questions = None
                print(
                    "The viewer couldn't ask your questions, so it stopped asking. "
                    "Training carries on. The reason: {}".format(problem),
                    flush=True,
                )

    return Helper()


def _answers(trainer, tokenizer, questions):
    import torch

    model = trainer.model
    was_training = model.training
    model.eval()
    try:
        with torch.no_grad(), trainer.compute_loss_context_manager():
            return [_answer(model, tokenizer, question) for question in questions]
    finally:
        model.train(was_training)


def _answer(model, tokenizer, question):
    text, ready = question, False
    if getattr(tokenizer, "chat_template", None):
        chat = [{"role": "user", "content": question}]
        text = tokenizer.apply_chat_template(chat, tokenize=False, add_generation_prompt=True)
        ready = True  # the special pieces are already in there
    asked = tokenizer(text, return_tensors="pt", add_special_tokens=not ready).to(model.device)
    pad = tokenizer.pad_token_id if tokenizer.pad_token_id is not None else tokenizer.eos_token_id
    reply = model.generate(
        input_ids=asked["input_ids"],
        attention_mask=asked["attention_mask"],
        max_new_tokens=LONGEST_ANSWER,
        do_sample=False,
        pad_token_id=pad,
    )
    return tokenizer.decode(reply[0, asked["input_ids"].shape[1] :], skip_special_tokens=True)
