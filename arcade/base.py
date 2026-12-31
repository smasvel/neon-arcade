"""Shared building blocks: Game base class, fonts, gradients, particles."""
import colorsys
import math
import random

import pygame

from .difficulty import COLORS, DEFAULT, normalize

_font_cache = {}
_gradient_cache = {}


def get_font(size, bold=False):
    """Cached default font (avoids re-creating fonts every frame)."""
    key = (size, bold)
    if key not in _font_cache:
        _font_cache[key] = pygame.font.Font(None, size)
    return _font_cache[key]


def draw_text(surf, text, size, color, center, bold=False, shadow=True):
    """Render text centered at *center*; returns its rect. Optional drop shadow."""
    font = get_font(size, bold)
    rect = font.render(text, True, color).get_rect(center=center)
    if shadow:
        sh = font.render(text, True, (10, 8, 24)).get_rect(
            center=(center[0] + 2, center[1] + 2))
        surf.blit(font.render(text, True, (10, 8, 24)), sh)
    surf.blit(font.render(text, True, color), rect)
    return rect


def vertical_gradient(w, h, top, bottom):
    """Cached surface with a smooth vertical gradient (sky, grass, ...)."""
    key = (w, h, top, bottom)
    if key not in _gradient_cache:
        surf = pygame.Surface((w, h))
        for y in range(h):
            t = y / max(h - 1, 1)
            color = tuple(int(a + (b - a) * t) for a, b in zip(top, bottom))
            pygame.draw.line(surf, color, (0, y), (w, y))
        _gradient_cache[key] = surf
    return _gradient_cache[key]


def draw_demo_banner(surf, game, elapsed):
    """Demo-mode overlay: a how-to-play strip for the first seconds, then a
    small persistent DEMO dot so players know the bot is driving."""
    if elapsed < 8.0 and game.howto:
        bar = pygame.Surface((surf.get_width(), 34), pygame.SRCALPHA)
        fade = max(0.0, min(1.0, (8.0 - elapsed) / 1.5))   # fade out at the end
        bar.fill((10, 8, 30, int(200 * fade)))
        surf.blit(bar, (0, surf.get_height() - 34))
        img = get_font(18).render(f"DEMO · {game.name}: {game.howto}", True,
                                  tuple(int(c * fade + 10 * (1 - fade))
                                        for c in (255, 220, 120)))
        surf.blit(img, img.get_rect(center=(surf.get_width() // 2,
                                            surf.get_height() - 17)))
    dot = pygame.Surface((150, 26), pygame.SRCALPHA)
    pygame.draw.rect(dot, (255, 90, 130, 190), dot.get_rect(), border_radius=13)
    img = get_font(15, bold=True).render("● DEMO  T = take over", True,
                                       (20, 10, 24))
    dot.blit(img, img.get_rect(center=dot.get_rect().center))
    surf.blit(dot, (10, surf.get_height() - 36))


def rainbow(t, sat=0.75, val=1.0):
    """Color cycling through the hue wheel as *t* grows — pure arcade juice."""
    r, g, b = colorsys.hsv_to_rgb(t % 1.0, sat, val)
    return int(r * 255), int(g * 255), int(b * 255)


class Sparks:
    """Tiny particle bursts for eating, bricks breaking, whacks, crashes..."""

    def __init__(self):
        self.particles = []

    def burst(self, x, y, color, count=14, speed=260, life=0.5, gravity=500):
        for _ in range(count):
            angle = random.uniform(0, math.tau)
            spd = random.uniform(speed * 0.3, speed)
            self.particles.append({
                "x": x, "y": y,
                "vx": math.cos(angle) * spd, "vy": math.sin(angle) * spd,
                "life": life * random.uniform(0.6, 1.2), "age": 0.0,
                "color": color, "size": random.uniform(2, 5),
                "gravity": gravity,
            })

    def update(self, dt):
        alive = []
        for p in self.particles:
            p["age"] += dt
            if p["age"] >= p["life"]:
                continue
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
            p["vy"] += p["gravity"] * dt
            alive.append(p)
        self.particles = alive

    def draw(self, surf):
        for p in self.particles:
            t = 1.0 - p["age"] / p["life"]
            r = max(1, int(p["size"] * t))
            pygame.draw.circle(surf, p["color"], (int(p["x"]), int(p["y"])), r)


class Game:
    """Base class every mini-game inherits from.

    Subclasses override :meth:`reset`, :meth:`handle_event`, :meth:`update`
    and :meth:`draw`, set ``self.status`` (end-screen message) and flip
    ``self.over = True`` when the round ends. The main loop shows a generic
    game-over panel with score / best score and handles retry & quit keys.
    """

    name = "Game"
    tagline = ""
    color = (255, 255, 255)
    howto = ""            # one-line "how to play", shown in demo mode

    def __init__(self, width, height, difficulty=DEFAULT):
        self.width = width
        self.height = height
        self.difficulty = normalize(difficulty)
        self.score = 0
        self.over = False
        self.status = ""
        self.time = 0.0
        self.demo = False      # True -> demo_update() auto-plays the round
        self.reset()

    def reset(self):
        self.score = 0
        self.over = False
        self.status = ""
        self.time = 0.0

    def handle_event(self, event):
        """React to a pygame event (key, mouse, quit...)."""

    def demo_update(self, dt):
        """Auto-play hook for demo mode; games override with their bot."""

    def update(self, dt):
        """Advance the game by *dt* seconds."""

    def draw(self, screen):
        """Render the current frame onto *screen*."""

    def badge_center(self):
        """Center point for the speed pill; games override to dodge their HUD."""
        return (self.width - 90, 26)  # top-right corner by default

    def draw_speed_badge(self, screen):
        """Small pill showing which speed level this round uses.

        Games call this from their ``draw`` so players always know whether
        they're on Beginner, Mid or Expert tuning.
        """
        col = COLORS.get(self.difficulty, (200, 200, 230))
        img = get_font(18, bold=True).render(self.difficulty.upper(), True, col)
        w, h = img.get_width() + 24, img.get_height() + 10
        rect = pygame.Rect(0, 0, w, h)
        rect.center = self.badge_center()
        bg = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(bg, (12, 10, 30, 200), bg.get_rect(), border_radius=h // 2)
        pygame.draw.rect(bg, tuple(col) + (160,), bg.get_rect(),
                         width=2, border_radius=h // 2)
        screen.blit(bg, rect.topleft)
        screen.blit(img, img.get_rect(center=rect.center))

    @staticmethod
    def icon(surf, cx, cy, r):
        """Small menu icon; overridden per game."""
        pygame.draw.circle(surf, Game.color, (cx, cy), r)