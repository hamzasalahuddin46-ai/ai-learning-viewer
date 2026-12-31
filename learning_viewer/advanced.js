// The advanced view: details, settings, extra metrics and comparing runs.

const COLORS = ["var(--series-1)", "var(--series-2)", "var(--series-3)", "var(--series-4)"];
const bothChart = makeChart($("both-chart"), { label: "Graph of the loss on practice and on the quiz" });
const compareChart = makeChart($("compare-chart"), { label: "Graph comparing the loss of several runs" });
const metricCharts = Object.create(null);  // so a metric can have any name
let advanced = false;
let current = null;            // the newest data from the training program
let others = [];               // earlier runs
const compared = new Map();    // which of them are on the graph, and their colour
let choseRuns = false;
let runsAskedAt = 0;

function make(kind, text, className) {
  const node = document.createElement(kind);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

const whole = n => n.toLocaleString("en");
const orDash = value => value === null || value === undefined ? "–" : typeof value === "number" ? format(value) : String(value);

function duration(seconds) {
  const s = Math.floor(seconds);
  if (s < 60) return s + " sec";
  if (s < 3600) return Math.floor(s / 60) + " min " + s % 60 + " sec";
  return Math.floor(s / 3600) + " hr " + Math.floor(s % 3600 / 60) + " min";
}

function showLegend(box, series) {
  box.replaceChildren(...series.map(s => {
    const item = make("span");
    const key = make("span", undefined, "key");
    key.style.background = s.color;
    item.append(key, s.name);
    return item;
  }));
}

function showAdvanced(data) {
  current = data;
  if (!advanced) return;
  showStats(data);
  showBoth(data);
  showMixups(data.quiz && data.quiz.mixups);
  showSettings(data.settings);
  showMetrics(data.metrics);
  showComparison();
  $("compare").hidden = Boolean(window.SAVED);
  if (!window.SAVED && Date.now() - runsAskedAt > 10000) loadRuns();
}

function showStats({ run, latest }) {
  const stats = [
    ["Latest loss", orDash(latest), "this one step"],
    ["Loss at the end", orDash(run.final_loss), "average of the last tenth"],
    ["Speed", run.seconds > 0 ? format(run.steps / run.seconds) : "–", "steps per second"],
  ];
  if (run.quiz) stats.push(["Best quiz", whole(run.quiz.best) + " of " + whole(run.quiz.total),
    run.quiz.best_step ? "at step " + whole(run.quiz.best_step) : "before training"]);
  if (run.state === "training") stats[1][0] = "Recent loss";
  $("stats").replaceChildren(...stats.map(([name, value, about]) => {
    const box = make("div"), number = make("dd", value);
    number.append(make("small", about));
    box.append(make("dt", name), number);
    return box;
  }));
}

function showBoth({ run, points }) {
  const losses = run.quiz ? run.quiz.losses : [];
  $("both").hidden = losses.length < 2 || !points.length;
  if ($("both").hidden) return;
  const series = [
    { name: "Practice", color: COLORS[0], points },
    { name: "Quiz", color: COLORS[1], points: losses },
  ];
  showLegend($("both-legend"), series);
  bothChart(series);
}

// Every right answer against every answer the model gave.
function showMixups(mixups) {
  $("mixup-card").hidden = !mixups || !mixups.table;
  if ($("mixup-card").hidden) return;
  const { labels, table } = mixups;
  const most = Math.max(1, ...table.flatMap((row, i) => row.filter((_, j) => i !== j)));
  const head = make("tr"), corner = make("th", "Right answer");
  corner.scope = "col";
  head.append(corner, ...labels.map(label => {
    const cell = make("th", "Said " + label);
    cell.scope = "col";
    return cell;
  }));
  const rows = table.map((counts, i) => {
    const row = make("tr"), name = make("th", labels[i]);
    name.scope = "row";
    row.append(name, ...counts.map((count, j) => {
      const cell = make("td", count ? whole(count) : "·", i === j ? "same" : "");
      if (count && i !== j) {
        cell.style.background = "color-mix(in srgb, var(--critical) " + Math.round(10 + 30 * count / most) + "%, transparent)";
      }
      return cell;
    }));
    return row;
  });
  const top = make("thead"), body = make("tbody");
  top.append(head);
  body.append(...rows);
  $("mixup-table").replaceChildren(top, body);
}

function showSettings(settings) {
  const names = Object.keys(settings);
  $("settings-help").textContent = names.length ? "What was chosen for this run."
    : "None yet. Add them in your code, for example: watch(\"My run\", settings={\"learning rate\": 0.02})";
  $("settings-list").replaceChildren(...names.flatMap(name => [make("dt", name), make("dd", orDash(settings[name]))]));
}

function showMetrics(metrics) {
  for (const [name, points] of Object.entries(metrics)) {
    if (!points.length) continue;
    if (!metricCharts[name]) {
      const card = make("section", undefined, "card"), now = make("p"), box = make("div", undefined, "chart");
      card.append(make("h3", name.replaceAll("_", " ")), now, box);
      $("settings").before(card);
      metricCharts[name] = { now, update: makeChart(box, { label: "Graph of " + name, startAtZero: false }) };
    }
    metricCharts[name].now.textContent = "Now " + format(points[points.length - 1][1]);
    metricCharts[name].update([{ name: name.replaceAll("_", " "), color: COLORS[0], points }]);
  }
}

// ---- Comparing runs ----

async function loadRuns() {
  runsAskedAt = Date.now();
  try {
    others = await (await fetch("runs")).json();
  } catch {
    return;  // the training program has closed; keep what we have
  }
  for (const id of compared.keys()) if (!others.some(r => r.id === id)) compared.delete(id);
  // Start with the previous run, so there is something to see.
  if (!choseRuns && !compared.size && others.length) compared.set(others[0].id, COLORS[1]);
  showComparison();
}

function runName(run) {
  const when = new Date(run.started * 1000);
  const today = when.toDateString() === new Date().toDateString();
  const time = when.toLocaleTimeString([], { hour: "numeric", minute: "2-digit", second: "2-digit" });
  return run.name + ", " + (today ? "" : when.toLocaleDateString([], { month: "short", day: "numeric" }) + " ") + time;
}

// Quiz scores only compare when the quizzes were the same size.
const sameQuiz = runs => Boolean(runs[0].quiz) && runs.every(r => r.quiz && r.quiz.total === runs[0].quiz.total);
const hasLoss = run => typeof run.final_loss === "number";

// The runs that did best, or none if they can't be compared fairly.
function bestRuns(runs) {
  if (runs.length < 2) return [];
  const score = sameQuiz(runs) ? r => r.quiz.right : runs.every(hasLoss) ? r => -r.final_loss : null;
  if (!score) return [];
  const top = Math.max(...runs.map(score));
  const best = runs.filter(r => score(r) === top);
  return best.length === runs.length ? [] : best;
}

// How one run differs from this one, in words.
function difference(run, mine) {
  const parts = [];
  if (sameQuiz([mine, run])) {
    const gap = run.quiz.right - mine.quiz.right;
    parts.push(gap ? whole(Math.abs(gap)) + (gap > 0 ? " more right" : " fewer right") : "the same quiz score");
  }
  if (hasLoss(run) && hasLoss(mine)) {
    const gap = run.final_loss - mine.final_loss;
    parts.push(gap ? "loss " + format(Math.abs(gap)) + (gap < 0 ? " lower" : " higher") : "the same loss");
  }
  const value = (r, name) => Object.hasOwn(r.settings, name) ? orDash(r.settings[name]) : "not given";
  const changed = [...new Set([...Object.keys(mine.settings), ...Object.keys(run.settings)])]
    .filter(name => value(run, name) !== value(mine, name))
    .map(name => name + " was " + value(run, name) + " (this run: " + value(mine, name) + ")");
  return (parts.join(", ") || "no results to compare") + ". "
    + (changed.length ? "Settings that differ: " + changed.join(", ") + "." : "Same settings.");
}

function verdict(runs) {
  if (runs.length < 2) return "";
  if (!sameQuiz(runs)) {
    const [best] = bestRuns(runs);
    return best ? (best === runs[0] ? "This run" : runName(best)) + " had the lowest loss at the end: "
      + format(best.final_loss) + ". That is only a fair test if they practised on the same examples." : "";
  }
  const total = runs[0].quiz.total;
  const top = Math.max(...runs.map(r => r.quiz.right));
  const best = runs.filter(r => r.quiz.right === top);
  const score = whole(top) + " of " + whole(total) + " right at the end.";
  if (best.length === runs.length) return "They did equally well on the quiz: " + score;
  if (best.length > 1) return best.length + " runs share the best quiz score: " + score;
  return (best[0] === runs[0] ? "This run" : runName(best[0])) + " did best on the quiz: " + score;
}

function showComparison() {
  if (!current) return;
  const mine = current.run;
  $("compare-body").hidden = !others.length;
  $("compare-help").textContent = others.length ? "Tick up to three earlier runs to see them on the graph."
    : "Nothing to compare yet. Every run is saved, so your next one will show this one here.";
  if (!others.length) return;

  const picked = others.filter(r => compared.has(r.id));
  $("verdict").textContent = verdict([mine, ...picked]);
  $("verdict").hidden = !$("verdict").textContent;
  const best = bestRuns([mine, ...picked]);
  $("differences").replaceChildren(...picked.map(r => {
    const item = make("li");
    item.append(make("strong", runName(r) + ": "), difference(r, mine));
    return item;
  }));
  const series = [{ name: "This run", color: COLORS[0], points: mine.points },
    ...picked.map(r => ({ name: runName(r), color: compared.get(r.id), points: r.points }))];
  showLegend($("compare-legend"), series);
  compareChart(series);

  // Rebuilding the table would drop keyboard focus, so only do it when something changed.
  const all = [mine, ...others];
  const settings = [...new Set([mine, ...picked].flatMap(r => Object.keys(r.settings)))];
  const rows = all.map(r => [r.quiz ? whole(r.quiz.right) + " of " + whole(r.quiz.total) : "–", orDash(r.final_loss),
    whole(r.steps || 0), duration(r.seconds || 0), ...settings.map(s => orDash(Object.hasOwn(r.settings, s) ? r.settings[s] : null))]);
  const signature = JSON.stringify([rows, [...compared], all.map(r => r.state), best.map(r => r.id)]);
  const table = $("compare-table");
  if (table.dataset.signature === signature) return;
  table.dataset.signature = signature;
  const focused = document.activeElement && document.activeElement.dataset.run;

  const head = make("thead"), titles = make("tr");
  for (const title of ["Run", "Quiz at the end", "Loss at the end", "Steps", "Time", ...settings]) {
    const cell = make("th", title);
    cell.scope = "col";
    titles.append(cell);
  }
  head.append(titles);

  const body = make("tbody");
  all.forEach((run, i) => {
    const row = make("tr"), cell = make("th"), label = make("label"), key = make("span", undefined, "key");
    const box = make("input");
    const color = i ? compared.get(run.id) : COLORS[0];
    cell.scope = "row";
    box.type = "checkbox";
    box.checked = Boolean(color);
    box.disabled = !i || (!color && compared.size === 3);
    box.dataset.run = run.id;
    box.onchange = () => choose(run.id, box.checked);
    row.classList.toggle("on", Boolean(color));
    key.style.background = color || "none";
    label.append(box, key, i ? runName(run) + (run.state === "finished" ? "" : run.state === "training" ? " (still training)" : " (stopped early)") : "This run");
    if (best.includes(run)) label.append(make("span", "★ Best", "best"));
    cell.append(label);
    row.append(cell);
    rows[i].forEach((text, column) => {
      const data = make("td", text);
      if (i && column >= 4 && text !== rows[0][column]) data.className = "differs";
      row.append(data);
    });
    body.append(row);
  });
  table.replaceChildren(head, body);
  if (focused) [...table.querySelectorAll("input")].find(b => b.dataset.run === focused)?.focus();
}

function choose(id, on) {
  choseRuns = true;
  if (on) compared.set(id, COLORS.slice(1).find(c => ![...compared.values()].includes(c)));
  else compared.delete(id);
  showComparison();
}

// ---- Switching between simple and advanced ----

function setView(name) {
  advanced = name === "advanced";
  $("advanced").hidden = !advanced;
  document.querySelector("main").classList.toggle("advanced", advanced);
  for (const button of $("view").children) button.setAttribute("aria-pressed", button.dataset.view === name);
  try { localStorage.setItem("view", name); } catch { /* private window: just don't remember */ }
  redrawCharts();
  if (current) showAdvanced(current);
}

$("view").addEventListener("click", event => {
  if (event.target.dataset.view) setView(event.target.dataset.view);
});
let remembered = null;
try { remembered = localStorage.getItem("view"); } catch { /* same */ }
if (remembered === "advanced") setView("advanced");
