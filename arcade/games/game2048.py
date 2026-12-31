"""2048 — slide neon tiles, merge doubles, chase the golden 2048."""
import math
import random

import pygame

from ..base import Game, Sparks, draw_text, vertical_gradient

N = 4                       # board is N x N
CELL, GAP = 104, 12
BOARD = N * CELL + (N - 1) * GAP

# Chance a fresh tile spawns as a 4 instead of a 2, and how long slides take.
FOUR_CHANCE = {"Beginner": 0.02, "Mid": 0.08, "Expert": 0.18}
ANIM_TIME = {"Beginner": 0.14, "Mid": 0.10, "Expert": 0.07}

TILE_COLORS = {             # value -> (background, text)
    2: ((40, 36, 86), (235, 235, 255)),
    4: ((52, 46, 110), (235, 235, 255)),
    8: ((70, 60, 160), (255, 255, 255)),
    16: ((96, 70, 200), (255, 255, 255)),
    32: ((150, 80, 220), (255, 255, 255)),
    64: ((210, 90, 200), (255, 255, 255)),
    128: ((255, 110, 130), (255, 255, 255)),
    256: ((255, 140, 90), (255, 255, 255)),
    512: ((255, 180, 70), (40, 24, 10)),
    1024: ((255, 205, 70), (40, 24, 10)),
    2048: ((255, 230, 110), (40, 24, 10)),
}
FALLBACK = ((255, 240, 160), (40, 24, 10))


class Tile:
    __slots__ = ("value", "row", "col", "prev_row", "prev_col", "pop")

    def __init__(self, value, row, col):
        self.value = value
        self.row = self.prev_row = row
        self.col = self.prev_col = col
        self.pop = 1.0                      # spawn/merge pop animation


