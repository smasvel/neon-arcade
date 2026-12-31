# Neon Arcade

A colorful desktop arcade built with **pygame** — fourteen mini-games in one
window, with an animated neon menu and automatically saved high scores.

*(Python's modern stand-in for the old Flash-game era: pick a game from a
bright menu and play instantly.)*

## Install

**Requirements:** Python 3.9+ (tested on 3.14).

- The **web edition** runs on the bare standard library — no packages at all.
- The **desktop edition** needs pygame-ce (`pip install -r requirements.txt`).
  Prebuilt wheels exist for Windows, macOS and Linux, so no SDL or other
  system libraries are required.

### Linux

```bash
sudo apt install python3 python3-venv python3-pip   # Debian / Ubuntu
# sudo dnf install python3 python3-pip              # Fedora
# sudo pacman -S python                            # Arch

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### macOS

```bash
brew install python            # or grab an installer from python.org
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Windows

```powershell
winget install Python.Python.3.12   # or the python.org installer —
                                    # tick "Add python.exe to PATH"
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

The two terminal extras (`bricks.py`, `pacman_terminal.py`) use `curses`,
which ships with Linux/macOS — on Windows run
`pip install windows-curses` first.

### Run it

```bash
python main.py      # desktop arcade (pygame window)
python webapp.py    # browser edition — picks a free port, opens your browser
python bricks.py    # terminal Tetris   (any console)
python pacman_terminal.py   # terminal Pac-Man (needs ≥ 61×24 console)
```

On Linux you can also run the web edition as an auto-start service and expose
it over your tailnet — see [Run as an auto-start service](#run-as-an-auto-start-service-systemd)
below.

## The games

| Game | Controls | Goal |
|---|---|---|
| **Snake** | Arrows / WASD | Eat, grow, don't hit walls or yourself |
| **Pong** | Mouse, or ↑/↓ / W/S | First to 5 points beats the computer |
| **Breakout** | Mouse, or ←/→ / A/D; Space launches | Smash rainbow bricks, 3 lives, endless levels |
| **Flappy** | Space / ↑ / click | Flap between the pipes |
| **Whack-a-Mole** | Click the moles | Score as much as possible in 45 s (golden moles = +50) |
| **Space Invaders** | ←/→ / A/D, Space fires | Blast the descending fleet before it lands — 3 lives, endless waves |
| **2048** | Arrows / WASD | Slide & merge tiles up to the golden 2048, then keep going |
| **Simon Says** | Keys 1–4, or click the pads | Repeat the growing light sequence without breaking the chain |
| **Dodge Rain** | ←/→ / A/D, or move the mouse | Slip between the falling drops — 3 lives, +5 per drop dodged |
| **Stack Tower** | Space / Enter | Time the sliding block's drop; perfect drops build combos, a miss ends it |
| **F1 Racer** | W/↑ throttle, S/↓ brake, A/D steer | Three laps of the grand prix — sector checkpoints, lap timer, DRS on the home straight |
| **Blackjack** | H hit, S stand, D double (or click) | Beat the dealer to 21 and survive on your bankroll — naturals pay 3:2 |
| **Higher or Lower** | ↑/W higher, ↓/S lower (or click) | Call the next card's rank before the clock runs out; streaks multiply your score |
| **Crazy Eights** | ←/→ pick, Enter play, P draw (or click) | Match suit or rank and empty your hand first — 8s are wild and call a suit |

Global keys: **P** pauses, **Esc** returns to the menu, **Enter/R** replays
after a round. High scores live in `highscores.json` next to the app.

## Speed levels: Beginner / Mid / Expert

Pick a speed in the menu before launching — **←/→** (or click the pills)
cycles **Beginner** 🟢 / **Mid** 🟡 / **Expert** 🔴. The choice sticks across
replays and is shown on the pause screen, the game-over panel, and a small
badge in each game's HUD. Every game tunes its own pace per level:

| Game | Beginner | Mid | Expert |
|---|---|---|---|
| Snake | lazy crawl (0.22 s/step) | brisk (0.14 s/step) | sprint (0.10 s/step), lower floor |
| Pong | gentle serves, lazy AI, 520 px/s cap | livelier serves & AI, 680 cap | hot serves, sharp AI, 780 px/s cap |
| Breakout | 240 px/s ball, ×1.04/level, 430 cap | 310 px/s, ×1.07/level, 545 cap | 400 px/s, ×1.10/level, 670 cap |
| Flappy | drifts at 130 px/s, wide gaps | 175 px/s, medium gaps | rushes at 220 px/s, tight gaps |
| Whack-a-Mole | moles pop up lazily and linger | steady rhythm | moles swarm and duck fast |
| Space Invaders | fleet steps every 0.55 s, 1 shot in the air | 0.40 s, 2 shots | 0.28 s, 3 shots, faster bullets |
| 2048 | fresh tiles are almost never 4s, slow slides | 8% 4s, snappier | 18% 4s, instant slides |
| Simon Says | long flashes (0.55 s), big gaps | medium flashes & gaps | quick flashes, tight gaps |
| Dodge Rain | drops fall at 170 px/s, sparse | 230 px/s, thicker storm | 310 px/s, downpour |
| Stack Tower | slow slider (150 px/s), ±10 px perfect | 210 px/s, ±7 px | 290 px/s, ±5 px |
| F1 Racer | 430 px/s top, draggy grip | 530 px/s, balanced grip | 630 px/s, sharp grip — DRS lifts the straight |
| Blackjack | 150-chip bankroll | 100 chips | 70 chips, dealer hits soft 17 |
| Higher or Lower | 25 s per guess | 15 s | 9 s |
| Crazy Eights | AI plays lazily every 1.6 s | 1.1 s, moderately smart | 0.7 s, sharp AI |

Bird physics, paddle sizes and scoring are identical at every level — only
the speed/timing changes. High scores stay a single best per game.

## Demo mode: watch the bot play

Every game has an auto-play demo so you can see how it works before trying it
yourself. Press **T** on the menu to launch the highlighted game in demo mode,
or press **T** during play to toggle the bot on/off.

In demo mode:
- A **how-to-play strip** appears for the first 8 seconds, then fades out
- A persistent **● DEMO  T = take over** indicator shows in the corner
- The bot plays using the game's normal input path (synthetic key presses or
  direct state moves, depending on the game)
- Demo rounds **never submit high scores** — your best runs are always real
- After a game over, the demo auto-returns to the menu after 3.5 seconds

Each bot uses a different strategy tuned to its game: Snake uses BFS pathfinding
to food with flood-fill fallback, Pong tracks the ball with predictive intercept,
Flappy hovers just below each gap's centre line, 2048 plays greedy one-ply search,
the card trio uses basic strategy / rank counting / suit management, and so on.

## Project layout

```
main.py                  entry point + menu/game/game-over state machine
bricks.py                terminal Tetris (curses, stdlib only)
pacman_terminal.py       terminal Pac-Man (curses, stdlib only)
arcade/
  base.py                Game base class, fonts, gradients, particles
  cards.py               shared deck + neon card art for the card trio
  difficulty.py          Beginner/Mid/Expert level names + colors (shared)
  menu.py                animated neon main menu + speed selector
  scores.py              JSON high-score persistence
  games/
    snake.py  pong.py  breakout.py  flappy.py  whackamole.py
    spaceinvaders.py  game2048.py  simon.py  dodgerain.py  stacktower.py
    f1racer.py               Catmull-Rom circuit, grip/drift car physics
    blackjack.py  higherlower.py  crazyeights.py   the card trio
