"""Simon Says — repeat the growing neon light sequence."""
import math
import random

import pygame

from ..base import Game, Sparks, draw_text, get_font, vertical_gradient

PAD_COLORS = [(255, 90, 110), (120, 255, 130), (255, 205, 70), (90, 180, 255)]
PAD_KEYS = [pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4]
PAD_SIZE, PAD_GAP = 160, 18

# How long each pad flashes and the pause between flashes.
FLASH = {"Beginner": 0.55, "Mid": 0.40, "Expert": 0.28}
GAP = {"Beginner": 0.28, "Mid": 0.18, "Expert": 0.10}
READY_PAUSE = 0.85                  # breather between rounds (all levels)


class SimonGame(Game):
    name = "Simon Says"
    tagline = "Repeat the light sequence"
    color = (190, 130, 255)
    howto = "Watch the flashes, then repeat them with keys 1–4 or clicks"

    def reset(self):
        super().reset()
        self.seq = [random.randrange(4)]
        self.round = 1
        self.phase = "ready"            # ready -> show -> input
        self.timer = READY_PAUSE
        self.show_idx = -1              # pad currently flashing (-1 = gap)
        self.input_pos = 0
        self.lit = -1                   # pad being lit right now
        self.sparks = Sparks()
        bx = (self.width - (2 * PAD_SIZE + PAD_GAP)) // 2
        self.pads = []
        for i in range(4):
            x = bx + (i % 2) * (PAD_SIZE + PAD_GAP)
            y = 190 + (i // 2) * (PAD_SIZE + PAD_GAP)
            self.pads.append(pygame.Rect(x, y, PAD_SIZE, PAD_SIZE))

    # ------------------------------------------------------------- input
    def handle_event(self, event):
        if self.over or self.phase != "input":
            return
        pad = -1
        if event.type == pygame.KEYDOWN:
            for i, key in enumerate(PAD_KEYS):
                if event.key == key:
                    pad = i
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, rect in enumerate(self.pads):
                if rect.collidepoint(event.pos):
                    pad = i
        if pad >= 0:
            self._press(pad)

    def _press(self, pad):
        if pad == self.seq[self.input_pos]:
            self.lit = pad
            self.timer = 0.18                       # brief confirm flash
            self.sparks.burst(*self.pads[pad].center, PAD_COLORS[pad], count=10)
            self.input_pos += 1
            if self.input_pos >= len(self.seq):     # round complete!
                self.score += 10 * self.round
                self.round += 1
                self.seq.append(random.randrange(4))
                self.phase = "ready"
                self.timer = READY_PAUSE
                self.input_pos = 0
        else:
            self.over = True
            self.status = f"You broke the chain in round {self.round}!"
            self.sparks.burst(*self.pads[pad].center, (255, 90, 90),
                              count=26, speed=340)

    # ------------------------------------------------------------------ demo
    def demo_update(self, dt):
        """Bot: it just memorised the sequence — replay it with a short,
        human-ish pause between presses."""
        if self.over or self.phase != "input":
            return
        react = getattr(self, "_react", 0.0) - dt
        if react > 0:
            self._react = react
            return
        pad = self.seq[self.input_pos]
        self._react = random.uniform(0.16, 0.34)
        self.handle_event(pygame.event.Event(pygame.KEYDOWN, key=PAD_KEYS[pad]))

    # ------------------------------------------------------------- update
    def update(self, dt):
        if self.over:
            return
        self.time += dt
        self.sparks.update(dt)
        self.timer -= dt
        if self.phase == "ready":
            self.lit = -1
            if self.timer <= 0:
                self.phase = "show"
                self.show_idx = -1              # next update lights pad #0
                self.timer = 0.0
        elif self.phase == "show":
            if self.timer <= 0:
                if self.lit >= 0:               # a flash just ended -> gap
                    self.lit = -1
                    self.timer = GAP[self.difficulty]
                else:                           # gap ended -> light the next pad
                    self.show_idx += 1
                    if self.show_idx >= len(self.seq):
                        self.phase = "input"    # your turn!
                        self.input_pos = 0
                    else:
                        self.lit = self.seq[self.show_idx]
                        self.timer = FLASH[self.difficulty]
        elif self.phase == "input":
            if self.lit >= 0 and self.timer <= 0:
                self.lit = -1                       # confirm flash expired

    # ------------------------------------------------------------- render
    def draw(self, screen):
        screen.blit(vertical_gradient(self.width, self.height,
                                      (16, 12, 42), (28, 18, 58)), (0, 0))
        for i, rect in enumerate(self.pads):
            lit = (self.lit == i)
            base = PAD_COLORS[i]
            if lit:
                col = tuple(min(255, int(c * 1.25)) for c in base)
            else:
                col = tuple(int(c * 0.32) for c in base)
            pygame.draw.rect(screen, col, rect, border_radius=22)
            edge = base if lit else tuple(int(c * 0.5) for c in base)
            pygame.draw.rect(screen, edge, rect, width=3, border_radius=22)
            if lit:                                 # halo
                halo = pygame.Surface((rect.width + 40, rect.height + 40),
                                      pygame.SRCALPHA)
                pygame.draw.rect(halo, tuple(base) + (90,),
                                 halo.get_rect(), width=18, border_radius=30)
                screen.blit(halo, (rect.x - 20, rect.y - 20),
                             special_flags=pygame.BLEND_ADD)
            label = get_font(30, bold=True).render(str(i + 1), True,
                                                   (255, 255, 255) if lit
                                                   else (190, 190, 220))
            screen.blit(label, label.get_rect(center=rect.center))

        self.sparks.draw(screen)
        draw_text(screen, f"SCORE {self.score}", 28, (255, 255, 255),
                  (110, 24), bold=True)
        phase_text = {"ready": "get ready…", "show": "watch the lights",
                      "input": "your turn!"}.get(self.phase, "")
        pulse = 0.6 + 0.4 * math.sin(self.time * 6)
        col = (int(190 * pulse) + 40, int(130 * pulse) + 40, 255)
        draw_text(screen, f"ROUND {self.round} — {phase_text}", 24, col,
                  (self.width // 2, 66))
        # Sequence progress dots during input.
        if self.phase == "input":
            n = len(self.seq)
            dots_y = 560
            x0 = self.width // 2 - (n - 1) * 9
            for k in range(n):
                c = (140, 255, 170) if k < self.input_pos else (90, 85, 140)
                pygame.draw.circle(screen, c, (x0 + k * 18, dots_y), 5)
        self.draw_speed_badge(screen)

    def badge_center(self):
        return (self.width - 90, 24)

    @staticmethod
    def icon(surf, cx, cy, r):
        s = max(5, r - 3)
        for i, col in enumerate(PAD_COLORS):
            x = cx - s + (i % 2) * (s + 2)
            y = cy - s + (i // 2) * (s + 2)
            pygame.draw.rect(surf, col if i == 1 else tuple(int(c * 0.45) for c in col),
                             (x, y, s, s), border_radius=2)