"""Pong — you vs. the computer, first to 5 points."""
import math
import random

import pygame

from ..base import Game, draw_text, vertical_gradient

PAD_W, PAD_H = 14, 92
BALL_R = 8
WIN_POINTS = 5

# Speed tuning per difficulty. Beginner: gentle serves, lazy AI, low ball
# cap. Expert: hot serves, sharp AI, high ball cap. The player's own paddle
# moves at the same speed either way.
SERVE_SPEED = {"Beginner": 210, "Mid": 300, "Expert": 375}
AI_SPEED = {"Beginner": 160, "Mid": 240, "Expert": 300}
MAX_BALL = {"Beginner": 520, "Mid": 680, "Expert": 780}
AI_RAMP = 22            # extra AI speed per total point played
PLAYER_SPEED = 520      # player paddle px/s (same at every level)


class PongGame(Game):
    name = "Pong"
    tagline = "First to 5 beats the computer"
    color = (90, 220, 255)
    howto = "Move the mouse or use ↑/↓ / W/S — return the ball, first to 5 wins"

    def reset(self):
        self.player_y = self.height / 2 - PAD_H / 2
        self.ai_y = self.height / 2 - PAD_H / 2
        self.p_points = self.a_points = 0
        self.rally = 0
        self.best_rally = 0
        self.serve_dir = random.choice((-1, 1))
        self.freeze = 1.0
        self.ball = pygame.Vector2(self.width / 2, self.height / 2)
        self.vel = pygame.Vector2()
        self.trail = []
        self._serve()               # pre-load the ball; freeze pauses it
        self.ai_timer = 0.0
        self.ai_target = self.height / 2
        super().reset()

    # ------------------------------------------------------------------ input
    def handle_event(self, event):
        if event.type == pygame.MOUSEMOTION:
            self.player_y = max(0, min(self.height - PAD_H,
                                       event.pos[1] - PAD_H / 2))

    def _paddle_rect(self, x, y):
        return pygame.Rect(x, int(y), PAD_W, PAD_H)

    # ------------------------------------------------------------------ logic
    def _serve(self):
        self.ball = pygame.Vector2(self.width / 2, self.height / 2)
        angle = random.uniform(-0.6, 0.6)
        speed = SERVE_SPEED[self.difficulty]
        self.vel = pygame.Vector2(math.cos(angle) * speed * self.serve_dir,
                                  math.sin(angle) * speed)
        self.trail.clear()
        self.rally = 0

    def update(self, dt):
        if self.over:
            return
        self.time += dt

        # Player paddle: keys (mouse handled in handle_event).
        keys = pygame.key.get_pressed()
        move = 0
        if keys[pygame.K_UP] or keys[pygame.K_w]:
            move -= 1
        if keys[pygame.K_DOWN] or keys[pygame.K_s]:
            move += 1
        self.player_y = max(0, min(self.height - PAD_H,
                                   self.player_y + move * PLAYER_SPEED * dt))

        if self.freeze > 0:
            self.freeze -= dt
            return

        # AI paddle: chase the ball when it comes toward us, else drift home.
        self.ai_timer -= dt
        if self.ai_timer <= 0:
            self.ai_timer = 0.12
            if self.vel.x > 0:
                self.ai_target = self.ball.y + random.uniform(-26, 26)
            else:
                self.ai_target = self.height / 2
        ai_speed = AI_SPEED[self.difficulty] + (self.p_points + self.a_points) * AI_RAMP
        center = self.ai_y + PAD_H / 2
        diff = self.ai_target - center
        step = max(-ai_speed * dt, min(ai_speed * dt, diff))
        self.ai_y = max(0, min(self.height - PAD_H, self.ai_y + step))

        # Ball movement with substeps so fast balls can't tunnel.
        steps = max(1, int(self.vel.length() * dt / 8))
        for _ in range(steps):
            sdt = dt / steps
            self.ball += self.vel * sdt
            if self.ball.y < BALL_R:
                self.ball.y = BALL_R
                self.vel.y = abs(self.vel.y)
            elif self.ball.y > self.height - BALL_R:
                self.ball.y = self.height - BALL_R
                self.vel.y = -abs(self.vel.y)
            self._paddle_collide()
            if self.ball.x < -BALL_R * 2:      # ball escaped past the player
                self._point("ai")
                break
            if self.ball.x > self.width + BALL_R * 2:  # ...or past the AI
                self._point("player")
                break
            if self.over:
                return

        self.trail.append((self.ball.x, self.ball.y))
        if len(self.trail) > 12:
            self.trail.pop(0)

    def _paddle_collide(self):
        # Sweep segment from where the ball was a moment ago to now.
        prev = (self.ball.x - self.vel.x / 60, self.ball.y - self.vel.y / 60)
        if self.vel.x < 0:  # moving toward the player's (left) paddle
            pad = self._paddle_rect(26, self.player_y)
            if (pad.collidepoint(self.ball.x, self.ball.y)
                    or pad.clipline(*prev, self.ball.x, self.ball.y)):
                self._bounce(pad, +1)
        elif self.vel.x > 0:  # moving toward the AI's (right) paddle
            pad = self._paddle_rect(self.width - 26 - PAD_W, self.ai_y)
            if (pad.collidepoint(self.ball.x, self.ball.y)
                    or pad.clipline(*prev, self.ball.x, self.ball.y)):
                self._bounce(pad, -1)

    def _bounce(self, pad, direction):
        offset = (self.ball.y - (pad.y + PAD_H / 2)) / (PAD_H / 2)
        offset = max(-1.0, min(1.0, offset))
        speed = min(MAX_BALL[self.difficulty], self.vel.length() * 1.05 + 8)
        angle = offset * 0.9
        self.vel = pygame.Vector2(math.cos(angle) * speed * direction,
                                  math.sin(angle) * speed)
        self.ball.x = pad.right + BALL_R + 1 if direction > 0 else pad.left - BALL_R - 1
        self.rally += 1
        self.best_rally = max(self.best_rally, self.rally)
        if direction > 0:
            self.score += 5  # rally bonus for every clean return

    def _point(self, who):
        if who == "player":
            self.p_points += 1
            self.score += 100
            self.serve_dir = 1  # serve toward the computer next point
        else:
            self.a_points += 1
            self.serve_dir = -1
        if self.p_points >= WIN_POINTS or self.a_points >= WIN_POINTS:
            self.over = True
            self.status = ("You win the match!" if self.p_points > self.a_points
                           else "The computer takes it!")
        else:
            self.freeze = 1.0
            self._serve()

    # ------------------------------------------------------------------ demo
    def demo_update(self, dt):
        """Bot: track the ball's y when it comes toward us, else drift home."""
        if self.over:
            return
        target = self.ball.y if self.vel.x < 0 else self.height / 2
        center = self.player_y + PAD_H / 2
        diff = target - center
        step = max(-PLAYER_SPEED * dt, min(PLAYER_SPEED * dt, diff))
        self.player_y = max(0, min(self.height - PAD_H,
                                   self.player_y + step))

    # ------------------------------------------------------------------ render
    def draw(self, screen):
        screen.blit(vertical_gradient(self.width, self.height,
                                      (12, 16, 40), (20, 26, 58)), (0, 0))
        # Court border + dashed center line.
        pygame.draw.rect(screen, (70, 90, 160), (6, 6, self.width - 12,
                                                 self.height - 12), width=3,
                         border_radius=10)
        for y in range(20, self.height - 20, 34):
            pygame.draw.line(screen, (60, 75, 130), (self.width / 2, y),
                             (self.width / 2, y + 18), 4)

        # Scoreboard.
        draw_text(screen, f"{self.p_points}  :  {self.a_points}", 56,
                  (235, 240, 255), (self.width / 2, 52), bold=True)
        draw_text(screen, "YOU", 22, (90, 220, 255), (self.width / 2 - 90, 92))
        draw_text(screen, "CPU", 22, (255, 120, 140), (self.width / 2 + 90, 92))

        # Ball trail.
        for i, (tx, ty) in enumerate(self.trail):
            t = i / max(1, len(self.trail))
            col = (int(90 + 160 * t), int(220 * t + 30), 255)
            pygame.draw.circle(screen, col, (int(tx), int(ty)),
                               max(2, int(BALL_R * t)))

        # Paddles with glow.
        for x, y, col in ((26, self.player_y, (90, 220, 255)),
                          (self.width - 26 - PAD_W, self.ai_y, (255, 120, 140))):
            glow = pygame.Surface((PAD_W + 16, PAD_H + 16), pygame.SRCALPHA)
            pygame.draw.rect(glow, (*col, 70), glow.get_rect(), border_radius=12)
            screen.blit(glow, (x - 8, int(y) - 8))
            pygame.draw.rect(screen, col, (x, int(y), PAD_W, PAD_H), border_radius=7)

        # Ball.
        pygame.draw.circle(screen, (255, 255, 255),
                           (int(self.ball.x), int(self.ball.y)), BALL_R)

        if self.freeze > 0 and not self.over:
            draw_text(screen, "get ready...", 30, (255, 220, 120),
                      (self.width / 2, self.height / 2 - 60))
        draw_text(screen, f"rally {self.rally}   ·   score {self.score}", 20,
                  (160, 170, 210), (self.width / 2, self.height - 24))
        self.draw_speed_badge(screen)

    @staticmethod
    def icon(surf, cx, cy, r):
        pygame.draw.rect(surf, (90, 220, 255), (cx - r, cy - r + 3, 5, 2 * r - 6),
                         border_radius=2)
        pygame.draw.rect(surf, (255, 120, 140), (cx + r - 5, cy - r + 3, 5, 2 * r - 6),
                         border_radius=2)
        pygame.draw.circle(surf, (255, 255, 255), (cx, cy), 4)