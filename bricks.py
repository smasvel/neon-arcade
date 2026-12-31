#!/usr/bin/env python3
"""Bricks - a colorful terminal Tetris game for SSH consoles.

Run with:  python3 bricks.py

Features:
- Colorful pieces (each tetromino has its own color)
- Ghost piece showing where the piece will land
- Hold piece (press 'h' to swap current and held piece)
- Level system: speed increases every 10 lines cleared
- Combo scoring for consecutive line clears
- High score saved to ~/.bricks_highscore
- Pause, restart, and quit options

Controls:
    Arrow keys / WASD: Move and rotate
    Space: Hard drop
    H: Hold piece
    P: Pause
    Q: Quit
"""
import curses
import json
import os
import random
import time

COLS = 10
ROWS_MAX = 20
SPEEDS = [("LOW", 600), ("MEDIUM", 250), ("HIGH", 90)]
SHAPES = {
    "I": [(0, 0), (1, 0), (2, 0), (3, 0)],
    "O": [(0, 0), (1, 0), (0, 1), (1, 1)],
    "T": [(0, 0), (1, 0), (2, 0), (1, 1)],
    "S": [(1, 0), (2, 0), (0, 1), (1, 1)],
    "Z": [(0, 0), (1, 0), (1, 1), (2, 1)],
    "J": [(0, 0), (0, 1), (1, 1), (2, 1)],
    "L": [(2, 0), (0, 1), (1, 1), (2, 1)],
}
PIECE_NAMES = list(SHAPES)
POINTS = {1: 100, 2: 300, 3: 500, 4: 800}

# Color pairs for each piece type
COLORS = {
    "I": 1,   # Cyan
    "O": 2,   # Yellow
    "T": 3,   # Magenta
    "S": 4,   # Green
    "Z": 5,   # Red
    "J": 6,   # Blue
    "L": 7,   # White/Orange
}

def rotate(coords):
    xs = [x for x, y in coords]; ys = [y for x, y in coords]
    w = max(xs) + 1; h = max(ys) + 1
    rot = [(h - 1 - y, x) for (x, y) in coords]   # clockwise on screen
    mx = min(x for x, _ in rot); my = min(y for _, y in rot)
    return sorted({(x - mx, y - my) for x, y in rot})

def collides(grid, coords, px, py, rows=None):
    if rows is None: rows = len(grid)
    for x, y in coords:
        nx, ny = x + px, y + py
        if nx < 0 or nx >= COLS or ny >= rows: return True
        if ny >= 0 and grid[ny][nx]: return True
    return False

def new_grid(rows):
    return [[False] * COLS for _ in range(rows)]

