/* Neon Arcade — 2048 (browser port): slide, merge, chase the golden tile. */
Arcade.register("game2048", {
  title: "2048",
  icon: "🔢",
  color: "#ffcd46",
  tagline: "Merge tiles to the golden 2048",
  help: "Arrow keys or WASD to slide · matching tiles merge · no moves left = over",

  start(canvas, ctx, input, api) {
    const W = canvas.width, H = canvas.height;
    const N = 4;
    const CELL = 104, GAP = 12;
    const BOARD = N * CELL + (N - 1) * GAP;
    const X0 = (W - BOARD) / 2, Y0 = 118;

    // Chance a fresh tile spawns as a 4, and how long slides take.
    const SPEED = {
      Beginner: { four: 0.02, anim: 0.14 },
      Mid: { four: 0.08, anim: 0.10 },
      Expert: { four: 0.18, anim: 0.07 },
    };
    const level = Arcade.normalizeLevel(api.difficulty);
    const T = SPEED[level];

    // value -> [background, text] (mirrors TILE_COLORS in game2048.py)
    const TILE_COLORS = {
      2: ["#282456", "#ebebff"], 4: ["#342e6e", "#ebebff"],
      8: ["#463ca0", "#ffffff"], 16: ["#6046c8", "#ffffff"],
      32: ["#9650dc", "#ffffff"], 64: ["#d25ac8", "#ffffff"],
      128: ["#ff6e82", "#ffffff"], 256: ["#ff8c5a", "#ffffff"],
      512: ["#ffb446", "#28180a"], 1024: ["#ffcd46", "#28180a"],
      2048: ["#ffe66e", "#28180a"],
    };
    const FALLBACK = ["#fff0a0", "#28180a"];

    let tiles, won, animT, score, over, status, t;
    const sparks = new Arcade.Sparks();

    function cellPos(row, col) {
      return [X0 + col * (CELL + GAP), Y0 + row * (CELL + GAP)];
    }

    function emptyCells() {
      const taken = new Set(tiles.map(tl => tl.row * N + tl.col));
      const free = [];
      for (let r = 0; r < N; r++)
        for (let c = 0; c < N; c++)
          if (!taken.has(r * N + c)) free.push([r, c]);
      return free;
    }

    function spawn() {
      const free = emptyCells();
      if (!free.length) return;
      const [row, col] = free[Math.floor(Math.random() * free.length)];
      tiles.push({ value: Math.random() < T.four ? 4 : 2, row, col,
                   prevRow: row, prevCol: col, pop: 1 });
    }

    function movesLeft() {
      if (tiles.length < N * N) return true;
      const g = Array.from({ length: N }, () => new Array(N).fill(0));
      for (const tl of tiles) g[tl.row][tl.col] = tl.value;
      for (let r = 0; r < N; r++)
        for (let c = 0; c < N; c++) {
          if (c + 1 < N && g[r][c] === g[r][c + 1]) return true;
          if (r + 1 < N && g[r][c] === g[r + 1][c]) return true;
        }
      return false;
    }

    function reset() {
      tiles = []; won = false; animT = T.anim; score = 0; over = false;
      status = ""; t = 0;
      spawn(); spawn();
    }

    // Slide and merge everything toward (dr, dc); spawn when it changed.
    function move(dr, dc) {
      const absorbed = new Set();               // tile objects merged away
      for (let idx = 0; idx < N; idx++) {       // one line per row / column
        let line;
        if (dr) {
          line = tiles.filter(tl => tl.col === idx);
          line.sort((a, b) => dr > 0 ? b.row - a.row : a.row - b.row);
        } else {
          line = tiles.filter(tl => tl.row === idx);
          line.sort((a, b) => dc > 0 ? b.col - a.col : a.col - b.col);
        }
        const out = [];
        let i = 0;
        while (i < line.length) {
          if (i + 1 < line.length && line[i].value === line[i + 1].value) {
            const tl = line[i];                // merge pair into the front tile
            tl.value *= 2;
            score += tl.value;
            tl.pop = 1;
            absorbed.add(line[i + 1]);
            out.push(tl);
            if (tl.value === 2048 && !won) {
              won = true;
              const [x, y] = cellPos(tl.row, tl.col);
              sparks.burst(x + CELL / 2, y + CELL / 2, "#ffe66e", 30, 380);
            }
            i += 2;
          } else {
            out.push(line[i]);
            i += 1;
          }
        }
        for (let k = 0; k < out.length; k++) {  // compact toward the edge
          if (dr) { out[k].prevRow = out[k].row; out[k].row = dr < 0 ? k : N - 1 - k; out[k].col = idx; }
          else { out[k].prevCol = out[k].col; out[k].col = dc < 0 ? k : N - 1 - k; out[k].row = idx; }
        }
      }
      const changed = absorbed.size > 0 ||
        tiles.some(tl => tl.prevRow !== tl.row || tl.prevCol !== tl.col);
      if (!changed) {
        if (!movesLeft()) { over = true; status = "No moves left!"; }
        return;
      }
      tiles = tiles.filter(tl => !absorbed.has(tl));
      animT = 0;
      spawn();
      if (!movesLeft()) { over = true; status = "No moves left!"; }
    }

    reset();

    // Demo bot: greedy one-ply — simulate all four slides on a copy of the
    // value grid, keep the one that merges the most and leaves the most room
    // (mirrors game2048.py demo_update). Waits ~0.25 s between moves so the
    // demo is watchable instead of a blur.
    let demoCd = 0;
    function simMove(grid, dr, dc) {
      const g = grid.map(r => r.slice());
      let gained = 0;
      for (let idx = 0; idx < N; idx++) {
        // Extract the line from the destination edge inward, compact + merge
        // toward the front, then write it back the same way.
        const line = [];
        for (let k = 0; k < N; k++) {
          const r = dr ? (dr > 0 ? N - 1 - k : k) : idx;
          const c = dr ? idx : (dc > 0 ? N - 1 - k : k);
          line.push(g[r][c]);
        }
        const out = [];
        let i = 0;
        while (i < N) {
          if (line[i] !== 0 && i + 1 < N && line[i] === line[i + 1]) {
            out.push(line[i] * 2); gained += line[i] * 2; i += 2;
          } else {
            if (line[i] !== 0) out.push(line[i]);
            i += 1;
          }
        }
        while (out.length < N) out.push(0);
        for (let k = 0; k < N; k++) {
          const r = dr ? (dr > 0 ? N - 1 - k : k) : idx;
          const c = dr ? idx : (dc > 0 ? N - 1 - k : k);
          g[r][c] = out[k];
        }
      }
      return { grid: g, gained };
    }

    function demoBot(dt) {
      if (over) return;
      demoCd -= dt;
      if (demoCd > 0) return;
      const grid = Array.from({ length: N }, () => new Array(N).fill(0));
      for (const tl of tiles) grid[tl.row][tl.col] = tl.value;
      let bestKey = null, bestVal = null;
      for (const [code, dr, dc] of [["ArrowLeft", 0, -1], ["ArrowRight", 0, 1],
                                    ["ArrowUp", -1, 0], ["ArrowDown", 1, 0]]) {
        const { grid: ng, gained } = simMove(grid, dr, dc);
        if (ng.every((row, r) => row.every((v, c) => v === grid[r][c])))
          continue;                        // that direction is a no-op
        let empties = 0, maxV = 0;
        for (const row of ng) for (const v of row) {
          if (!v) empties++;
          if (v > maxV) maxV = v;
        }
        const val = gained * 3 + empties * 2 + maxV;
        if (bestVal === null || val > bestVal) { bestKey = code; bestVal = val; }
      }
      // A fully stuck board still needs one move attempt to trigger the
      // "no moves left" game-over check.
      input.tapped.push(bestKey || "ArrowLeft");
      demoCd = 0.25;
    }

    const loop = Arcade.createLoop(dt => {
      t += dt;
      if (over) { sparks.update(dt); return; }
      if (api.demo) demoBot(dt);
      animT = Math.min(T.anim, animT + dt);
      for (const tl of tiles) tl.pop = Math.max(0, tl.pop - dt / 0.18);
      sparks.update(dt);

      for (const code of input.drainTaps()) {
        const d = { ArrowUp: [-1, 0], KeyW: [-1, 0],
                    ArrowDown: [1, 0], KeyS: [1, 0],
                    ArrowLeft: [0, -1], KeyA: [0, -1],
                    ArrowRight: [0, 1], KeyD: [0, 1] }[code];
        if (d && !over) move(d[0], d[1]);
      }
      if (over) api.gameOver(status, score);
    }, draw);

    function draw() {
      const g = ctx.createLinearGradient(0, 0, 0, H);
      g.addColorStop(0, "#120e2e"); g.addColorStop(1, "#1e143e");
      ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);

      Arcade.fillRoundRect(ctx, X0 - 10, Y0 - 10, BOARD + 20, BOARD + 20, 18,
                           "#181438");
      ctx.strokeStyle = "#5a50aa"; ctx.lineWidth = 2;
      Arcade.roundRect(ctx, X0 - 10, Y0 - 10, BOARD + 20, BOARD + 20, 18);
      ctx.stroke();
      for (let r = 0; r < N; r++)
        for (let c = 0; c < N; c++) {
          const [x, y] = cellPos(r, c);
          Arcade.fillRoundRect(ctx, x, y, CELL, CELL, 10, "#221e4a");
        }

      // Smoothstep slide tween between previous and current cells.
      const prog = T.anim ? Math.min(1, animT / T.anim) : 1;
      const ease = prog * prog * (3 - 2 * prog);
      for (const tl of tiles) {
        const row = tl.prevRow + (tl.row - tl.prevRow) * ease;
        const col = tl.prevCol + (tl.col - tl.prevCol) * ease;
        const [x, y] = cellPos(row, col);
        let size = CELL;
        const scale = 1 + 0.18 * Math.sin(tl.pop * Math.PI);
        if (scale > 1) size = CELL * scale;          // pop grows the tile a touch
        const [bg, fg] = TILE_COLORS[tl.value] || FALLBACK;
        const tx = x + (CELL - size) / 2, ty = y + (CELL - size) / 2;
        ctx.shadowColor = bg; ctx.shadowBlur = 14;
        Arcade.fillRoundRect(ctx, tx, ty, size, size, 10, bg);
        ctx.shadowBlur = 0;
        Arcade.text(ctx, String(tl.value), tx + size / 2, ty + size / 2 + 1,
                    tl.value < 100 ? 44 : tl.value < 1000 ? 36 : 30, fg);
      }

      sparks.draw(ctx);
      Arcade.text(ctx, `SCORE ${score}`, 24, 30, 26, "#fff", "left");
      if (won)
        Arcade.text(ctx, "2048! keep merging for a higher score", W / 2, 66,
                    22, "#ffe66e");
      Arcade.speedBadge(ctx, level, W - 18, 26, "right");
    }

    return loop;
  },
});