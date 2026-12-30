const ICONS = { waiting: "…", starting: "…", improving: "↓", level: "→", worse: "↑", broken: "!", finished: "✓", ended: "■", memorizing: "!", stuck: "→" };
const MARKS = { memorizing: "!", progress: "↗", mixup: "⇄", hardest: "?" };
const lossChart = makeChart($("chart"), { label: "Graph of the loss" });
let shown = [];      // the averaged points on screen
let last = "";
let everConnected = false;
let ended = false;
let failures = 0;
let lossPoints = [];

function drawLoss() {
  const step = followNow || !quiz ? null : Number($("when").dataset.step);
  lossChart([{ name: "Loss", color: "var(--series-1)", points: lossPoints }], step);
}

function fillTable() {
  if (!$("numbers").open) return;
  $("rows").replaceChildren(...shown.map(p => {
    const row = document.createElement("tr");
    row.insertCell().textContent = p[0].toLocaleString("en");
    row.insertCell().textContent = format(p[1]);
    return row;
  }));
}

function say(mood, title, text) {
  $("status").className = "status " + mood;
  $("icon").textContent = ICONS[mood];
  if ($("title").textContent !== title) $("title").textContent = title;
  $("text").textContent = text;
}

function show(data) {
  $("name").textContent = data.name;
  document.title = data.explanation.title + " · " + data.name;
  $("progress").textContent = data.steps.toLocaleString("en") + (data.steps === 1 ? " step · " : " steps · ") + duration(data.seconds);
  say(data.explanation.mood, data.explanation.title, data.explanation.text);
  shown = smooth(data.points);
  lossPoints = data.points;
  drawLoss();
  showInsights(data.insights);
  if (data.quiz) showQuiz(data.quiz);
  fillTable();
  showAdvanced(data);
}

function showInsights(list) {
  $("insights").hidden = !list.length;
  $("findings").replaceChildren(...list.map(finding => {
    const item = document.createElement("li");
    const mark = document.createElement("span");
    mark.className = "mark " + finding.kind;
    mark.textContent = finding.title.startsWith("It knows less") ? "↘" : MARKS[finding.kind];
    mark.setAttribute("aria-hidden", "true");
    const title = document.createElement("b");
    title.textContent = finding.title;
    const text = document.createElement("p");
    text.textContent = finding.text;
    item.append(mark, title, text);
    return item;
  }));
}

// ---- The quiz ----
let quiz = null;
let examples = null;
let askedForExamples = false;
let chosen = null;     // the example whose story is shown
let choseIt = false;   // true once the reader has picked one
let followNow = true;  // false while the reader looks at an earlier quiz
let filter = "all";

async function showQuiz(latest) {
  quiz = latest;
  if (!examples) {
    if (askedForExamples) return;
    askedForExamples = true;
    try {
      const received = window.SAVED ? window.SAVED.examples : await (await fetch("examples")).json();
      makeTiles(received);
      examples = received;
    } catch {
      askedForExamples = false;
      return;
    }
    $("quiz").hidden = false;
    document.querySelector("main").classList.add("wide");
    redrawCharts();
  }
  const newest = quiz.rounds.length - 1;
  const step = followNow ? null : Number($("when").dataset.step);
  $("when").max = newest;
  // Older quizzes get thinned out, so find the moment again by its step.
  $("when").value = followNow ? newest : quiz.rounds.reduce((best, r, i) => r.step <= step ? i : best, 0);
  drawQuiz();
}

function fill(box, example, number) {
  let inside;
  if (example.picture) {
    inside = document.createElement("img");
    inside.src = example.picture;
    inside.alt = "";
  } else {
    inside = document.createElement("span");
    inside.textContent = example.words || "#" + (number + 1);
  }
  box.replaceChildren(inside);
}

function makeTiles(list) {
  if (list.some(e => e.words)) {
    $("tiles").classList.add("words");
    $("tiles").style.setProperty("--tile", "180px");
  } else if (list.some(e => e.answer.length > 3)) {
    $("tiles").style.setProperty("--tile", "76px");
  }
  $("tiles").replaceChildren(...list.map((example, i) => {
    const tile = document.createElement("button");
    tile.className = "tile";
    const thing = document.createElement("div");
    thing.className = "thing";
    fill(thing, example, i);
    const guess = document.createElement("span");
    guess.className = "guess";
    tile.append(thing, guess);
    tile.onclick = () => { chosen = i; choseIt = true; drawQuiz(); };
    return tile;
  }));
}

