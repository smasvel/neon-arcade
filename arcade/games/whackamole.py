"""Whack-a-Mole — 45 seconds of colorful chaos. Click the moles!"""
import math
import random

import pygame

from ..base import Game, Sparks, draw_text, vertical_gradient

ROUND_TIME = 45.0
HEAD_R = 32

# Pace per difficulty: multiplies the delay between spawns and the time a
# mole stays visible. Beginner = lazy moles, expert = frantic ones.
SPAWN_SCALE = {"Beginner": 2.1, "Mid": 1.25, "Expert": 0.8}
UP_SCALE = {"Beginner": 2.0, "Mid": 1.25, "Expert": 0.85}


class Mole:
    """One mole living in one hole."""

    def __init__(self, hx, hy):
        self.hx, self.hy = hx, hy
        self.state = "hidden"   # hidden | rising | up | hit | falling
        self.t = 0.0
        self.up_time = 1.0
        self.golden = False

    @property
    def head_y(self):
        """Current head center y for the current state."""
        if self.state == "hidden":
            return self.hy + 26
        if self.state == "rising":
            k = self.t / 0.12
            return self.hy + 26 - k * 60
        if self.state == "up":
            return self.hy - 34 + math.sin(self.t * 9) * 3
        if self.state == "hit":
            return self.hy - 26
        # falling
        k = min(1.0, self.t / 0.18)
        return self.hy - 34 + k * 60

    def update(self, dt):
        self.t += dt
        if self.state == "rising" and self.t >= 0.12:
            self.state, self.t = "up", 0.0
        elif self.state == "up" and self.t >= self.up_time:
            self.state, self.t = "falling", 0.0
        elif self.state == "hit" and self.t >= 0.3:
            self.state, self.t = "hidden", 0.0
        elif self.state == "falling" and self.t >= 0.18:
            self.state, self.t = "hidden", 0.0

    def whackable(self):
        return self.state in ("rising", "up")


