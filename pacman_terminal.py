#!/usr/bin/env python3
"""
TERMINAL PAC-MAN  --  curses, multiple levels, colored ghosts.

Play from any SSH terminal (needs >= 61x24). Standard library only.

Features:
  - 5 hand-tuned levels (generated mazes, fully connected, reproducible seeds)
  - Colored ghosts: Blinky (red), Pinky (magenta), Inky (cyan), Clyde (yellow)
  - Ghost AI: scatter/chase phases, chase personalities, frightened mode
  - Eaten ghosts become eyes and path home (BFS), then revive at spawn
  - Fruit bonus items, combo scoring (200/400/800/1600), floating popups
  - High-score persistence, extra life every 10k, per-level wall themes
  - Score, lives, level progression, pause, restart

Controls:
  Arrow keys or WASD : move
  P                  : pause / resume
  M                  : toggle sound (beeps/flashes)
  Q                  : quit
  R                  : restart after game over

Run:  python3 pacman_terminal.py
"""

import curses
import json
import os
import random
import time
from collections import deque

# ---------------------------------------------------------------- constants
WALL = "#"
PELLET = "."
POWER = "o"
EMPTY = " "

MAZE_W = 29   # odd
MAZE_H = 15   # odd

# Per-level tuning: fixed seed (reproducible maze), loop density (more loops =
# easier to outrun ghosts), ghost move period in ticks, active ghost count.
LEVEL_CONFIGS = [
    {"name": "WARM-UP",    "seed": 11,  "loops": 0.35, "ghost_period": 3, "ghosts": 2},
    {"name": "THE GRID",   "seed": 42,  "loops": 0.25, "ghost_period": 3, "ghosts": 3},
    {"name": "CROSSROADS", "seed": 77,  "loops": 0.18, "ghost_period": 2, "ghosts": 4},
    {"name": "GAUNTLET",   "seed": 128, "loops": 0.12, "ghost_period": 2, "ghosts": 4},
    {"name": "ENDLESS",    "seed": 999, "loops": 0.08, "ghost_period": 2, "ghosts": 4},
]

GHOST_DEFS = [
    ("B", "Blinky", "red"),
    ("K", "Pinky", "magenta"),
    ("I", "Inky", "cyan"),
    ("C", "Clyde", "yellow"),
]

DIRS = {"up": (-1, 0), "down": (1, 0), "left": (0, -1), "right": (0, 1)}
OPPOSITE = {"up": "down", "down": "up", "left": "right", "right": "left"}
KEYMAP = {
    curses.KEY_UP: "up", ord("w"): "up",
    curses.KEY_DOWN: "down", ord("s"): "down",
    curses.KEY_LEFT: "left", ord("a"): "left",
    curses.KEY_RIGHT: "right", ord("d"): "right",
}

HIGH_FILE = os.path.expanduser("~/.pacman_terminal_highscore")

# scatter/chase phase cycle: (mode, duration in ticks); None = forever
PHASES = [("scatter", 50), ("chase", 170), ("scatter", 40),
          ("chase", 170), ("scatter", 20), ("chase", None)]

FRIGHT_TICKS = 40          # power pellet duration
FRUIT_EVERY = 200          # ticks between fruit spawns (~24s)
FRUIT_TTL = 70             # how long fruit lasts (~8.5s)
EYES_RESPAWN = 8           # ticks a ghost rests at spawn after being eaten
EXTRA_LIFE_EVERY = 10000   # bonus life at this score, then repeats

# fruit per level: (char, color name, base points)
FRUITS = [("c", "red", 100), ("s", "magenta", 200), ("w", "green", 300),
          ("b", "red", 400), ("l", "yellow", 500)]

# scatter corners per ghost character (x, y)
SCATTER_CORNERS = {"B": (MAZE_W - 2, 1), "K": (1, 1),
                   "I": (MAZE_W - 2, MAZE_H - 2), "C": (1, MAZE_H - 2)}

# wall color theme per level (curses pair numbers)
WALL_THEMES = [8, 4, 6, 3, 2]


def load_high():
    try:
        with open(HIGH_FILE) as f:
            return int(json.load(f).get("high", 0))
    except Exception:
        return 0


def save_high(score):
    try:
        with open(HIGH_FILE, "w") as f:
            json.dump({"high": score}, f)
    except Exception:
        pass


