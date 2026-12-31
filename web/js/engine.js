/* Neon Arcade — shared engine: game registry, input, loop, particles. */
window.Arcade = (() => {
  const games = {};

  function register(name, def) { games[name] = def; }

  /* ------------------------------------------------------------------ *\
   * Input: held keys, one-shot taps, and canvas-space mouse/touch.     *
   * Games drain taps/clicks once per frame; `held` is polled live.     *
   * ------------------------------------------------------------------ */
  const PREVENT = new Set(["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight",
                           "Space"]);

  class Input {
    constructor(canvas) {
      this.canvas = canvas;
      this.held = new Set();
      this.tapped = [];
      this.clicks = [];
      this.mouse = { x: -999, y: -999 };
      this._kd = e => {
        if (PREVENT.has(e.code)) e.preventDefault();
        if (!e.repeat) this.tapped.push(e.code);
        this.held.add(e.code);
      };
      this._ku = e => this.held.delete(e.code);
      this._mm = e => {
        const p = this._toCanvas(e.clientX, e.clientY);
        this.mouse.x = p.x; this.mouse.y = p.y;
      };
      this._md = e => {
        const p = this._toCanvas(e.clientX, e.clientY);
        this.mouse.x = p.x; this.mouse.y = p.y;
        this.clicks.push(p);
      };
      this._ts = e => {           // touch -> click (and stops scrolling)
        e.preventDefault();
        const t = e.changedTouches[0];
        const p = this._toCanvas(t.clientX, t.clientY);
        this.mouse.x = p.x; this.mouse.y = p.y;
        this.clicks.push(p);
      };
      this._tm = e => {           // finger drag steers mouse-style games
        if (!e.touches.length) return;
        e.preventDefault();
        const t = e.touches[0];
        const p = this._toCanvas(t.clientX, t.clientY);
        this.mouse.x = p.x; this.mouse.y = p.y;
      };
      window.addEventListener("keydown", this._kd);
      window.addEventListener("keyup", this._ku);
      canvas.addEventListener("mousemove", this._mm);
      canvas.addEventListener("mousedown", this._md);
      canvas.addEventListener("touchstart", this._ts, { passive: false });
      canvas.addEventListener("touchmove", this._tm, { passive: false });
    }

    _toCanvas(cx, cy) {
      const r = this.canvas.getBoundingClientRect();
      return {
        x: (cx - r.left) * (this.canvas.width / r.width),
        y: (cy - r.top) * (this.canvas.height / r.height),
      };
    }

    drainTaps() { const t = this.tapped; this.tapped = []; return t; }
    drainClicks() { const c = this.clicks; this.clicks = []; return c; }

    destroy() {
      window.removeEventListener("keydown", this._kd);
      window.removeEventListener("keyup", this._ku);
      this.canvas.removeEventListener("mousemove", this._mm);
      this.canvas.removeEventListener("mousedown", this._md);
      this.canvas.removeEventListener("touchstart", this._ts);
      this.canvas.removeEventListener("touchmove", this._tm);
      this.held.clear();
    }
  }

  /* ------------------------------------------------------------------ *\
   * Touch controls: wire the on-screen d-pad / action buttons to an     *
   * Input instance so phone players get held keys + taps, exactly like  *
   * a keyboard. Returns a detach function.                              *
   \* ------------------------------------------------------------------ */
  function attachTouchControls(input) {
    const wrap = document.getElementById("touch-controls");
    if (!wrap) return () => {};
    const offs = [];
    for (const btn of wrap.querySelectorAll(".tc-btn")) {
      const code = btn.dataset.code;
      const down = e => {
        e.preventDefault();
        try { btn.setPointerCapture(e.pointerId); } catch (_) {}
        btn.classList.add("active");
        if (!input.held.has(code)) input.tapped.push(code);
        input.held.add(code);
      };
      const up = () => {
        btn.classList.remove("active");
        input.held.delete(code);
      };
      const menu = e => e.preventDefault();   // no long-press context menu
      btn.addEventListener("pointerdown", down);
      btn.addEventListener("pointerup", up);
      btn.addEventListener("pointercancel", up);
      btn.addEventListener("lostpointercapture", up);
      btn.addEventListener("contextmenu", menu);
      offs.push(() => {
        btn.removeEventListener("pointerdown", down);
        btn.removeEventListener("pointerup", up);
        btn.removeEventListener("pointercancel", up);
        btn.removeEventListener("lostpointercapture", up);
        btn.removeEventListener("contextmenu", menu);
        btn.classList.remove("active");
      });
    }
    return () => { for (const off of offs) off(); };
  }

  /* ------------------------------------------------------------------ */
  function createLoop(update, draw) {
    let raf = 0, last = performance.now(), running = true;
    function frame(now) {
      if (!running) return;
      const dt = Math.min((now - last) / 1000, 0.05);
      last = now;
      update(dt);
      draw();
      raf = requestAnimationFrame(frame);
    }
    raf = requestAnimationFrame(frame);
    return { stop() { running = false; cancelAnimationFrame(raf); } };
  }

  /* ------------------------------------------------------------------ */
  class Sparks {
    constructor() { this.particles = []; }
    burst(x, y, color, count = 14, speed = 260, life = 0.5, gravity = 500) {
      for (let i = 0; i < count; i++) {
        const a = Math.random() * Math.PI * 2;
        const s = speed * (0.3 + Math.random() * 0.7);
        this.particles.push({
          x, y, vx: Math.cos(a) * s, vy: Math.sin(a) * s,
          life: life * (0.6 + Math.random() * 0.6), age: 0,
          color, size: 2 + Math.random() * 3, gravity,
        });
      }
    }
    update(dt) {
      this.particles = this.particles.filter(p => {
        p.age += dt;
        if (p.age >= p.life) return false;
        p.x += p.vx * dt; p.y += p.vy * dt; p.vy += p.gravity * dt;
        return true;
      });
    }
    draw(ctx) {
      for (const p of this.particles) {
        const t = 1 - p.age / p.life;
        ctx.globalAlpha = Math.max(0, t);
        ctx.fillStyle = p.color;
        ctx.beginPath();
        ctx.arc(p.x, p.y, Math.max(1, p.size * t), 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.globalAlpha = 1;
    }
  }

  /* ------------------------------------------------------------------ */
  function roundRect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    if (ctx.roundRect) ctx.roundRect(x, y, w, h, r);
    else ctx.rect(x, y, w, h);
  }

  function fillRoundRect(ctx, x, y, w, h, r, color) {
    ctx.fillStyle = color;
    roundRect(ctx, x, y, w, h, r);
    ctx.fill();
  }

  function rainbow(t, sat = 75, val = 100) {
    return `hsl(${((t % 1) * 360).toFixed(1)}, ${sat}%, ${val / 2.55}%)`;
  }

  function text(ctx, str, x, y, size, color, align = "center",
               bold = true, shadow = true) {
    ctx.font = `${bold ? "bold " : ""}${size}px "Trebuchet MS", Verdana, sans-serif`;
    ctx.textAlign = align;
    ctx.textBaseline = "middle";
    if (shadow) {
      ctx.fillStyle = "rgba(8,6,24,0.85)";
      ctx.fillText(str, x + 2, y + 2);
    }
    ctx.fillStyle = color;
    ctx.fillText(str, x, y);
  }

  /* ------------------------------------------------------------------ *\
   * Difficulty: Beginner / Mid / Expert — shared by every game and the  *
   * menu (mirrors arcade/difficulty.py in the desktop edition).         *
  \* ------------------------------------------------------------------ */
  const LEVELS = ["Beginner", "Mid", "Expert"];
  const DEFAULT_LEVEL = "Beginner";
  const LEVEL_COLORS = { Beginner: "#78ff96", Mid: "#ffcd46", Expert: "#ff785a" };

  function normalizeLevel(x) {
    return LEVELS.includes(x) ? x : DEFAULT_LEVEL;
  }

  // Small pill badge showing the active speed level, drawn into a canvas.
  function speedBadge(ctx, level, x, y, align = "center") {
    level = normalizeLevel(level);
    const col = LEVEL_COLORS[level];
    ctx.font = 'bold 15px "Trebuchet MS", Verdana, sans-serif';
    const label = level.toUpperCase();
    const w = ctx.measureText(label).width + 24, h = 24;
    const bx = align === "left" ? x : align === "right" ? x - w : x - w / 2;
    ctx.globalAlpha = 0.8;
    fillRoundRect(ctx, bx, y - h / 2, w, h, 12, "rgba(10,8,30,0.9)");
    ctx.globalAlpha = 1;
    roundRect(ctx, bx, y - h / 2, w, h, 12);
    ctx.strokeStyle = col; ctx.lineWidth = 2; ctx.stroke();
    text(ctx, label, bx + w / 2, y + 1, 15, col, "center", true, false);
  }

  return { games, register, Input, attachTouchControls, createLoop, Sparks,
           roundRect, fillRoundRect, rainbow, text,
           LEVELS, DEFAULT_LEVEL, LEVEL_COLORS, normalizeLevel, speedBadge };
})();