function drawQuiz() {
  const now = Number($("when").value), round = quiz.rounds[now];
  const isRight = i => round.guesses[i] === examples[i].answer;
  const count = n => n.toLocaleString("en");
  const moment = round.step ? "Step " + count(round.step) : "Before training";

  $("right").textContent = count(round.right);
  $("total").textContent = "of " + count(quiz.total) + " right";
  $("moment").textContent = moment;
  $("when").dataset.step = round.step;
  $("when").setAttribute("aria-valuetext", moment);

  // Until the reader picks one, show an example that started wrong and is now right.
  if (!choseIt) {
    const first = quiz.rounds[0].guesses, last = quiz.rounds[quiz.rounds.length - 1].guesses;
    const learned = i => first[i] !== examples[i].answer && last[i] === examples[i].answer;
    if (chosen === null || !learned(chosen)) {
      const found = examples.findIndex((_, i) => learned(i));
      if (found >= 0) chosen = found;
      else if (chosen === null) chosen = 0;
    }
  }

  let right = 0;
  [...$("tiles").children].forEach((tile, i) => {
    const ok = isRight(i);
    right += ok;
    tile.classList.toggle("wrong", !ok);
    tile.hidden = filter !== "all" && (filter === "right") !== ok;
    tile.setAttribute("aria-pressed", i === chosen);
    tile.lastChild.textContent = (ok ? "" : "✗ ") + round.guesses[i];
    const about = "It said " + round.guesses[i] + (ok ? ", which is right." : ". The answer is " + examples[i].answer + ".");
    tile.title = about;
    tile.setAttribute("aria-label", "Example " + (i + 1) + ". " + about);
  });

  const totals = { all: examples.length, right, wrong: examples.length - right };
  const names = { all: "All", right: "Right", wrong: "Wrong" };
  for (const tab of $("tabs").children) {
    tab.textContent = names[tab.dataset.show] + " " + totals[tab.dataset.show];
    tab.setAttribute("aria-pressed", tab.dataset.show === filter);
  }
  if (quiz.total > examples.length) $("tabs").title = "Showing the first " + examples.length + " examples.";
  $("none").hidden = totals[filter] > 0;

  fill($("story-thing"), examples[chosen], chosen);
  $("story-answer").textContent = "The right answer is " + examples[chosen].answer + ".";
  $("story-text").textContent = quiz.stories[chosen];

  // Its answers in order, without repeats: 1 → 9 → 7
  const answers = quiz.rounds.map(r => r.guesses[chosen]).filter((g, i, all) => g !== all[i - 1]);
  const parts = [];
  if (answers.length > 8) parts.push(["i", "…"]);
  answers.slice(-8).forEach((g, i) => {
    if (i || parts.length) parts.push(["i", "→"]);
    parts.push(["span", g, g === examples[chosen].answer]);
  });
  $("story-path").replaceChildren(...parts.map(([kind, text, ok]) => {
    const node = document.createElement(kind);
    node.textContent = kind === "i" ? text : text + (ok ? " ✓" : " ✗");
    if (kind === "span") node.className = ok ? "ok" : "bad";
    return node;
  }));
}

function goTo(round) {
  $("when").value = round;
  followNow = $("when").value === $("when").max;
  drawQuiz();
  drawLoss();
}

let playing = null;
function stopPlaying() {
  clearInterval(playing);
  playing = null;
  $("play").textContent = "▶";
  $("play").setAttribute("aria-label", "Play from the start");
}
$("play").addEventListener("click", () => {
  if (playing) return stopPlaying();
  $("play").textContent = "❚❚";
  $("play").setAttribute("aria-label", "Pause");
  goTo(0);
  playing = setInterval(() => {
    goTo(Number($("when").value) + 1);
    if (followNow) stopPlaying();
  }, 250);
});
$("when").addEventListener("input", () => {
  stopPlaying();
  goTo($("when").value);
});
$("tabs").addEventListener("click", event => {
  if (!event.target.dataset.show) return;
  filter = event.target.dataset.show;
  drawQuiz();
});

$("save").addEventListener("click", async event => {
  event.preventDefault();
  let page;
  try {
    page = await (await fetch("replay")).blob();
  } catch {
    $("save").textContent = "Start the program again to save";
    return;
  }
  const link = document.createElement("a");
  link.href = URL.createObjectURL(page);
  link.download = ($("name").textContent.replace(/[^\p{L}\p{N}]+/gu, "-").replace(/^-|-$/g, "") || "my-run") + ".html";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 10000);
});

async function update() {
  try {
    const response = await fetch("data");
    const body = await response.text();
    failures = 0;
    everConnected = true;
    if (body !== last) {
      last = body;
      const data = JSON.parse(body);
      ended = data.state !== "training";
      show(data);
    }
  } catch {
    failures++;
    // Once training is over, a missing program is expected. Keep the last result.
    if (failures >= 3 && !ended) {
      if (everConnected) say("ended", "Training stopped", "The training program has closed. This is the last thing it sent.");
      else say("waiting", "Can't find your training program", "Start it again and this page will connect by itself.");
    }
  }
  setTimeout(update, failures || ended ? 2000 : 500);
}

$("numbers").addEventListener("toggle", fillTable);
if (window.SAVED) {
  $("save").hidden = true;
  show(window.SAVED.data);
} else {
  update();
}
