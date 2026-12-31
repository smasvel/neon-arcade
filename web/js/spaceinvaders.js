/* Neon Arcade — Space Invaders (browser port): blast the descending fleet. */
Arcade.register("spaceinvaders", {
  title: "Space Invaders",
  icon: "👾",
  color: "#5adcff",
  tagline: "Blast the descending fleet",
  help: "← → / A D to move · Space or click to fire · don't let them land",

  start(canvas, ctx, input, api) {
    const W = canvas.width, H = canvas.height;
    const COLS = 8, ROWS = 4;
    const IW = 36, IH = 24, GAP = 12;
    const STEP = 18, DROP = 22, SHIP_Y = 556;
    const PLAYER_SPEED = 380, PLAYER_BULLET = 540;   // identical at every level
    const COOLDOWN = 0.32, LIVES = 3;
    const ROW_COLORS = ["#ff5a82", "#ffcd46", "#8cff82", "#5adcff"];

    // Fleet step time, shot gap, bullet speed and max shots in the air.
    const SPEED = {
      Beginner: { step: 0.55, fire: 1.7, bullet: 250, maxB: 1 },
      Mid: { step: 0.40, fire: 1.15, bullet: 330, maxB: 2 },
      Expert: { step: 0.28, fire: 0.75, bullet: 430, maxB: 3 },
    };
    const level = Arcade.normalizeLevel(api.difficulty);
    const T = SPEED[level];

    let wave, lives, shipX, cooldown, invuln, bullet, enemyBullets;
    let invaders, dir, stepT, fireT, t, over, score, status;
    const sparks = new Arcade.Sparks();
    const stars = Array.from({ length: 70 }, () => ({
      x: Math.random() * W, y: Math.random() * H, r: 0.6 + Math.random() * 1.6,
    }));

    function buildWave() {
      const w = COLS * IW + (COLS - 1) * GAP;
      const x0 = (W - w) / 2;
      invaders = [];
      for (let row = 0; row < ROWS; row++)
        for (let col = 0; col < COLS; col++)
          invaders.push({ x: x0 + col * (IW + GAP), y: 84 + row * (IH + 10),
                          row, alive: true });
      dir = 1; stepT = 0;
      fireT = 0.5 + Math.random() * 0.7;
    }

    function reset() {
      wave = 1; lives = LIVES; shipX = W / 2; cooldown = 0; invuln = 0;
      bullet = null; enemyBullets = []; t = 0; over = false;
      score = 0; status = "";
      buildWave();
    }

    // Formation speeds up as the fleet thins; waves tighten it further.
    function stepInterval() {
      const alive = invaders.filter(i => i.alive).length;
      const base = T.step * Math.pow(0.92, wave - 1);
      return Math.max(0.10, base * (0.30 + 0.70 * alive / invaders.length));
    }
    function fireInterval() { return T.fire * Math.pow(0.93, wave - 1); }

    reset();

    const loop = Arcade.createLoop(dt => {
      t += dt;
      if (over) { sparks.update(dt); return; }
      cooldown = Math.max(0, cooldown - dt);
      invuln = Math.max(0, invuln - dt);

      // --- input: held keys steer, taps/clicks fire -----------------------
      let move = 0;
      if (api.demo) {
        // Demo bot: slide under the lowest invader and fire whenever ready;
        // sidestep any enemy shot heading for our column (mirrors
        // spaceinvaders.py demo_update).
        const aliveList = invaders.filter(i => i.alive);
        const threat = enemyBullets.find(b =>
          Math.abs(b.x - shipX) < 34 && b.y > SHIP_Y - 240);
        if (threat) {                             // dodge first
          move = threat.x >= shipX ? -1 : 1;
        } else if (aliveList.length) {
          let target = null;                      // lowest, then nearest
          for (const inv of aliveList) {
            if (!target || inv.y > target.y ||
                (inv.y === target.y &&
                 Math.abs(inv.x + IW / 2 - shipX) <
                 Math.abs(target.x + IW / 2 - shipX)))
              target = inv;
          }
          const diff = target.x + IW / 2 - shipX;
          if (Math.abs(diff) > 2) move = diff > 0 ? 1 : -1;
        }
      } else {
        if (input.held.has("ArrowLeft") || input.held.has("KeyA")) move -= 1;
        if (input.held.has("ArrowRight") || input.held.has("KeyD")) move += 1;
      }
      shipX = Math.min(W - 30, Math.max(30, shipX + move * PLAYER_SPEED * dt));

      let shoot = false;
      const taps = input.drainTaps();             // always drain, even in demo
      const clicks = input.drainClicks();
      if (api.demo) {
        if (bullet === null && cooldown <= 0) shoot = true;
      } else {
        for (const code of taps)
          if (code === "Space" || code === "Enter") shoot = true;
        if (clicks.length) shoot = true;
      }
      if (shoot && bullet === null && cooldown <= 0) {
        bullet = SHIP_Y - 14;
        cooldown = COOLDOWN;
      }

      // --- player shot climbs; it dies on the top edge or on an invader ---
      if (bullet !== null) {
        bullet -= PLAYER_BULLET * dt;
        let hit = null;
        for (const inv of invaders) {
          if (inv.alive && bullet <= inv.y + IH && bullet >= inv.y &&
              Math.abs(shipX - (inv.x + IW / 2)) < IW / 2 + 4) { hit = inv; break; }
        }
        if (hit) {
          hit.alive = false;
          score += 10;
          sparks.burst(hit.x + IW / 2, hit.y + IH / 2, ROW_COLORS[hit.row], 16);
          bullet = null;
          if (!invaders.some(i => i.alive)) {
            score += 100 * wave;
            wave++;
            buildWave();
          }
        } else if (bullet < -10) bullet = null;
      }

      // --- the formation slides side to side, dropping at the edges ------
      stepT += dt;
      const interval = stepInterval();
      while (stepT >= interval && !over) {
        stepT -= interval;
        const alive = invaders.filter(i => i.alive);
        if (!alive.length) break;
        const left = Math.min(...alive.map(i => i.x));
        const right = Math.max(...alive.map(i => i.x + IW));
        if ((dir > 0 && right + STEP > W - 10) ||
            (dir < 0 && left - STEP < 10)) {
          dir *= -1;
          for (const inv of alive) inv.y += DROP;
        } else {
          for (const inv of alive) inv.x += dir * STEP;
        }
        if (alive.some(i => i.y + IH >= SHIP_Y - 8)) {
          over = true; status = "The fleet landed!";
          break;
        }
      }

      // --- enemy fire: one random invader shoots when the gap expires ----
      if (!over) {
        fireT -= dt;
        if (fireT <= 0) {
          fireT = fireInterval() * (0.7 + Math.random() * 0.6);
          const alive = invaders.filter(i => i.alive);
          if (alive.length && enemyBullets.length < T.maxB) {
            const shooter = alive[Math.floor(Math.random() * alive.length)];
            enemyBullets.push({ x: shooter.x + IW / 2, y: shooter.y + IH });
          }
        }
      }

      const kept = [];
      for (const b of enemyBullets) {
        b.y += T.bullet * dt;
        if (invuln <= 0 &&
            Math.abs(b.x - shipX) < 22 && b.y > SHIP_Y - 9 && b.y < SHIP_Y + 9) {
          lives--;
          invuln = 1.5;
          sparks.burst(shipX, SHIP_Y, "#ff785a", 26, 340);
          if (lives <= 0) {
            over = true; status = "Your ship was shot down!";
            break;
          }
          continue;
        }
        if (b.y < H + 10) kept.push(b);
      }
      enemyBullets = kept;

      sparks.update(dt);
      if (over) api.gameOver(status, score);
    }, draw);

    function draw() {
      const g = ctx.createLinearGradient(0, 0, 0, H);
      g.addColorStop(0, "#08081e"); g.addColorStop(1, "#160e34");
      ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);

      for (const s of stars) {                       // twinkling starfield
        const tw = 0.5 + 0.5 * Math.sin(t * 2 + s.x);
        ctx.fillStyle = `rgb(${120 + 100 * tw | 0},${120 + 100 * tw | 0},${120 + 100 * tw | 0})`;
        ctx.beginPath();
        ctx.arc(s.x, s.y, Math.max(1, s.r), 0, Math.PI * 2);
        ctx.fill();
      }

      for (const inv of invaders) {                  // the fleet
        if (!inv.alive) continue;
        const col = ROW_COLORS[inv.row];
        ctx.shadowColor = col; ctx.shadowBlur = 10;
        Arcade.fillRoundRect(ctx, inv.x, inv.y, IW, IH, 6, col);
        ctx.shadowBlur = 0;
        ctx.strokeStyle = "#0c0a1e"; ctx.lineWidth = 2;
        Arcade.roundRect(ctx, inv.x, inv.y, IW, IH, 6); ctx.stroke();
        const wig = 2 * Math.sin(t * 6 + inv.x);     // eyes
        ctx.fillStyle = "#0c0a1e";
        for (const s of [-1, 1]) {
          ctx.beginPath();
          ctx.arc(inv.x + IW / 2 + s * 7, inv.y + IH / 2 + wig / 2, 3, 0,
                  Math.PI * 2);
          ctx.fill();
        }
      }

      if (bullet !== null) {                         // player shot
        ctx.fillStyle = "#fff";
        ctx.fillRect(shipX - 2, bullet - 10, 4, 12);
      }
      ctx.fillStyle = "#ff6e6e";                     // enemy fire
      for (const b of enemyBullets) ctx.fillRect(b.x - 2, b.y, 4, 12);

      // Ship: triangle with an engine glow; blinks while invulnerable.
      if (invuln <= 0 || Math.floor(t * 12) % 2 === 0) {
        ctx.beginPath();
        ctx.moveTo(shipX, SHIP_Y - 14);
        ctx.lineTo(shipX - 22, SHIP_Y + 8);
        ctx.lineTo(shipX + 22, SHIP_Y + 8);
        ctx.closePath();
        ctx.fillStyle = "#8cffc8"; ctx.fill();
        ctx.strokeStyle = "#fff"; ctx.lineWidth = 2; ctx.stroke();
        const glow = 4 + 2 * Math.sin(t * 20);
        ctx.fillStyle = "#ffcd46";
        ctx.beginPath(); ctx.arc(shipX, SHIP_Y + 10, glow, 0, Math.PI * 2);
        ctx.fill();
      }

      sparks.draw(ctx);
      Arcade.text(ctx, `SCORE ${score}`, 24, 30, 26, "#fff", "left");
      Arcade.text(ctx, `WAVE ${wave}`, W / 2, 24, 22, "#aaaad2");
      for (let i = 0; i < lives; i++) {              // life pips
        ctx.fillStyle = "#ff5a82";
        ctx.beginPath(); ctx.arc(30 + i * 26, 56, 8, 0, Math.PI * 2); ctx.fill();
        ctx.strokeStyle = "#ffc8d2"; ctx.lineWidth = 2; ctx.stroke();
      }
      Arcade.speedBadge(ctx, level, W - 18, 26, "right");
    }

    return loop;
  },
});