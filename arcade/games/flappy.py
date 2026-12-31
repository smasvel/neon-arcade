"""Flappy — flap between the pipes, how long can you last?"""
import math
import random

import pygame

from ..base import Game, Sparks, draw_text, vertical_gradient

BIRD_X = 230
BIRD_R = 15
GRAVITY = 1500
FLAP = -430
PIPE_W = 78
GROUND_H = 56

# World speed and pipe gaps per difficulty. Beginner drifts with wide
# gaps; expert rushes in with tight ones. Bird physics stay identical so
# the feel of flapping is the same at every level.
SCROLL_SPEED = {"Beginner": 130.0, "Mid": 175.0, "Expert": 220.0}   # start px/s
SCROLL_MAX = {"Beginner": 190.0, "Mid": 255.0, "Expert": 320.0}     # fastest world gets
GAP_START = {"Beginner": 225, "Mid": 190, "Expert": 155}          # first pipe gap (px)
GAP_MIN = {"Beginner": 185, "Mid": 150, "Expert": 120}            # smallest gap (px)


class FlappyGame(Game):
    name = "Flappy"
    tagline = "Tap to flap — dodge the pipes"
    color = (255, 150, 70)
    howto = "Space / ↑ / click flaps up — slip through each pipe gap"

    def reset(self):
        self.bird_y = self.height / 2
        self.vy = 0.0
        self.pipes = []          # {x, gap_y, gap, scored}
        self.spawn_x = self.width + 120
        self.speed = SCROLL_SPEED[self.difficulty]
        self.ground_scroll = 0.0
        self.clouds = [[random.uniform(0, self.width), random.uniform(40, 220),
                        random.uniform(24, 46)] for _ in range(5)]
        self.sparks = Sparks()
        self.flap_anim = 0.0
        super().reset()

    # ------------------------------------------------------------------ input
    def handle_event(self, event):
        flap = (event.type == pygame.KEYDOWN and
                event.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w,
                              pygame.K_RETURN)) or \
               (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1)
        if flap and not self.over:
            self.vy = FLAP
            self.flap_anim = 0.25

    # ------------------------------------------------------------------ logic
    def _spawn_pipe(self):
        gap = max(GAP_MIN[self.difficulty],
                  GAP_START[self.difficulty] - len(self.pipes) * 2 - self.score)
        margin = 90
        gap_y = random.uniform(margin, self.height - GROUND_H - margin - gap)
        self.pipes.append({"x": self.width + 10, "gap_y": gap_y,
                           "gap": gap, "scored": False})

    def update(self, dt):
        if self.over:
            self.sparks.update(dt)
            return
        self.time += dt
        self.sparks.update(dt)
        self.flap_anim = max(0.0, self.flap_anim - dt)

        # Bird physics.
        self.vy = min(720, self.vy + GRAVITY * dt)
        self.bird_y += self.vy * dt
        if self.bird_y < BIRD_R:
            self.bird_y = BIRD_R
            self.vy = 0.0

        # World scroll speeds up gently with the score.
        self.speed = min(SCROLL_MAX[self.difficulty],
                         SCROLL_SPEED[self.difficulty] + self.score * 2.5)
        self.ground_scroll = (self.ground_scroll + self.speed * dt) % 48

        for pipe in self.pipes:
            pipe["x"] -= self.speed * dt
        self.pipes = [p for p in self.pipes if p["x"] > -PIPE_W - 20]
        if not self.pipes or self.pipes[-1]["x"] < self.width - 290:
            self._spawn_pipe()

        # Scoring + collisions.
        for pipe in self.pipes:
            if not pipe["scored"] and pipe["x"] + PIPE_W < BIRD_X - BIRD_R:
                pipe["scored"] = True
                self.score += 1
                self.sparks.burst(BIRD_X, self.bird_y, (255, 230, 120),
                                  count=8, speed=160, life=0.35)
            top = pygame.Rect(pipe["x"], -40, PIPE_W, pipe["gap_y"] + 40)
            bottom = pygame.Rect(pipe["x"], pipe["gap_y"] + pipe["gap"],
                                 PIPE_W, self.height)
            if (self._hits(top) or self._hits(bottom)
                    or self.bird_y + BIRD_R >= self.height - GROUND_H):
                self.over = True
                self.status = "Crashed!"
                self.sparks.burst(BIRD_X, self.bird_y, (255, 120, 90),
                                  count=30, speed=380)
                return

        for c in self.clouds:
            c[0] -= 18 * dt
            if c[0] < -60:
                c[0] = self.width + 60

    def _hits(self, rect):
        cx = max(rect.left, min(BIRD_X, rect.right))
        cy = max(rect.top, min(self.bird_y, rect.bottom))
        return math.hypot(BIRD_X - cx, self.bird_y - cy) < BIRD_R

    # ------------------------------------------------------------------ demo
    def demo_update(self, dt):
        """Bot: hovers in the lower half of each gap. One flap carries the
        bird ~62 px upward, so it only flaps when that glide would still
        finish below the nearest pipe's safe ceiling — otherwise it lets
        gravity bring it back down instead of clipping the top corner.
        When the *next* gap sits much lower, it aims low on exit so the
        unpowered dive has time to catch down before the next wall."""
        if self.over:
            return
        ahead = [p for p in self.pipes if p["x"] + PIPE_W > BIRD_X - BIRD_R]
        rise = FLAP * FLAP / (2 * GRAVITY)          # ~62 px per flap
        if ahead:
            order = sorted(ahead, key=lambda p: p["x"])
            pipe = order[0]
            want = pipe["gap_y"] + pipe["gap"] / 2 + 20
            ceiling = pipe["gap_y"] + BIRD_R + 8    # lowest safe bird centre
            if len(order) > 1:               # next gap much lower? leave the
                nxt = order[1]              # current one at its lowest safe
                b_want = nxt["gap_y"] + nxt["gap"] / 2 + 20   # point so the
                low_exit = pipe["gap_y"] + pipe["gap"] - BIRD_R - 10
                if b_want > want + 30:      # unpowered dive gets a head start
                    want = min(b_want, low_exit)
            close = pipe["x"] - BIRD_X < 300
        else:
            want = (self.height - GROUND_H) / 2
            ceiling, close = -1e9, False
        apex = self.bird_y - rise                    # where a flap would end
        if self.bird_y > want and not (close and apex < ceiling):
            self.handle_event(pygame.event.Event(pygame.KEYDOWN,
                                                 key=pygame.K_SPACE))

    # ------------------------------------------------------------------ render
    def draw(self, screen):
        sky_h = self.height - GROUND_H
        screen.blit(vertical_gradient(self.width, sky_h,
                                      (110, 190, 250), (185, 225, 250)), (0, 0))

        # Clouds.
        cloud_layer = pygame.Surface((self.width, sky_h), pygame.SRCALPHA)
        for x, y, r in self.clouds:
            for dx, dy, rr in ((0, 0, r), (r * 0.8, r * 0.2, r * 0.7),
                               (-r * 0.8, r * 0.25, r * 0.6)):
                pygame.draw.circle(cloud_layer, (255, 255, 255, 165),
                                   (int(x + dx), int(y + dy)), int(rr))
        screen.blit(cloud_layer, (0, 0))

        # Pipes.
        for pipe in self.pipes:
            self._draw_pipe(screen, pipe, top=True)
            self._draw_pipe(screen, pipe, top=False)

        # Ground with moving stripes.
        ground = vertical_gradient(self.width, GROUND_H, (120, 200, 90),
                                   (86, 160, 70))
        screen.blit(ground, (0, sky_h))
        stripe = pygame.Surface((24, GROUND_H), pygame.SRCALPHA)
        pygame.draw.polygon(stripe, (255, 255, 255, 40),
                            [(0, GROUND_H), (12, 0), (24, 0), (12, GROUND_H)])
        x = -self.ground_scroll
        while x < self.width:
            screen.blit(stripe, (int(x), sky_h))
            x += 48
        pygame.draw.line(screen, (60, 120, 55), (0, sky_h),
                         (self.width, sky_h), 3)

        self._draw_bird(screen)
        self.sparks.draw(screen)

        draw_text(screen, str(self.score), 64, (255, 255, 255),
                  (self.width / 2, 64), bold=True)
        if self.time < 2.2 and not self.over:
            draw_text(screen, "space / click to flap", 26, (255, 255, 255),
                      (self.width / 2, self.height / 2 + 90))
        self.draw_speed_badge(screen)

    def _draw_pipe(self, screen, pipe, top):
        x = pipe["x"]
        if top:
            body = pygame.Rect(int(x), -10, PIPE_W, pipe["gap_y"] + 10)
            rim_y = pipe["gap_y"] - 26
        else:
            y0 = pipe["gap_y"] + pipe["gap"]
            body = pygame.Rect(int(x), y0, PIPE_W, self.height - y0)
            rim_y = y0
        grad = vertical_gradient(PIPE_W, max(1, body.h), (96, 214, 110),
                                 (46, 148, 66))
        screen.blit(grad, body.topleft)
        pygame.draw.rect(screen, (30, 96, 44), body, width=3, border_radius=4)
        rim = pygame.Rect(int(x) - 5, rim_y, PIPE_W + 10, 26)
        screen.blit(vertical_gradient(PIPE_W + 10, 26, (120, 230, 130),
                                      (60, 165, 80)), rim.topleft)
        pygame.draw.rect(screen, (30, 96, 44), rim, width=3, border_radius=6)

    def _draw_bird(self, screen):
        x, y = BIRD_X, int(self.bird_y)
        tilt = max(-0.5, min(0.9, self.vy / 600))
        # Body.
        pygame.draw.circle(screen, (255, 200, 60), (x, y), BIRD_R + 2)
        pygame.draw.circle(screen, (255, 214, 90), (x, y), BIRD_R)
        # Wing flaps when recently flapped, else glides.
        wing_up = self.flap_anim > 0 or math.sin(self.time * 14) > 0
        wy = y - 6 if wing_up else y + 4
        wing = pygame.Surface((22, 12), pygame.SRCALPHA)
        pygame.draw.ellipse(wing, (255, 170, 40), wing.get_rect())
        screen.blit(wing, (x - 16, wy))
        # Eye + beak (beak dips with the tilt).
        pygame.draw.circle(screen, (255, 255, 255), (x + 6, y - 5), 5)
        pygame.draw.circle(screen, (30, 30, 40), (x + 8, y - 5), 2.5)
        beak_y = y + 3 + int(tilt * 6)
        pygame.draw.polygon(screen, (255, 130, 40),
                            [(x + BIRD_R - 2, beak_y - 4),
                             (x + BIRD_R + 12, beak_y + 1),
                             (x + BIRD_R - 2, beak_y + 5)])

    @staticmethod
    def icon(surf, cx, cy, r):
        pygame.draw.rect(surf, (70, 190, 90), (cx + r // 3, cy - r, r // 2,
                         2 * r // 3), border_radius=2)
        pygame.draw.rect(surf, (70, 190, 90), (cx + r // 3, cy + r // 4,
                         r // 2, 3 * r // 4), border_radius=2)
        pygame.draw.circle(surf, (255, 205, 70), (cx - r // 2, cy), r // 2)
        pygame.draw.circle(surf, (40, 40, 50), (cx - r // 3, cy - 3), 2)