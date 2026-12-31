/* Neon Arcade — F1 Racer (browser port): three laps of the neon grand prix.
   Mirrors arcade/games/f1racer.py: same circuit, same physics, same tuning. */

// Circuit + pre-rendered surfaces are built once per page and shared by
// every round (the pygame edition caches them the same way).
let f1Track = null;

// --- circuit geometry ------------------------------------------------------
const F1_WORLD_W = 3200, F1_WORLD_H = 2200;
const F1_TRACK_HALF = 60, F1_GRAVEL_HALF = 88;
const F1_N_PTS = 256, F1_CP_EVERY = F1_N_PTS / 8, F1_CP_R = 110;
const F1_LAPS = 3, F1_COUNT_TIME = 3.6, F1_GO_FLASH = 0.8;

// Control points of the circuit (clockwise), Catmull-Rom smoothed.
const F1_POINTS = [
  [600, 1950], [1600, 1950],                 // home straight (east)
  [2100, 1750], [2350, 1400], [2350, 1000],  // T1 sweeper up the right
  [2150, 700], [1850, 750], [1650, 550],     // chicane
  [1100, 500],                               // top straight (west)
  [650, 600], [450, 900], [650, 1150],       // hairpin, top-left
  [1000, 1250], [1300, 1100], [1550, 1250],  // S-block
  [1800, 1450], [1450, 1650],                // down to the final corner
];

// --- car tuning per level (mirrors the pygame tables) -----------------------
const F1_SPEED = {
  Beginner: { top: 430, accel: 300, grip: 5.0, turn: 2.4 },
  Mid:      { top: 530, accel: 380, grip: 6.5, turn: 2.8 },
  Expert:   { top: 630, accel: 470, grip: 8.0, turn: 3.2 },
};
const F1_BRAKE = 520, F1_REVERSE_MAX = 110, F1_DRAG = 0.35;
const F1_KMH = 0.5, F1_DRS_MULT = 1.12, F1_DRS_MIN_SPEED = 0.55;
const F1_GRASS = { top: 0.45, accel: 0.55, grip: 0.5, turn: 0.8 };
const F1_START_IDX = 10;

// Race-timing format: m:ss.mmm (dashes before a time exists).
function f1FmtTime(t) {
  if (t === null || t === undefined) return "--:--.---";
  const m = Math.floor(t / 60);
  return `${m}:${(t - 60 * m).toFixed(3).padStart(6, "0")}`;
}

// Closed Catmull-Rom spline through the control points.
function f1CatmullRom(pts, samples = 16) {
  const out = [], n = pts.length;
  for (let i = 0; i < n; i++) {
    const p0 = pts[(i - 1 + n) % n], p1 = pts[i];
    const p2 = pts[(i + 1) % n], p3 = pts[(i + 2) % n];
    for (let s = 0; s < samples; s++) {
      const t = s / samples, t2 = t * t, t3 = t2 * t;
      out.push([
        0.5 * (2 * p1[0] + (-p0[0] + p2[0]) * t
               + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2
               + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3),
        0.5 * (2 * p1[1] + (-p0[1] + p2[1]) * t
               + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2
               + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3),
      ]);
    }
  }
  return out;
}

// Walk the closed polyline by equal arc length -> n evenly spaced points.
function f1Resample(pts, n) {
  const m = pts.length;
  const cum = [0];
  for (let i = 0; i < m; i++)
    cum.push(cum[i] + Math.hypot(pts[(i + 1) % m][0] - pts[i][0],
                                 pts[(i + 1) % m][1] - pts[i][1]));
  const step = cum[m] / n;
  const out = [];
  let i = 0;
  for (let k = 0; k < n; k++) {
    const target = k * step;
    while (cum[i + 1] < target) i++;
    const span = cum[i + 1] - cum[i];
    const f = span > 0 ? (target - cum[i]) / span : 0;
    out.push([pts[i][0] + (pts[(i + 1) % m][0] - pts[i][0]) * f,
              pts[i][1] + (pts[(i + 1) % m][1] - pts[i][1]) * f]);
  }
  return out;
}

