"""Higher or Lower — call the next card's rank and build a streak."""
import random

import pygame

from ..base import Game, Sparks, draw_text, get_font, vertical_gradient
from ..cards import CARD_H, CARD_W, draw_card, draw_suit, new_deck, rank_label

LIVES = 3                          # wrong guesses (and timeouts) you get
REVEAL_TIME = 0.85                 # pause showing the revealed card
THINK_TIME = {"Beginner": 25.0, "Mid": 15.0, "Expert": 9.0}

BIG_W, BIG_H = CARD_W * 2, CARD_H * 2


class HigherLowerGame(Game):
    name = "Higher or Lower"
    tagline = "Guess the next card rank"
    color = (90, 220, 255)
    howto = "↑ higher · ↓ lower — equal ranks push; three lives"

    def reset(self):
        super().reset()
        self.deck = new_deck()
        self.current = self._draw()
        self.reveal = None          # card shown during the reveal pause
        self.outcome = None         # win / lose / push / timeout
        self.streak = 0
        self.best_streak = 0
        self.lives = LIVES
        self.phase = "guess"        # guess -> reveal -> guess ...
        self.timer = THINK_TIME[self.difficulty]
        self.message = ""
        self.sparks = Sparks()

    def _draw(self):
        """Pop the next card, reshuffling a worn deck."""
        if not self.deck:
            self.deck = new_deck()
        return self.deck.pop()

    # ------------------------------------------------------------- input
    def _buttons(self):
        out = []
        if self.phase == "guess":
            bw, bh, gap = 210, 54, 36
            x0 = self.width // 2 - bw - gap // 2
            out.append(("HIGHER  ↑", pygame.Rect(x0, 492, bw, bh), True))
            out.append(("LOWER  ↓", pygame.Rect(x0 + bw + gap, 492, bw, bh),
                        True))
        return out

    def handle_event(self, event):
        if self.over or self.phase != "guess":
            return
        higher = None
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_UP, pygame.K_w):
                higher = True
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                higher = False
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for label, rect, _ in self._buttons():
                if rect.collidepoint(event.pos):
                    higher = label.startswith("HIGHER")
        if higher is not None:
            self._guess(higher)

    def _guess(self, higher):
        """Lock in a call; the verdict lands when the reveal pause ends."""
        nxt = self._draw()
        self.reveal = nxt
        self.outcome = "push" if nxt[0] == self.current[0] else (
            "win" if (nxt[0] > self.current[0]) == higher else "lose")
        self.phase = "reveal"
        self.timer = REVEAL_TIME

    def _timeout(self):
        self.outcome = "timeout"
        self.reveal = None
        self.phase = "reveal"
        self.timer = REVEAL_TIME

    def _apply(self):
        """Apply the pending outcome once the reveal pause is over."""
        out, self.outcome = self.outcome, None
        if out == "win":
            self.streak += 1
            self.best_streak = max(self.best_streak, self.streak)
            gain = 10 * self.streak
            self.score += gain
            self.current = self.reveal
            self.message = f"+{gain} — streak ×{self.streak}"
            self.sparks.burst(self.width // 2, 250, (140, 255, 170),
                              count=18, speed=300)
        elif out == "push":
            self.current = self.reveal
            self.message = "Same rank — push, guess again"
        else:                                    # lose or timeout
            self.lives -= 1
            self.streak = 0
            self.message = ("Time's up!" if out == "timeout"
                            else f"{rank_label(self.reveal[0])} — wrong call!")
            if out != "timeout":
                self.current = self.reveal
            if self.lives <= 0:
                self.over = True
                self.status = (f"Out of lives after a best streak of "
                               f"{self.best_streak} — scored {self.score}.")
        self.reveal = None
        self.phase = "guess"
        self.timer = THINK_TIME[self.difficulty]

    # ------------------------------------------------------------------ demo
    def demo_update(self, dt):
        """Bot: calls the side with more ranks still unseen above/below
        the current card — low cards say higher, high cards say lower."""
        if self.over or self.phase != "guess":
            return
        react = getattr(self, "_react", 0.0) - dt
        if react > 0:
            self._react = react
            return
        self._react = random.uniform(0.5, 1.4)
        r = self.current[0]
        key = pygame.K_UP if r <= 7 else pygame.K_DOWN
        self.handle_event(pygame.event.Event(pygame.KEYDOWN, key=key))

    # ------------------------------------------------------------- update
    def update(self, dt):
        if self.over:
            return
        self.time += dt
        self.sparks.update(dt)
        self.timer -= dt
        if self.timer > 0:
            return
        if self.phase == "reveal":
            self._apply()
        else:
            self._timeout()

    # ------------------------------------------------------------- render
    def draw(self, screen):
        screen.blit(vertical_gradient(self.width, self.height,
                                      (18, 16, 48), (32, 22, 66)), (0, 0))

        draw_text(screen, f"SCORE {self.score}", 26, (255, 255, 255),
                  (110, 26), bold=True)
        streak_col = (255, 170, 80) if self.streak else (150, 150, 190)
        draw_text(screen, f"STREAK ×{self.streak}", 20, streak_col, (110, 56))

        # Lives as little hearts.
        for i in range(LIVES):
            x = self.width // 2 - 34 + i * 34
            col = (236, 62, 96) if i < self.lives else (70, 60, 90)
            draw_suit(screen, "H", (x, 30), 12, col)

        # Countdown — pulses red inside the last five seconds.
        if self.phase == "guess":
            t = max(0.0, self.timer)
            if t <= 5:
                on = int(self.time * 4) % 2 == 0
                col = (255, 90, 110) if on else (255, 170, 180)
            else:
                col = (170, 220, 255)
            draw_text(screen, f"{t:.0f}s", 30, col, (self.width // 2, 66),
                      bold=True)

        # The card(s): one while guessing, two during the reveal.
        if self.phase == "reveal" and self.reveal is not None:
            self._big_card(screen, self.current, self.width // 2 - 110, 250)
            self._big_card(screen, self.reveal, self.width // 2 + 110, 250)
            verdict = {"win": "CORRECT!", "lose": "WRONG!",
                       "push": "PUSH", "timeout": "TIME'S UP!"}[self.outcome]
            vcol = {"win": (140, 255, 170), "lose": (255, 110, 120),
                    "push": (255, 205, 70), "timeout": (255, 110, 120)}[self.outcome]
            draw_text(screen, verdict, 30, vcol, (self.width // 2, 408),
                      bold=True)
        else:
            self._big_card(screen, self.current, self.width // 2, 250)

        if self.message and self.phase == "guess":
            draw_text(screen, self.message, 20, (190, 200, 235),
                      (self.width // 2, 408))

        # Deck pile with the remaining-card count.
        for k in range(3):
            draw_card(screen, pygame.Rect(self.width - 150 + k * 3,
                                          190 + k * 3, CARD_W, CARD_H),
                      face_down=True)
        draw_text(screen, f"DECK {len(self.deck)}", 18, (170, 180, 220),
                  (self.width - 114, 320))

        for label, rect, _ in self._buttons():
            pygame.draw.rect(screen, (40, 60, 110), rect, border_radius=14)
            pygame.draw.rect(screen, (90, 220, 255), rect, width=2,
                             border_radius=14)
            img = get_font(22, bold=True).render(label, True, (220, 240, 255))
            screen.blit(img, img.get_rect(center=rect.center))

        draw_text(screen, "↑ / W higher   ·   ↓ / S lower   ·   equal rank pushes",
                  16, (150, 160, 200), (self.width // 2, 574))
        self.sparks.draw(screen)
        self.draw_speed_badge(screen)

    def _big_card(self, screen, card, cx, cy):
        rect = pygame.Rect(0, 0, BIG_W, BIG_H)
        rect.center = (cx, cy)
        draw_card(screen, rect, card)

    @staticmethod
    def icon(surf, cx, cy, r):
        """A mini card flanked by up/down arrows."""
        w, h = max(8, int(r * 1.1)), max(12, int(r * 1.6))
        card = pygame.Rect(cx - w // 2, cy - h // 2, w, h)
        pygame.draw.rect(surf, (244, 244, 252), card, border_radius=3)
        pygame.draw.rect(surf, (90, 220, 255), card, width=1, border_radius=3)
        a = max(4, r // 3)
        up = [(cx + w // 2 + a + 2, cy - h // 2),
              (cx + w // 2 + 2, cy - h // 2 + a * 2),
              (cx + w // 2 + a * 2 + 2, cy - h // 2)]
        down = [(cx - w // 2 - a - 2, cy + h // 2),
                (cx - w // 2 - 2, cy + h // 2 - a * 2),
                (cx - w // 2 - a * 2 - 2, cy + h // 2)]
        pygame.draw.polygon(surf, (140, 255, 170), up)
        pygame.draw.polygon(surf, (255, 110, 120), down)