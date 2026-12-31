/* Neon Arcade — Whack-a-Mole (browser port): 45s round, golden bonus moles. */
Arcade.register("mole", {
  title: "Whack-a-Mole",
  icon: "🐹",
  color: "#be82ff",
  tagline: "Bonk moles in 45 seconds",
  help: "Click the moles before they hide · golden moles are worth +50",

  start(canvas, ctx, input, api) {
    const W = canvas.width, H = canvas.height;
    const ROUND = 45;
    const COLS = 3, ROWS = 3;
    const holeW = 190, holeH = 120;
    const gridX = (W - COLS * holeW) / 2, gridY = (H - ROWS * holeH) / 2 + 20;

    // Spawn pace + up-time per level (mirrors arcade/games/whackamole.py):
    // beginner moles pop up lazily and linger; expert moles swarm and duck.
    const SPEED = {
      Beginner: { spawn: 2.1, up: 2.0 },
      Mid: { spawn: 1.25, up: 1.25 },
      Expert: { spawn: 0.8, up: 0.85 },
    };
    const level = Arcade.normalizeLevel(api.difficulty);
    const T = SPEED[level];

    let moles, timeLeft, score, over, t, combo, popups;
    const sparks = new Arcade.Sparks();

    function makeMoles() {
      moles = [];
      for (let r = 0; r < ROWS; r++)
        for (let c = 0; c < COLS; c++)
          moles.push({
            hx: gridX + c * holeW + holeW / 2,
            hy: gridY + r * holeH + holeH * 0.62,
            state: "hidden", tt: 0, upFor: 0, golden: false, rise: 0,
          });
    }

    function reset() {
      makeMoles(); timeLeft = ROUND; score = 0; over = false; t = 0;
      combo = 0; popups = [];
    }

    reset();

    // Demo bot: whack the most urgent mole (golden first, then the one
    // closest to ducking), with a short human-ish reaction delay (mirrors
    // whackamole.py demo_update). Clicks go through the normal click path.
    let react = 0;
    function demoBot(dt) {
      if (over) return;
      react -= dt;
      if (react > 0) return;
      react = 0.05 + Math.random() * 0.17;        // next reaction delay
      const up = moles.filter(m => m.state === "up" || m.state === "rising");
      if (!up.length) return;
      const goldens = up.filter(m => m.golden);
      const pool = goldens.length ? goldens : up;
      let target = pool[0];
      for (const m of pool) if (m.tt > target.tt) target = m;
      input.clicks.push({ x: target.hx, y: target.hy - 46 * target.rise });
    }

    const loop = Arcade.createLoop(dt => {
      t += dt;
      if (over) { sparks.update(dt); return; }
      timeLeft -= dt;
      if (timeLeft <= 0) { timeLeft = 0; over = true; }

      // spawn / animate moles
      for (const m of moles) {
        m.tt += dt;
        if (m.state === "hidden") {
          if (Math.random() < dt * 0.9 / T.spawn) {   // chance to pop up
            m.state = "rising"; m.tt = 0; m.rise = 0;
            m.golden = Math.random() < 0.14;
            m.upFor = (0.7 + Math.random() * 0.9) * T.up;
          }
        } else if (m.state === "rising") {
          m.rise = Math.min(1, m.tt / 0.16);
          if (m.rise >= 1) { m.state = "up"; m.tt = 0; }
        } else if (m.state === "up") {
          if (m.tt >= m.upFor) { m.state = "falling"; m.tt = 0; combo = 0; }
        } else if (m.state === "hit") {
          if (m.tt >= 0.22) { m.state = "falling"; m.tt = 0; }
        } else if (m.state === "falling") {
          m.rise = Math.max(0, 1 - m.tt / 0.18);
          if (m.rise <= 0) { m.state = "hidden"; m.tt = 0; m.rise = 0; }
        }
      }

      if (api.demo) demoBot(dt);

      // clicks -> whack
      for (const c of input.drainClicks()) {
        let hit = false;
        for (const m of moles) {
          if (m.state !== "up" && m.state !== "rising") continue;
          const topY = m.hy - 46 * m.rise;
          if (Math.abs(c.x - m.hx) < 46 && c.y > topY - 30 && c.y < m.hy + 20) {
            m.state = "hit"; m.tt = 0; hit = true;
            const pts = m.golden ? 50 : 10;
            score += pts;
            combo++;
            sparks.burst(m.hx, topY, m.golden ? "#ffcd46" : "#be82ff",
                         m.golden ? 26 : 16, 300);
            popups.push({ x: m.hx, y: topY - 20, txt: "+" + pts,
                          life: 0.8, age: 0,
                          col: m.golden ? "#ffcd46" : "#7dff8a" });
            break;
          }
        }
        if (!hit) combo = 0;
      }

      for (const p of popups) { p.age += dt; p.y -= 40 * dt; }
      popups = popups.filter(p => p.age < p.life);
      sparks.update(dt);
      if (over) api.gameOver("Time's up!", score);
    }, draw);

    function draw() {
      const g = ctx.createLinearGradient(0, 0, 0, H);
      g.addColorStop(0, "#1c1246"); g.addColorStop(1, "#120c30");
      ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);

      // holes + moles
      for (const m of moles) {
        // hole
        ctx.fillStyle = "rgba(0,0,0,0.55)";
        ctx.beginPath();
        ctx.ellipse(m.hx, m.hy + 14, 62, 24, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = "rgba(190,130,255,0.4)"; ctx.lineWidth = 3;
        ctx.stroke();

        if (m.rise > 0.01) {
          const topY = m.hy - 46 * m.rise;
          const bodyCol = m.golden ? "#ffcd46" : "#a9743f";
          // body
          ctx.fillStyle = bodyCol;
          ctx.shadowColor = m.golden ? "#ffcd46" : "#000";
          ctx.shadowBlur = m.golden ? 22 : 8;
          ctx.beginPath();
          ctx.ellipse(m.hx, topY + 22, 34, 40 * m.rise + 6, 0, 0, Math.PI * 2);
          ctx.fill();
          ctx.shadowBlur = 0;
          // face
          if (m.rise > 0.5) {
            const squish = m.state === "hit";
            ctx.fillStyle = "#fff";
            ctx.beginPath();
            ctx.arc(m.hx - 12, topY + 12, squish ? 2 : 6, 0, Math.PI * 2);
            ctx.arc(m.hx + 12, topY + 12, squish ? 2 : 6, 0, Math.PI * 2);
            ctx.fill();
            ctx.fillStyle = "#222";
            if (!squish) {
              ctx.beginPath();
              ctx.arc(m.hx - 11, topY + 13, 3, 0, Math.PI * 2);
              ctx.arc(m.hx + 13, topY + 13, 3, 0, Math.PI * 2);
              ctx.fill();
            }
            // nose
            ctx.fillStyle = m.golden ? "#ff9d46" : "#ff8fae";
            ctx.beginPath();
            ctx.arc(m.hx, topY + 26, 5, 0, Math.PI * 2); ctx.fill();
          }
        }
      }

      sparks.draw(ctx);
      for (const p of popups) {
        ctx.globalAlpha = 1 - p.age / p.life;
        Arcade.text(ctx, p.txt, p.x, p.y, 26, p.col);
        ctx.globalAlpha = 1;
      }

      // HUD: timer bar + score
      const frac = timeLeft / ROUND;
      ctx.fillStyle = "rgba(255,255,255,0.12)";
      Arcade.fillRoundRect(ctx, 20, 20, W - 40, 16, 8, "rgba(255,255,255,0.12)");
      const barCol = frac > 0.5 ? "#7dff8a" : frac > 0.2 ? "#ffcd46" : "#ff5a8c";
      Arcade.fillRoundRect(ctx, 20, 20, (W - 40) * frac, 16, 8, barCol);
      Arcade.text(ctx, `Score ${score}`, 24, 58, 26, "#fff", "left");
      Arcade.text(ctx, `Best ${api.best}`, W - 24, 58, 22, "#ffcd46", "right");
      Arcade.speedBadge(ctx, level, W / 2, H - 26);
      if (combo >= 3)
        Arcade.text(ctx, `${combo}x combo!`, W / 2, 58, 24, "#5adcff");
    }

    return loop;
  },
});