class WhackAMoleGame(Game):
    name = "Whack-a-Mole"
    tagline = "45 seconds of clicking chaos"
    color = (200, 130, 255)
    howto = "Click the moles before they duck — golden moles are worth +50"

    def reset(self):
        self.remaining = ROUND_TIME
        self.spawn_timer = 0.6
        self.moles = []
        self.popups = []   # {x, y, text, age, color}
        self.sparks = Sparks()
        # 3x3 grid of holes.
        for row in range(3):
            for col in range(3):
                hx = self.width // 2 + (col - 1) * 220
                hy = 250 + row * 118
                self.moles.append(Mole(hx, hy))
        # Pre-build the "front lip" surfaces that make moles look like they
        # come out of the ground (bottom half of each hole ellipse).
        self.lip = pygame.Surface((150, 56), pygame.SRCALPHA)
        pygame.draw.ellipse(self.lip, (92, 62, 34), self.lip.get_rect())
        pygame.draw.ellipse(self.lip, (58, 38, 20), self.lip.get_rect(), 3)
        self.lip.fill((0, 0, 0, 0), pygame.Rect(0, 0, 150, 28))
        super().reset()

    # ------------------------------------------------------------------ input
    def handle_event(self, event):
        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return
        if self.over:
            return
        for mole in self.moles:
            if not mole.whackable():
                continue
            head = (mole.hx, int(mole.head_y))
            if math.hypot(event.pos[0] - head[0], event.pos[1] - head[1]) <= HEAD_R + 6:
                value = 50 if mole.golden else 10
                self.score += value
                mole.state, mole.t = "hit", 0.0
                col = (255, 215, 80) if mole.golden else (255, 140, 120)
                self.sparks.burst(head[0], head[1], col, count=14, speed=240)
                self.popups.append({"x": head[0], "y": head[1] - 30,
                                    "text": f"+{value}", "age": 0.0,
                                    "color": col})
                break

    # ------------------------------------------------------------------ demo
    def demo_update(self, dt):
        """Bot: whack the most urgent mole (golden first, then the one
        closest to ducking), with a short human-ish reaction delay."""
        if self.over:
            return
        react = getattr(self, "_react", 0.0) - dt
        if react > 0:
            self._react = react
            return
        self._react = random.uniform(0.05, 0.22)     # next reaction delay
        up = [m for m in self.moles if m.whackable()]
        if not up:
            return
        goldens = [m for m in up if m.golden]
        target = max(goldens or up, key=lambda m: m.t)
        head = (target.hx, int(target.head_y))
        self.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                             pos=head, button=1))

    # ------------------------------------------------------------------ logic
    def update(self, dt):
        if self.over:
            self.sparks.update(dt)
            return
        self.time += dt
        self.remaining -= dt
        self.sparks.update(dt)
        for p in self.popups:
            p["age"] += dt
            p["y"] -= 46 * dt
        self.popups = [p for p in self.popups if p["age"] < 0.9]

        if self.remaining <= 0:
            self.remaining = 0
            self.over = True
            self.status = "Time's up!"
            return

        # Spawn new moles; the pace ramps up as the clock runs down.
        self.spawn_timer -= dt
        if self.spawn_timer <= 0:
            progress = self.remaining / ROUND_TIME
            self.spawn_timer = (random.uniform(0.42, 0.8)
                                * (0.55 + 0.45 * progress)
                                * SPAWN_SCALE[self.difficulty])
            hidden = [m for m in self.moles if m.state == "hidden"]
            if hidden:
                mole = random.choice(hidden)
                mole.golden = random.random() < 0.12
                mole.up_time = ((0.55 + 0.5 * progress)
                                * (0.7 if mole.golden else 1.0)
                                * UP_SCALE[self.difficulty])
                mole.state, mole.t = "rising", 0.0

        for mole in self.moles:
            mole.update(dt)

    # ------------------------------------------------------------------ render
    def draw(self, screen):
        screen.blit(vertical_gradient(self.width, self.height,
                                      (135, 206, 235), (150, 210, 130)), (0, 0))
        # Sun.
        pygame.draw.circle(screen, (255, 230, 120), (self.width - 90, 84), 44)
        pygame.draw.circle(screen, (255, 245, 190), (self.width - 90, 84), 34)

        for mole in self.moles:
            # Hole.
            hole = pygame.Rect(mole.hx - 75, mole.hy - 28, 150, 56)
            pygame.draw.ellipse(screen, (46, 30, 16), hole)
            pygame.draw.ellipse(screen, (70, 46, 24), hole, 3)
            # Mole (skip when hidden).
            if mole.state != "hidden":
                self._draw_mole(screen, mole)
            # Front lip covers the mole's lower half -> "inside the hole".
            screen.blit(self.lip, (mole.hx - 75, mole.hy - 28 + 28))

        # Score popups.
        for p in self.popups:
            alpha = max(0, 1 - p["age"] / 0.9)
            img = pygame.Surface((90, 34), pygame.SRCALPHA)
            font = pygame.font.Font(None, 34)
            txt = font.render(p["text"], True, (*p["color"], int(255 * alpha)))
            img.blit(txt, txt.get_rect(center=(45, 17)))
            screen.blit(img, (p["x"] - 45, p["y"] - 17))

        self.sparks.draw(screen)

        # HUD: score + timer bar.
        draw_text(screen, f"SCORE {self.score}", 30, (255, 255, 255),
                  (110, 30), bold=True)
        bar_w = 380
        bx = self.width // 2 - bar_w // 2
        pygame.draw.rect(screen, (40, 34, 60), (bx - 4, 16, bar_w + 8, 32),
                         border_radius=16)
        frac = self.remaining / ROUND_TIME
        col = ((80, 220, 110) if frac > 0.5 else
               (255, 205, 70) if frac > 0.25 else (255, 90, 90))
        if frac > 0:
            fill = pygame.Rect(bx, 20, int(bar_w * frac), 24)
            pygame.draw.rect(screen, col, fill, border_radius=12)
        draw_text(screen, f"{math.ceil(self.remaining)}s", 26, (255, 255, 255),
                  (bx + bar_w + 44, 32), bold=True)
        self.draw_speed_badge(screen)

    def _draw_mole(self, screen, mole):
        x, y = mole.hx, int(mole.head_y)
        body = (255, 215, 80) if mole.golden else (150, 100, 62)
        dark = (200, 160, 40) if mole.golden else (110, 72, 44)
        if mole.state == "hit":
            # Squashed with dizzy eyes.
            sq = pygame.Rect(x - HEAD_R - 6, y - 8, (HEAD_R + 6) * 2, 26)
            pygame.draw.ellipse(screen, body, sq)
            for dx in (-14, 14):
                pygame.draw.line(screen, (40, 30, 20), (x + dx - 5, y - 2),
                                 (x + dx + 5, y + 6), 3)
                pygame.draw.line(screen, (40, 30, 20), (x + dx + 5, y - 2),
                                 (x + dx - 5, y + 6), 3)
            return
        # Ears.
        pygame.draw.circle(screen, dark, (x - HEAD_R + 6, y - HEAD_R + 8), 9)
        pygame.draw.circle(screen, dark, (x + HEAD_R - 6, y - HEAD_R + 8), 9)
        # Head.
        pygame.draw.circle(screen, body, (x, y), HEAD_R)
        # Muzzle.
        muzzle = (255, 235, 200) if not mole.golden else (255, 245, 190)
        pygame.draw.ellipse(screen, muzzle,
                            pygame.Rect(x - 16, y + 2, 32, 22))
        pygame.draw.ellipse(screen, (240, 120, 130),
                            pygame.Rect(x - 6, y + 4, 12, 9))
        # Eyes.
        for dx in (-12, 12):
            pygame.draw.circle(screen, (30, 24, 20), (x + dx, y - 8), 4)
            pygame.draw.circle(screen, (255, 255, 255), (x + dx + 1.5, y - 9.5), 1.5)
        if mole.golden:
            # Little sparkle so bonus moles are easy to spot.
            t = self.time * 6
            for k in range(3):
                a = t + k * math.tau / 3
                sx = x + math.cos(a) * (HEAD_R + 10)
                sy = y + math.sin(a) * (HEAD_R + 10)
                pygame.draw.circle(screen, (255, 250, 200), (int(sx), int(sy)), 3)

    @staticmethod
    def icon(surf, cx, cy, r):
        pygame.draw.ellipse(surf, (70, 46, 24),
                            pygame.Rect(cx - r, cy + r // 4, 2 * r, r // 2))
        pygame.draw.circle(surf, (150, 100, 62), (cx, cy - r // 4), r // 2 + 2)
        pygame.draw.circle(surf, (30, 24, 20), (cx - 4, cy - r // 3), 2)
        pygame.draw.circle(surf, (30, 24, 20), (cx + 4, cy - r // 3), 2)