"""Animated main menu: neon orb trails, rainbow title, game cards and a
Beginner / Mid / Expert speed selector.

Keyboard (arrows/WASD + Enter) and mouse are both supported.
``handle_event`` returns:
  * (Game subclass, difficulty) -> launch that game at that speed level
  * (Game subclass, difficulty, True) -> same, but as a self-playing demo
  * False                       -> keep running the menu
  * None                        -> quit the app
"""
import math
import random

import pygame

from .base import draw_text, get_font, rainbow
from .difficulty import COLORS, DEFAULT, LEVELS
from .scores import best_for

CARD_W, CARD_H = 300, 62         # three columns of compact cards
COLS = 3
GAP_X, GAP_Y = 12, 6
SLOT = CARD_H + GAP_Y            # vertical distance between card rows
START_Y = 160
DIFF_Y = 138                     # vertical center of the speed selector row


class Menu:
    def __init__(self, width, height, games):
        self.width = width
        self.height = height
        self.games = games
        self.index = 0
        self.difficulty = DEFAULT
        self.time = 0.0

        # Persistent surface that orbs paint trails onto; faded each frame.
        self.trail = pygame.Surface((width, height))
        self.trail.fill((10, 8, 28))
        fade = pygame.Surface((width, height))
        fade.fill((10, 8, 28))
        fade.set_alpha(26)
        self.fade = fade

        palette = [(255, 90, 130), (90, 220, 255), (255, 205, 70),
                   (140, 255, 130), (190, 130, 255), (255, 150, 70)]
        self.orbs = []
        for i in range(26):
            self.orbs.append({
                "x": random.uniform(0, width), "y": random.uniform(0, height),
                "vx": random.uniform(-46, 46), "vy": random.uniform(-46, 46),
                "r": random.uniform(2.5, 6),
                "color": palette[i % len(palette)],
                "phase": random.uniform(0, math.tau),
            })

    # ------------------------------------------------------------------ layout
    def card_rect(self, i):
        """Grid slot for card *i*: fills left-to-right, top-to-bottom."""
        col, row = i % COLS, i // COLS
        grid_w = COLS * CARD_W + (COLS - 1) * GAP_X
        x = (self.width - grid_w) // 2 + col * (CARD_W + GAP_X)
        y = START_Y + row * SLOT
        return pygame.Rect(x, y, CARD_W, CARD_H)

    def speed_layout(self):
        """Return (label_rect, [(level, pill_rect), ...]) for the speed row."""
        pill_font = get_font(22, bold=True)
        label_font = get_font(20, bold=True)
        label_w = label_font.size("SPEED")[0]
        pad = 18
        pills = [(lvl, pill_font.size(lvl)[0] + pad * 2) for lvl in LEVELS]
        spacing = 14
        total = label_w + 22 + sum(w for _, w in pills) + spacing * (len(pills) - 1)
        x = (self.width - total) // 2
        label_rect = pygame.Rect(x, DIFF_Y - 14, label_w, 28)
        x += label_w + 22
        out = []
        for lvl, w in pills:
            out.append((lvl, pygame.Rect(x, DIFF_Y - 17, w, 34)))
            x += w + spacing
        return label_rect, out

    # ------------------------------------------------------------------ input
    def _cycle_difficulty(self, step):
        i = LEVELS.index(self.difficulty)
        self.difficulty = LEVELS[(i + step) % len(LEVELS)]

    def handle_event(self, event):
        if event.type == pygame.QUIT:
            return None
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_UP, pygame.K_w):
                self.index = (self.index - 1) % len(self.games)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self.index = (self.index + 1) % len(self.games)
            elif event.key in (pygame.K_LEFT, pygame.K_a):
                self._cycle_difficulty(-1)
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                self._cycle_difficulty(+1)
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                return (self.games[self.index], self.difficulty)
            elif event.key == pygame.K_t:
                # Launch the highlighted game as a self-playing demo.
                return (self.games[self.index], self.difficulty, True)
            elif event.key in (pygame.K_q, pygame.K_ESCAPE):
                return None
        if event.type == pygame.MOUSEMOTION:
            for i in range(len(self.games)):
                if self.card_rect(i).collidepoint(event.pos):
                    self.index = i
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for lvl, rect in self.speed_layout()[1]:
                if rect.collidepoint(event.pos):
                    self.difficulty = lvl
                    return False
            for i in range(len(self.games)):
                if self.card_rect(i).collidepoint(event.pos):
                    return (self.games[i], self.difficulty)
        return False

    # ------------------------------------------------------------------ frame
    def update(self, dt):
        self.time += dt
        self.trail.blit(self.fade, (0, 0))
        for o in self.orbs:
            o["x"] += o["vx"] * dt
            o["y"] += o["vy"] * dt
            if o["x"] < -10: o["x"] = self.width + 10
            if o["x"] > self.width + 10: o["x"] = -10
            if o["y"] < -10: o["y"] = self.height + 10
            if o["y"] > self.height + 10: o["y"] = -10
            pulse = 1.0 + 0.35 * math.sin(self.time * 3 + o["phase"])
            r = max(1, int(o["r"] * pulse))
            halo = tuple(min(255, int(c * 0.28)) for c in o["color"])
            pygame.draw.circle(self.trail, halo, (int(o["x"]), int(o["y"])), r * 3)
            pygame.draw.circle(self.trail, o["color"], (int(o["x"]), int(o["y"])), r)

    def _draw_speed_row(self, screen):
        label_rect, pills = self.speed_layout()
        draw_text(screen, "SPEED", 20, (170, 170, 210), label_rect.center,
                  bold=True)
        for lvl, rect in pills:
            col = COLORS[lvl]
            selected = lvl == self.difficulty
            pill = pygame.Surface(rect.size, pygame.SRCALPHA)
            if selected:
                pygame.draw.rect(pill, tuple(col) + (60,), pill.get_rect(),
                                 border_radius=17)
                pulse = 2 + int(1.5 + 1.5 * math.sin(self.time * 5))
                pygame.draw.rect(pill, tuple(col) + (255,), pill.get_rect(),
                                 width=pulse, border_radius=17)
            else:
                pygame.draw.rect(pill, (34, 30, 74, 220), pill.get_rect(),
                                 border_radius=17)
                pygame.draw.rect(pill, (110, 110, 150, 255), pill.get_rect(),
                                 width=2, border_radius=17)
            screen.blit(pill, rect.topleft)
            text_col = (12, 10, 30) if selected else (200, 200, 230)
            img = get_font(22, bold=True).render(lvl, True, text_col)
            screen.blit(img, img.get_rect(center=rect.center))

    def draw(self, screen):
        screen.blit(self.trail, (0, 0))

        # Rainbow title with a soft glow.
        title_col = rainbow(self.time * 0.12)
        glow = get_font(64, bold=True).render("NEON ARCADE", True, title_col)
        for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
            screen.blit(glow, glow.get_rect(
                center=(self.width // 2 + dx, 54 + dy)))
        screen.blit(glow, glow.get_rect(center=(self.width // 2, 54)))
        draw_text(screen, "fourteen colorful games in one screen", 24,
                  (200, 200, 235), (self.width // 2, 100))

        # Beginner / Mid / Expert speed selector.
        self._draw_speed_row(screen)

        # Game cards.
        for i, game_cls in enumerate(self.games):
            rect = self.card_rect(i)
            selected = i == self.index
            panel = pygame.Surface((CARD_W, CARD_H), pygame.SRCALPHA)
            fill = (34, 30, 74, 235) if selected else (22, 19, 52, 215)
            pygame.draw.rect(panel, fill, panel.get_rect(), border_radius=16)
            if selected:
                pulse = 2 + int(1.5 + 1.5 * math.sin(self.time * 5))
                pygame.draw.rect(panel, game_cls.color, panel.get_rect(),
                                 width=pulse, border_radius=16)
            screen.blit(panel, rect.topleft)

            # Icon badge on the left.
            badge = rect.move(27, rect.height // 2)
            pygame.draw.circle(screen, (12, 10, 30), badge.center, 17)
            pygame.draw.circle(screen, game_cls.color, badge.center, 17, 2)
            game_cls.icon(screen, badge.center[0], badge.center[1], 12)

            # Name + tagline.
            text_x = rect.x + 48
            font_name = get_font(21, bold=True)
            img = font_name.render(game_cls.name, True,
                                   (255, 255, 255) if selected else (210, 210, 238))
            screen.blit(img, (text_x, rect.y + 6))
            tag = get_font(12).render(game_cls.tagline, True, (150, 150, 190))
            screen.blit(tag, (text_x, rect.y + 36))

            # Best score on the right.
            best = best_for(game_cls.name)
            label = f"BEST {best}" if best else "no record yet"
            col = (255, 215, 90) if best else (120, 120, 160)
            bimg = get_font(14, bold=True).render(label, True, col)
            screen.blit(bimg, bimg.get_rect(midright=(rect.right - 12, rect.centery)))

        draw_text(screen, "↑↓ choose   ·   ←→ speed   ·   Enter play   ·   T demo   ·   Q quits",
                  20, (170, 170, 210), (self.width // 2, self.height - 20))