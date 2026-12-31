/* Neon Arcade — Dodge Rain (browser port): umbrella duty in a downpour. */
Arcade.register("dodgerain", {
  title: "Dodge Rain",
  icon: "🌧️",
  color: "#5ac8ff",
  tagline: "Umbrella duty in a neon downpour",
  help: "← → / A D or move the mouse · slip between the drops · 3 lives",

  start(canvas, ctx, input, api) {
    const W = canvas.width, H = canvas.height;

    // Base fall speed, gap between drops, and how fast the storm ramps up.
    const SPEED = {
      Beginner: { drop: 170, spawn: 0.55 },
      Mid: { drop: 230, spawn: 0.38 },
      Expert: { drop: 310, spawn: 0.26 },
    };
    const RAMP_PER_SEC = 0.014, RAMP_MAX = 1.2;   // shared: storm intensifies
    const PLAYER_SPEED = 400;                     // identical at every level
    const PLAYER_Y = 552, PLAYER_R = 15, LIVES = 3;

    const level = Arcade.normalizeLevel(api.difficulty);
    const T = SPEED[level];

    let shipX, lives, invuln, drops, spawnT, score, over, status, t;
    let mouseActive = false, mouseX = W / 2, lastMX = -999;
    const sparks = new Arcade.Sparks();

    function reset() {
      shipX = W / 2; lives = LIVES; invuln = 0; drops = []; spawnT = 0.4;
      score = 0; over = false; status = ""; t = 0;
      mouseActive = false; mouseX = W / 2; lastMX = -999;
    }

    // The storm intensifies over time, capped at +120%.
    function ramp() { return 1 + Math.min(RAMP_MAX, t * RAMP_PER_SEC); }

    reset();

    // Demo bot: scan candidate spots, pick the one where the soonest drop
    // would arrive latest (i.e. the safest), and walk toward it
    // (mirrors dodgerain.py demo_update).
    function demoBot(dt) {
      if (over) return;
      let bestX = shipX, bestVal = -1e9;
      for (let cand = 24; cand <= W - 24; cand += 24) {
        let risk = 1e9;                     // seconds until a drop hits us
        for (const d of drops) {
          if (d.y > PLAYER_Y + 10) continue;
          const tHit = (PLAYER_Y - d.y) / Math.max(1.0, d.vy);
          const xAt = d.x + d.vx * tHit;    // where it'll be then
          if (Math.abs(xAt - cand) < PLAYER_R + 10 && tHit < risk) risk = tHit;
        }
        const val = Math.min(risk, 5.0) - Math.abs(cand - shipX) * 0.0004;
        if (val > bestVal) { bestVal = val; bestX = cand; }
      }
      const diff = bestX - shipX;
      const maxStep = PLAYER_SPEED * dt;
      shipX += Math.max(-maxStep, Math.min(maxStep, diff));
      shipX = Math.min(W - 24, Math.max(24, shipX));
    }

    const loop = Arcade.createLoop(dt => {
      t += dt;
      if (over) { sparks.update(dt); return; }
      invuln = Math.max(0, invuln - dt);

      // --- steering: keys win over the mouse; the mouse eases toward -----
      if (api.demo) {
        demoBot(dt);
      } else {
      if (input.mouse.x !== lastMX) {           // finger/mouse moved?
        lastMX = input.mouse.x;
        mouseActive = true; mouseX = input.mouse.x;
      }
      let move = 0;
      if (input.held.has("ArrowLeft") || input.held.has("KeyA")) move -= 1;
      if (input.held.has("ArrowRight") || input.held.has("KeyD")) move += 1;
      if (move) {
        mouseActive = false;
        shipX += move * PLAYER_SPEED * dt;
      } else if (mouseActive) {
        shipX += (mouseX - shipX) * Math.min(1, dt * 12);
      }
      shipX = Math.min(W - 24, Math.max(24, shipX));
      }

      // --- spawn new drops; the storm thickens as the ramp grows ---------
      spawnT -= dt;
      if (spawnT <= 0) {
        spawnT = T.spawn / ramp() * (0.75 + Math.random() * 0.5);
        drops.push({
          x: 20 + Math.random() * (W - 40), y: -18,
          vx: -25 + Math.random() * 50,
          vy: T.drop * ramp() * (0.85 + Math.random() * 0.35),
        });
      }

      const kept = [];
      for (const d of drops) {
        d.x += d.vx * dt;
        d.y += d.vy * dt;
        const hit = invuln <= 0 &&
          Math.hypot(d.x - shipX, d.y - PLAYER_Y) < PLAYER_R + 8;
        if (hit) {
          lives--;
          invuln = 1.5;
          sparks.burst(d.x, d.y, "#78c8ff", 22, 320);
          if (lives <= 0) {
            over = true; status = "Soaked! The storm won this time.";
            break;
          }
          continue;
        }
        if (d.y > H + 18) { score += 5; continue; }   // slipped past you
        if (d.x > -20 && d.x < W + 20) kept.push(d);
      }
      drops = kept;

      sparks.update(dt);
      if (over) api.gameOver(status, score);
    }, draw);

    function draw() {
      const g = ctx.createLinearGradient(0, 0, 0, H);
      g.addColorStop(0, "#0e102c"); g.addColorStop(1, "#1a163c");
      ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);

      // faint rain streaks in the background for mood
      ctx.strokeStyle = "#3c4678"; ctx.lineWidth = 2;
      ctx.beginPath();
      for (let i = 0; i < 24; i++) {
        const x = (i * 137 + t * 60) % W;
        const y = (i * 211 + t * 260) % H;
        ctx.moveTo(x, y); ctx.lineTo(x - 3, y + 14);
      }
      ctx.stroke();

      // teardrops
      for (const d of drops) {
        ctx.fillStyle = "#5abeff";
        ctx.beginPath(); ctx.arc(d.x, d.y + 3, 7, 0, Math.PI * 2); ctx.fill();
        ctx.beginPath();
        ctx.moveTo(d.x, d.y - 12);
        ctx.lineTo(d.x - 6, d.y + 2);
        ctx.lineTo(d.x + 6, d.y + 2);
        ctx.closePath(); ctx.fill();
        ctx.fillStyle = "#c8f0ff";
        ctx.beginPath(); ctx.arc(d.x - 2, d.y + 1, 2, 0, Math.PI * 2); ctx.fill();
      }

      // Umbrella: canopy arc + shaft + hook; blinks while invulnerable.
      if (invuln <= 0 || Math.floor(t * 12) % 2 === 0) {
        const x = shipX, col = "#ff78aa";
        ctx.strokeStyle = col; ctx.lineWidth = 5;
        ctx.beginPath();
        ctx.ellipse(x, PLAYER_Y - 6, 26, 20, 0, Math.PI, Math.PI * 2);
        ctx.stroke();
        ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.moveTo(x, PLAYER_Y - 22); ctx.lineTo(x, PLAYER_Y + 12);
        ctx.stroke();
        ctx.beginPath();
        ctx.arc(x, PLAYER_Y + 12, 6, Math.PI * 1.5, Math.PI * 0.5, true);
        ctx.stroke();
        ctx.shadowColor = col; ctx.shadowBlur = 24;   // soft glow
        ctx.strokeStyle = "rgba(255,120,170,0.35)";
        ctx.beginPath();
        ctx.ellipse(x, PLAYER_Y - 6, 26, 20, 0, Math.PI, Math.PI * 2);
        ctx.stroke();
        ctx.shadowBlur = 0;
      }

      sparks.draw(ctx);
      Arcade.text(ctx, `SCORE ${score}`, 24, 30, 26, "#fff", "left");
      Arcade.text(ctx, `TIME ${t | 0}s`, W / 2, 24, 22, "#aaaad2");
      for (let i = 0; i < lives; i++) {              // life pips
        ctx.fillStyle = "#78dcff";
        ctx.beginPath(); ctx.arc(30 + i * 26, 56, 8, 0, Math.PI * 2); ctx.fill();
        ctx.strokeStyle = "#d2f5ff"; ctx.lineWidth = 2; ctx.stroke();
      }
      Arcade.speedBadge(ctx, level, W - 18, 26, "right");
    }

    return loop;
  },
});