// Deterministic speckle pattern (same seed as the pygame edition).
function f1Rng(seed) {
  let a = seed >>> 0;
  return () => {
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// Centreline data + the pre-rendered world and minimap canvases.
function f1BuildTrack() {
  const dense = f1Resample(f1CatmullRom(F1_POINTS), F1_N_PTS);
  const n = dense.length;
  const tang = [];
  for (let i = 0; i < n; i++) {                    // unit tangents, closed loop
    const [x0, y0] = dense[(i - 1 + n) % n];
    const [x1, y1] = dense[(i + 1) % n];
    const d = Math.hypot(x1 - x0, y1 - y0) || 1;
    tang.push([(x1 - x0) / d, (y1 - y0) / d]);
  }
  const cps = [];
  for (let k = 0; k < n / F1_CP_EVERY; k++) cps.push(dense[k * F1_CP_EVERY]);
  const drs = dense.map(p => p[1] > 1860);         // home straight only

  const world = document.createElement("canvas");
  world.width = F1_WORLD_W; world.height = F1_WORLD_H;
  const c = world.getContext("2d");
  c.fillStyle = "#163622"; c.fillRect(0, 0, F1_WORLD_W, F1_WORLD_H);
  const rnd = f1Rng(7);
  for (let i = 0; i < 5000; i++) {                 // fixed grass speckle
    c.fillStyle = rnd() < 0.5 ? "#1e422a" : "#102c1c";
    c.fillRect((rnd() * F1_WORLD_W) | 0, (rnd() * F1_WORLD_H) | 0, 1, 1);
  }

  function ribbon(half, color) {                   // one smooth band
    c.strokeStyle = color; c.lineWidth = half * 2;
    c.lineJoin = "round"; c.lineCap = "round";
    c.beginPath();
    c.moveTo(dense[0][0], dense[0][1]);
    for (let i = 1; i <= n; i++) c.lineTo(dense[i % n][0], dense[i % n][1]);
    c.stroke();
  }
  ribbon(F1_GRAVEL_HALF, "#8b7856");               // gravel runoff apron
  ribbon(F1_TRACK_HALF, "#2c2c3a");                // asphalt

  // DRS zone: dashed green line down the middle of the home straight.
  c.strokeStyle = "#3c965f"; c.lineWidth = 3;
  c.beginPath();
  let pen = false;
  for (let i = 0; i < n; i++) {
    if (drs[i] && i % 4 === 0) {
      const [x1, y1] = dense[(i + 1) % n];
      if (!pen) { c.moveTo(dense[i][0], dense[i][1]); pen = true; }
      else c.lineTo(dense[i][0], dense[i][1]);
      c.lineTo(x1, y1);
    } else pen = false;
  }
  c.stroke();

  // Curbs on quick sections, white edge lines elsewhere.
  for (let i = 0; i < n; i++) {
    const [x0, y0] = dense[i];
    const [x1, y1] = dense[(i + 1) % n];
    const [tx0, ty0] = tang[i], [tx1, ty1] = tang[(i + 1) % n];
    let dA = Math.atan2(ty1, tx1) - Math.atan2(ty0, tx0);
    while (dA > Math.PI) dA -= 2 * Math.PI;
    while (dA < -Math.PI) dA += 2 * Math.PI;
    const b = Math.abs(dA);
    const nx0 = -ty0, ny0 = tx0, nx1 = -ty1, ny1 = tx1;
    if (b > 0.07) {
      c.fillStyle = (i >> 1) % 2 === 0 ? "#eb3c46" : "#f0f0f5";
      for (const side of [1, -1]) {
        c.beginPath();
        c.moveTo(x0 + side * nx0 * 48, y0 + side * ny0 * 48);
        c.lineTo(x1 + side * nx1 * 62, y1 + side * ny1 * 62);
        c.lineTo(x1 + side * nx1 * 48, y1 + side * ny1 * 48);
        c.lineTo(x0 + side * nx0 * 62, y0 + side * ny0 * 62);
        c.closePath(); c.fill();
      }
    } else {
      c.strokeStyle = "#e1e4f0"; c.lineWidth = 3;
      for (const side of [1, -1]) {
        c.beginPath();
        c.moveTo(x0 + side * nx0 * 55, y0 + side * ny0 * 55);
        c.lineTo(x1 + side * nx1 * 55, y1 + side * ny1 * 55);
        c.stroke();
      }
    }
  }

  // Start/finish: chequered band across the track at index 0.
  {
    const [tx, ty] = tang[0];
    const nx = -ty, ny = tx;
    const [px, py] = dense[0];
    for (let r = 0; r < 2; r++) {
      for (let col = 0; col < 10; col++) {
        c.fillStyle = (r + col) % 2 === 0 ? "#f5f5fa" : "#191920";
        const o0 = -55 + col * 11, o1 = -55 + (col + 1) * 11;
        const a0 = -12 + r * 12, a1 = -12 + (r + 1) * 12;
        c.beginPath();
        c.moveTo(px + tx * a0 + nx * o0, py + ty * a0 + ny * o0);
        c.lineTo(px + tx * a1 + nx * o0, py + ty * a1 + ny * o0);
        c.lineTo(px + tx * a1 + nx * o1, py + ty * a1 + ny * o1);
        c.lineTo(px + tx * a0 + nx * o1, py + ty * a0 + ny * o1);
        c.closePath(); c.fill();
      }
    }
  }

  // Thin sector lines at the other checkpoints.
  for (let k = 1; k < cps.length; k++) {
    const i = k * F1_CP_EVERY;
    const [cx, cy] = cps[k];
    const [tx, ty] = tang[i];
    c.strokeStyle = "#7882af"; c.lineWidth = 3;
    c.beginPath();
    c.moveTo(cx + ty * 55, cy - tx * 55);
    c.lineTo(cx - ty * 55, cy + tx * 55);
    c.stroke();
  }

  // Minimap: the whole circuit scaled into a small panel.
  const mm = 200 / F1_WORLD_W;
  const mini = document.createElement("canvas");
  mini.width = 200; mini.height = 138;
  const m = mini.getContext("2d");
  Arcade.fillRoundRect(m, 0, 0, 200, 138, 8, "rgba(12,10,30,0.75)");
  Arcade.roundRect(m, 1, 1, 198, 136, 8);
  m.strokeStyle = "#464b78"; m.lineWidth = 2; m.stroke();
  m.strokeStyle = "#96a0d2"; m.lineWidth = 3;
  m.beginPath();
  m.moveTo(dense[0][0] * mm, dense[0][1] * mm);
  for (let i = 1; i <= n; i++)
    m.lineTo(dense[i % n][0] * mm, dense[i % n][1] * mm);
  m.stroke();
  m.fillStyle = "#ffffff";
  m.beginPath();
  m.arc(dense[0][0] * mm, dense[0][1] * mm, 3, 0, Math.PI * 2); m.fill();

  return { pts: dense, tang, cps, drs, world, mini, mm };
}

Arcade.register("f1racer", {
  title: "F1 Racer",
  icon: "🏎️",
  color: "#ff465a",
  tagline: "Three laps of the neon grand prix",
  help: "W/↑ throttle · S/↓ brake & reverse · A D steer · DRS on the home straight",

  start(canvas, ctx, input, api) {
    const W = canvas.width, H = canvas.height;
    const level = Arcade.normalizeLevel(api.difficulty);
    const T = F1_SPEED[level];

    if (!f1Track) f1Track = f1BuildTrack();
    const tr = f1Track;
    const sparks = new Arcade.Sparks();

    let carX, carY, heading, vel, steerVal, braking, trackIdx, offTrack, drs;
    let countdown, goTimer, raceTime, lapStart, lapsDone, lapTimes, bestLap;
    let nextCp, score, over, status, camX, camY;

    function reset() {
      [carX, carY] = tr.pts[F1_START_IDX];
      const [tx, ty] = tr.tang[F1_START_IDX];
      heading = Math.atan2(ty, tx);
      vel = [0, 0]; steerVal = 0; braking = false;
      trackIdx = F1_START_IDX; offTrack = false; drs = false;
      countdown = F1_COUNT_TIME; goTimer = 0;
      raceTime = 0; lapStart = 0; lapsDone = 0; lapTimes = []; bestLap = null;
      nextCp = 1; score = 0; over = false; status = "";
      camX = Math.min(F1_WORLD_W - W, Math.max(0, carX - W / 2));
      camY = Math.min(F1_WORLD_H - H, Math.max(0, carY - H / 2));
    }

    // Local-window search keeps the car glued to its bit of circuit.
    function nearestTrackPoint() {
      const pts = tr.pts, n = pts.length;
      let best = trackIdx, bestD = Infinity;
      for (let k = -14; k <= 14; k++) {
        const i = (trackIdx + k + n) % n;
        const d = (pts[i][0] - carX) ** 2 + (pts[i][1] - carY) ** 2;
        if (d < bestD) { best = i; bestD = d; }
      }
      trackIdx = best;
      offTrack = Math.sqrt(bestD) > F1_TRACK_HALF;
    }

    function checkCps() {
      const [cx, cy] = tr.cps[nextCp];
      if (Math.hypot(cx - carX, cy - carY) > F1_CP_R) return;
      if (nextCp === 0) {
        // Crossed the line with every sector behind us -> lap complete.
        const lapT = raceTime - lapStart;
        lapTimes.push(lapT);
        if (bestLap === null || lapT < bestLap) bestLap = lapT;
        lapsDone++; score += 500; lapStart = raceTime;
        sparks.burst(carX, carY, "#78ff96", 26, 300, 0.7, 120);
        if (lapsDone >= F1_LAPS) {
          over = true; score += 1000;
          status = `Race complete! Best lap ${f1FmtTime(bestLap)}`;
          return;
        }
        nextCp = 1;
      } else {
        score += 10;
        nextCp = (nextCp + 1) % tr.cps.length;
      }
    }

    function updateCamera(dt) {
      const tx = Math.min(F1_WORLD_W - W, Math.max(0, carX - W / 2));
      const ty = Math.min(F1_WORLD_H - H, Math.max(0, carY - H / 2));
      const k = Math.min(1, dt * 6);
      camX += (tx - camX) * k;
      camY += (ty - camY) * k;
    }

    reset();

    const loop = Arcade.createLoop(dt => {
      if (over) { sparks.update(dt); return; }

      // Start lights: the world is frozen until they go out.
      if (countdown > 0) {
        countdown -= dt;
        if (countdown <= 0) goTimer = F1_GO_FLASH;
        updateCamera(dt);
        return;
      }
      goTimer = Math.max(0, goTimer - dt);
      raceTime += dt;

      let throttle = 0, brake = 0, steer = 0;
      if (api.demo) {
        // Demo bot: pure-pursuit driver — aims at a point on the centreline
        // ahead of the car and lifts off / brakes before big bends (mirrors
        // f1racer.py demo_update). Uses last frame's trackIdx, like the
        // desktop bot running before update().
        const pts = tr.pts, n = pts.length;
        const spd = Math.hypot(vel[0], vel[1]);
        // Aim point further ahead the faster we go.
        const i2 = (trackIdx + 5 + Math.floor(spd / 55)) % n;
        const want = Math.atan2(pts[i2][1] - carY, pts[i2][0] - carX);
        let diff = (want - heading) % (Math.PI * 2);
        if (diff > Math.PI) diff -= Math.PI * 2;
        if (diff < -Math.PI) diff += Math.PI * 2;
        steer = Math.max(-1, Math.min(1, diff * 2.4));
        // Upcoming bend: tangent swing over the next ~26 points decides how
        // fast the corner can be taken.
        const t0 = tr.tang[trackIdx];
        const t1 = tr.tang[(trackIdx + 26) % n];
        const bend = Math.abs(Math.atan2(t0[0] * t1[1] - t0[1] * t1[0],
                                         t0[0] * t1[0] + t0[1] * t1[1]));
        let cornerSpeed = T.top * Math.max(0.42, 1 - bend * 1.15);
        cornerSpeed *= 1 - Math.min(0.45, Math.abs(diff));  // wide lines slow
        if (spd > cornerSpeed * 1.04) brake = 1;
        else throttle = 1;
      } else {
        if (input.held.has("ArrowUp") || input.held.has("KeyW")) throttle = 1;
        if (input.held.has("ArrowDown") || input.held.has("KeyS")) brake = 1;
        if (input.held.has("ArrowRight") || input.held.has("KeyD")) steer += 1;
        if (input.held.has("ArrowLeft") || input.held.has("KeyA")) steer -= 1;
      }

      nearestTrackPoint();
      const speed = Math.hypot(vel[0], vel[1]);
      // DRS: open the second wind gate on the home straight when quick.
      drs = !offTrack && tr.drs[trackIdx] && speed > F1_DRS_MIN_SPEED * T.top;
      const top = T.top * (drs ? F1_DRS_MULT : 1);
      let accel = T.accel, grip = T.grip, turn = T.turn;
      if (offTrack) {                       // grass slows everything down
        top *= F1_GRASS.top; accel *= F1_GRASS.accel;
        grip *= F1_GRASS.grip; turn *= F1_GRASS.turn;
      }

      let cosA = Math.cos(heading), sinA = Math.sin(heading);
      let fwd = vel[0] * cosA + vel[1] * sinA;
      if (throttle && fwd < top) {
        vel[0] += cosA * accel * dt;
        vel[1] += sinA * accel * dt;
      }
      braking = false;
      if (brake) {
        if (fwd > 1) {
          const dec = Math.min(F1_BRAKE * dt, fwd);
          vel[0] -= cosA * dec;
          vel[1] -= sinA * dec;
          braking = true;
        } else if (fwd > -F1_REVERSE_MAX) { // stuck? creep backwards
          vel[0] -= cosA * accel * 0.35 * dt;
          vel[1] -= sinA * accel * 0.35 * dt;
        }
      }

      const drag = Math.max(0, 1 - F1_DRAG * dt);   // coast-down
      vel[0] *= drag; vel[1] *= drag;

      // Steering needs speed to bite, and flips when reversing.
      steerVal += (steer - steerVal) * Math.min(1, dt * 12);
      const bite = Math.min(1, Math.abs(fwd) / 140);
      heading += steerVal * turn * bite * (fwd >= 0 ? 1 : -1) * dt;

      // Grip: bleed lateral slide away — low grip drifts, high grip bites.
      cosA = Math.cos(heading); sinA = Math.sin(heading);
      fwd = vel[0] * cosA + vel[1] * sinA;
      const latX = vel[0] - cosA * fwd, latY = vel[1] - sinA * fwd;
      const keep = Math.exp(-grip * dt);
      vel[0] = cosA * fwd + latX * keep;
      vel[1] = sinA * fwd + latY * keep;

      let sp = Math.hypot(vel[0], vel[1]);
      if (sp > top) {                        // top-speed cap
        vel[0] *= top / sp; vel[1] *= top / sp;
      }

      carX += vel[0] * dt;
      carY += vel[1] * dt;
      carX = Math.min(F1_WORLD_W - 30, Math.max(30, carX));
      carY = Math.min(F1_WORLD_H - 30, Math.max(30, carY));

      // Tyre smoke when sliding sideways or churning on the grass.
      const slip = Math.hypot(latX, latY);
      if (sp > 60 && (slip > 130 || (offTrack && sp > 90))) {
        if (Math.random() < dt * 30) {
          sparks.burst(carX - cosA * 16, carY - sinA * 16,
                       offTrack ? "#968c78" : "#aaaab9",
                       2, 26, 0.55, 0);
        }
      }
      sparks.update(dt);

      checkCps();
      updateCamera(dt);
      if (over) api.gameOver(status, score);
    }, draw);

    function drawCar(x, y) {
      ctx.save();
      ctx.translate(x, y);
      ctx.rotate(heading);
      ctx.fillStyle = "#121218";                    // tyres
      for (const [wx, wy] of [[13, -10], [13, 10], [-12, -11], [-12, 11]])
        ctx.fillRect(wx - 5, wy - 3, 10, 6);
      ctx.fillStyle = "#232330";
      ctx.fillRect(-24, -12, 5, 24);                // rear wing
      ctx.fillRect(19, -13, 5, 26);                 // front wing
      ctx.beginPath();                              // body
      ctx.moveTo(22, 0); ctx.lineTo(10, -6); ctx.lineTo(-14, -7);
      ctx.lineTo(-18, -4); ctx.lineTo(-18, 4); ctx.lineTo(-14, 7);
      ctx.lineTo(10, 6); ctx.closePath();
      ctx.fillStyle = "#eb2d46"; ctx.fill();
      ctx.strokeStyle = "#ff788c"; ctx.lineWidth = 1; ctx.stroke();
      if (braking) {                                // brake glow behind
        ctx.fillStyle = "#ff3c3c";
        ctx.beginPath(); ctx.arc(-22, 0, 6, 0, Math.PI * 2); ctx.fill();
      }
      ctx.fillStyle = "#f0f5ff";                    // helmet
      ctx.beginPath(); ctx.arc(0, 0, 4, 0, Math.PI * 2); ctx.fill();
      ctx.restore();
    }

    function draw() {
      const ox = Math.round(camX), oy = Math.round(camY);
      ctx.save();                                   // --- world space ---
      ctx.translate(-ox, -oy);
      ctx.drawImage(tr.world, 0, 0);
      sparks.draw(ctx);                             // tyre smoke
      drawCar(carX, carY);
      ctx.restore();

      // Minimap with a live car dot.
      ctx.drawImage(tr.mini, 16, H - 154);
      const mx = 16 + carX * tr.mm, my = H - 154 + carY * tr.mm;
      ctx.fillStyle = "#ff5064";
      ctx.beginPath(); ctx.arc(mx, my, 4, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = "#ffffff"; ctx.lineWidth = 1; ctx.stroke();

      // HUD
      Arcade.text(ctx, `LAP ${Math.min(lapsDone + 1, F1_LAPS)}/${F1_LAPS}`,
                  96, 26, 30, "#fff");
      Arcade.text(ctx, `LAP TIME ${f1FmtTime(raceTime - lapStart)}`,
                  160, 58, 22, "#c8cdf0");
      Arcade.text(ctx, `BEST ${f1FmtTime(bestLap)}`, 120, 86, 20, "#aaafd7");
      const kmh = Math.round(Math.hypot(vel[0], vel[1]) * F1_KMH);
      Arcade.text(ctx, `${kmh} KM/H`, W - 90, 66, 30, "#ffdc78");
      if (drs) Arcade.text(ctx, "DRS", W - 190, 66, 26, "#5aff8c");

      if (countdown > 0) {                          // five red lights, then go
        const lit = Math.min(5, Math.floor((F1_COUNT_TIME - countdown) / 0.6));
        for (let i = 0; i < 5; i++) {
          const x = W / 2 - 72 + i * 36;
          if (i < lit) {
            ctx.shadowColor = "#ff3c46"; ctx.shadowBlur = 20;
            ctx.fillStyle = "#ff3c46";
            ctx.beginPath(); ctx.arc(x, 96, 13, 0, Math.PI * 2); ctx.fill();
            ctx.shadowBlur = 0;
          } else {
            ctx.strokeStyle = "#3c3750"; ctx.lineWidth = 2;
            ctx.beginPath(); ctx.arc(x, 96, 13, 0, Math.PI * 2); ctx.stroke();
          }
        }
        Arcade.text(ctx, "W/UP throttle · S/DOWN brake · A D steer",
                    W / 2, H - 40, 22, "#bec3e6");
      } else if (goTimer > 0) {
        Arcade.text(ctx, "GO!", W / 2, H / 2 - 40, 64, "#78ff96");
      }
      Arcade.speedBadge(ctx, level, W - 18, 26, "right");
    }

    return loop;
  },
});