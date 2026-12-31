"""Breakout — smash rainbow bricks, don't drop the ball (3 lives)."""
import math
import random

import pygame

from ..base import Game, Sparks, draw_text, rainbow, vertical_gradient

PADDLE_W, PADDLE_H = 110, 16
BALL_R = 7
BRICK_COLS, BRICK_ROWS = 12, 6

# Ball speed per difficulty: starting speed, how much it grows each level,
# and the ceiling. Beginner stays stroll-able, expert gets scary fast.
BALL_SPEED = {"Beginner": 240.0, "Mid": 310.0, "Expert": 400.0}
LEVEL_GROWTH = {"Beginner": 1.04, "Mid": 1.07, "Expert": 1.10}
MAX_SPEED = {"Beginner": 430.0, "Mid": 545.0, "Expert": 670.0}
PADDLE_SPEED = 620      # player paddle px/s (same at every level)


class BreakoutGame(Game):
    name = "Breakout"
    tagline = "Smash the rainbow bricks"
    color = (255, 205, 70)
    howto = "Move the mouse or ←/→ / A/D — Space launches; don't drop the ball"

    def reset(self):
        self.level = 1
        self.lives = 3
        self.paddle_x = self.width / 2 - PADDLE_W / 2
        self.ball = pygame.Vector2(self.width / 2, self.height - 60)
        self.vel = pygame.Vector2()
        self.on_paddle = True
        self.speed = BALL_SPEED[self.difficulty]
        self.bricks = []
        self._build_bricks()
        self.sparks = Sparks()
        self.message = "LEVEL 1 — click or press space to launch"
        self.message_timer = 2.5
        super().reset()

    def _build_bricks(self):
        self.bricks = []
        margin = 60
        cell_w = (self.width - margin * 2) / BRICK_COLS
        top, row_h = 84, 27
        for row in range(BRICK_ROWS):
            col_color = rainbow(row / BRICK_ROWS + 0.02, sat=0.85, val=1.0)
            for col in range(BRICK_COLS):
                x = margin + col * cell_w + 3
                y = top + row * row_h
                self.bricks.append({
                    "rect": pygame.Rect(int(x), int(y), int(cell_w) - 6, 21),
                    "color": col_color,
                })

    # ------------------------------------------------------------------ input
    def handle_event(self, event):
        if event.type == pygame.MOUSEMOTION:
            self.paddle_x = max(0, min(self.width - PADDLE_W,
                                  event.pos[0] - PADDLE_W / 2))
        if event.type == pygame.KEYDOWN and event.key in (
                pygame.K_SPACE, pygame.K_UP, pygame.K_RETURN):
            self._launch()

    def _launch(self):
        if self.on_paddle and not self.over:
            angle = random.uniform(-0.5, 0.5) - math.pi / 2
            self.vel = pygame.Vector2(math.cos(angle), math.sin(angle)) * self.speed
            self.on_paddle = False

    # ------------------------------------------------------------------ logic
    def update(self, dt):
        if self.over:
            return
        self.time += dt
        self.sparks.update(dt)
        if self.message_timer > 0:
            self.message_timer -= dt

        keys = pygame.key.get_pressed()
        move = 0
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            move -= 1
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            move += 1
        self.paddle_x = max(0, min(self.width - PADDLE_W,
                                   self.paddle_x + move * PADDLE_SPEED * dt))

        if self.on_paddle:
            self.ball.x = self.paddle_x + PADDLE_W / 2
            self.ball.y = self.height - 40 - BALL_R - 2
            return

        # Substeps keep fast balls from tunnelling through bricks.
        steps = max(1, int(self.vel.length() * dt / 6))
        for _ in range(steps):
            sdt = dt / steps
            self.ball += self.vel * sdt
            if self._walls():
                break
            if self._bricks():
                break
            if self._paddle():
                break
            if self.ball.y - BALL_R > self.height:
                self._lose_ball()
                break

        if not self.bricks and not self.over:
            self.level += 1
            self.score += 100
            self.speed = min(MAX_SPEED[self.difficulty],
                             self.speed * LEVEL_GROWTH[self.difficulty])
            self._build_bricks()
            self.lives = min(3, self.lives + 1)
            self.on_paddle = True
            self.vel = pygame.Vector2()
            self.message = f"LEVEL {self.level}!  +100 bonus, one life back"
            self.message_timer = 2.2

    def _walls(self):
        if self.ball.x < BALL_R:
            self.ball.x = BALL_R
            self.vel.x = abs(self.vel.x)
        elif self.ball.x > self.width - BALL_R:
            self.ball.x = self.width - BALL_R
            self.vel.x = -abs(self.vel.x)
        if self.ball.y < BALL_R:
            self.ball.y = BALL_R
            self.vel.y = abs(self.vel.y)
        return False

    def _paddle(self):
        pad = pygame.Rect(int(self.paddle_x), self.height - 40, PADDLE_W, PADDLE_H)
        if (self.vel.y > 0 and pad.collidepoint(self.ball.x, self.ball.y)
                or pad.clipline(self.ball.x, self.ball.y - 12,
                                self.ball.x, self.ball.y)):
            offset = (self.ball.x - (pad.centerx)) / (PADDLE_W / 2)
            offset = max(-1.0, min(1.0, offset))
            angle = offset * 1.05 - math.pi / 2
            self.vel = pygame.Vector2(math.cos(angle), math.sin(angle)) * self.speed
            self.ball.y = pad.top - BALL_R - 1
            return True
        return False

    def _bricks(self):
        for brick in self.bricks:
            rect = brick["rect"]
            if not rect.clipline(self.ball.x - self.vel.x / 60,
                                 self.ball.y - self.vel.y / 60,
                                 self.ball.x, self.ball.y) and \
                    not rect.collidepoint(self.ball.x, self.ball.y):
                continue
            # Reflect on the axis of least penetration.
            cx = max(rect.left, min(self.ball.x, rect.right))
            cy = max(rect.top, min(self.ball.y, rect.bottom))
            dx = self.ball.x - cx
            dy = self.ball.y - cy
            if abs(dx) > abs(dy):
                self.vel.x = -self.vel.x
                self.ball.x += math.copysign(2, dx)
            else:
                self.vel.y = -self.vel.y
                self.ball.y += math.copysign(2, dy)
            self.bricks.remove(brick)
            self.score += 10
            self.sparks.burst(rect.centerx, rect.centery, brick["color"],
                              count=10, speed=200, life=0.4)
            return True
        return False

    def _lose_ball(self):
        self.lives -= 1
        self.vel = pygame.Vector2()
        if self.lives <= 0:
            self.over = True
            self.status = "Out of lives!"
        else:
            self.on_paddle = True
            self.message = f"{self.lives} live{'s' if self.lives > 1 else ''} left"
            self.message_timer = 1.6

    # ------------------------------------------------------------------ demo
    def demo_update(self, dt):
        """Bot: predict where the ball crosses the paddle line (reflecting
        off side walls) and slide under it; launch whenever it's served."""
        if self.over:
            return
        if self.on_paddle:
            self._launch()
            return
        pad_y = self.height - 40
        if self.vel.y > 0:                       # ball falling: intercept it
            t = (pad_y - self.ball.y) / self.vel.y
            px = (self.ball.x + self.vel.x * t - BALL_R) % (2 * (self.width - 2 * BALL_R))
            span = self.width - 2 * BALL_R
            if px > span:
                px = 2 * span - px
            # Alternate a small offset so returns aren't perfectly vertical.
            target = px + BALL_R + (22 if int(self.time * 2) % 2 else -22)
        else:
            target = self.width / 2
        center = self.paddle_x + PADDLE_W / 2
        diff = target - center
        step = max(-PADDLE_SPEED * dt, min(PADDLE_SPEED * dt, diff))
        self.paddle_x = max(0, min(self.width - PADDLE_W,
                                   self.paddle_x + step))

    # ------------------------------------------------------------------ render
    def draw(self, screen):
        screen.blit(vertical_gradient(self.width, self.height,
                                      (24, 14, 48), (44, 22, 66)), (0, 0))

        for brick in self.bricks:
            r = brick["rect"]
            pygame.draw.rect(screen, tuple(max(0, c - 90) for c in brick["color"]),
                             r.move(0, 3), border_radius=5)
            pygame.draw.rect(screen, brick["color"], r, border_radius=5)
            highlight = pygame.Rect(r.x + 3, r.y + 3, r.w - 6, 5)
            pygame.draw.rect(screen, tuple(min(255, c + 70) for c in brick["color"]),
                             highlight, border_radius=3)

        # Paddle with glow.
        pad = pygame.Rect(int(self.paddle_x), self.height - 40, PADDLE_W, PADDLE_H)
        glow = pygame.Surface((PADDLE_W + 18, PADDLE_H + 18), pygame.SRCALPHA)
        pygame.draw.rect(glow, (255, 205, 70, 60), glow.get_rect(), border_radius=14)
        screen.blit(glow, (pad.x - 9, pad.y - 9))
        pygame.draw.rect(screen, (255, 215, 100), pad, border_radius=8)

        # Ball.
        pygame.draw.circle(screen, (255, 255, 255),
                           (int(self.ball.x), int(self.ball.y)), BALL_R)
        self.sparks.draw(screen)

        # HUD.
        draw_text(screen, f"SCORE {self.score}", 28, (255, 255, 255),
                  (100, 26), bold=True)
        draw_text(screen, f"LEVEL {self.level}", 24, (200, 180, 255),
                  (self.width / 2, 26))
        for i in range(3):
            col = (255, 90, 110) if i < self.lives else (70, 60, 90)
            pygame.draw.circle(screen, col, (self.width - 40 - i * 30, 26), 10)
        if self.message_timer > 0 and not self.over:
            draw_text(screen, self.message, 30, (255, 235, 160),
                      (self.width / 2, self.height / 2 + 60))
        self.draw_speed_badge(screen)

    def badge_center(self):
        # Sits between the LEVEL text and the top brick row.
        return (self.width / 2, 58)

    @staticmethod
    def icon(surf, cx, cy, r):
        cols = [(255, 90, 110), (255, 205, 70), (120, 255, 130)]
        for row in range(2):
            for col in range(3):
                pygame.draw.rect(surf, cols[(row + col) % 3],
                                 (cx - r + col * ((2 * r) // 3),
                                  cy - r + row * 8, (2 * r) // 3 - 3, 6),
                                 border_radius=2)
        pygame.draw.rect(surf, (255, 215, 100),
                         (cx - r // 2, cy + r - 6, r, 5), border_radius=2)