/* Neon Arcade — Breakout (browser port): rainbow bricks, 3 lives, levels. */
Arcade.register("breakout", {
  title: "Breakout",
  icon: "🧱",
  color: "#ffcd46",
  tagline: "Smash rainbow bricks · 3 lives",
  help: "Mouse or ←/→ / A/D to move · Space to launch · clear all bricks",

  start(canvas, ctx, input, api) {
    const W = canvas.width, H = canvas.height;
    const PW = 120, PH = 16, BALL = 8;
    const ROWS = 6, COLS = 10, BW = 82, BH = 26, GAP = 8;
    const boardX = (W - (COLS * (BW + GAP) - GAP)) / 2;
    const boardY = 70;

    // Ball speed per level (mirrors arcade/games/breakout.py): starting
    // speed, growth per cleared level, and the ceiling.
    const SPEED = {
      Beginner: { ball: 240, growth: 1.04, max: 430 },
      Mid: { ball: 310, growth: 1.07, max: 545 },
      Expert: { ball: 400, growth: 1.10, max: 670 },
    };
    const speedLevel = Arcade.normalizeLevel(api.difficulty);
    const T = SPEED[speedLevel];

    let paddle, ball, vel, onPaddle, lives, score, level, bricks, over, t;
    const sparks = new Arcade.Sparks();

    function makeBricks() {
      bricks = [];
      for (let r = 0; r < ROWS; r++)
        for (let c = 0; c < COLS; c++)
          bricks.push({
            x: boardX + c * (BW + GAP), y: boardY + r * (BH + GAP),
            hue: (r / ROWS + level * 0.13) % 1, alive: true,
          });
    }

    function reset() {
      paddle = W / 2 - PW / 2; lives = 3; score = 0; level = 1;
      over = false; t = 0; makeBricks(); resetBall();
    }

    function resetBall() {
      onPaddle = true;
      ball = { x: paddle + PW / 2, y: H - 46 };
      vel = { x: 0, y: 0 };
    }

    function launch() {
      if (!onPaddle) return;
      onPaddle = false;
      const sp = Math.min(T.max, T.ball * Math.pow(T.growth, level - 1));
      const ang = -Math.PI / 2 + (Math.random() * 0.6 - 0.3);
      vel = { x: Math.cos(ang) * sp, y: Math.sin(ang) * sp };
    }

    function loseBall() {
      lives--;
      sparks.burst(ball.x, ball.y, "#ff5a8c", 26, 300);
      if (lives <= 0) { over = true; }
      else resetBall();
    }

    reset();

    // Demo bot: predict where the ball crosses the paddle line (reflecting
    // off side walls) and slide under it; launch whenever it's served
    // (mirrors breakout.py demo_update).
    function demoBot(dt) {
      if (over) return;
      if (onPaddle) { launch(); return; }
      const padY = H - 42;                       // ball centre at paddle contact
      let target;
      if (vel.y > 0) {                           // ball falling: intercept it
        const tt = (padY - ball.y) / vel.y;
        const span = W - 2 * BALL, m = 2 * span;
        let px = ((ball.x + vel.x * tt - BALL) % m + m) % m;
        if (px > span) px = 2 * span - px;       // fold the reflection back in
        // Alternate a small offset so returns aren't perfectly vertical.
        target = px + BALL + (Math.floor(t * 2) % 2 ? 22 : -22);
      } else {
        target = W / 2;
      }
      const diff = target - (paddle + PW / 2);
      const maxStep = 640 * dt;
      paddle += Math.max(-maxStep, Math.min(maxStep, diff));
      paddle = Math.max(0, Math.min(W - PW, paddle));
    }

    const loop = Arcade.createLoop(dt => {
      t += dt;
      if (api.demo) {
        input.drainTaps();          // discard human input while the bot drives
        demoBot(dt);
      } else {
      // paddle control
      let kdir = 0;
      if (input.held.has("ArrowLeft") || input.held.has("KeyA")) kdir = -1;
      if (input.held.has("ArrowRight") || input.held.has("KeyD")) kdir = 1;
      const targetX = input.mouse.x > -500 ? input.mouse.x - PW / 2 : paddle;
      if (kdir) paddle += kdir * 640 * dt;
      else paddle += (targetX - paddle) * Math.min(1, dt * 16);
      paddle = Math.max(0, Math.min(W - PW, paddle));

      for (const code of input.drainTaps())
        if (code === "Space") launch();
      }

      if (onPaddle) { ball.x = paddle + PW / 2; ball.y = H - 46; }
      else {
        // substep so a fast ball can't tunnel through bricks/paddle
        const steps = Math.max(1, Math.ceil(Math.hypot(vel.x, vel.y) * dt / 6));
        for (let i = 0; i < steps && !over; i++) {
          const sdt = dt / steps;
          ball.x += vel.x * sdt; ball.y += vel.y * sdt;
          if (ball.x < BALL) { ball.x = BALL; vel.x = Math.abs(vel.x); }
          if (ball.x > W - BALL) { ball.x = W - BALL; vel.x = -Math.abs(vel.x); }
          if (ball.y < BALL) { ball.y = BALL; vel.y = Math.abs(vel.y); }

          // paddle bounce
          if (vel.y > 0 && ball.y + BALL > H - 34 && ball.y < H - 20 &&
              ball.x > paddle - 6 && ball.x < paddle + PW + 6) {
            const rel = (ball.x - (paddle + PW / 2)) / (PW / 2);
            const sp = Math.hypot(vel.x, vel.y);
            const ang = -Math.PI / 2 + rel * 1.05;
            vel = { x: Math.cos(ang) * sp, y: Math.sin(ang) * sp };
            ball.y = H - 34 - BALL;
          }

          // brick collisions
          for (const b of bricks) {
            if (!b.alive) continue;
            if (ball.x > b.x - BALL && ball.x < b.x + BW + BALL &&
                ball.y > b.y - BALL && ball.y < b.y + BH + BALL) {
              b.alive = false; score += 10;
              const overlapX = Math.min(ball.x + BALL - b.x, b.x + BW - (ball.x - BALL));
              const overlapY = Math.min(ball.y + BALL - b.y, b.y + BH - (ball.y - BALL));
              if (overlapX < overlapY) vel.x = -vel.x; else vel.y = -vel.y;
              sparks.burst(b.x + BW / 2, b.y + BH / 2,
                           Arcade.rainbow(b.hue), 14, 260);
              break;
            }
          }

          if (ball.y > H + 30) { loseBall(); break; }
        }

        if (!over && bricks.every(b => !b.alive)) {
          level++; score += 100; makeBricks(); resetBall();
        }
      }

      sparks.update(dt);
      if (over) api.gameOver("Game over!", score);
    }, draw);

    function draw() {
      const g = ctx.createLinearGradient(0, 0, 0, H);
      g.addColorStop(0, "#1a1040"); g.addColorStop(1, "#0d0a24");
      ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);

      for (const b of bricks) {
        if (!b.alive) continue;
        const col = Arcade.rainbow(b.hue + t * 0.05);
        ctx.fillStyle = col; ctx.shadowColor = col; ctx.shadowBlur = 10;
        Arcade.fillRoundRect(ctx, b.x, b.y, BW, BH, 6, col);
      }
      ctx.shadowBlur = 0;

      // paddle
      const pg = ctx.createLinearGradient(paddle, 0, paddle + PW, 0);
      pg.addColorStop(0, "#5adcff"); pg.addColorStop(1, "#7dff8a");
      ctx.fillStyle = pg; ctx.shadowColor = "#5adcff"; ctx.shadowBlur = 16;
      Arcade.fillRoundRect(ctx, paddle, H - 34, PW, PH, 8, pg);
      ctx.shadowBlur = 0;

      // ball
      ctx.fillStyle = "#fff"; ctx.shadowColor = "#fff"; ctx.shadowBlur = 16;
      ctx.beginPath(); ctx.arc(ball.x, ball.y, BALL, 0, Math.PI * 2); ctx.fill();
      ctx.shadowBlur = 0;

      sparks.draw(ctx);

      Arcade.text(ctx, `Score ${score}`, 18, 28, 24, "#fff", "left");
      Arcade.text(ctx, `Level ${level}`, W / 2, 28, 22, "#be82ff");
      Arcade.text(ctx, "♥".repeat(Math.max(0, lives)), W - 18, 28, 26,
                  "#ff5a8c", "right");
      Arcade.speedBadge(ctx, speedLevel, W / 2, 52);
      if (onPaddle && !over)
        Arcade.text(ctx, "Press Space to launch", W / 2, H - 70, 22, "#ffcd46");
    }

    return loop;
  },
});