"""Tests the one-line setup with Hugging Face's real Trainer and a tiny model."""

import subprocess
import sys

import pytest

import learning_viewer
from learning_viewer import watch_trainer


def test_viewer_does_not_load_other_toolkits():
    code = "import sys, learning_viewer; sys.exit(any(m in sys.modules for m in ('torch', 'transformers')))"
    where = str(learning_viewer.__path__[0]) + "/.."
    assert subprocess.run([sys.executable, "-c", code], cwd=where).returncode == 0


torch = pytest.importorskip("torch")
transformers = pytest.importorskip("transformers")
pytest.importorskip("accelerate")

from tokenizers import Tokenizer, models, pre_tokenizers

WORDS = "[PAD] [END] what is the moon a cat rock animal ?".split()
ASK = ["what is the moon ?", "what is a cat ?"]


@pytest.fixture(autouse=True)
def close_viewers():
    opened = []
    yield opened
    for viewer in opened:
        viewer.close()


def tiny_tokenizer():
    inner = Tokenizer(models.WordLevel({w: i for i, w in enumerate(WORDS)}, unk_token="[PAD]"))
    inner.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
    return transformers.PreTrainedTokenizerFast(tokenizer_object=inner, pad_token="[PAD]", eos_token="[END]")


def tiny_trainer(tmp_path, steps=12, tokenizer=True, model=None, callbacks=None, **settings):
    torch.manual_seed(0)
    if model is None:
        model = transformers.LlamaForCausalLM(
            transformers.LlamaConfig(
                vocab_size=len(WORDS), hidden_size=16, intermediate_size=32, num_hidden_layers=1,
                num_attention_heads=2, max_position_embeddings=64, pad_token_id=0, eos_token_id=1,
            )
        )
    row = {"input_ids": [2, 3, 4, 5, 10, 6, 8, 1], "labels": [2, 3, 4, 5, 10, 6, 8, 1]}
    args = transformers.TrainingArguments(
        output_dir=str(tmp_path / "out"), max_steps=steps, per_device_train_batch_size=2, learning_rate=0.01,
        report_to=[], save_strategy="no", disable_tqdm=True, use_cpu=True, **settings
    )
    words = {"processing_class": tiny_tokenizer()} if tokenizer else {}
    return transformers.Trainer(
        model=model, args=args, train_dataset=[row] * 64, eval_dataset=[row] * 4, callbacks=callbacks, **words
    )


def start(trainer, opened, **options):
    viewer = watch_trainer(trainer, port=0, open_browser=False, **options)
    opened.append(viewer)
    return viewer


def test_one_line_shows_every_step(tmp_path, close_viewers):
    trainer = tiny_trainer(tmp_path)  # its own reports come only every 500 steps
    viewer = start(trainer, close_viewers)
    assert viewer._snapshot()["state"] == "training"
    trainer.train()
    d = viewer._snapshot()
    assert d["steps"] == 12
    assert d["state"] == "finished"
    assert d["points"][-1][1] < d["points"][0][1]
    assert d["chat"] is None
    assert d["settings"]["learning rate"] == 0.01
    assert d["settings"]["batch size"] == 2


def test_the_loss_matches_what_the_trainer_reports(tmp_path, close_viewers):
    trainer = tiny_trainer(tmp_path, steps=4, logging_steps=1, gradient_accumulation_steps=2)
    viewer = start(trainer, close_viewers)
    trainer.train()
    reported = [entry["loss"] for entry in trainer.state.log_history if "loss" in entry]
    d = viewer._snapshot()
    assert d["steps"] == 4
    assert [loss for _, loss in d["points"]] == pytest.approx([float(r) for r in reported], abs=2e-3)
    assert d["settings"]["batch size"] == 4
    assert d["metrics"]["learning rate"][0][0] == 1


def test_asks_before_during_and_after(tmp_path, close_viewers):
    trainer = tiny_trainer(tmp_path, steps=7)
    viewer = start(trainer, close_viewers, questions=ASK, ask_every=3, check=lambda q, a: True)
    trainer.train()
    chat = viewer._snapshot()["chat"]
    assert chat["questions"] == ASK
    assert [r["step"] for r in chat["rounds"]] == [0, 3, 6, 7]
    assert chat["rounds"][-1]["right"] == 2
    assert not any("what is" in answer for answer in chat["rounds"][0]["answers"])  # not the question


