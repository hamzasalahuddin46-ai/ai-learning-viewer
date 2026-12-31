// The chat: the same questions, answered again and again.
const chatPlayer = makePlayer($("chat"), 900, drawChat);
let chat = null;
let asked = 0;  // the question whose answers are shown

function showChat(latest, moments) {
  const isNew = !chat;
  chat = latest;
  if (isNew) {
    $("questions").replaceChildren(...chat.questions.map((question, i) => {
      const button = document.createElement("button");
      const mark = document.createElement("span");
      button.append(mark, question);
      button.onclick = () => { asked = i; drawChat(); };
      return button;
    }));
    $("ask-another").hidden = chat.questions.length < 2;
    $("chat").hidden = false;
    document.querySelector("main").classList.add("wide");
    redrawCharts();
  }
  chatPlayer.update(chat.rounds, moments);
}

function fillAnswer(box, round, when) {
  const passed = round.passed && round.passed[asked], text = round.answers[asked];
  box.querySelector(".when").textContent = when;
  const verdict = box.querySelector(".verdict-mark");
  verdict.hidden = !round.passed;
  verdict.className = "verdict-mark " + (passed ? "ok" : "bad");
  verdict.textContent = passed ? "✓ Passes the check" : "✗ Doesn't pass the check";
  const answer = box.querySelector(".answer");
  answer.textContent = text.trim() || "It said nothing.";
  answer.classList.toggle("silent", !text.trim());
}

function drawChat() {
  const first = chat.rounds[0], round = chat.rounds[chatPlayer.now];
  const count = n => n.toLocaleString("en");
  const scored = round.right !== null;
  $("chat-count").textContent = count(scored ? round.right : round.changed);
  $("chat-total").textContent = "of " + count(chat.total) + (scored ? " pass the check" : " answers changed");
  $("chat-note").textContent = scored
    ? "The check is a simple rule from the training code. It can miss things, so read the answers too."
    : "Changed doesn't always mean better. Read the answers and judge for yourself.";

  $("question").textContent = chat.questions[asked];
  fillAnswer($("answer-first"), first, first.step ? "First time asked" : "Before training");
  const onFirst = chatPlayer.now === 0;
  $("answer-now").hidden = onFirst;
  const newest = chatPlayer.now === chat.rounds.length - 1;
  if (!onFirst) fillAnswer($("answer-now"), round, (newest ? "Latest, step " : "Step ") + count(round.step));

  [...$("questions").children].forEach((button, i) => {
    button.setAttribute("aria-pressed", i === asked);
    const mark = button.firstChild;
    mark.hidden = !round.passed;
    mark.textContent = round.passed && round.passed[i] ? "✓" : "✗";
    mark.className = round.passed && round.passed[i] ? "ok" : "bad";
  });
}
