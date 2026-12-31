"""Space Invaders — defend the neon strip from a descending fleet."""
import math
import random

import pygame

from ..base import Game, Sparks, draw_text, get_font, vertical_gradient

COLS, ROWS = 8, 4            # invader grid size
IW, IH = 36, 24              # invader size in px
GAP = 12
STEP = 18                    # px the formation slides per tick
DROP = 22                    # px it falls when it touches an edge
SHIP_Y = 556

# Formation step time (smaller = faster), gap between enemy shots, enemy
# bullet speed and how many shots may be in the air at once.
STEP_INTERVAL = {"Beginner": 0.55, "Mid": 0.40, "Expert": 0.28}
FIRE_INTERVAL = {"Beginner": 1.7, "Mid": 1.15, "Expert": 0.75}
BULLET_SPEED = {"Beginner": 250, "Mid": 330, "Expert": 430}
MAX_BULLETS = {"Beginner": 1, "Mid": 2, "Expert": 3}

PLAYER_SPEED = 380           # identical at every level — skill, not speed
PLAYER_BULLET = 540
COOLDOWN = 0.32
LIVES = 3
ROW_COLORS = [(255, 90, 130), (255, 205, 70), (140, 255, 130), (90, 220, 255)]


class SpaceInvadersGame(Game):
    name = "Space Invaders"
    tagline = "Blast the descending fleet"
    color = (90, 220, 255)
    howto = "←/→ / A/D move, Space fires — clear waves before the fleet lands"

    def reset(self):
        super().reset()
        self.wave = 1
        self.lives = LIVES
        self.ship_x = self.width / 2
        self.cooldown = 0.0
        self.invuln = 0.0
        self.bullet = None                    # player shot: y or None
        self.enemy_bullets = []               # [{"x", "y"}, ...]
        self.sparks = Sparks()
        self.stars = [(random.uniform(0, self.width),
                       random.uniform(0, self.height),
                       random.uniform(0.6, 2.2)) for _ in range(70)]
        self._build_wave()

    def _build_wave(self):
        w = COLS * IW + (COLS - 1) * GAP
        x0 = (self.width - w) / 2
        self.invaders = [{"x": x0 + col * (IW + GAP),
                          "y": 84 + row * (IH + 10), "row": row, "alive": True}
                         for row in range(ROWS) for col in range(COLS)]
        self.dir = 1
        self.step_t = 0.0
        self.fire_t = random.uniform(0.5, 1.2)

    # ------------------------------------------------------------ tuning
    def _step_interval(self):
        """Formation speeds up as the fleet thins; waves tighten it further."""
        alive = sum(1 for i in self.invaders if i["alive"])
        base = STEP_INTERVAL[self.difficulty] * (0.92 ** (self.wave - 1))
        return max(0.10, base * (0.30 + 0.70 * alive / len(self.invaders)))

    def _fire_interval(self):
        return FIRE_INTERVAL[self.difficulty] * (0.93 ** (self.wave - 1))

    # ------------------------------------------------------------- input
    def handle_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE:
            self._shoot()

    def _shoot(self):
        if self.over or self.bullet is not None or self.cooldown > 0:
            return
        self.bullet = SHIP_Y - 14
        self.cooldown = COOLDOWN

    # ------------------------------------------------------------------ demo
    def demo_update(self, dt):
        """Bot: slide under the lowest invader and fire whenever ready;
        sidestep any enemy shot heading for our column."""
        if self.over:
            return
        alive = [i for i in self.invaders if i["alive"]]
        threat = next((b for b in self.enemy_bullets
                       if abs(b["x"] - self.ship_x) < 34
                       and b["y"] > SHIP_Y - 240), None)
        if threat is not None:                       # dodge first
            away = -1 if threat["x"] >= self.ship_x else 1
            self.ship_x += away * PLAYER_SPEED * dt
        elif alive:
            target = min(alive, key=lambda i: (i["y"],
                                               abs(i["x"] + IW / 2
                                                   - self.ship_x)))
            tx = target["x"] + IW / 2
            diff = tx - self.ship_x
            step = max(-PLAYER_SPEED * dt, min(PLAYER_SPEED * dt, diff))
            self.ship_x += step
        self.ship_x = min(self.width - 30, max(30, self.ship_x))
        if self.bullet is None and self.cooldown <= 0:
            self._shoot()

    # ------------------------------------------------------------- logic
    def update(self, dt):
        if self.over:
            return
        self.time += dt
        self.sparks.update(dt)
        self.cooldown = max(0.0, self.cooldown - dt)
        self.invuln = max(0.0, self.invuln - dt)

        keys = pygame.key.get_pressed()
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            self.ship_x -= PLAYER_SPEED * dt
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            self.ship_x += PLAYER_SPEED * dt
        self.ship_x = min(self.width - 30, max(30, self.ship_x))

        # Player shot climbs; it dies on the top edge or on an invader.
        if self.bullet is not None:
            self.bullet -= PLAYER_BULLET * dt
            hit = None
            for inv in self.invaders:
                if (inv["alive"] and self.bullet <= inv["y"] + IH
                        and self.bullet >= inv["y"]
                        and abs(self.ship_x - (inv["x"] + IW / 2)) < IW / 2 + 4):
                    hit = inv
                    break
            if hit is not None:
                hit["alive"] = False
                self.score += 10
                self.sparks.burst(hit["x"] + IW / 2, hit["y"] + IH / 2,
                                  ROW_COLORS[hit["row"]], count=16)
                self.bullet = None
                if not any(i["alive"] for i in self.invaders):
                    self.score += 100 * self.wave
                    self.wave += 1
                    self._build_wave()
            elif self.bullet < -10:
                self.bullet = None

        # The formation slides side to side, dropping at the edges.
        self.step_t += dt
        interval = self._step_interval()
        while self.step_t >= interval and not self.over:
            self.step_t -= interval
            alive = [i for i in self.invaders if i["alive"]]
            if not alive:
                break
            left = min(i["x"] for i in alive)
            right = max(i["x"] + IW for i in alive)
            if (self.dir > 0 and right + STEP > self.width - 10) or \
               (self.dir < 0 and left - STEP < 10):
                self.dir *= -1
                for inv in alive:
                    inv["y"] += DROP
            else:
                for inv in alive:
                    inv["x"] += self.dir * STEP
            if any(inv["y"] + IH >= SHIP_Y - 8 for inv in alive):
                self.over = True
                self.status = "The fleet landed!"
                return

        # Enemy fire: one random invader shoots when the gap expires.
        self.fire_t -= dt
        if self.fire_t <= 0:
            self.fire_t = self._fire_interval() * random.uniform(0.7, 1.3)
            alive = [i for i in self.invaders if i["alive"]]
            if alive and len(self.enemy_bullets) < MAX_BULLETS[self.difficulty]:
                shooter = random.choice(alive)
                self.enemy_bullets.append({"x": shooter["x"] + IW / 2,
                                           "y": shooter["y"] + IH})

        speed = BULLET_SPEED[self.difficulty]
        kept = []
        for b in self.enemy_bullets:
            b["y"] += speed * dt
            ship = pygame.Rect(self.ship_x - 22, SHIP_Y - 9, 44, 18)
            if ship.collidepoint(b["x"], b["y"]) and self.invuln <= 0:
                self.lives -= 1
                self.invuln = 1.5
                self.sparks.burst(self.ship_x, SHIP_Y, (255, 120, 90),
                                  count=26, speed=340)
                if self.lives <= 0:
                    self.over = True
                    self.status = "Your ship was shot down!"
                    return
                continue
            if b["y"] < self.height + 10:
                kept.append(b)
        self.enemy_bullets = kept

    # ------------------------------------------------------------- render
    def draw(self, screen):
        screen.blit(vertical_gradient(self.width, self.height,
                                      (8, 8, 30), (22, 14, 52)), (0, 0))
        for x, y, r in self.stars:                     # twinkling starfield
            tw = 0.5 + 0.5 * math.sin(self.time * 2 + x)
            pygame.draw.circle(screen, (int(120 + 100 * tw),) * 3,
                               (int(x), int(y)), max(1, int(r)))

        for inv in self.invaders:
            if not inv["alive"]:
                continue
            col = ROW_COLORS[inv["row"]]
            rect = pygame.Rect(inv["x"], inv["y"], IW, IH)
            pygame.draw.rect(screen, col, rect, border_radius=6)
            pygame.draw.rect(screen, (12, 10, 30), rect, width=2, border_radius=6)
            wig = int(2 * math.sin(self.time * 6 + inv["x"]))
            for s in (-1, 1):                        # eyes
                pygame.draw.circle(screen, (12, 10, 30),
                                   (int(inv["x"] + IW / 2 + s * 7),
                                    int(inv["y"] + IH / 2 + wig / 2)), 3)

        if self.bullet is not None:
            pygame.draw.rect(screen, (255, 255, 255),
                             (self.ship_x - 2, self.bullet - 10, 4, 12),
                             border_radius=2)
        for b in self.enemy_bullets:
            pygame.draw.rect(screen, (255, 110, 110),
                             (b["x"] - 2, b["y"], 4, 12), border_radius=2)

        # Ship: triangle with an engine glow; blinks while invulnerable.
        if self.invuln <= 0 or int(self.time * 12) % 2 == 0:
            pts = [(self.ship_x, SHIP_Y - 14), (self.ship_x - 22, SHIP_Y + 8),
                   (self.ship_x + 22, SHIP_Y + 8)]
            pygame.draw.polygon(screen, (140, 255, 200), pts)
            pygame.draw.polygon(screen, (255, 255, 255), pts, width=2)
            glow = 4 + int(2 * math.sin(self.time * 20))
            pygame.draw.circle(screen, (255, 205, 70),
                               (int(self.ship_x), SHIP_Y + 10), glow)

        self.sparks.draw(screen)
        draw_text(screen, f"SCORE {self.score}", 28, (255, 255, 255),
                  (110, 24), bold=True)
        draw_text(screen, f"WAVE {self.wave}", 22, (170, 170, 210),
                  (self.width // 2, 24))
        for i in range(self.lives):                   # life pips
            pygame.draw.circle(screen, (255, 90, 130), (30 + i * 26, 56), 8)
            pygame.draw.circle(screen, (255, 200, 210), (30 + i * 26, 56), 8, 2)
        self.draw_speed_badge(screen)

    @staticmethod
    def icon(surf, cx, cy, r):
        rect = pygame.Rect(cx - r, cy - r // 2, r * 2, r)
        pygame.draw.rect(surf, (90, 220, 255), rect, border_radius=4)
        for s in (-1, 1):
            pygame.draw.circle(surf, (12, 10, 30), (cx + s * r // 2, cy), 2)