/* Neon Arcade — Higher or Lower (browser port).
   Mirrors arcade/games/higherlower.py: same rules, same tuning tables. */

const HL_LIVES = 3;
const HL_REVEAL_TIME = 0.85;
const HL_THINK_TIME = { Beginner: 25.0, Mid: 15.0, Expert: 9.0 };
const HL_BIG_W = Cards.CARD_W * 2, HL_BIG_H = Cards.CARD_H * 2;

Arcade.register("higherlower", {
  title: "Higher or Lower",
  icon: "🔼",
  color: "#5adcff",
  tagline: "Guess the next card rank",
  help: "↑/W higher · ↓/S lower — equal rank pushes; beat the clock",

  start(canvas, ctx, input, api) {
    const W = canvas.width, H = canvas.height;
    const level = Arcade.normalizeLevel(api.difficulty);
    const sparks = new Arcade.Sparks();

    let deck, current, reveal, outcome, streak, bestStreak, lives;
    let phase, timer, message, score, over, status, time;

    function drawCardFromDeck() {                 // pop, reshuffling if worn
      if (!deck.length) deck = Cards.newDeck();
      return deck.pop();
    }

    function reset() {
      deck = Cards.newDeck();
      current = drawCardFromDeck();
      reveal = null; outcome = null;
      streak = 0; bestStreak = 0; lives = HL_LIVES;
      phase = "guess"; timer = HL_THINK_TIME[level];
      message = ""; score = 0; over = false; status = ""; time = 0;
    }
    reset();

    function guess(higher) {
      const nxt = drawCardFromDeck();
      reveal = nxt;
      outcome = nxt[0] === current[0] ? "push"
              : (nxt[0] > current[0]) === higher ? "win" : "lose";
      phase = "reveal"; timer = HL_REVEAL_TIME;
    }

    function apply() {                            // settle the pending outcome
      const out = outcome;
      outcome = null;
      if (out === "win") {
        streak++; bestStreak = Math.max(bestStreak, streak);
        const gain = 10 * streak;
        score += gain;
        current = reveal;
        message = `+${gain} — streak ×${streak}`;
        sparks.burst(W / 2, 250, "#8cffaa", 18, 300);
      } else if (out === "push") {
        current = reveal;
        message = "Same rank — push, guess again";
      } else {                                    // lose or timeout
        lives--; streak = 0;
        message = out === "timeout" ? "Time's up!"
                : `${Cards.rankLabel(reveal[0])} — wrong call!`;
        if (out !== "timeout") current = reveal;
        if (lives <= 0) {
          over = true;
          status = `Out of lives after a best streak of ${bestStreak}`
                 + ` — scored ${score}.`;
        }
      }
      reveal = null; phase = "guess"; timer = HL_THINK_TIME[level];
    }

    function bigCard(card, cx, cy) {
      Cards.drawCard(ctx, cx - HL_BIG_W / 2, cy - HL_BIG_H / 2,
                     HL_BIG_W, HL_BIG_H, card, false);
    }

    // Demo bot: calls the side with more ranks still unseen above/below the
    // current card — low cards say higher, high cards say lower (mirrors
    // higherlower.py demo_update).
    let react = 0;
    function demoBot(dt) {
      if (over || phase !== "guess") return;
      react -= dt;
      if (react > 0) return;
      react = 0.5 + Math.random() * 0.9;
      input.tapped.push(current[0] <= 7 ? "ArrowUp" : "ArrowDown");
    }

    const loop = Arcade.createLoop(dt => {
      if (over) { sparks.update(dt); return; }
      time += dt;
      timer -= dt;
      if (timer <= 0) {
        if (phase === "reveal") apply();
        else {                                    // guess phase timed out
          outcome = "timeout"; reveal = null;
          phase = "reveal"; timer = HL_REVEAL_TIME;
        }
      }
      if (api.demo) demoBot(dt);
      if (phase === "guess") {
        for (const c of input.drainClicks()) {
          if (c.y >= 492 && c.y <= 546) guess(c.x < W / 2);
        }
        for (const k of input.drainTaps()) {
          if (k === "ArrowUp" || k === "KeyW") guess(true);
          else if (k === "ArrowDown" || k === "KeyS") guess(false);
        }
      } else input.drainClicks(), input.drainTaps();
      sparks.update(dt);
      if (over) api.gameOver(status, score);
    }, draw);

    function draw() {
      const grad = ctx.createLinearGradient(0, 0, 0, H);
      grad.addColorStop(0, "#121030"); grad.addColorStop(1, "#201642");
      ctx.fillStyle = grad; ctx.fillRect(0, 0, W, H);

      Arcade.text(ctx, `SCORE ${score}`, 110, 26, 26, "#fff", "left", true);
      Arcade.text(ctx, `STREAK ×${streak}`, 110, 56, 20,
                  streak ? "#ffaa50" : "#9696be", "left");

      for (let i = 0; i < HL_LIVES; i++) {        // lives as little hearts
        Cards.drawSuit(ctx, "H", W / 2 - 34 + i * 34, 30, 12,
                       i < lives ? Cards.RED : "#463c5a");
      }

      if (phase === "guess") {                    // countdown, pulsing when low
        const t = Math.max(0, timer);
        let col = "#aadcff";
        if (t <= 5) col = Math.floor(time * 4) % 2 === 0 ? "#ff5a6e"
                                                          : "#ffaab4";
        Arcade.text(ctx, `${Math.ceil(t)}s`, W / 2, 66, 30, col, "center",
                    true);
      }

      if (phase === "reveal" && reveal) {
        bigCard(current, W / 2 - 110, 250);
        bigCard(reveal, W / 2 + 110, 250);
        const verdict = { win: "CORRECT!", lose: "WRONG!", push: "PUSH",
                          timeout: "TIME'S UP!" }[outcome];
        const vcol = { win: "#8cffaa", lose: "#ff6e78", push: "#ffcd46",
                       timeout: "#ff6e78" }[outcome];
        Arcade.text(ctx, verdict, W / 2, 408, 30, vcol, "center", true);
      } else {
        bigCard(current, W / 2, 250);
      }

      if (message && phase === "guess")
        Arcade.text(ctx, message, W / 2, 408, 20, "#bec8eb");

      for (let k = 0; k < 3; k++)                 // deck pile + count
        Cards.drawCard(ctx, W - 150 + k * 3, 190 + k * 3, Cards.CARD_W,
                       Cards.CARD_H, null, true);
      Arcade.text(ctx, `DECK ${deck.length}`, W - 114, 320, 18, "#aab4dc");

      if (phase === "guess") {                    // the two call buttons
        const bw = 210, gap = 36, x0 = W / 2 - bw - gap / 2;
        for (const [label, bx] of [["HIGHER  ↑", x0], ["LOWER  ↓", x0 + bw + gap]]) {
          Arcade.fillRoundRect(ctx, bx, 492, bw, 54, 14, "#283c6e");
          ctx.strokeStyle = "#5adcff"; ctx.lineWidth = 2;
          Arcade.roundRect(ctx, bx + 1, 493, bw - 2, 52, 13);
          ctx.stroke();
          Arcade.text(ctx, label, bx + bw / 2, 519, 22, "#dcf0ff", "center",
                      true);
        }
      }

      Arcade.text(ctx, "↑ / W higher   ·   ↓ / S lower   ·   equal rank pushes",
                  W / 2, H - 26, 16, "#96a0c8");
      sparks.draw(ctx);
      Arcade.speedBadge(ctx, level, W - 18, 26, "right");
    }

    return loop;
  },
});