def bfs_step(grid, start, goal):
    """First step direction from start toward goal along open cells, or None."""
    if start == goal:
        return None
    h, w = len(grid), len(grid[0])
    prev = {start: None}
    q = deque([start])
    found = False
    while q:
        cx, cy = q.popleft()
        if (cx, cy) == goal:
            found = True
            break
        for dx, dy in DIRS.values():
            nx, ny = cx + dx, cy + dy
            if 0 <= ny < h and 0 <= nx < w and grid[ny][nx] != WALL \
                    and (nx, ny) not in prev:
                prev[(nx, ny)] = (cx, cy)
                q.append((nx, ny))
    if not found:
        return None
    node = goal
    while prev[node] is not None and prev[prev[node]] is not None:
        node = prev[node]
    dx, dy = node[0] - start[0], node[1] - start[1]
    for d, (ddx, ddy) in DIRS.items():
        if (ddx, ddy) == (dx, dy):
            return d
    return None


# ---------------------------------------------------------------- maze gen
def generate_maze(seed, loops):
    """Recursive-backtracker maze on odd cells; extra walls knocked out to
    create loops (classic Pac-Man feel). Every open cell stays connected."""
    rng = random.Random(seed)
    grid = [[WALL] * MAZE_W for _ in range(MAZE_H)]

    valid_x = set(range(1, MAZE_W - 1, 2))
    valid_y = set(range(1, MAZE_H - 1, 2))

    start = (1, 1)
    visited = {start}
    stack = [start]
    grid[1][1] = EMPTY

    while stack:
        cx, cy = stack[-1]
        neighbors = []
        for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2)):
            nx, ny = cx + dx, cy + dy
            if nx in valid_x and ny in valid_y and (nx, ny) not in visited:
                neighbors.append((nx, ny, dx, dy))
        if not neighbors:
            stack.pop()
            continue
        nx, ny, dx, dy = rng.choice(neighbors)
        grid[cy + dy // 2][cx + dx // 2] = EMPTY   # wall between cells
        grid[ny][nx] = EMPTY
        visited.add((nx, ny))
        stack.append((nx, ny))

    # loops: open random interior walls that sit between two open cells
    for y in range(1, MAZE_H - 1):
        for x in range(1, MAZE_W - 1):
            if grid[y][x] != WALL:
                continue
            horiz = grid[y][x - 1] != WALL and grid[y][x + 1] != WALL
            vert = grid[y - 1][x] != WALL and grid[y + 1][x] != WALL
            if (horiz or vert) and rng.random() < loops:
                grid[y][x] = EMPTY

    # pellets everywhere open; power pellets in the four corners
    for y in range(1, MAZE_H - 1):
        for x in range(1, MAZE_W - 1):
            if grid[y][x] == EMPTY:
                grid[y][x] = PELLET
    for cx, cy in ((1, 1), (MAZE_W - 2, 1), (1, MAZE_H - 2), (MAZE_W - 2, MAZE_H - 2)):
        grid[cy][cx] = POWER

    # pacman spawn: center cell (marked 'P'); ghosts spawn near top-middle
    grid[(MAZE_H // 2) | 1][(MAZE_W // 2) | 1] = "P"
    return grid


# ---------------------------------------------------------------- game
class Game:
    def __init__(self, stdscr):
        self.stdscr = stdscr
        self.score = 0
        self.lives = 3
        self.level_idx = 0
        self.paused = False
        self.state = "playing"   # playing | levelcleared | gameover
        self.clear_timer = 0.0
        self.sound = True
        self.high = load_high()
        self.start_high = self.high
        self.record = False
        self.combo = 0
        self.fright_ticks = 0
        self.mode = "scatter"
        self.mode_idx = 0
        self.mode_ticks = PHASES[0][1]
        self.popups = []
        self.fruit = None
        self.next_fruit = 150
        self.next_extra = EXTRA_LIFE_EVERY
        self.init_colors()
        self.load_level()

    # ------------------------------------------------------------ colors
    def init_colors(self):
        curses.start_color()
        curses.use_default_colors()
        pairs = [
            (1, curses.COLOR_YELLOW, -1),   # pacman
            (2, curses.COLOR_RED, -1),      # blinky
            (3, curses.COLOR_MAGENTA, -1),  # pinky
            (4, curses.COLOR_CYAN, -1),     # inky / power pellet
            (5, curses.COLOR_YELLOW, -1),   # clyde
            (6, curses.COLOR_BLUE, -1),     # frightened ghost
            (7, curses.COLOR_WHITE, -1),    # pellets / text
            (8, curses.COLOR_GREEN, -1),    # walls
            (9, curses.COLOR_RED, -1),      # lives
        ]
        for num, fg, bg in pairs:
            curses.init_pair(num, fg, bg)

    def attr(self, name):
        table = {
            "pacman": 1, "red": 2, "magenta": 3, "cyan": 4, "yellow": 5,
            "fright": 6, "text": 7, "wall": 8, "life": 9,
        }
        return curses.color_pair(table[name]) | curses.A_BOLD

    # ------------------------------------------------------------ level
    def load_level(self):
        cfg = LEVEL_CONFIGS[self.level_idx % len(LEVEL_CONFIGS)]
        self.cfg = cfg
        self.grid = generate_maze(cfg["seed"] + self.level_idx // len(LEVEL_CONFIGS),
                                  cfg["loops"])
        self.h = MAZE_H
        self.w = MAZE_W

        # pacman start from 'P' marker
        self.px = self.py = None
        for y, row in enumerate(self.grid):
            for x, c in enumerate(row):
                if c == "P":
                    self.px, self.py = x, y
        self.grid[self.py][self.px] = EMPTY
        self.pdir = self.next_dir = "left"

        # ghost spawns: open cells near top-middle
        spawn_cells = [(1, 13), (1, 15), (3, 13), (3, 15)]  # (y, x)
        self.ghosts = []
        for i, (ch, name, color) in enumerate(GHOST_DEFS[:cfg["ghosts"]]):
            y, x = spawn_cells[i % len(spawn_cells)]
            guard = 0
            while self.grid[y][x] == WALL and guard < self.h:
                y += 2
                guard += 1
            self.ghosts.append({
                "ch": ch, "name": name, "color": color,
                "x": x, "y": y, "dir": random.choice(list(DIRS)),
                "state": "active", "revive_ttl": 0, "spawn": (x, y),
            })

        # fruit spot: open cell nearest to lower-middle of the maze
        tx, ty = self.w // 2, int(self.h * 0.75)
        best, bestd = None, 10 ** 9
        for y in range(1, self.h - 1):
            for x in range(1, self.w - 1):
                if self.grid[y][x] != WALL:
                    d = abs(x - tx) + abs(y - ty)
                    if d < bestd:
                        best, bestd = (x, y), d
        self.fruit_spot = best

        # per-level resets
        self.combo = 0
        self.fright_ticks = 0
        self.mode = "scatter"
        self.mode_idx = 0
        self.mode_ticks = PHASES[0][1]
        self.popups = []
        self.fruit = None
        self.next_fruit = 150

        self.pellets_left = sum(
            row.count(PELLET) + row.count(POWER) for row in self.grid
        )
        self.tick = 0

    # ------------------------------------------------------------ helpers
    def walkable(self, x, y):
        return 0 <= y < self.h and 0 <= x < self.w and self.grid[y][x] != WALL

    # ------------------------------------------------------------ update
    def update(self):
        if self.state != "playing" or self.paused:
            return
        self.tick += 1

        # --- scatter/chase phase timer
        if self.mode_ticks is not None:
            self.mode_ticks -= 1
            if self.mode_ticks <= 0:
                self.mode_idx = (self.mode_idx + 1) % len(PHASES)
                self.set_mode(*PHASES[self.mode_idx])

        # --- power pellet timer
        if self.fright_ticks > 0:
            self.fright_ticks -= 1
            if self.fright_ticks == 0:
                self.combo = 0   # combo resets when fright ends

        # --- pacman: prefer queued direction, else keep current
        pac_old = (self.px, self.py)
        for d in (self.next_dir, self.pdir):
            dx, dy = DIRS[d]
            nx, ny = self.px + dx, self.py + dy
            if self.walkable(nx, ny):
                self.pdir = d
                self.px, self.py = nx, ny
                break

        # --- eat fruit
        if self.fruit and (self.px, self.py) == (self.fruit["x"], self.fruit["y"]):
            self.score += self.fruit["value"]
            self.add_popup(self.fruit["x"], self.fruit["y"],
                           "+%d" % self.fruit["value"], "yellow")
            self.beep()
            self.fruit = None

        # --- eat pellet / power pellet
        cell = self.grid[self.py][self.px]
        if cell == PELLET:
            self.grid[self.py][self.px] = EMPTY
            self.score += 10
            self.pellets_left -= 1
        elif cell == POWER:
            self.grid[self.py][self.px] = EMPTY
            self.score += 50
            self.pellets_left -= 1
            self.combo = 0
            self.fright_ticks = FRIGHT_TICKS
            for g in self.ghosts:
                if g["state"] == "active":
                    g["dir"] = OPPOSITE[g["dir"]]   # classic reversal

        # --- fruit spawn / expiry
        if self.fruit:
            self.fruit["ttl"] -= 1
            if self.fruit["ttl"] <= 0:
                self.fruit = None
        elif self.tick >= self.next_fruit and self.pellets_left > 0 \
                and self.fruit_spot:
            ch, color, base = FRUITS[self.level_idx % len(FRUITS)]
            self.fruit = {
                "x": self.fruit_spot[0], "y": self.fruit_spot[1],
                "ch": ch, "color": color,
                "value": base + 100 * (self.level_idx // len(FRUITS)),
                "ttl": FRUIT_TTL,
            }
            self.next_fruit = self.tick + FRUIT_EVERY

        # --- score popups age out
        for p in self.popups:
            p["ttl"] -= 1
        self.popups = [p for p in self.popups if p["ttl"] > 0]

        # --- bonus life
        while self.score >= self.next_extra:
            self.next_extra += EXTRA_LIFE_EVERY
            if self.lives < 5:
                self.lives += 1
                self.add_popup(self.px, self.py, "+1 LIFE", "cyan")
            self.beep()

        # --- ghosts: eyes travel home / revive every tick
        for g in self.ghosts:
            if g["state"] == "eyes":
                if (g["x"], g["y"]) == g["spawn"]:
                    g["state"] = "reviving"
                    g["revive_ttl"] = EYES_RESPAWN
                else:
                    d = bfs_step(self.grid, (g["x"], g["y"]), g["spawn"])
                    if d:
                        dx, dy = DIRS[d]
                        g["x"], g["y"] = g["x"] + dx, g["y"] + dy
                        g["dir"] = d
            elif g["state"] == "reviving":
                g["revive_ttl"] -= 1
                if g["revive_ttl"] <= 0:
                    g["state"] = "active"
                    g["dir"] = random.choice(list(DIRS))

        # --- active ghosts move on their own period (slower than pacman)
        gpos_old = [(g["x"], g["y"]) for g in self.ghosts]
        if self.tick % self.cfg["ghost_period"] == 0:
            for g in self.ghosts:
                if g["state"] == "active":
                    self.move_ghost(g)

        # --- collisions (active/reviving ghosts; same cell or swapped past)
        for i, g in enumerate(self.ghosts):
            if g["state"] not in ("active", "reviving"):
                continue
            same_cell = (g["x"], g["y"]) == (self.px, self.py)
            swapped = (gpos_old[i] == (self.px, self.py)
                       and (g["x"], g["y"]) == pac_old)
            if not (same_cell or swapped):
                continue
            if self.fright_ticks > 0:
                value = min(1600, 200 * (2 ** min(self.combo, 3)))
                self.combo += 1
                self.score += value
                self.add_popup(g["x"], g["y"], "+%d" % value, "cyan")
                g["state"] = "eyes"
                self.beep()
            else:
                self.lose_life()
                break

        # --- level cleared?
        if self.pellets_left <= 0 and self.state == "playing":
            self.state = "levelcleared"
            self.clear_timer = time.time() + 1.5
            self.flash()

    def set_mode(self, mode, duration):
        self.mode = mode
        self.mode_ticks = duration
        for g in self.ghosts:   # classic: ghosts reverse on phase change
            if g["state"] == "active":
                g["dir"] = OPPOSITE[g["dir"]]

    def add_popup(self, x, y, text, color):
        self.popups.append({"x": x, "y": y, "text": text,
                            "color": color, "ttl": 12})

    def beep(self):
        if self.sound:
            try:
                self.stdscr.beep()
            except Exception:
                pass

    def flash(self):
        if self.sound:
            try:
                self.stdscr.flash()
            except Exception:
                pass

    def move_ghost(self, g):
        options = []
        for d, (dx, dy) in DIRS.items():
            nx, ny = g["x"] + dx, g["y"] + dy
            if self.walkable(nx, ny) and d != OPPOSITE[g["dir"]]:
                options.append((d, nx, ny))
        if not options:  # dead end: allow reversing
            options = [(d, g["x"] + dx, g["y"] + dy)
                       for d, (dx, dy) in DIRS.items()
                       if self.walkable(g["x"] + dx, g["y"] + dy)]
        if not options:
            return

        if self.fright_ticks > 0:
            d, nx, ny = random.choice(options)
        else:
            # target: scatter corner, or chase pacman with personality
            if self.mode == "scatter":
                tx, ty = SCATTER_CORNERS[g["ch"]]
            else:
                tx, ty = self.px, self.py
                if g["ch"] == "K":  # Pinky aims ahead of pacman
                    adx, ady = DIRS[self.pdir]
                    tx, ty = self.px + adx * 3, self.py + ady * 3
            bias = {"B": 0.0, "K": 1.5, "I": 3.0, "C": 4.5}.get(g["ch"], 2.0)

            def cost(d):
                dx, dy = DIRS[d]
                dist = abs(tx - (g["x"] + dx)) + abs(ty - (g["y"] + dy))
                return dist + bias + random.random()
            d, nx, ny = min(options, key=lambda o: cost(o[0]))

        g["dir"] = d
        g["x"], g["y"] = nx, ny

    def lose_life(self):
        self.lives -= 1
        self.flash()
        if self.lives <= 0:
            self.state = "gameover"
            if self.score > self.start_high:
                self.record = True
                save_high(self.score)
        else:
            # reset positions, keep maze and score
            self.px, self.py = self.pac_start
            self.pdir = self.next_dir = "left"
            self.fright_ticks = 0
            self.combo = 0
            for g in self.ghosts:
                g["x"], g["y"] = g["spawn"]
                g["state"] = "active"
                g["revive_ttl"] = 0
                g["dir"] = random.choice(list(DIRS))

    # ------------------------------------------------------------ draw
    def draw(self, stdscr):
        stdscr.erase()
        max_y, max_x = stdscr.getmaxyx()
        top = 2

        high = max(self.high, self.score)
        hud = (f" SCORE:{self.score:<7} HIGH:{high:<7}"
               f" LIVES:{'<3' * self.lives:<6}"
               f" LVL:{self.level_idx + 1}/{len(LEVEL_CONFIGS)}"
               f" {self.cfg['name']:<10} DOTS:{self.pellets_left:<4} ")
        try:
            stdscr.addstr(0, 1, hud[:max_x - 2],
                          self.attr("text") | curses.A_REVERSE)
        except curses.error:
            pass
        if max_x >= 56:
            try:
                stdscr.addstr(0, max_x - 24, " M:snd P:pause Q:quit ")
            except curses.error:
                pass

        # info line: mode / sound / fruit timer / combo
        fruit_str = "--"
        if self.fruit:
            fruit_str = "%ds" % max(1, (self.fruit["ttl"] + 7) // 8)
        combo_str = ""
        if self.fright_ticks > 0:
            combo_str = " COMBO:%d" % min(1600, 200 * (2 ** min(self.combo, 3)))
        info = (f" MODE:{self.mode.upper():<7}"
                f" SND:{'ON ' if self.sound else 'OFF'}(M)"
                f"  FRUIT:{fruit_str:<4}{combo_str}")
        try:
            stdscr.addstr(1, 1, info[:max_x - 2], self.attr("text"))
        except curses.error:
            pass

        wall_attr = curses.color_pair(
            WALL_THEMES[self.level_idx % len(WALL_THEMES)]) | curses.A_BOLD
        blink_power = (self.tick // 6) % 2 == 0

        for y in range(self.h):
            sy = top + y
            if sy >= max_y - 1:
                break
            for x in range(self.w):
                c = self.grid[y][x]
                sx = x + 1
                if sx >= max_x - 1:
                    break
                try:
                    if c == WALL:
                        stdscr.addch(sy, sx, "#", wall_attr)
                    elif c == PELLET:
                        stdscr.addch(sy, sx, ".", self.attr("text"))
                    elif c == POWER:
                        stdscr.addch(sy, sx, "O" if blink_power else "o",
                                     self.attr("cyan"))
                except curses.error:
                    pass

        # fruit (blinks when about to expire)
        if self.fruit and not (self.fruit["ttl"] < 15 and self.tick % 2):
            try:
                stdscr.addch(top + self.fruit["y"], self.fruit["x"] + 1,
                             ord(self.fruit["ch"]), self.attr(self.fruit["color"]))
            except curses.error:
                pass

        for g in self.ghosts:
            try:
                if g["state"] == "eyes":
                    # eaten ghost: eyes travelling home
                    stdscr.addch(top + g["y"], g["x"] + 1, ord("@"),
                                 self.attr("text"))
                elif g["state"] == "reviving":
                    if g["revive_ttl"] % 2:
                        pass  # blink while resting at spawn
                    else:
                        stdscr.addch(top + g["y"], g["x"] + 1, ord(g["ch"]),
                                     self.attr(g["color"]))
                elif self.fright_ticks > 0:
                    # blue; blinks white just before the power wears off
                    color = ("text" if self.fright_ticks <= 12 and self.tick % 2
                             else "fright")
                    stdscr.addch(top + g["y"], g["x"] + 1, ord(g["ch"]),
                                 self.attr(color))
                else:
                    stdscr.addch(top + g["y"], g["x"] + 1, ord(g["ch"]),
                                 self.attr(g["color"]))
            except curses.error:
                pass

        # score popups (+200, +1 LIFE, ...)
        for p in self.popups:
            try:
                stdscr.addstr(top + p["y"], p["x"] + 1, p["text"],
                              self.attr(p["color"]))
            except curses.error:
                pass

        pac_ch = {"left": "<", "right": ">", "up": "^", "down": "v"}[self.pdir]
        try:
            stdscr.addch(top + self.py, self.px + 1, pac_ch, self.attr("pacman"))
        except curses.error:
            pass

        def banner(msg, attr_name, row=0):
            msg = f" {msg} "
            try:
                stdscr.addstr(top + self.h // 2 + row,
                              max(0, (max_x - len(msg)) // 2),
                              msg, self.attr(attr_name) | curses.A_REVERSE | curses.A_BOLD)
            except curses.error:
                pass

        if self.paused and self.state == "playing":
            banner("PAUSED - press P to resume", "text")
        elif self.state == "levelcleared":
            banner(f"LEVEL {self.level_idx + 1} CLEARED!", "cyan")
        elif self.state == "gameover":
            if self.record:
                banner("NEW HIGH SCORE!", "yellow", row=-2)
            banner(f"GAME OVER - score {self.score} - R:restart Q:quit", "red")

        stdscr.refresh()


# ---------------------------------------------------------------- main loop
def main(stdscr):
    curses.curs_set(0)
    stdscr.nodelay(True)
    stdscr.keypad(True)

    if curses.LINES < MAZE_H + 6 or curses.COLS < MAZE_W + 4:
        raise SystemExit(
            f"Terminal too small: need at least {MAZE_W + 4}x{MAZE_H + 6}, "
            f"got {curses.COLS}x{curses.LINES}"
        )

    game = Game(stdscr)
    game.pac_start = (game.px, game.py)
    last = time.time()

    while True:
        key = stdscr.getch()
        if key in (ord("q"), ord("Q")):
            if game.score > game.start_high:
                save_high(game.score)
            return
        elif key in (ord("m"), ord("M")):
            game.sound = not game.sound
        elif key in (ord("p"), ord("P")) and game.state == "playing":
            game.paused = not game.paused
        elif key in (ord("r"), ord("R")) and game.state == "gameover":
            game = Game(stdscr)
            game.pac_start = (game.px, game.py)
        elif key in KEYMAP and game.state == "playing" and not game.paused:
            game.next_dir = KEYMAP[key]

        now = time.time()
        if now - last >= 0.12:
            last = now
            if game.state == "levelcleared":
                if now > game.clear_timer:
                    game.level_idx += 1
                    game.load_level()
                    game.pac_start = (game.px, game.py)
                    game.state = "playing"
            else:
                game.update()

        game.draw(stdscr)
        time.sleep(0.02)


if __name__ == "__main__":
    try:
        curses.wrapper(main)
    except KeyboardInterrupt:
        pass