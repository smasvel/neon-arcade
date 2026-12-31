/* Neon Arcade — Pong (browser port): you vs computer, first to 5. */
Arcade.register("pong", {
  title: "Pong",
  icon: "🏓",
  color: "#5adcff",
  tagline: "First to 5 beats the computer",
  help: "Move the mouse or use ↑/↓ / W/S · first to 5 points wins",

  start(canvas, ctx, input, api) {
    const W = canvas.width, H = canvas.height;
    const PW = 14, PH = 92, BALL = 9;
    const WIN = 5;

    // Speed tuning per level (mirrors arcade/games/pong.py): gentle serves,
    // lazy AI and a low ball cap for beginners; hot everything for experts.
    const SPEED = {
      Beginner: { serve: 210, ai: 160, maxBall: 520 },
      Mid: { serve: 300, ai: 240, maxBall: 680 },
      Expert: { serve: 375, ai: 300, maxBall: 780 },
    };
    const AI_RAMP = 22;   // extra AI speed per total point played
    const level = Arcade.normalizeLevel(api.difficulty);
    const T = SPEED[level];

    let py, ay, ball, vel, pScore, aScore, rally, freeze, over, t, msg;
    const sparks = new Arcade.Sparks();

    function reset() {
      py = ay = H / 2 - PH / 2;
      pScore = aScore = 0; rally = 0; over = false; t = 0; msg = "";
      serve(Math.random() < 0.5 ? 1 : -1);
    }

    function serve(dirX) {
      ball = { x: W / 2, y: H / 2 };
      const speed = T.serve;
      const ang = (Math.random() * 0.6 - 0.3) * Math.PI;
      vel = { x: Math.cos(ang) * speed * dirX, y: Math.sin(ang) * speed };
      freeze = 0.7;
    }

    function pointScored(who) {
      if (who === "player") pScore++; else aScore++;
      rally = 0;
      sparks.burst(who === "player" ? W - 30 : 30, ball.y,
                   who === "player" ? "#7dff8a" : "#ff5a8c", 26, 320);
      if (pScore >= WIN || aScore >= WIN) {
        over = true;
        msg = pScore >= WIN ? "You win the match!" : "Computer wins!";
      } else {
        serve(who === "player" ? -1 : 1);
      }
    }

    reset();

    // Demo bot: track the ball's y when it comes toward us, else drift home
    // (mirrors pong.py demo_update).
    function demoBot(dt) {
      if (over) return;
      const target = vel.x < 0 ? ball.y : H / 2;
      const diff = target - (py + PH / 2);
      const maxStep = 520 * dt;
      py += Math.max(-maxStep, Math.min(maxStep, diff));
      py = Math.max(0, Math.min(H - PH, py));
    }

    const loop = Arcade.createLoop(dt => {
      t += dt;
      if (api.demo) {
        input.drainTaps();          // discard human input while the bot drives
        demoBot(dt);
      } else {
      // player paddle: mouse follows, keys nudge
      const targetY = input.mouse.y > -500 ? input.mouse.y - PH / 2 : py;
      let kdir = 0;
      for (const code of input.drainTaps()) { /* taps unused here */ }
      if (input.held.has("ArrowUp") || input.held.has("KeyW")) kdir = -1;
      if (input.held.has("ArrowDown") || input.held.has("KeyS")) kdir = 1;
      if (kdir) py += kdir * 520 * dt;
      else py += (targetY - py) * Math.min(1, dt * 14);
      py = Math.max(0, Math.min(H - PH, py));
      }

      // AI tracks the ball with limited speed (grows as points are played)
      const aiCenter = ay + PH / 2;
      const diff = ball.y - aiCenter;
      const aiMax = (T.ai + (pScore + aScore) * AI_RAMP) * dt;
      ay += Math.max(-aiMax, Math.min(aiMax, diff * 60 * dt));
      ay = Math.max(0, Math.min(H - PH, ay));

      if (freeze > 0) { freeze -= dt; }
      else {
        ball.x += vel.x * dt; ball.y += vel.y * dt;
        if (ball.y < BALL) { ball.y = BALL; vel.y = Math.abs(vel.y); }
        if (ball.y > H - BALL) { ball.y = H - BALL; vel.y = -Math.abs(vel.y); }

        // player paddle (left)
        if (vel.x < 0 && ball.x - BALL < 26 + PW && ball.x > 20 &&
            ball.y > py && ball.y < py + PH) {
          rally++;
          const sp = Math.min(T.maxBall, Math.hypot(vel.x, vel.y) * 1.045);
          const rel = (ball.y - (py + PH / 2)) / (PH / 2);
          const ang = rel * 0.9;
          vel = { x: Math.cos(ang) * sp, y: Math.sin(ang) * sp };
          ball.x = 26 + PW + BALL;
          sparks.burst(ball.x, ball.y, "#5adcff", 8, 200, 0.35, 0);
        }
        // AI paddle (right)
        if (vel.x > 0 && ball.x + BALL > W - 26 - PW && ball.x < W - 20 &&
            ball.y > ay && ball.y < ay + PH) {
          rally++;
          const sp = Math.min(T.maxBall, Math.hypot(vel.x, vel.y) * 1.045);
          const rel = (ball.y - (ay + PH / 2)) / (PH / 2);
          const ang = Math.PI - rel * 0.9;
          vel = { x: Math.cos(ang) * sp, y: Math.sin(ang) * sp };
          ball.x = W - 26 - PW - BALL;
        }

        if (ball.x < -20) pointScored("ai");
        else if (ball.x > W + 20) pointScored("player");
      }

      sparks.update(dt);
      if (over) api.gameOver(msg, pScore * 100 + (WIN - aScore) * 25);
    }, draw);

    function paddle(x, y, color) {
      ctx.fillStyle = color; ctx.shadowColor = color; ctx.shadowBlur = 18;
      Arcade.fillRoundRect(ctx, x, y, PW, PH, 7, color);
      ctx.shadowBlur = 0;
    }

    function draw() {
      const g = ctx.createLinearGradient(0, 0, W, 0);
      g.addColorStop(0, "#141033"); g.addColorStop(1, "#0d1a3a");
      ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);

      // center dashed line
      ctx.strokeStyle = "rgba(150,150,255,0.35)"; ctx.lineWidth = 4;
      ctx.setLineDash([14, 18]);
      ctx.beginPath(); ctx.moveTo(W / 2, 0); ctx.lineTo(W / 2, H); ctx.stroke();
      ctx.setLineDash([]);

      paddle(26, py, "#5adcff");
      paddle(W - 26 - PW, ay, "#ff5a8c");

      // ball
      ctx.fillStyle = "#fff"; ctx.shadowColor = "#fff"; ctx.shadowBlur = 20;
      ctx.beginPath(); ctx.arc(ball.x, ball.y, BALL, 0, Math.PI * 2); ctx.fill();
      ctx.shadowBlur = 0;

      sparks.draw(ctx);

      Arcade.text(ctx, String(pScore), W / 2 - 70, 54, 52, "#5adcff");
      Arcade.text(ctx, String(aScore), W / 2 + 70, 54, 52, "#ff5a8c");
      Arcade.speedBadge(ctx, level, W - 18, 26, "right");
      if (freeze > 0 && !over)
        Arcade.text(ctx, "Get ready…", W / 2, H / 2, 30, "#ffcd46");
    }

    return loop;
  },
});