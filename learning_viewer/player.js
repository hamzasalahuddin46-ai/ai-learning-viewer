// The play button and slider that move through time. The quiz and the chat each have one.
const players = [];
let used = null;     // the player the reader touched last, which the keyboard moves
let looking = null;  // the player showing an earlier moment, which the loss graph marks

function makePlayer(root, speed, draw) {
  const play = root.querySelector(".play"), slider = root.querySelector("input[type=range]");
  const ticks = root.querySelector(".ticks"), chips = root.querySelector(".moments");
  const player = { rounds: [], now: 0, step: null, following: true };  // following: stay on the newest
  let playing = null;
  let marks = "";

  function show(now) {
    const round = player.rounds[now];
    const moment = round.step ? "Step " + round.step.toLocaleString("en") : "Before training";
    player.now = now;
    player.step = round.step;
    slider.value = now;
    slider.setAttribute("aria-valuetext", moment);
    root.querySelector("output").textContent = moment;
    draw();
  }

  function goTo(now) {
    player.following = now >= player.rounds.length - 1;
    if (!player.following) looking = player;
    else if (looking === player) looking = null;
    show(Math.min(now, player.rounds.length - 1));
    drawLoss();
  }

  function stop() {
    clearInterval(playing);
    playing = null;
    play.textContent = "▶";
    play.setAttribute("aria-label", "Play from the start");
  }

  function toggle() {
    used = player;
    if (playing) return stop();
    play.textContent = "❚❚";
    play.setAttribute("aria-label", "Pause");
    goTo(0);
    playing = setInterval(() => {
      goTo(player.now + 1);
      if (player.following) stop();
    }, speed);
  }

  // Moments worth a look: a tick on the slider, and a button that says what happened.
  function showMoments(moments) {
    const last = player.rounds.length - 1;
    const at = moments.map(m => {
      const i = player.rounds.findIndex(r => r.step >= m.step);
      return i < 0 ? last : i;
    });
    const signature = JSON.stringify([moments, at, last]);
    if (signature === marks) return;  // rebuilding would drop keyboard focus
    marks = signature;
    chips.hidden = !moments.length;
    ticks.replaceChildren(...at.map((i, n) => {
      const tick = document.createElement("i");
      tick.className = moments[n].kind;
      tick.style.left = 100 * i / Math.max(1, last) + "%";
      return tick;
    }));
    chips.replaceChildren(...moments.map((m, n) => {
      const button = document.createElement("button");
      const dot = document.createElement("i");
      dot.className = m.kind;
      button.append(dot, "Step " + m.step.toLocaleString("en") + ": " + m.text);
      button.onclick = () => player.jump(at[n]);
      return button;
    }));
  }

  play.addEventListener("click", toggle);
  slider.addEventListener("input", () => {
    player.jump(Number(slider.value));
  });

  player.jump = now => {
    used = player;
    stop();
    goTo(Math.max(0, now));
  };
  player.toggle = toggle;
  player.owns = node => root.contains(node);
  player.isShown = () => !root.hidden;
  player.update = (rounds, moments) => {
    player.rounds = rounds;
    slider.max = rounds.length - 1;
    // Older rounds get thinned out, so find the moment again by its step.
    show(player.following ? rounds.length - 1 : rounds.reduce((best, r, i) => r.step <= player.step ? i : best, 0));
    showMoments(moments);
  };
  player.redraw = () => show(player.now);
  players.push(player);
  return player;
}

// Left and right move through time, and space plays or pauses.
document.addEventListener("keydown", event => {
  if (event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
  const player = used || players.find(p => p.isShown());
  const on = event.target, slider = on.type === "range";
  if (!player || !player.rounds.length || on.closest(".chart")) return;
  const move = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
  if (move && on.tagName !== "INPUT") player.jump(player.now + move);
  // Until a slider has been used, space scrolls the page as usual.
  else if (event.key === " " && (slider || (used && on === document.body))) {
    (slider ? players.find(p => p.owns(on)) : player).toggle();
  } else return;
  event.preventDefault();
});