webapp.py                stdlib-only web server (auth, sessions, scores)
web/                     browser UI + canvas game ports (index/style/js)
deploy/
  install-service.sh     systemd user service installer (auto-start at boot)
  setup-tailscale.sh     expose over tailnet via tailscale serve (HTTPS+cert)
smoke_test.py            headless "doesn't crash" fuzz test
test_logic.py            headless gameplay-mechanics tests
test_demo.py             demo-mode bots: all 14 games play without crashing
test_webapp.py           end-to-end HTTP tests for the web edition
```

## Tests

All run headlessly (no window needed):

```bash
python smoke_test.py   # random-input fuzz across every game
python test_logic.py   # targeted checks: scoring, collisions, win conditions
python test_demo.py    # demo-mode bots: all 14 games play without crashing
```

---

# Web edition

The same fourteen games also run in the browser as a self-contained web app
(`webapp.py` + `web/`). It uses **only the Python standard library** — no
external assets or dependencies.

* **First run:** open the URL; with no accounts yet the page asks you to create
  the **admin** account (user ID + password). The first account becomes admin.
* **Speed levels:** the menu has a **Beginner / Mid / Expert** pill selector —
  the same tuning as the desktop edition, remembered between visits
  (localStorage) and shown on the game-over overlay plus an in-game badge.
* **Accounts & scores:** HttpOnly cookie sessions, PBKDF2-SHA256 password
  hashing, and per-user high scores stored in **SQLite** (`webdata/arcade.db`,
  stdlib `sqlite3` — no extra dependencies). Legacy `users.json` /
  `scores.json` from older versions are imported automatically on first start
  and kept as `*.migrated` backups.
* **Admin tools:** the **All scores** button opens a panel listing every
  player's records and a form to **add new players** (user ID + password).
  Only admins can create accounts; regular users just play.
* **Mobile:** phones and tablets get on-screen **touch controls** (d-pad +
  action button) automatically during gameplay — the d-pad drives F1 Racer's
  throttle, brake and steering; finger-drag also steers the
  mouse-style games (Pong, Breakout, Whack-a-Mole, Dodge Rain), and tapping
  the canvas works for tap-based games (Mole, Simon, Stack Tower, Invaders).
* **Demo mode:** every game has an auto-play bot, just like the desktop
  edition. Click the **▶ demo** pill on any menu card to watch it play, or
  press **T** mid-round to toggle the bot on/off. As on desktop, a how-to
  strip shows for the first 8 seconds, then a persistent **● DEMO** badge
  appears — click it (or press T) to take over. Demo rounds never submit
  high scores, and after a game over the demo auto-returns to the menu
  after 3.5 seconds. Taking over mid-round makes that round count normally.
* **Data dir:** defaults to `webdata/` next to the app; override with the
  `ARCADE_DATA_DIR` environment variable.

Run it manually:

```bash
python webapp.py                      # picks a free port, opens your browser
python webapp.py --no-browser --port 8484
```

## Run as an auto-start service (systemd)

`deploy/install-service.sh` installs a **systemd user service** that starts
automatically at boot (via linger), restarts on failure, and falls back to any
free port if the preferred one is busy.

```bash
./deploy/install-service.sh [PORT] [HOST]
#   PORT defaults to 8484.
#   HOST defaults to 127.0.0.1 (local-only). Pass 0.0.0.0 for direct LAN access.
```

Useful commands:

```bash
systemctl --user status  neon-arcade.service
systemctl --user restart neon-arcade.service
journalctl --user -u neon-arcade.service -f      # live logs
```

The live local URL is written to `neon-arcade.url`.

## Secure access over your tailnet (HTTPS + Tailscale DNS name)

`deploy/setup-tailscale.sh` exposes the app with **`tailscale serve`**, which:

* gives you an HTTPS URL on this node's MagicDNS name, e.g.
  `https://<node>.<tailnet>.ts.net:8484/`;
* provisions and **auto-renews a Let's Encrypt certificate** automatically — no
  manual cert files;
* is reachable **only from devices on your tailnet** (not the public internet).

Because the service binds to `127.0.0.1`, there is **no plain-HTTP exposure** —
all remote traffic goes through the HTTPS proxy.

```bash
./deploy/setup-tailscale.sh [PORT]    # default PORT 8484
```

The secure URL is saved to `neon-arcade-tailscale.url`. Requirements: Tailscale
installed & logged in, and HTTPS certificates enabled for your tailnet in the
admin console (**DNS → HTTPS Certificates**). To remove the proxy later:
`tailscale serve --https=8484 off`.

> `tailscale serve` config is stored by tailscaled and survives reboots; the
> systemd service + linger bring the app itself back at boot too.