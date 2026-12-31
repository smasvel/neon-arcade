/* Neon Arcade — Flappy (browser port): flap between the pipes. */
Arcade.register("flappy", {
  title: "Flappy",
  icon: "🐤",
  color: "#ff5a8c",
  tagline: "Flap between the neon pipes",
  help: "Space / ↑ / click to flap · slip through the gaps · don't hit the ground",

  start(canvas, ctx, input, api) {
    const W = canvas.width, H = canvas.height;
    const GRAVITY = 1500, FLAP = -430;
    const PIPE_W = 78, SPACING = 300;
    const GROUND_H = 70, BIRD_R = 15;

    // World speed and pipe gaps per level (mirrors arcade/games/flappy.py).
    // Bird physics stay identical so flapping feels the same everywhere.
    const SPEED = {
      Beginner: { scroll: 130, scrollMax: 190, gap: 225, gapMin: 185 },
      Mid: { scroll: 175, scrollMax: 255, gap: 190, gapMin: 150 },
      Expert: { scroll: 220, scrollMax: 320, gap: 155, gapMin: 120 },
    };
    const level = Arcade.normalizeLevel(api.difficulty);
    const T = SPEED[level];
    let worldSpeed = T.scroll;

    let birdY, vy, pipes, score, over, t, started, clouds, groundX;
    const sparks = new Arcade.Sparks();

    function reset() {
      birdY = H / 2; vy = 0; pipes = []; score = 0; over = false;
      t = 0; started = false; groundX = 0;
      clouds = Array.from({ length: 5 }, () => ({
        x: Math.random() * W, y: 40 + Math.random() * 200,
        s: 24 + Math.random() * 26, v: 12 + Math.random() * 18,
      }));
      spawnPipe(W + 100);
    }

    function spawnPipe(x) {
      const margin = 90;
      const gap = Math.max(T.gapMin, T.gap - pipes.length * 2 - score);
      const gapY = margin + Math.random() * (H - GROUND_H - margin * 2 - gap);
      pipes.push({ x, gapY, gap, scored: false });
    }

    reset();

    // Demo bot: hovers in the lower half of each gap. One flap carries the
    // bird ~62 px upward, so it only flaps when that glide would still
    // finish below the nearest pipe's safe ceiling — otherwise it lets
    // gravity bring it back down instead of clipping the top corner.
    // When the *next* gap sits much lower, it aims low on exit so the
    // unpowered dive has time to catch down before the next wall
    // (mirrors flappy.py demo_update). Flaps go through the normal input
    // path as synthetic Space taps.
    const BIRD_X = 180;
    function demoBot() {
      if (over) return;
      const rise = FLAP * FLAP / (2 * GRAVITY);          // ~62 px per flap
      const ahead = pipes.filter(p => p.x + PIPE_W > BIRD_X - BIRD_R)
                         .sort((a, b) => a.x - b.x);
      let want, ceiling, close;
      if (ahead.length) {
        const pipe = ahead[0];
        want = pipe.gapY + pipe.gap / 2 + 20;
        ceiling = pipe.gapY + BIRD_R + 8;    // lowest safe bird centre
        if (ahead.length > 1) {             // next gap much lower? leave the
          const nxt = ahead[1];             // current one at its lowest safe
          const bWant = nxt.gapY + nxt.gap / 2 + 20;   // point so the
          const lowExit = pipe.gapY + pipe.gap - BIRD_R - 10;
          if (bWant > want + 30) want = Math.min(bWant, lowExit);
        }                                   // unpowered dive gets a head start
        close = pipe.x - BIRD_X < 300;
      } else {
        want = (H - GROUND_H) / 2; ceiling = -1e9; close = false;
      }
      const apex = birdY - rise;            // where a flap would end
      if (birdY > want && !(close && apex < ceiling))
        input.tapped.push("Space");
    }

    const loop = Arcade.createLoop(dt => {
      t += dt;
      if (api.demo) demoBot();
      // flap input
      let flap = false;
      for (const code of input.drainTaps())
        if (code === "Space" || code === "ArrowUp" || code === "KeyW") flap = true;
      for (const c of input.drainClicks()) flap = true;

      if (!over) {
        if (flap) { vy = FLAP; started = true; sparks.burst(180, birdY + 10, "#ffcd46", 5, 120, 0.3, 200); }
        if (started) {
          worldSpeed = Math.min(T.scrollMax, T.scroll + score * 2.5);
          vy += GRAVITY * dt;
          birdY += vy * dt;
          groundX = (groundX - worldSpeed * dt) % 40;

          // pipes move
          for (const p of pipes) p.x -= worldSpeed * dt;
          if (pipes.length && pipes[0].x < -PIPE_W - 40) pipes.shift();
          const last = pipes[pipes.length - 1];
          if (!last || last.x < W - SPACING) spawnPipe(W + 20);

          // collisions + scoring
          for (const p of pipes) {
            const hOverlap = 180 + BIRD_R > p.x && 180 - BIRD_R < p.x + PIPE_W;
            const inGap = birdY - BIRD_R >= p.gapY && birdY + BIRD_R <= p.gapY + p.gap;
            if (hOverlap && !inGap) over = true;
            if (!p.scored && p.x + PIPE_W < 180) {
              p.scored = true; score++;
              sparks.burst(180, birdY, "#7dff8a", 10, 200, 0.4, 100);
            }
          }
          if (birdY + BIRD_R > H - GROUND_H || birdY - BIRD_R < 0) over = true;
        } else {
          birdY = H / 2 + Math.sin(t * 3) * 12;  // idle bob before start
        }
      }

      for (const c of clouds) { c.x -= c.v * dt; if (c.x < -60) { c.x = W + 60; c.y = 40 + Math.random() * 200; } }
      sparks.update(dt);
      if (over) api.gameOver("Crashed!", score);
    }, draw);

    function draw() {
      // sky
      const g = ctx.createLinearGradient(0, 0, 0, H);
      g.addColorStop(0, "#2a1a5e"); g.addColorStop(0.6, "#4a2a7e");
      g.addColorStop(1, "#1a1040");
      ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);

      // clouds
      ctx.fillStyle = "rgba(255,255,255,0.10)";
      for (const c of clouds) {
        ctx.beginPath();
        ctx.arc(c.x, c.y, c.s, 0, Math.PI * 2);
        ctx.arc(c.x + c.s * 0.8, c.y + 6, c.s * 0.7, 0, Math.PI * 2);
        ctx.arc(c.x - c.s * 0.8, c.y + 8, c.s * 0.6, 0, Math.PI * 2);
        ctx.fill();
      }

      // pipes
      for (const p of pipes) {
        const col = Arcade.rainbow((p.x / W + t * 0.1) % 1, 80, 90);
        ctx.fillStyle = col; ctx.shadowColor = col; ctx.shadowBlur = 14;
        // top
        Arcade.fillRoundRect(ctx, p.x, 0, PIPE_W, p.gapY, 8, col);
        // bottom
        Arcade.fillRoundRect(ctx, p.x, p.gapY + p.gap, PIPE_W,
                             H - GROUND_H - (p.gapY + p.gap), 8, col);
        ctx.shadowBlur = 0;
      }

      // ground
      ctx.fillStyle = "#241a4e";
      ctx.fillRect(0, H - GROUND_H, W, GROUND_H);
      ctx.strokeStyle = "rgba(255,205,70,0.5)"; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.moveTo(0, H - GROUND_H); ctx.lineTo(W, H - GROUND_H);
      ctx.stroke();
      ctx.strokeStyle = "rgba(255,255,255,0.08)"; ctx.lineWidth = 2;
      for (let x = groundX; x < W; x += 40) {
        ctx.beginPath(); ctx.moveTo(x, H - GROUND_H);
        ctx.lineTo(x + 20, H); ctx.stroke();
      }

      // bird
      ctx.save();
      ctx.translate(180, birdY);
      ctx.rotate(Math.max(-0.5, Math.min(0.9, vy / 600)));
      ctx.fillStyle = "#ffcd46"; ctx.shadowColor = "#ffcd46"; ctx.shadowBlur = 18;
      ctx.beginPath(); ctx.arc(0, 0, BIRD_R, 0, Math.PI * 2); ctx.fill();
      ctx.shadowBlur = 0;
      ctx.fillStyle = "#ff9d46";                       // beak
      ctx.beginPath(); ctx.moveTo(BIRD_R - 2, 0);
      ctx.lineTo(BIRD_R + 9, 3); ctx.lineTo(BIRD_R - 2, 7); ctx.fill();
      ctx.fillStyle = "#fff";                          // eye
      ctx.beginPath(); ctx.arc(6, -5, 4.5, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#222";
      ctx.beginPath(); ctx.arc(7.5, -5, 2.2, 0, Math.PI * 2); ctx.fill();
      ctx.restore();

      sparks.draw(ctx);
      Arcade.text(ctx, String(score), W / 2, 60, 54, "#fff");
      Arcade.speedBadge(ctx, level, W - 18, 26, "right");
      if (!started && !over)
        Arcade.text(ctx, "Tap / Space to flap", W / 2, H / 2 + 90, 26, "#ffcd46");
    }

    return loop;
  },
});