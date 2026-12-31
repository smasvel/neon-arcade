/* Neon Arcade — Snake (browser port). */
Arcade.register("snake", {
  title: "Snake",
  icon: "🐍",
  color: "#7dff8a",
  tagline: "Eat, grow, don't hit the walls",
  help: "Arrow keys or WASD to steer · eat the glowing food · avoid walls & yourself",

  start(canvas, ctx, input, api) {
    const W = canvas.width, H = canvas.height;
    const CELL = 24, COLS = Math.floor(W / CELL), ROWS = Math.floor(H / CELL);
    const ox = (W - COLS * CELL) / 2, oy = (H - ROWS * CELL) / 2;

    // Seconds per snake step + the floor it shrinks to as the snake eats
    // (mirrors arcade/games/snake.py). Beginner crawls, expert sprints.
    const SPEED = {
      Beginner: { interval: 0.22, min: 0.12 },
      Mid: { interval: 0.14, min: 0.08 },
      Expert: { interval: 0.10, min: 0.06 },
    };
    const level = Arcade.normalizeLevel(api.difficulty);
    const T = SPEED[level];

    let snake, dir, pending, food, score, step, acc, interval, over, t;
    const sparks = new Arcade.Sparks();

    function reset() {
      const cx = Math.floor(COLS / 2), cy = Math.floor(ROWS / 2);
      snake = [{ x: cx, y: cy }, { x: cx - 1, y: cy }, { x: cx - 2, y: cy }];
      dir = { x: 1, y: 0 }; pending = { x: 1, y: 0 };
      score = 0; interval = T.interval; acc = 0; step = 0; over = false; t = 0;
      placeFood();
    }

    function placeFood() {
      do {
        food = { x: (Math.random() * COLS) | 0, y: (Math.random() * ROWS) | 0 };
      } while (snake.some(s => s.x === food.x && s.y === food.y));
    }

    function advance() {
      dir = pending;
      const head = { x: snake[0].x + dir.x, y: snake[0].y + dir.y };
      if (head.x < 0 || head.y < 0 || head.x >= COLS || head.y >= ROWS ||
          snake.some(s => s.x === head.x && s.y === head.y)) {
        over = true;
        sparks.burst(ox + head.x * CELL + 12, oy + head.y * CELL + 12,
                     "#ff5a8c", 30, 320);
        return;
      }
      snake.unshift(head);
      if (head.x === food.x && head.y === food.y) {
        score += 10;
        interval = Math.max(T.min, interval * 0.982);
        sparks.burst(ox + food.x * CELL + 12, oy + food.y * CELL + 12,
                     "#ffcd46", 18, 260);
        placeFood();
      } else {
        snake.pop();
      }
    }

    reset();

    // Demo bot: BFS to the food avoiding the body; when cornered, pick the
    // safe direction with the most open space (flood fill) — mirrors
    // snake.py demo_update. Turns go through the normal tap path.
    const DIR_CODES = [["ArrowUp", 0, -1], ["ArrowDown", 0, 1],
                       ["ArrowLeft", -1, 0], ["ArrowRight", 1, 0]];
    function demoBot() {
      if (over) return;
      const head = snake[0];
      const blocked = new Set(snake.map(s => s.y * COLS + s.x));
      // Breadth-first search over free cells for the shortest safe route.
      const queue = [[head.x, head.y, null]];
      const seen = new Set([head.y * COLS + head.x]);
      let path = null;
      while (queue.length && !path) {
        const [x, y, first] = queue.shift();
        for (const [code, dx, dy] of DIR_CODES) {
          const nx = x + dx, ny = y + dy;
          if (nx < 0 || ny < 0 || nx >= COLS || ny >= ROWS) continue;
          const k = ny * COLS + nx;
          if (blocked.has(k) || seen.has(k)) continue;
          const f = first || code;
          if (nx === food.x && ny === food.y) { path = f; break; }
          seen.add(k);
          queue.push([nx, ny, f]);
        }
      }
      if (path) { input.tapped.push(path); return; }
      // No route to the food: survive — pick any safe direction, preferring
      // the one with the most open space (simple flood fill).
      let best = null, bestRoom = -1;
      for (const [code, dx, dy] of DIR_CODES) {
        const nx = head.x + dx, ny = head.y + dy;
        if (nx < 0 || ny < 0 || nx >= COLS || ny >= ROWS) continue;
        if (blocked.has(ny * COLS + nx)) continue;
        let room = 0;
        const stack = [[nx, ny]];
        const local = new Set([ny * COLS + nx]);
        while (stack.length) {
          const [cx, cy] = stack.pop();
          room++;
          for (const [ddx, ddy] of [[0, -1], [0, 1], [-1, 0], [1, 0]]) {
            const ax = cx + ddx, ay = cy + ddy;
            if (ax < 0 || ay < 0 || ax >= COLS || ay >= ROWS) continue;
            const ak = ay * COLS + ax;
            if (blocked.has(ak) || local.has(ak)) continue;
            local.add(ak); stack.push([ax, ay]);
          }
        }
        if (room > bestRoom) { best = code; bestRoom = room; }
      }
      if (best) input.tapped.push(best);
    }

    const loop = Arcade.createLoop(dt => {
      t += dt;
      if (api.demo) demoBot();
      for (const code of input.drainTaps()) {
        const d = {
          ArrowUp: { x: 0, y: -1 }, KeyW: { x: 0, y: -1 },
          ArrowDown: { x: 0, y: 1 }, KeyS: { x: 0, y: 1 },
          ArrowLeft: { x: -1, y: 0 }, KeyA: { x: -1, y: 0 },
          ArrowRight: { x: 1, y: 0 }, KeyD: { x: 1, y: 0 },
        }[code];
        if (d && !(d.x === -dir.x && d.y === -dir.y)) pending = d;
      }
      if (!over) {
        acc += dt;
        while (acc >= interval) { acc -= interval; advance(); if (over) break; }
      }
      sparks.update(dt);
      if (over) api.gameOver("Game over!", score);
    }, draw);

    function draw() {
      const g = ctx.createLinearGradient(0, 0, 0, H);
      g.addColorStop(0, "#120c30"); g.addColorStop(1, "#1b1046");
      ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);

      // subtle grid
      ctx.strokeStyle = "rgba(120,110,220,0.10)"; ctx.lineWidth = 1;
      for (let c = 0; c <= COLS; c++) {
        ctx.beginPath(); ctx.moveTo(ox + c * CELL, oy);
        ctx.lineTo(ox + c * CELL, oy + ROWS * CELL); ctx.stroke();
      }
      for (let r = 0; r <= ROWS; r++) {
        ctx.beginPath(); ctx.moveTo(ox, oy + r * CELL);
        ctx.lineTo(ox + COLS * CELL, oy + r * CELL); ctx.stroke();
      }

      // food (pulsing)
      const pulse = 1 + Math.sin(t * 6) * 0.15;
      ctx.fillStyle = "#ffcd46";
      ctx.shadowColor = "#ffcd46"; ctx.shadowBlur = 18;
      ctx.beginPath();
      ctx.arc(ox + food.x * CELL + 12, oy + food.y * CELL + 12,
              8 * pulse, 0, Math.PI * 2);
      ctx.fill();
      ctx.shadowBlur = 0;

      // snake (rainbow head->tail)
      for (let i = snake.length - 1; i >= 0; i--) {
        const s = snake[i];
        ctx.fillStyle = Arcade.rainbow(i * 0.06 + t * 0.3);
        ctx.shadowColor = ctx.fillStyle; ctx.shadowBlur = i === 0 ? 16 : 6;
        Arcade.fillRoundRect(ctx, ox + s.x * CELL + 2, oy + s.y * CELL + 2,
                             CELL - 4, CELL - 4, 7, ctx.fillStyle);
      }
      ctx.shadowBlur = 0;

      sparks.draw(ctx);
      Arcade.text(ctx, `Score ${score}`, 18, 26, 24, "#fff", "left");
      Arcade.text(ctx, `Best ${api.best}`, W - 18, 26, 20, "#ffcd46", "right");
      Arcade.speedBadge(ctx, level, W / 2, 26);
    }

    return loop;
  },
});