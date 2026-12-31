"""Stack Tower — drop the sliding block, keep the tower true."""
import math
import random

import pygame

from ..base import Game, Sparks, draw_text, get_font, rainbow, vertical_gradient

BLOCK_H = 30
START_W = 200
GROUND_Y = 560                  # screen y of the ground line
CAM_LINE = 260                  # keep the fresh block around this height

# Slide speed, perfect-drop tolerance, and how much each placed block speeds
# the next one up (capped).
BLOCK_SPEED = {"Beginner": 150, "Mid": 210, "Expert": 290}
PERFECT_TOL = {"Beginner": 10, "Mid": 7, "Expert": 5}
SPEED_RAMP = 0.02                 # shared: +2% per block, capped below
RAMP_CAP = 0.8


class StackTowerGame(Game):
    name = "Stack Tower"
    tagline = "Time the drop, build skyward"
    color = (255, 150, 70)
    howto = "Space / Enter / click drops the block — centre it for PERFECT combos"

    def reset(self):
        super().reset()
        self.history = [[(self.width - START_W) / 2, START_W]]  # [x, w] per level
        self.cam = 0.0
        self.combo = 0
        self.debris = []                        # sliced-off chunks falling
        self.floaters = []                      # "PERFECT!" pop-ups
        self.sparks = Sparks()
        self._spawn_mover()

    @property
    def levels(self):
        return len(self.history)

    @property
    def stack(self):
        return self.history[-1]

    @property
    def speed(self):
        ramp = 1.0 + min(RAMP_CAP, (self.levels - 1) * SPEED_RAMP)
        return BLOCK_SPEED[self.difficulty] * ramp

    def _spawn_mover(self):
        w = self.stack[1]
        side = self.levels % 2                    # alternate entry sides
        # Spawn just inside the edge so the block is always visible.
        self.mover = {"x": 0.0 if side else self.width - w, "w": float(w),
                      "dir": 1 if side else -1}

    def _level_y(self, k):
        """Screen y of the block sitting at height level *k* (0 = bottom)."""
        return GROUND_Y - (k + 1) * BLOCK_H + self.cam

    # ------------------------------------------------------------- input
    def handle_event(self, event):
        drop = (event.type == pygame.KEYDOWN
                and event.key in (pygame.K_SPACE, pygame.K_RETURN))
        drop = drop or (event.type == pygame.MOUSEBUTTONDOWN
                        and event.button == 1)
        if drop:
            self._drop()

    # ------------------------------------------------------------- logic
    def _drop(self):
        if self.over:
            return
        m = self.mover
        bx, bw = self.stack
        new_x = max(m["x"], bx)
        new_w = min(m["x"] + m["w"], bx + bw) - new_x
        if new_w <= 0:                           # total miss — it's over
            self.over = True
            self.status = "The tower crumbled!"
            self.sparks.burst(m["x"] + m["w"] / 2, self._level_y(self.levels),
                              (255, 120, 90), count=30, speed=380)
            return

        offset = abs((m["x"] + m["w"] / 2) - (bx + bw / 2))
        perfect = offset <= PERFECT_TOL[self.difficulty]
        if perfect:
            new_x, new_w = bx, bw                 # snap flush
            self.combo += 1
            self.score += 6                          # 1 for the block + 5 bonus
            self.floaters.append({"text": f"PERFECT!  x{self.combo}",
                                  "x": self.width / 2,
                                  "y": self._level_y(self.levels) - 26,
                                  "age": 0.0})
            self.sparks.burst(self.width / 2, self._level_y(self.levels),
                              (255, 230, 110), count=18, speed=300)
        else:
            self.combo = 0
            self.score += 1
            # Sliced-off overhang becomes falling debris.
            if m["x"] < new_x:
                self.debris.append({"x": m["x"], "y": self._level_y(self.levels),
                                    "w": new_x - m["x"], "vy": 0.0})
            if m["x"] + m["w"] > new_x + new_w:
                self.debris.append({"x": new_x + new_w,
                                    "y": self._level_y(self.levels),
                                    "w": m["x"] + m["w"] - (new_x + new_w),
                                    "vy": 0.0})

        self.history.append([new_x, new_w])
        self._spawn_mover()

    # ------------------------------------------------------------------ demo
    def demo_update(self, dt):
        """Bot: drop exactly when the sliding block crosses the stack's
        centre line — near-perfect timing every time."""
        if self.over:
            return
        m = self.mover
        bx, bw = self.stack
        target = bx + bw / 2
        mc = m["x"] + m["w"] / 2
        nxt = mc + m["dir"] * self.speed * dt
        if (mc - target) * (nxt - target) <= 0:      # crossing centre now
            self._drop()

    # ------------------------------------------------------------- update
    def update(self, dt):
        if self.over:
            return
        self.time += dt
        self.sparks.update(dt)

        m = self.mover
        m["x"] += m["dir"] * self.speed * dt
        if m["dir"] > 0 and m["x"] + m["w"] >= self.width:
            m["x"] = self.width - m["w"]
            m["dir"] = -1
        elif m["dir"] < 0 and m["x"] <= 0:
            m["x"] = 0
            m["dir"] = 1

        target = max(0.0, self.levels * BLOCK_H - (GROUND_Y - CAM_LINE))
        self.cam += (target - self.cam) * min(1.0, dt * 6)

        for d in self.debris:
            d["vy"] += 900 * dt
            d["y"] += d["vy"] * dt
        self.debris = [d for d in self.debris if d["y"] < self.height + 40]
        for f in self.floaters:
            f["age"] += dt
        self.floaters = [f for f in self.floaters if f["age"] < 0.9]

    # ------------------------------------------------------------- render
    def draw(self, screen):
        screen.blit(vertical_gradient(self.width, self.height,
                                      (16, 12, 44), (34, 20, 58)), (0, 0))
        pygame.draw.line(screen, (90, 80, 150), (0, GROUND_Y + self.cam - 0),
                         (self.width, GROUND_Y + self.cam), 3)

        # Placed blocks (rainbow by height); skip ones scrolled off-screen.
        for k in range(self.levels):
            y = self._level_y(k)
            if y > self.height or y < -BLOCK_H:
                continue
            x, w = self.history[k]
            col = rainbow(0.55 + k * 0.07, sat=0.7, val=0.95)
            rect = pygame.Rect(int(x), int(y), max(1, int(w)), BLOCK_H - 2)
            pygame.draw.rect(screen, col, rect, border_radius=6)
            pygame.draw.rect(screen, (255, 255, 255), rect, width=1,
                             border_radius=6)

        for d in self.debris:
            col = rainbow(0.55 + (self.levels - 1) * 0.07, sat=0.5, val=0.7)
            rect = pygame.Rect(int(d["x"]), int(d["y"]), max(1, int(d["w"])),
                               BLOCK_H - 2)
            pygame.draw.rect(screen, col, rect, border_radius=6)

        # The sliding block, one level above the stack.
        y = self._level_y(self.levels)
        m = self.mover
        col = rainbow(0.55 + (self.levels - 1) * 0.07, sat=0.85, val=1.0)
        rect = pygame.Rect(int(m["x"]), int(y), max(1, int(m["w"])), BLOCK_H - 2)
        pygame.draw.rect(screen, col, rect, border_radius=6)
        pulse = 2 + int(1.5 * math.sin(self.time * 8))
        pygame.draw.rect(screen, (255, 255, 255), rect, width=pulse,
                         border_radius=6)

        self.sparks.draw(screen)
        for f in self.floaters:
            t = f["age"] / 0.9
            img = get_font(26, bold=True).render(f["text"], True, (255, 235, 130))
            img.set_alpha(int(255 * (1 - t)))
            screen.blit(img, img.get_rect(center=(f["x"], f["y"] - 46 * t)))

        draw_text(screen, f"SCORE {self.score}", 28, (255, 255, 255),
                  (110, 24), bold=True)
        draw_text(screen, f"HEIGHT {self.levels - 1}", 22, (170, 170, 210),
                  (self.width // 2, 24))
        self.draw_speed_badge(screen)

    @staticmethod
    def icon(surf, cx, cy, r):
        widths = [r * 2, int(r * 1.5), r]
        for i, w in enumerate(widths):
            rect = pygame.Rect(cx - w // 2, cy + r - (i + 1) * (r // 2 + 1),
                               w, r // 2)
            col = rainbow(0.55 + i * 0.12, sat=0.7, val=0.95)
            pygame.draw.rect(surf, col, rect, border_radius=2)