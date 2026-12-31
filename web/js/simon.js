/* Neon Arcade — Simon Says (browser port): repeat the growing light chain. */
Arcade.register("simon", {
  title: "Simon Says",
  icon: "🎮",
  color: "#be82ff",
  tagline: "Repeat the light sequence",
  help: "Watch the flashes, then press 1-4 or click the pads in order",

  start(canvas, ctx, input, api) {
    const W = canvas.width, H = canvas.height;
    const PAD_COLORS = ["#ff5a6e", "#78ff82", "#ffcd46", "#5ab4ff"];
    const PAD_SIZE = 160, PAD_GAP = 18;

    // How long each pad flashes and the pause between flashes.
    const SPEED = {
      Beginner: { flash: 0.55, gap: 0.28 },
      Mid: { flash: 0.40, gap: 0.18 },
      Expert: { flash: 0.28, gap: 0.10 },
    };
    const READY_PAUSE = 0.85;                 // breather between rounds
    const level = Arcade.normalizeLevel(api.difficulty);
    const T = SPEED[level];

    const bx = (W - (2 * PAD_SIZE + PAD_GAP)) / 2;
    const pads = [];
    for (let i = 0; i < 4; i++)
      pads.push({ x: bx + (i % 2) * (PAD_SIZE + PAD_GAP),
                  y: 190 + Math.floor(i / 2) * (PAD_SIZE + PAD_GAP) });

    let seq, round, phase, timer, lit, inputPos, showIdx, score, over, status, t;
    const sparks = new Arcade.Sparks();

    function reset() {
      seq = [Math.floor(Math.random() * 4)];
      round = 1; phase = "ready"; timer = READY_PAUSE;
      lit = -1; inputPos = 0; showIdx = -1;
      score = 0; over = false; status = ""; t = 0;
    }

    function press(pad) {
      if (over) return;
      if (pad === seq[inputPos]) {
        lit = pad;
        timer = 0.18;                          // brief confirm flash
        sparks.burst(pads[pad].x + PAD_SIZE / 2, pads[pad].y + PAD_SIZE / 2,
                     PAD_COLORS[pad], 10);
        inputPos++;
        if (inputPos >= seq.length) {          // round complete!
          score += 10 * round;
          round++;
          seq.push(Math.floor(Math.random() * 4));
          phase = "ready"; timer = READY_PAUSE; inputPos = 0;
        }
      } else {
        over = true;
        status = `You broke the chain in round ${round}!`;
        sparks.burst(pads[pad].x + PAD_SIZE / 2, pads[pad].y + PAD_SIZE / 2,
                     "#ff5a5a", 26, 340);
      }
    }

    reset();

    // Demo bot: it just memorised the sequence — replay it with a short,
    // human-ish pause between presses (mirrors simon.py demo_update).
    let react = 0;
    function demoBot(dt) {
      if (over || phase !== "input") return;
      react -= dt;
      if (react > 0) return;
      const pad = seq[inputPos];
      react = 0.16 + Math.random() * 0.18;
      input.tapped.push("Digit" + (pad + 1));
    }

    const loop = Arcade.createLoop(dt => {
      t += dt;
      if (over) { sparks.update(dt); return; }
      timer -= dt;

      if (phase === "ready") {
        lit = -1;
        if (timer <= 0) { phase = "show"; showIdx = -1; timer = 0; }
      } else if (phase === "show") {
        if (timer <= 0) {
          if (lit >= 0) {                      // a flash just ended -> gap
            lit = -1; timer = T.gap;
          } else {                             // gap ended -> light the next pad
            const idx = showIdx + 1;
            if (idx >= seq.length) {           // your turn!
              phase = "input"; inputPos = 0;
            } else {
              showIdx = idx;
              lit = seq[idx]; timer = T.flash;
            }
          }
        }
      } else if (phase === "input") {
        if (lit >= 0 && timer <= 0) lit = -1;  // confirm flash expired
      }

      // --- player input: number keys or clicks on the pads ---------------
      if (api.demo) demoBot(dt);
      if (phase === "input") {
        for (const code of input.drainTaps()) {
          const m = /^Digit([1-4])$/.exec(code) || /^Numpad([1-4])$/.exec(code);
          if (m) press(Number(m[1]) - 1);
        }
        for (const c of input.drainClicks()) {
          for (let i = 0; i < 4; i++) {
            const p = pads[i];
            if (c.x >= p.x && c.x <= p.x + PAD_SIZE &&
                c.y >= p.y && c.y <= p.y + PAD_SIZE) { press(i); break; }
          }
        }
      } else {
        input.drainTaps(); input.drainClicks();   // don't let taps pile up
      }

      sparks.update(dt);
      if (over) api.gameOver(status, score);
    }, draw);

    function draw() {
      const g = ctx.createLinearGradient(0, 0, 0, H);
      g.addColorStop(0, "#100c2a"); g.addColorStop(1, "#1c123a");
      ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);

      for (let i = 0; i < 4; i++) {
        const p = pads[i], base = PAD_COLORS[i];
        const isLit = lit === i;
        ctx.globalAlpha = isLit ? 1 : 0.55;
        ctx.shadowColor = base; ctx.shadowBlur = isLit ? 30 : 0;
        Arcade.fillRoundRect(ctx, p.x, p.y, PAD_SIZE, PAD_SIZE, 22,
                             isLit ? base : shade(base, 0.32));
        ctx.shadowBlur = 0;
        ctx.strokeStyle = isLit ? "#fff" : shade(base, 0.5);
        ctx.lineWidth = 3;
        Arcade.roundRect(ctx, p.x, p.y, PAD_SIZE, PAD_SIZE, 22); ctx.stroke();
        ctx.globalAlpha = 1;
        Arcade.text(ctx, String(i + 1), p.x + PAD_SIZE / 2,
                    p.y + PAD_SIZE / 2, 30, isLit ? "#fff" : "#bebade");
      }

      sparks.draw(ctx);
      Arcade.text(ctx, `SCORE ${score}`, 24, 30, 26, "#fff", "left");
      const phaseText = { ready: "get ready…", show: "watch the lights",
                          input: "your turn!" }[phase] || "";
      const pulse = 0.6 + 0.4 * Math.sin(t * 6);
      Arcade.text(ctx, `ROUND ${round} — ${phaseText}`, W / 2, 66, 24,
                  `rgb(${190 * pulse + 40 | 0},${130 * pulse + 40 | 0},255)`);
      if (phase === "input") {                 // sequence progress dots
        const n = seq.length;
        const x0 = W / 2 - (n - 1) * 9;
        for (let k = 0; k < n; k++) {
          ctx.fillStyle = k < inputPos ? "#8cffaa" : "#5a558c";
          ctx.beginPath(); ctx.arc(x0 + k * 18, 560, 5, 0, Math.PI * 2);
          ctx.fill();
        }
      }
      Arcade.speedBadge(ctx, level, W - 90, 24);
    }

    // Multiply an #rrggbb color's channels by f (dim/lit pad shading).
    function shade(hex, f) {
      const n = parseInt(hex.slice(1), 16);
      const r = Math.min(255, ((n >> 16) & 255) * f) | 0;
      const g = Math.min(255, ((n >> 8) & 255) * f) | 0;
      const b = Math.min(255, (n & 255) * f) | 0;
      return `rgb(${r},${g},${b})`;
    }

    return loop;
  },
});