class Game2048(Game):
    name = "2048"
    tagline = "Merge tiles to the golden 2048"
    color = (255, 205, 70)
    howto = "Arrows / WASD slide — matching tiles merge; reach the golden 2048"

    def reset(self):
        super().reset()
        self.tiles = []
        self.won = False
        self.anim_t = ANIM_TIME[self.difficulty]     # start settled
        self.sparks = Sparks()
        self.x0 = (self.width - BOARD) // 2
        self.y0 = 118
        self._spawn()
        self._spawn()

    # ------------------------------------------------------------ helpers
    def _cell_pos(self, row, col):
        return (self.x0 + col * (CELL + GAP), self.y0 + row * (CELL + GAP))

    def _empty_cells(self):
        taken = {(t.row, t.col) for t in self.tiles}
        return [(r, c) for r in range(N) for c in range(N) if (r, c) not in taken]

    def _spawn(self):
        free = self._empty_cells()
        if not free:
            return
        row, col = random.choice(free)
        value = 4 if random.random() < FOUR_CHANCE[self.difficulty] else 2
        self.tiles.append(Tile(value, row, col))

    def _value_grid(self):
        grid = [[0] * N for _ in range(N)]
        for t in self.tiles:
            grid[t.row][t.col] = t.value
        return grid

    def _moves_left(self):
        if len(self.tiles) < N * N:
            return True
        g = self._value_grid()
        for r in range(N):
            for c in range(N):
                if c + 1 < N and g[r][c] == g[r][c + 1]:
                    return True
                if r + 1 < N and g[r][c] == g[r + 1][c]:
                    return True
        return False

    # ------------------------------------------------------------- input
    def handle_event(self, event):
        if event.type != pygame.KEYDOWN or self.over:
            return
        moves = {pygame.K_UP: (-1, 0), pygame.K_w: (-1, 0),
                 pygame.K_DOWN: (1, 0), pygame.K_s: (1, 0),
                 pygame.K_LEFT: (0, -1), pygame.K_a: (0, -1),
                 pygame.K_RIGHT: (0, 1), pygame.K_d: (0, 1)}
        d = moves.get(event.key)
        if d:
            self._move(*d)

    # ------------------------------------------------------------- logic
    def _move(self, dr, dc):
        """Slide and merge everything toward (dr, dc); spawn when it changed."""
        absorbed = set()                     # ids of tiles merged away
        for idx in range(N):                 # one line per row / column
            if dr:                           # vertical move: line = column idx
                line = [t for t in self.tiles if t.col == idx]
                line.sort(key=lambda t: t.row, reverse=(dr > 0))
            else:                            # horizontal move: line = row idx
                line = [t for t in self.tiles if t.row == idx]
                line.sort(key=lambda t: t.col, reverse=(dc > 0))
            out = []
            i = 0
            while i < len(line):
                if i + 1 < len(line) and line[i].value == line[i + 1].value:
                    t = line[i]              # merge pair into the front tile
                    t.value *= 2
                    self.score += t.value
                    t.pop = 1.0
                    absorbed.add(id(line[i + 1]))
                    out.append(t)
                    if t.value == 2048 and not self.won:
                        self.won = True
                        x, y = self._cell_pos(t.row, t.col)
                        self.sparks.burst(x + CELL // 2, y + CELL // 2,
                                          (255, 230, 110), count=30, speed=380)
                    i += 2
                else:
                    out.append(line[i])
                    i += 1
            for k, t in enumerate(out):      # compact toward the edge
                if dr:
                    new_row = k if dr < 0 else N - 1 - k
                    new_col = idx
                else:
                    new_row = idx
                    new_col = k if dc < 0 else N - 1 - k
                t.prev_row, t.prev_col = t.row, t.col
                t.row, t.col = new_row, new_col
        changed = (len(absorbed) > 0
                   or any((t.prev_row, t.prev_col) != (t.row, t.col)
                          for t in self.tiles))
        if not changed:
            if not self._moves_left():       # stuck board — nothing can move
                self.over = True
                self.status = "No moves left!"
            return
        self.tiles = [t for t in self.tiles if id(t) not in absorbed]
        self.anim_t = 0.0
        self._spawn()
        if not self._moves_left():
            self.over = True
            self.status = "No moves left!"

    # ------------------------------------------------------------------ demo
    @staticmethod
    def _sim_move(grid, dr, dc):
        """Pure copy of the slide/merge rules — returns (new grid, gained)."""
        g = [row[:] for row in grid]
        gained = 0
        for i in range(N):
            if dr:
                pos = list(range(N - 1, -1, -1)) if dr > 0 else list(range(N))
                line = [g[r][i] for r in pos]
            else:
                pos = list(range(N - 1, -1, -1)) if dc > 0 else list(range(N))
                line = [g[i][c] for c in pos]
            out, k = [], 0
            while k < len(line):
                if k + 1 < len(line) and line[k] and line[k] == line[k + 1]:
                    out.append(line[k] * 2)
                    gained += line[k] * 2
                    k += 2
                elif line[k]:
                    out.append(line[k])
                    k += 1
                else:
                    k += 1
            out += [0] * (N - len(out))
            for p, v in zip(pos, out):
                if dr:
                    g[p][i] = v
                else:
                    g[i][p] = v
        return g, gained

    def demo_update(self, dt):
        """Bot: try all four slides on a copy, keep the one that merges the
        most and leaves the most room (greedy one-ply). Waits ~0.25 s between
        moves so the demo is watchable instead of a blur."""
        if self.over:
            return
        if not hasattr(self, "_demo_cd"):
            self._demo_cd = 0.0
        self._demo_cd -= dt
        if self._demo_cd > 0:
            return
        grid = self._value_grid()
        best_key, best_val = None, None
        for key, (dr, dc) in ((pygame.K_LEFT, (0, -1)),
                              (pygame.K_RIGHT, (0, 1)),
                              (pygame.K_UP, (-1, 0)),
                              (pygame.K_DOWN, (1, 0))):
            new, gained = self._sim_move(grid, dr, dc)
            if new == grid:
                continue                        # that direction is a no-op
            empties = sum(row.count(0) for row in new)
            val = gained * 3 + empties * 2 + max(max(r) for r in new)
            if best_val is None or val > best_val:
                best_key, best_val = key, val
        if best_key is not None:
            self.handle_event(pygame.event.Event(pygame.KEYDOWN,
                                                 key=best_key))
            self._demo_cd = 0.25                # pause before the next move

    # ------------------------------------------------------------- update
    def update(self, dt):
        if self.over:
            return
        self.time += dt
        self.anim_t = min(ANIM_TIME[self.difficulty], self.anim_t + dt)
        for t in self.tiles:
            t.pop = max(0.0, t.pop - dt / 0.18)
        self.sparks.update(dt)

    # ------------------------------------------------------------- render
    def draw(self, screen):
        screen.blit(vertical_gradient(self.width, self.height,
                                      (18, 14, 46), (30, 20, 62)), (0, 0))
        panel = pygame.Rect(self.x0 - 10, self.y0 - 10, BOARD + 20, BOARD + 20)
        pygame.draw.rect(screen, (24, 20, 56), panel, border_radius=18)
        pygame.draw.rect(screen, (90, 80, 170), panel, width=2, border_radius=18)
        for r in range(N):
            for c in range(N):
                x, y = self._cell_pos(r, c)
                pygame.draw.rect(screen, (34, 30, 74),
                                 (x, y, CELL, CELL), border_radius=10)

        anim = ANIM_TIME[self.difficulty]
        t = min(1.0, self.anim_t / anim) if anim else 1.0
        ease = t * t * (3 - 2 * t)                  # smoothstep slide tween
        for tile in self.tiles:
            row = tile.prev_row + (tile.row - tile.prev_row) * ease
            col = tile.prev_col + (tile.col - tile.prev_col) * ease
            x, y = self._cell_pos(row, col)
            rect = pygame.Rect(int(x), int(y), CELL, CELL)
            scale = 1.0 + 0.18 * math.sin(tile.pop * math.pi)
            if scale > 1.0:                         # pop grows the tile a touch
                grow = rect.width * (scale - 1) / 2
                rect.inflate_ip(int(grow * 2), int(grow * 2))
            bg, fg = TILE_COLORS.get(tile.value, FALLBACK)
            pygame.draw.rect(screen, bg, rect, border_radius=10)
            glow = pygame.Surface(rect.size, pygame.SRCALPHA)
            pygame.draw.rect(glow, tuple(bg) + (70,), glow.get_rect(),
                             width=6, border_radius=10)
            screen.blit(glow, rect.topleft, special_flags=pygame.BLEND_ADD)
            size = 44 if tile.value < 100 else (36 if tile.value < 1000 else 30)
            draw_text(screen, str(tile.value), size, fg, rect.center, bold=True,
                      shadow=False)

        self.sparks.draw(screen)
        draw_text(screen, f"SCORE {self.score}", 28, (255, 255, 255),
                  (110, 24), bold=True)
        if self.won:
            draw_text(screen, "2048! keep merging for a higher score", 22,
                      (255, 230, 110), (self.width // 2, 66))
        self.draw_speed_badge(screen)

    @staticmethod
    def icon(surf, cx, cy, r):
        s = max(5, r - 2)
        for i, col in enumerate([(255, 205, 70), (255, 140, 90),
                                 (150, 80, 220), (90, 220, 255)]):
            x = cx - s + (i % 2) * (s + 2)
            y = cy - s + (i // 2) * (s + 2)
            pygame.draw.rect(surf, col, (x, y, s, s), border_radius=2)