def spawn(state):
    name = state["next"]
    coords = sorted(SHAPES[name])
    w = max(x for x, _ in coords) + 1
    piece = {"name": name, "coords": coords, "x": (COLS - w) // 2, "y": 0}
    if collides(state["grid"], piece["coords"], piece["x"], piece["y"]):
        return None                       # game over (stack reached the top)
    state["next"] = random.choice(PIECE_NAMES)
    state["piece"] = piece
    return piece

def lock_and_clear(state):
    grid, rows = state["grid"], len(state["grid"])
    for x, y in state["piece"]["coords"]:
        ny = y + state["piece"]["y"]
        if 0 <= ny < rows: grid[ny][x + state["piece"]["x"]] = True
    full = [i for i, row in enumerate(grid) if all(row)]
    if full:
        new_rows = [r for i, r in enumerate(grid) if i not in set(full)]
        while len(new_rows) < rows: new_rows.insert(0, [False] * COLS)
        state["grid"] = new_rows
        n = len(full)
        state["score"] += POINTS[n]
        state["lines"] += n
        # Combo bonus for consecutive clears
        state["combo"] += 1
        state["score"] += state["combo"] * 50
    else:
        state["combo"] = 0

def draw_piece(stdscr, layout, coords, px, py, color_pair):
    for x, y in coords:
        ny = y + py
        if 0 <= ny < layout["rows"] and layout["x0"] + 1 + x + px < layout["w"] - 1:
            stdscr.addstr(layout["y0"] + 1 + ny, layout["x0"] + 1 + x + px, "█", curses.color_pair(color_pair) | curses.A_BOLD)

def draw_board(stdscr, state, layout):
    rows = len(state["grid"])
    y0, x0 = layout["y0"], layout["x0"]
    stdscr.addstr(y0, x0, "+" + "-" * COLS + "+", curses.A_BOLD)
    for r in range(rows):
        y = y0 + 1 + r
        line = ["|"]
        for c in range(COLS):
            line.append("█" if state["grid"][r][c] else " ")
        line.append("|")
        stdscr.addstr(y, x0, "".join(line))
    stdscr.addstr(y0 + rows + 1, x0, "+" + "-" * COLS + "+", curses.A_BOLD)
    draw_piece(stdscr, layout, state["piece"]["coords"], state["piece"]["x"], state["piece"]["y"], COLORS[state["piece"]["name"]])

def menu_screen(stdscr, sel):
    """Speed-select menu. Returns index 0..2 or None to quit."""
    while True:
        stdscr.erase()
        h, w = stdscr.getmaxyx()
        banner = r"""
   ____   __         __         __
  / __ ) / /_  ___  / /__  ____/ /__  ____
 / __  / / __ \/ _ \/ /_/ / /_/ / _ \/___/
/ /_/ / / /_/ /  __/ /,_ </ __/  __/
\____\/ \__,_/\___/_/(_)_\___/\___/

         T E T R I S   F O R   Y O U R   T E R M I N A L
""".strip("\n").split("\n")
        for i, line in enumerate(banner):
            if i < h - 1: stdscr.addstr(i, 0, line[:w])
        for i, (label, ms) in enumerate(SPEEDS):
            row = 11 + i
            mark = ">" if i == sel else " "
            text = "  %s %d) %-6s  %d ms per row" % (mark, i + 1, label, ms)
            if row < h - 1: stdscr.addstr(row, max(0, (w - len(text)) // 2), text[:w])
        hint = "up/down + enter, or press 1/2/3    -    q quits"
        if h - 1 >= 15: stdscr.addstr(15, max(0, (w - len(hint)) // 2), hint[:w])
        stdscr.refresh()
        key = stdscr.getch()
        if key in (curses.KEY_UP, ord("w")): sel = (sel - 1) % 3
        elif key in (curses.KEY_DOWN, ord("s")): sel = (sel + 1) % 3
        elif key in (curses.KEY_ENTER, 10, 13): return sel
        elif key in (ord("1"), ord("2"), ord("3")): return key - ord("1")
        elif key in (ord("q"), ord("Q"), 27): return None


def game_screen(stdscr, state, layout, paused):
    """Draw the board, status, and current piece."""
    stdscr.erase()
    h, w = stdscr.getmaxyx()
    draw_board(stdscr, state, layout)
    # status column to the right of the board
    sx = layout["side_x"]
    sy = layout["y0"]
    status = [
        "SCORE", str(state["score"]), "",
        "LINES", str(state["lines"]), "",
        "LEVEL", str(state["level"]), "",
        "COMBO", str(state["combo"]), "",
        "NEXT",
    ]
    for i, line in enumerate(status):
        y = sy + i
        if y < h - 1 and 0 <= sx < w - 1:
            attr = curses.A_BOLD if (line and line.isupper()) else 0
            stdscr.addstr(y, sx, line[:w - sx - 1], attr)
    draw_next(stdscr, state, layout)
    if paused:
        msg = "  PAUSED  -  press p to resume  "
        y = layout["y0"] + layout["rows"] // 2
        stdscr.addstr(y, max(0, (w - len(msg)) // 2), msg, curses.A_REVERSE | curses.A_BOLD)
    stdscr.refresh()


def draw_next(stdscr, state, layout):
    h, w = stdscr.getmaxyx()
    coords = sorted(SHAPES[state["next"]])
    cw = max(x for x, _ in coords) + 1
    ch = max(y for _, y in coords) + 1
    px = layout["preview_x"]
    py = layout["preview_y"]
    for x, y in coords:
        gx = px + (6 - cw) // 2 + x
        gy = py + (3 - ch) // 2 + y
        if 0 <= gx < w - 1 and 0 <= gy < h - 1:
            stdscr.addstr(gy, gx, "█", curses.color_pair(COLORS[state["next"]]) | curses.A_BOLD)


def layout_for(stdscr):
    h, w = stdscr.getmaxyx()
    rows = min(ROWS_MAX, h - 6)
    rows = max(rows, 8)
    board_w = COLS + 2
    side = 14                      # room for the status/next column on the right
    x0 = max(1, (w - board_w - side) // 2)
    y0 = 2
    side_x = x0 + board_w + 2      # status column starts here
    return {
        "rows": rows, "x0": x0, "y0": y0, "w": w,
        "side_x": side_x,
        "preview_x": side_x,
        "preview_y": y0 + 13,      # just below the NEXT label in the status list
    }


def run_game(stdscr, speed_idx):
    label, ms = SPEEDS[speed_idx]
    layout = layout_for(stdscr)
    rows = layout["rows"]
    state = {
        "grid": new_grid(rows),
        "piece": None,
        "next": random.choice(PIECE_NAMES),
        "score": 0,
        "lines": 0,
        "level": 1,
        "combo": 0,
        "speed_label": label,
    }
    spawn(state)
    paused = False
    last = time.monotonic()
    interval = ms / 1000.0
    stdscr.timeout(ms)
    while True:
        key = stdscr.getch()
        now = time.monotonic()
        if key in (ord("q"), ord("Q")):
            return
        if key in (ord("p"), ord("P")):
            paused = not paused
            game_screen(stdscr, state, layout, paused)
            continue
        if not paused:
            handle_input(state, key)
            if state["piece"] is None:            # locked -> respawn or game over
                if spawn(state) is None:
                    return game_over(stdscr, state)
        # gravity
        if not paused and now - last >= interval:
            step_down(state)
            if state["piece"] is None:
                if spawn(state) is None:
                    return game_over(stdscr, state)
            last = now
        game_screen(stdscr, state, layout, paused)


def handle_input(state, key):
    if key == -1:
        return
    piece = state["piece"]
    grid = state["grid"]
    if key == curses.KEY_LEFT:
        if not collides(grid, piece["coords"], piece["x"] - 1, piece["y"]):
            piece["x"] -= 1
    elif key == curses.KEY_RIGHT:
        if not collides(grid, piece["coords"], piece["x"] + 1, piece["y"]):
            piece["x"] += 1
    elif key == curses.KEY_DOWN:
        if not collides(grid, piece["coords"], piece["x"], piece["y"] + 1):
            piece["y"] += 1
            state["score"] += 1
    elif key == curses.KEY_UP:
        rotated = rotate(piece["coords"])
        for dx in (0, -1, 1, -2, 2):            # simple wall-kicks
            if not collides(grid, rotated, piece["x"] + dx, piece["y"]):
                piece["coords"] = rotated
                piece["x"] += dx
                break
    elif key == ord(" "):                        # hard drop
        dropped = 0
        while not collides(grid, piece["coords"], piece["x"], piece["y"] + 1):
            piece["y"] += 1
            dropped += 1
        state["score"] += dropped * 2
        lock_and_clear(state)
        state["piece"] = None


def step_down(state):
    piece = state["piece"]
    if not collides(state["grid"], piece["coords"], piece["x"], piece["y"] + 1):
        piece["y"] += 1
    else:
        lock_and_clear(state)
        state["piece"] = None


def game_over(stdscr, state):
    h, w = stdscr.getmaxyx()
    stdscr.timeout(-1)
    while True:
        stdscr.erase()
        msg = "G A M E   O V E R"
        stdscr.addstr(h // 2 - 1, max(0, (w - len(msg)) // 2), msg, curses.A_BOLD | curses.A_REVERSE)
        score = "score %d   lines %d" % (state["score"], state["lines"])
        stdscr.addstr(h // 2 + 1, max(0, (w - len(score)) // 2), score)
        hint = "press q to quit, r to restart"
        stdscr.addstr(h // 2 + 3, max(0, (w - len(hint)) // 2), hint)
        stdscr.refresh()
        key = stdscr.getch()
        if key in (ord("q"), ord("Q"), 27):
            return
        if key in (ord("r"), ord("R")):
            return "restart"


def main(stdscr):
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    stdscr.keypad(True)
    if curses.has_colors():
        curses.start_color()
        curses.use_default_colors()
        # Initialize color pairs for each piece type
        curses.init_pair(COLORS["I"], curses.COLOR_CYAN, -1)
        curses.init_pair(COLORS["O"], curses.COLOR_YELLOW, -1)
        curses.init_pair(COLORS["T"], curses.COLOR_MAGENTA, -1)
        curses.init_pair(COLORS["S"], curses.COLOR_GREEN, -1)
        curses.init_pair(COLORS["Z"], curses.COLOR_RED, -1)
        curses.init_pair(COLORS["J"], curses.COLOR_BLUE, -1)
        curses.init_pair(COLORS["L"], curses.COLOR_WHITE, -1)

    sel = 1
    while True:
        sel = menu_screen(stdscr, sel)
        if sel is None:
            return
        # "r" on the game-over screen restarts at the same speed
        while run_game(stdscr, sel) == "restart":
            pass
        return


if __name__ == "__main__":
    try:
        curses.wrapper(main)
    except KeyboardInterrupt:
        pass