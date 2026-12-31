/* Neon Arcade — front-end controller: auth, menu, game hosting. */
(() => {
  const $ = id => document.getElementById(id);

  const screens = {
    auth: $("auth-screen"),
    menu: $("menu-screen"),
    game: $("game-screen"),
  };
  const GAME_ORDER = ["snake", "pong", "breakout", "flappy", "mole",
                      "spaceinvaders", "game2048", "simon", "dodgerain",
                      "stacktower", "f1racer", "blackjack", "higherlower",
                      "crazyeights"];

  let currentUser = null;   // {username, role}
  let bestScores = {};      // {gameName: best}
  let setupMode = false;
  let currentGame = null;   // {handle, name}
  let liveApi = null;       // gameApi of the running game (demo flag lives here)

  /* ------------------------------- demo mode -----------------------------
   * The bot drives the round through each game's demo hook (games check
   * `api.demo` every frame). Demo rounds never submit high scores, and a
   * demo game-over returns to the menu after 3.5 s — mirroring main.py. */
  let demoActive = false;
  let demoStripTimer = null;
  let demoReturnTimer = null;

  /* --------------------------- difficulty ------------------------------ */
  // Beginner / Mid / Expert speed level, remembered between visits.
  let difficulty = Arcade.DEFAULT_LEVEL;
  try {
    difficulty = Arcade.normalizeLevel(localStorage.getItem("neonArcadeDifficulty"));
  } catch (_) { /* private mode etc. — keep the default */ }

  function renderSpeedPills() {
    for (const btn of document.querySelectorAll(".speed-pill")) {
      const on = btn.dataset.level === difficulty;
      btn.classList.toggle("selected", on);
      btn.style.setProperty("--pill-color",
                           Arcade.LEVEL_COLORS[btn.dataset.level]);
    }
  }

  for (const btn of document.querySelectorAll(".speed-pill")) {
    btn.addEventListener("click", () => {
      difficulty = Arcade.normalizeLevel(btn.dataset.level);
      try { localStorage.setItem("neonArcadeDifficulty", difficulty); }
      catch (_) { /* not persistable — fine */ }
      renderSpeedPills();
    });
  }
  renderSpeedPills();

  /* ------------------------------- helpers ------------------------------ */
  async function api(path, opts = {}) {
    const res = await fetch(path, {
      headers: { "Content-Type": "application/json" },
      credentials: "same-origin",
      ...opts,
    });
    let data = {};
    try { data = await res.json(); } catch (_) { /* empty body */ }
    if (!res.ok) throw Object.assign(new Error(data.error || res.statusText),
                                     { status: res.status });
    return data;
  }

  function show(name) {
    for (const [key, el] of Object.entries(screens))
      el.classList.toggle("hidden", key !== name);
  }

  /* -------------------------------- auth -------------------------------- */
  function enterAuthMode(isSetup) {
    setupMode = isSetup;
    $("auth-subtitle").textContent = isSetup
      ? "First run — create the admin account"
      : "Sign in to play";
    $("auth-submit").textContent = isSetup ? "Create admin account" : "Sign in";
    $("confirm-row").classList.toggle("hidden", !isSetup);
    $("auth-pass").autocomplete = isSetup ? "new-password" : "current-password";
    $("auth-error").classList.add("hidden");
    show("auth");
    $("auth-user").focus();
  }

  function authError(msg) {
    const el = $("auth-error");
    el.textContent = msg;
    el.classList.remove("hidden");
  }

  $("auth-form").addEventListener("submit", async e => {
    e.preventDefault();
    const username = $("auth-user").value.trim();
    const password = $("auth-pass").value;
    try {
      let user;
      if (setupMode) {
        const confirm = $("auth-pass2").value;
        user = await api("/api/register", {
          method: "POST",
          body: JSON.stringify({ username, password, confirm }),
        });
      } else {
        user = await api("/api/login", {
          method: "POST",
          body: JSON.stringify({ username, password }),
        });
      }
      currentUser = { username: user.username, role: user.role };
      await enterMenu();
    } catch (err) {
      authError(err.message);
    }
  });

  $("logout-btn").addEventListener("click", async () => {
    try { await api("/api/logout", { method: "POST" }); } catch (_) {}
    currentUser = null;
    stopCurrentGame();
    enterAuthMode(false);
  });

  /* -------------------------------- menu -------------------------------- */
  async function enterMenu() {
    bestScores = await api("/api/scores");
    renderCards();
    $("whoami").textContent =
      `${currentUser.username}${currentUser.role === "admin" ? " (admin)" : ""}`;
    $("admin-btn").classList.toggle("hidden", currentUser.role !== "admin");
    show("menu");
  }

  function renderCards() {
    const wrap = $("game-cards");
    wrap.innerHTML = "";
    for (const name of GAME_ORDER) {
      const def = Arcade.games[name];
      if (!def) continue;
      const best = bestScores[name] || 0;
      const slot = document.createElement("div");
      slot.className = "card-slot";
      const card = document.createElement("button");
      card.className = "game-card";
      card.style.setProperty("--card-color", def.color);
      card.innerHTML = `
        <span class="card-icon">${def.icon}</span>
        <span class="card-body">
          <span class="card-name">${def.title}</span><br>
          <span class="card-tag">${def.tagline}</span>
        </span>
        <span class="card-best ${best ? "" : "none"}">
          ${best ? "BEST " + best : "no record yet"}</span>`;
      card.addEventListener("click", () => startGame(name, false));
      const demoBtn = document.createElement("button");
      demoBtn.className = "card-demo";
      demoBtn.textContent = "▶ demo";
      demoBtn.title = `Watch the bot play ${def.title}`;
      demoBtn.addEventListener("click", () => startGame(name, true));
      slot.appendChild(card);
      slot.appendChild(demoBtn);
      wrap.appendChild(slot);
    }
  }

  /* ------------------------------ game host ----------------------------- */
  function stopCurrentGame() {
    if (currentGame) {
      currentGame.handle.stop();
      currentGame = null;
    }
    liveApi = null;
    clearTimeout(demoStripTimer);
    clearTimeout(demoReturnTimer);
    $("demo-strip").classList.add("hidden");
    $("demo-badge").classList.add("hidden");
  }

  /* ------------------------------ demo mode ----------------------------- */
  // Show the how-to strip and restart its 8 s fade-in animation.
  function playDemoStrip(name) {
    const def = Arcade.games[name];
    $("demo-strip-text").textContent =
      `DEMO · ${def.title}: ${def.help}`;
    const strip = $("demo-strip");
    strip.classList.remove("hidden");
    strip.style.animation = "none";
    void strip.offsetWidth;               // force reflow → replay animation
    strip.style.animation = "";
    clearTimeout(demoStripTimer);
    demoStripTimer = setTimeout(
      () => strip.classList.add("hidden"), 8000);
  }

  function setDemoUI(on) {
    const btn = $("demo-btn");
    btn.classList.toggle("on", on);
    btn.textContent = on ? "⏹ Stop demo" : "▶ Demo";
    $("demo-badge").classList.toggle("hidden", !on);
    if (!on) {
      clearTimeout(demoStripTimer);
      $("demo-strip").classList.add("hidden");
    }
  }

  // T key / game-bar button / badge click — bot on ⇄ off mid-round.
  function toggleDemo() {
    if (!currentGame || !$("game-overlay").classList.contains("hidden"))
      return;                             // no toggling once the round is over
    demoActive = !demoActive;
    liveApi.demo = demoActive;
    setDemoUI(demoActive);
    if (demoActive && currentGame) playDemoStrip(currentGame.name);
  }

  async function startGame(name, demo = false) {
    lastGameName = name;
    const level = difficulty;          // fixed for this run (retry keeps it)
    stopCurrentGame();
    demoActive = demo;
    $("game-overlay").classList.add("hidden");
    $("game-title").textContent = Arcade.games[name].title;
    $("game-help").textContent = Arcade.games[name].help;
    const best = bestScores[name] || 0;
    $("game-best").textContent = best ? `Best: ${best}` : "No record yet";
    show("game");

    const canvas = $("game-canvas");
    const ctx = canvas.getContext("2d");
    const input = new Arcade.Input(canvas);
    const detachTouch = Arcade.attachTouchControls(input);

    const gameApi = {
      best,
      difficulty: level,
      demo: false,                     // flipped by toggleDemo() / startGame()
      async gameOver(status, score) {
        const wasDemo = demoActive;     // demo rounds never touch the scores
        stopCurrentGame();
        let result = { best, is_best: false };
        if (!wasDemo) {
          try {
            result = await api("/api/scores", {
              method: "POST",
              body: JSON.stringify({ game: name, score }),
            });
            bestScores[name] = result.best;
          } catch (_) { /* offline scoring just shows locally */ }
        }
        $("overlay-status").textContent = status;
        $("overlay-score").textContent = `Score: ${score}`;
        const bestEl = $("overlay-best");
        if (wasDemo) {
          bestEl.textContent = "Demo round — score not saved";
          bestEl.classList.remove("new-record");
        } else if (result.is_best && score > 0) {
          bestEl.textContent = "NEW HIGH SCORE!";
          bestEl.classList.add("new-record");
        } else {
          bestEl.textContent = `Best: ${result.best}`;
          bestEl.classList.remove("new-record");
        }
        const spEl = $("overlay-speed");
        spEl.textContent = `Speed: ${level}`;
        spEl.style.color = Arcade.LEVEL_COLORS[level];
        $("game-overlay").classList.remove("hidden");
        if (wasDemo) {
          // Attract mode: loop back to the menu after 3.5 s, like desktop.
          setDemoUI(false);
          demoReturnTimer = setTimeout(backToMenu, 3500);
        }
      },
    };

    try {
      const handle = Arcade.games[name].start(canvas, ctx, input, gameApi);
      currentGame = { name, handle: { stop() { detachTouch(); input.destroy(); handle.stop(); } } };
      liveApi = gameApi;
      gameApi.demo = demoActive;
      setDemoUI(demoActive);
      if (demoActive) playDemoStrip(name);
    } catch (err) {
      detachTouch();
      input.destroy();
      console.error(err);
      gameApi.gameOver("This game crashed :(", 0);
    }
  }

  function backToMenu() {
    clearTimeout(demoReturnTimer);
    demoActive = false;
    stopCurrentGame();
    enterMenu().catch(() => show("menu"));
  }

  $("back-btn").addEventListener("click", backToMenu);
  $("to-menu-btn").addEventListener("click", backToMenu);
  $("demo-btn").addEventListener("click", toggleDemo);
  $("demo-badge").addEventListener("click", toggleDemo);
  $("retry-btn").addEventListener("click", () => {
    if (lastGameName) startGame(lastGameName, demoActive);
  });
  let lastGameName = null;

  window.addEventListener("keydown", e => {
    if (screens.game.classList.contains("hidden")) return;
    if (e.key === "Escape") backToMenu();
    else if (e.key === "t" || e.key === "T") toggleDemo();
  });

  // No right-click / long-press menus anywhere — the CSS user-select:none
  // above already stops the Copy/Search toolbar from text selection.
  window.addEventListener("contextmenu", e => e.preventDefault());

  /* ----------------------------- admin panel ---------------------------- */
  async function renderAdminUsers() {
    const users = await api("/api/admin/users");
    const table = $("admin-table");
    table.innerHTML = "";
    for (const u of users) {
      const scores = Object.entries(u.scores)
        .map(([g, s]) => `${Arcade.games[g] ? Arcade.games[g].title : g}: ${s}`)
        .join(" · ") || "no games played yet";
      const row = document.createElement("div");
      row.className = "admin-row";
      row.innerHTML = `<span><strong>${u.username}</strong>
        ${u.role === "admin" ? '<span class="role">★ admin</span>' : ""}</span>
        <span class="scores">${scores}</span>`;
      table.appendChild(row);
    }
  }

  $("admin-btn").addEventListener("click", async () => {
    try {
      await renderAdminUsers();
      $("add-user-msg").classList.add("hidden");
      $("add-user-form").reset();
      $("admin-modal").classList.remove("hidden");
    } catch (err) {
      alert(err.message);
    }
  });

  $("add-user-form").addEventListener("submit", async e => {
    e.preventDefault();
    const msg = $("add-user-msg");
    msg.classList.remove("hidden", "ok");
    msg.textContent = "";
    try {
      const created = await api("/api/admin/users", {
        method: "POST",
        body: JSON.stringify({
          username: $("new-user").value.trim(),
          password: $("new-pass").value,
        }),
      });
      msg.textContent = `Created ${created.username} (${created.role}).`;
      msg.classList.add("ok");
      $("add-user-form").reset();
      await renderAdminUsers();
    } catch (err) {
      msg.textContent = err.message;
    }
  });

  $("admin-close").addEventListener("click", () =>
    $("admin-modal").classList.add("hidden"));

  /* -------------------------------- boot -------------------------------- */
  (async function boot() {
    try {
      const state = await api("/api/state");
      if (!state.has_users) {
        enterAuthMode(true);           // first run: create the admin account
        return;
      }
      if (state.username) {
        const me = await api("/api/me");
        currentUser = { username: me.username, role: me.role };
        await enterMenu();
      } else {
        enterAuthMode(false);
      }
    } catch (err) {
      authError("Cannot reach the server: " + err.message);
      show("auth");
    }
  })();
})();