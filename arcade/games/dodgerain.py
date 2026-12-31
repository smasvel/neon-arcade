"""Dodge Rain — umbrella duty: slip between the falling droplets."""
import math
import random

import pygame

from ..base import Game, Sparks, draw_text, vertical_gradient

# Base fall speed, gap between drops, and how fast the storm ramps up.
DROP_SPEED = {"Beginner": 170, "Mid": 230, "Expert": 310}
SPAWN_EVERY = {"Beginner": 0.55, "Mid": 0.38, "Expert": 0.26}
RAMP_PER_SEC = 0.014              # shared: storm intensifies over time
RAMP_MAX = 1.2                    # …capped at +120%

PLAYER_SPEED = 400                # identical at every level — skill, not speed
PLAYER_Y = 552
PLAYER_R = 15
LIVES = 3


class DodgeRainGame(Game):
    name = "Dodge Rain"
    tagline = "Umbrella duty in a neon downpour"
    color = (90, 200, 255)
    howto = "←/→ / A/D or mouse — slip between drops; 3 lives, +5 per dodge"

    def reset(self):
        super().reset()
        self.ship_x = self.width / 2
        self.lives = LIVES
        self.invuln = 0.0
        self.drops = []                       # [{"x","y","vx","vy"}, ...]
        self.spawn_t = 0.4
        self.sparks = Sparks()
        self.mouse_active = False
        self.mouse_x = self.width / 2

    @property
    def ramp(self):
        return 1.0 + min(RAMP_MAX, self.time * RAMP_PER_SEC)

    # ------------------------------------------------------------- input
    def handle_event(self, event):
        if event.type == pygame.MOUSEMOTION:
            self.mouse_active = True
            self.mouse_x = event.pos[0]

    # ------------------------------------------------------------------ demo
    def demo_update(self, dt):
        """Bot: scan candidate spots, pick the one where the soonest drop
        would arrive latest (i.e. the safest), and walk toward it."""
        if self.over:
            return
        best_x, best_val = self.ship_x, -1e9
        for cand in range(24, self.width - 23, 24):
            risk = 1e9                          # seconds until a drop hits us
            for d in self.drops:
                if d["y"] > PLAYER_Y + 10:
                    continue
                t_hit = (PLAYER_Y - d["y"]) / max(1.0, d["vy"])
                x_at = d["x"] + d["vx"] * t_hit      # where it'll be then
                if abs(x_at - cand) < PLAYER_R + 10 and t_hit < risk:
                    risk = t_hit
            val = min(risk, 5.0) - abs(cand - self.ship_x) * 0.0004
            if val > best_val:
                best_val, best_x = val, cand
        diff = best_x - self.ship_x
        step = max(-PLAYER_SPEED * dt, min(PLAYER_SPEED * dt, diff))
        self.ship_x += step

    # ------------------------------------------------------------- logic
    def update(self, dt):
        if self.over:
            return
        self.time += dt
        self.invuln = max(0.0, self.invuln - dt)
        self.sparks.update(dt)

        keys = pygame.key.get_pressed()
        left = keys[pygame.K_LEFT] or keys[pygame.K_a]
        right = keys[pygame.K_RIGHT] or keys[pygame.K_d]
        if left or right:
            self.mouse_active = False
            if left:
                self.ship_x -= PLAYER_SPEED * dt
            if right:
                self.ship_x += PLAYER_SPEED * dt
        elif self.mouse_active:
            self.ship_x += (self.mouse_x - self.ship_x) * min(1.0, dt * 12)
        self.ship_x = min(self.width - 24, max(24, self.ship_x))

        # Spawn new drops; the storm thickens as the ramp grows.
        self.spawn_t -= dt
        if self.spawn_t <= 0:
            self.spawn_t = (SPAWN_EVERY[self.difficulty] / self.ramp
                            * random.uniform(0.75, 1.25))
            self.drops.append({
                "x": random.uniform(20, self.width - 20), "y": -18.0,
                "vx": random.uniform(-25, 25),
                "vy": DROP_SPEED[self.difficulty] * self.ramp
                        * random.uniform(0.85, 1.2),
            })

        kept = []
        for d in self.drops:
            d["x"] += d["vx"] * dt
            d["y"] += d["vy"] * dt
            hit = (self.invuln <= 0
                   and math.hypot(d["x"] - self.ship_x, d["y"] - PLAYER_Y)
                   < PLAYER_R + 8)
            if hit:
                self.lives -= 1
                self.invuln = 1.5
                self.sparks.burst(d["x"], d["y"], (120, 200, 255),
                                  count=22, speed=320)
                if self.lives <= 0:
                    self.over = True
                    self.status = "Soaked! The storm won this time."
                    return
                continue
            if d["y"] > self.height + 18:      # slipped past you
                self.score += 5
                continue
            if -20 < d["x"] < self.width + 20:
                kept.append(d)
        self.drops = kept

    # ------------------------------------------------------------- render
    def draw(self, screen):
        screen.blit(vertical_gradient(self.width, self.height,
                                      (14, 16, 44), (26, 22, 60)), (0, 0))
        # faint rain streaks in the background for mood
        for i in range(24):
            x = (i * 137 + int(self.time * 60)) % self.width
            y = (i * 211 + int(self.time * 260)) % self.height
            pygame.draw.line(screen, (60, 70, 120), (x, y), (x - 3, y + 14), 2)

        for d in self.drops:                   # teardrops
            x, y = int(d["x"]), int(d["y"])
            pygame.draw.circle(screen, (90, 190, 255), (x, y + 3), 7)
            pygame.draw.polygon(screen, (90, 190, 255),
                                [(x, y - 12), (x - 6, y + 2), (x + 6, y + 2)])
            pygame.draw.circle(screen, (200, 240, 255), (x - 2, y + 1), 2)

        # Umbrella: canopy arc + shaft, blinking while invulnerable.
        if self.invuln <= 0 or int(self.time * 12) % 2 == 0:
            x = int(self.ship_x)
            col = (255, 120, 170)
            pygame.draw.arc(screen, col, (x - 26, PLAYER_Y - 26, 52, 40),
                            0, math.pi, 5)
            pygame.draw.line(screen, col, (x, PLAYER_Y - 22), (x, PLAYER_Y + 12), 3)
            pygame.draw.arc(screen, col, (x - 6, PLAYER_Y + 6, 12, 12),
                            math.pi / 2, math.pi * 1.5, 3)   # hook
            glow = pygame.Surface((72, 72), pygame.SRCALPHA)
            pygame.draw.circle(glow, tuple(col) + (46,), (36, 30), 30)
            screen.blit(glow, (x - 36, PLAYER_Y - 42),
                        special_flags=pygame.BLEND_ADD)

        self.sparks.draw(screen)
        draw_text(screen, f"SCORE {self.score}", 28, (255, 255, 255),
                  (110, 24), bold=True)
        draw_text(screen, f"TIME {int(self.time)}s", 22, (170, 170, 210),
                  (self.width // 2, 24))
        for i in range(self.lives):
            pygame.draw.circle(screen, (120, 220, 255), (30 + i * 26, 56), 8)
            pygame.draw.circle(screen, (210, 245, 255), (30 + i * 26, 56), 8, 2)
        self.draw_speed_badge(screen)

    @staticmethod
    def icon(surf, cx, cy, r):
        pygame.draw.arc(surf, (90, 200, 255), (cx - r, cy - r // 2, r * 2, r),
                        0, math.pi, 3)
        pygame.draw.line(surf, (90, 200, 255), (cx, cy - r // 2), (cx, cy + r // 2), 2)
        pygame.draw.circle(surf, (160, 225, 255), (cx + r // 2, cy + r // 2), 2)