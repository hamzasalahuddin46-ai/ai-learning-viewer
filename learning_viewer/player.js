// The play button and slider that move through time. The quiz and the chat each have one.
let looking = null;  // the player showing an earlier moment, which the loss graph marks

function makePlayer(root, speed, draw) {
  const play = root.querySelector(".play"), slider = root.querySelector("input[type=range]");
  const player = { rounds: [], now: 0, step: null, following: true };  // following: stay on the newest
  let playing = null;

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

  play.addEventListener("click", () => {
    if (playing) return stop();
    play.textContent = "❚❚";
    play.setAttribute("aria-label", "Pause");
    goTo(0);
    playing = setInterval(() => {
      goTo(player.now + 1);
      if (player.following) stop();
    }, speed);
  });
  slider.addEventListener("input", () => {
    stop();
    goTo(Number(slider.value));
  });

  player.update = rounds => {
    player.rounds = rounds;
    slider.max = rounds.length - 1;
    // Older rounds get thinned out, so find the moment again by its step.
    show(player.following ? rounds.length - 1 : rounds.reduce((best, r, i) => r.step <= player.step ? i : best, 0));
  };
  player.redraw = () => show(player.now);
  return player;
}