def test_asking_about_ten_times_by_default(tmp_path, close_viewers):
    trainer = tiny_trainer(tmp_path, steps=40)
    viewer = start(trainer, close_viewers, questions=ASK)
    trainer.train()
    assert 9 <= len(viewer._snapshot()["chat"]["rounds"]) <= 13


def test_watching_does_not_change_the_training(tmp_path, close_viewers):
    plain = tiny_trainer(tmp_path)
    plain.train()
    watched = tiny_trainer(tmp_path)
    start(watched, close_viewers, questions=ASK, ask_every=2)
    watched.train()
    for a, b in zip(plain.model.parameters(), watched.model.parameters()):
        assert torch.equal(a, b)
    assert watched.model.training == plain.model.training
    assert watched.args.logging_steps == plain.args.logging_steps


def test_a_failed_question_never_stops_training(tmp_path, close_viewers, capsys):
    trainer = tiny_trainer(tmp_path)

    def broken(*args, **kwargs):
        raise RuntimeError("out of memory")

    trainer.model.generate = broken
    viewer = start(trainer, close_viewers, questions=ASK, ask_every=2)
    trainer.train()
    assert viewer._snapshot()["steps"] == 12
    assert viewer._snapshot()["state"] == "finished"
    assert capsys.readouterr().out.count("out of memory") == 1


def test_clear_messages_before_training(tmp_path):
    with pytest.raises(ValueError, match="tokenizer"):
        watch_trainer(tiny_trainer(tmp_path, tokenizer=False), questions=ASK)
    classifier = transformers.BertForSequenceClassification(
        transformers.BertConfig(vocab_size=11, hidden_size=16, num_hidden_layers=1, num_attention_heads=2, intermediate_size=16)
    )
    with pytest.raises(ValueError, match="can't answer"):
        watch_trainer(tiny_trainer(tmp_path, model=classifier), questions=ASK)
    with pytest.raises(TypeError, match="list"):
        watch_trainer(tiny_trainer(tmp_path), questions="what is the moon ?")
    with pytest.raises(TypeError, match="Trainer"):
        watch_trainer("my model")


def test_training_twice_starts_a_fresh_page(tmp_path, close_viewers):
    trainer = tiny_trainer(tmp_path, steps=3)
    viewer = start(trainer, close_viewers, name="Twice")
    trainer.train()
    first = viewer._snapshot()
    trainer.train()
    second = viewer._snapshot()
    assert second["steps"] == 3
    assert second["state"] == "finished"
    assert first["run"]["id"] != second["run"]["id"]


def test_running_the_line_again_replaces_the_page(tmp_path, close_viewers):
    trainer = tiny_trainer(tmp_path, steps=3)
    old = watch_trainer(trainer, port=0, open_browser=False)
    new = start(trainer, close_viewers)
    trainer.train()
    assert old._snapshot()["steps"] == 0
    assert new._snapshot()["steps"] == 3


def test_a_stopped_run_does_not_claim_it_finished(tmp_path, close_viewers):
    class Crash(transformers.TrainerCallback):
        def on_step_end(self, args, state, control, **kwargs):
            if state.global_step == 2:
                raise KeyboardInterrupt

    trainer = tiny_trainer(tmp_path, callbacks=[Crash()])
    viewer = start(trainer, close_viewers)
    with pytest.raises(KeyboardInterrupt):
        trainer.train()
    assert viewer._snapshot()["state"] == "training"  # the page says "stopped" once the program closes


def test_evaluation_during_training_is_shown_apart(tmp_path, close_viewers):
    trainer = tiny_trainer(tmp_path, steps=6, eval_strategy="steps", eval_steps=2)
    viewer = start(trainer, close_viewers)
    trainer.train()
    d = viewer._snapshot()
    assert d["steps"] == 6  # evaluating is not a training step
    assert [step for step, _ in d["metrics"]["eval loss"]] == [2, 4, 6]


def test_a_problem_with_the_page_never_stops_training(tmp_path, close_viewers, capsys):
    trainer = tiny_trainer(tmp_path, steps=4)
    viewer = start(trainer, close_viewers)

    def broken(**numbers):
        raise RuntimeError("oops")

    viewer.log = broken
    trainer.train()
    assert trainer.state.global_step == 4
    assert capsys.readouterr().out.count("Training carries on") == 1
