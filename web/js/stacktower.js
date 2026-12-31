/* Neon Arcade — Stack Tower (browser port): time the drop, build skyward. */
Arcade.register("stacktower", {
  title: "Stack Tower",
  icon: "🧱",
  color: "#ff9646",
  tagline: "Time the drop, build skyward",
  help: "Space / Enter / click to drop · perfect drops build combos · miss = over",

  start(canvas, ctx, input, api) {
    const W = canvas.width, H = canvas.height;
    const BLOCK_H = 30, START_W = 200;
    const GROUND_Y = 560, CAM_LINE = 260;

    // Slide speed, perfect-drop tolerance, and how much each placed block
    // speeds the next one up (capped).
    const SPEED = {
      Beginner: { speed: 150, tol: 10 },
      Mid: { speed: 210, tol: 7 },
      Expert: { speed: 290, tol: 5 },
    };
    const SPEED_RAMP = 0.02, RAMP_CAP = 0.8;   // shared: +2% per block
    const level = Arcade.normalizeLevel(api.difficulty);
    const T = SPEED[level];

    let history, cam, combo, debris, floaters, mover;
    let score, over, status, t;
    const sparks = new Arcade.Sparks();

    const levels = () => history.length;
    const stack = () => history[history.length - 1];
    const speed = () => T.speed * (1 + Math.min(RAMP_CAP, (levels() - 1) * SPEED_RAMP));
    const levelY = k => GROUND_Y - (k + 1) * BLOCK_H + cam;

    function spawnMover() {
      const w = stack()[1];
      const side = levels() % 2;            // alternate entry sides
      // Spawn just inside the edge so the block is always visible.
      mover = { x: side ? 0 : W - w, w: w, dir: side ? 1 : -1 };
    }

    function reset() {
      history = [[(W - START_W) / 2, START_W]];   // [x, w] per level
      cam = 0; combo = 0; debris = []; floaters = [];
      score = 0; over = false; status = ""; t = 0;
      spawnMover();
    }

    function drop() {
      if (over) return;
      const m = mover, [bx, bw] = stack();
      let newX = Math.max(m.x, bx);
      let newW = Math.min(m.x + m.w, bx + bw) - newX;
      if (newW <= 0) {                         // total miss — it's over
        over = true; status = "The tower crumbled!";
        sparks.burst(m.x + m.w / 2, levelY(levels()), "#ff785a", 30, 380);
        return;
      }

      const offset = Math.abs((m.x + m.w / 2) - (bx + bw / 2));
      if (offset <= T.tol) {                   // perfect — snap flush
        newX = bx; newW = bw;
        combo++;
        score += 6;                            // 1 for the block + 5 bonus
        floaters.push({ text: `PERFECT!  x${combo}`, x: W / 2,
                        y: levelY(levels()) - 26, age: 0 });
        sparks.burst(W / 2, levelY(levels()), "#ffe66e", 18, 300);
      } else {
        combo = 0;
        score += 1;
        // Sliced-off overhang becomes falling debris.
        if (m.x < newX)
          debris.push({ x: m.x, y: levelY(levels()), w: newX - m.x, vy: 0 });
        if (m.x + m.w > newX + newW)
          debris.push({ x: newX + newW, y: levelY(levels()),
                        w: m.x + m.w - (newX + newW), vy: 0 });
      }

      history.push([newX, newW]);
      spawnMover();
    }

    reset();

    const loop = Arcade.createLoop(dt => {
      t += dt;
      if (over) { sparks.update(dt); return; }

      // Demo bot: drop exactly when the sliding block crosses the stack's
      // centre line — near-perfect timing every time (stacktower.py).
      if (api.demo) {
        const m = mover, [bx, bw] = stack();
        const target = bx + bw / 2;
        const mc = m.x + m.w / 2;
        const nxt = mc + m.dir * speed() * dt;
        if ((mc - target) * (nxt - target) <= 0) drop();
      }

      // --- the sliding block bounces between the edges -------------------
      mover.x += mover.dir * speed() * dt;
      if (mover.dir > 0 && mover.x + mover.w >= W) {
        mover.x = W - mover.w; mover.dir = -1;
      } else if (mover.dir < 0 && mover.x <= 0) {
        mover.x = 0; mover.dir = 1;
      }

      // Camera keeps the fresh block around CAM_LINE.
      const target = Math.max(0, levels() * BLOCK_H - (GROUND_Y - CAM_LINE));
      cam += (target - cam) * Math.min(1, dt * 6);

      for (const d of debris) { d.vy += 900 * dt; d.y += d.vy * dt; }
      debris = debris.filter(d => d.y < H + 40);
      for (const f of floaters) f.age += dt;
      floaters = floaters.filter(f => f.age < 0.9);

      // --- drop input -----------------------------------------------------
      let doDrop = false;
      for (const code of input.drainTaps())
        if (code === "Space" || code === "Enter") doDrop = true;
      if (input.drainClicks().length) doDrop = true;
      if (doDrop) drop();

      sparks.update(dt);
      if (over) api.gameOver(status, score);
    }, draw);

    function draw() {
      const g = ctx.createLinearGradient(0, 0, 0, H);
      g.addColorStop(0, "#100c2c"); g.addColorStop(1, "#22143a");
      ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);

      ctx.strokeStyle = "#5a5096"; ctx.lineWidth = 3;   // ground line
      ctx.beginPath();
      ctx.moveTo(0, GROUND_Y + cam); ctx.lineTo(W, GROUND_Y + cam);
      ctx.stroke();

      // Placed blocks (rainbow by height); skip ones scrolled off-screen.
      for (let k = 0; k < levels(); k++) {
        const y = levelY(k);
        if (y > H || y < -BLOCK_H) continue;
        const [x, w] = history[k];
        const col = Arcade.rainbow(0.55 + k * 0.07, 70, 95);
        Arcade.fillRoundRect(ctx, x, y, Math.max(1, w), BLOCK_H - 2, 6, col);
        ctx.strokeStyle = "#fff"; ctx.lineWidth = 1;
        Arcade.roundRect(ctx, x, y, Math.max(1, w), BLOCK_H - 2, 6); ctx.stroke();
      }

      for (const d of debris) {                // sliced-off chunks falling
        const col = Arcade.rainbow(0.55 + (levels() - 1) * 0.07, 50, 70);
        Arcade.fillRoundRect(ctx, d.x, d.y, Math.max(1, d.w), BLOCK_H - 2, 6, col);
      }

      // The sliding block, one level above the stack.
      {
        const y = levelY(levels()), m = mover;
        const col = Arcade.rainbow(0.55 + (levels() - 1) * 0.07, 85, 100);
        Arcade.fillRoundRect(ctx, m.x, y, Math.max(1, m.w), BLOCK_H - 2, 6, col);
        const pulse = 2 + 1.5 * Math.sin(t * 8);
        ctx.strokeStyle = "#fff"; ctx.lineWidth = pulse;
        Arcade.roundRect(ctx, m.x, y, Math.max(1, m.w), BLOCK_H - 2, 6);
        ctx.stroke();
      }

      sparks.draw(ctx);
      for (const f of floaters) {             // "PERFECT!" pop-ups
        const prog = f.age / 0.9;
        ctx.globalAlpha = 1 - prog;
        Arcade.text(ctx, f.text, f.x, f.y - 46 * prog, 26, "#ffeb82");
        ctx.globalAlpha = 1;
      }

      Arcade.text(ctx, `SCORE ${score}`, 24, 30, 26, "#fff", "left");
      Arcade.text(ctx, `HEIGHT ${levels() - 1}`, W / 2, 24, 22, "#aaaad2");
      Arcade.speedBadge(ctx, level, W - 18, 26, "right");
    }

    return loop;
  },
});