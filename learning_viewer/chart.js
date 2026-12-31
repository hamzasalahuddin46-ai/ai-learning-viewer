// One line graph, used everywhere on the page.
//
//   const update = makeChart(box, { label: "Graph of the loss" });
//   update([{ name: "Loss", color: "blue", points: [[step, value], ...] }]);

const $ = id => document.getElementById(id);
const SVG = "http://www.w3.org/2000/svg";
const MAX_DRAWN = 120;
const allCharts = [];

// Averages neighbouring points so the direction is easy to see.
function smooth(points) {
  const size = Math.ceil(points.length / MAX_DRAWN);
  const out = [];
  for (let i = 0; i < points.length; i += size) {
    const group = points.slice(i, i + size);
    out.push([group[group.length - 1][0], group.reduce((sum, p) => sum + p[1], 0) / group.length]);
  }
  return out;
}

function format(value) {
  if (value !== 0 && (Math.abs(value) < 0.0001 || Math.abs(value) >= 1e9)) return value.toExponential(1);
  if (Math.abs(value) < 1) return value.toLocaleString("en", { maximumSignificantDigits: 3 });
  return value.toLocaleString("en", { maximumFractionDigits: 2 });
}

function niceStep(range, count) {
  const rough = range / count, power = 10 ** Math.floor(Math.log10(rough));
  return [1, 2, 5, 10].find(n => n * power >= rough) * power;
}

const nearest = (points, step) => points.reduce((best, p) => Math.abs(p[0] - step) < Math.abs(best[0] - step) ? p : best);

// startAtZero: right for a loss; other numbers may need a closer look.
function makeChart(box, { label, startAtZero = true }) {
  let series = [];
  let picked = null;     // the step the reader is looking at
  let marker = null;     // a step to point out, when playing back
  let stepAt = () => 0;  // turns a position into a step
  box.tabIndex = 0;
  box.setAttribute("role", "img");
  box.setAttribute("aria-label", label + ". Use the left and right arrow keys to read values.");
  const svg = document.createElementNS(SVG, "svg");
  svg.setAttribute("aria-hidden", "true");
  const tip = document.createElement("div");
  tip.className = "tip";
  tip.hidden = true;
  box.append(svg, tip);

  function add(name, attributes, text) {
    const node = document.createElementNS(SVG, name);
    const { color, ...rest } = attributes;
    if (color) node.style[name === "path" ? "stroke" : "fill"] = color;  // the page's rules block style="..."
    for (const key in rest) node.setAttribute(key, rest[key]);
    if (text !== undefined) node.textContent = text;
    svg.append(node);
  }

  function draw() {
    svg.replaceChildren();
    tip.hidden = true;
    const width = box.clientWidth, height = box.clientHeight;
    if (!series.length || !width) return;

    const values = series.flatMap(s => s.points.map(p => p[1]));
    let low = Math.min(...values), high = Math.max(...values);
    if (startAtZero) { low = Math.min(0, low); high = Math.max(0, high); }
    if (high === low) { const room = Math.abs(high) / 2 || 1; high += room; low -= startAtZero ? 0 : room; }
    const gap = niceStep(high - low, 4);
    low = Math.floor(low / gap) * gap;
    high = Math.ceil(high / gap) * gap;
    const ticks = [];
    for (let i = 0; i <= Math.round((high - low) / gap); i++) ticks.push(Number((low + i * gap).toPrecision(6)));
    const labels = ticks.map(format);

    const left = 14 + 7.5 * Math.max(...labels.map(l => l.length));
    const right = width - 8, top = 10, bottom = height - 28;
    const first = Math.min(...series.map(s => s.points[0][0]));
    const final = Math.max(...series.map(s => s.points[s.points.length - 1][0]));
    const y = v => bottom - (v - low) / (high - low) * (bottom - top);
    const x = s => final === first ? left : left + (s - first) / (final - first) * (right - left);
    if (marker !== null) marker = Math.max(first, Math.min(final, marker));
    stepAt = position => first + (position - left) / (right - left) * (final - first);

    ticks.forEach((t, i) => {
      add("line", { class: "grid", x1: left, x2: right, y1: y(t), y2: y(t) });
      add("text", { x: left - 8, y: y(t) + 4, "text-anchor": "end" }, labels[i]);
    });
    add("text", { x: left, y: height - 6 }, "Start");
    add("text", { x: right, y: height - 6, "text-anchor": "end" }, "Step " + final.toLocaleString("en"));

    for (const s of series) {
      const path = s.points.map(p => x(p[0]).toFixed(1) + "," + y(p[1]).toFixed(1)).join("L");
      add("path", { class: "loss", color: s.color, d: "M" + path });
    }

    if (picked === null && marker !== null) {
      add("line", { class: "cross", x1: x(marker), x2: x(marker), y1: top, y2: bottom });
      for (const s of series) {
        const point = nearest(s.points, marker);
        add("circle", { class: "dot", color: s.color, cx: x(marker), cy: y(point[1]), r: 5 });
      }
      return;
    }

    if (picked === null) {
      for (const s of series) {
        const end = s.points[s.points.length - 1];
        add("circle", { class: "dot", color: s.color, cx: x(end[0]), cy: y(end[1]), r: 5 });
      }
      return;
    }

    // Snap to a real point, then show every line that reaches that step.
    const step = nearest(series.flatMap(s => s.points), picked)[0];
    add("line", { class: "cross", x1: x(step), x2: x(step), y1: top, y2: bottom });
    const lines = [];
    for (const s of series) {
      if (step > s.points[s.points.length - 1][0]) continue;
      const point = nearest(s.points, step);
      add("circle", { class: "dot", color: s.color, cx: x(point[0]), cy: y(point[1]), r: 5 });
      const line = document.createElement("div");
      const value = document.createElement("strong");
      value.textContent = format(point[1]);
      if (series.length > 1) {
        const key = document.createElement("span");
        key.className = "key";
        key.style.background = s.color;
        line.append(key);
      }
      line.append(value, s.name);
      lines.push(line);
    }
    const when = document.createElement("div");
    when.textContent = "around step " + step.toLocaleString("en");
    tip.replaceChildren(...lines, when);
    tip.hidden = false;
    const size = tip.offsetWidth, at = x(step);
    tip.style.left = (at + 12 + size > width ? Math.max(0, at - 12 - size) : at + 12) + "px";
  }

  box.addEventListener("pointermove", event => {
    picked = stepAt(event.clientX - box.getBoundingClientRect().left);
    draw();
  });
  const letGo = () => { picked = null; draw(); };
  box.addEventListener("pointerleave", letGo);
  box.addEventListener("blur", letGo);
  box.addEventListener("keydown", event => {
    const move = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (!move || !series.length) return;
    event.preventDefault();
    const steps = [...new Set(series.flatMap(s => s.points.map(p => p[0])))].sort((a, b) => a - b);
    const now = picked === null ? steps.length - 1 : steps.indexOf(nearest(steps.map(s => [s]), picked)[0]);
    picked = steps[Math.max(0, Math.min(steps.length - 1, now + move))];
    draw();
  });
  allCharts.push(draw);

  return (latest, mark = null) => {
    marker = mark;
    series = latest.filter(s => s.points.length).map(s => ({ ...s, points: smooth(s.points) }));
    draw();
  };
}

const redrawCharts = () => allCharts.forEach(draw => draw());
addEventListener("resize", redrawCharts);
