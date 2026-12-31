"""Blackjack — hit 21 before the dealer and survive on your bankroll."""
import random

import pygame

from ..base import Game, Sparks, draw_text, get_font, vertical_gradient
from ..cards import CARD_H, CARD_W, draw_card, draw_suit, new_deck

BET = 10                          # chips wagered on every hand
DEAL_STEP = 0.26                  # pause between dealt cards
DEALER_STEP = 0.5                 # pause between dealer draws

# Per-level tuning: a smaller starting bankroll is harder to survive, and
# Expert dealers hit soft 17 (the classic casino rule that tightens play).
BANKROLL = {"Beginner": 150, "Mid": 100, "Expert": 70}
HIT_SOFT_17 = {"Beginner": False, "Mid": False, "Expert": True}

FELT_TOP, FELT_BOTTOM = (16, 40, 31), (9, 24, 20)
GOLD = (255, 205, 70)


def hand_value(cards):
    """Best total for *cards*; returns ``(total, is_soft)``.

    Aces count as 1 first, then one ace upgrades to 11 whenever that still
    fits under 21 — so A+A reads 12 (soft) and K+Q+A reads 21 (hard).
    """
    total = sum(1 if r == 14 else (10 if r >= 10 else r) for r, _ in cards)
    aces = sum(1 for r, _ in cards if r == 14)
    soft = False
    if aces and total + 10 <= 21:
        total += 10
        soft = True
    return total, soft


class BlackjackGame(Game):
    name = "Blackjack"
    tagline = "Hit 21 before the dealer"
    color = GOLD
    howto = "H hit · S stand · D double — beat the dealer without busting"

    def reset(self):
        super().reset()
        self.deck = new_deck()
        self.bank = BANKROLL[self.difficulty]
        self.player, self.dealer = [], []
        self.phase = "deal"            # deal -> player -> dealer -> result
        self.timer = 0.4               # beat before the first card flies
        self.deal_i = 0                # cards dealt so far in the opener
        self.hidden = True             # dealer's hole card stays down
        self.message = ""
        self.hand_no = 0
        self.sparks = Sparks()
        self._start_hand()

    # ------------------------------------------------------------- hands
    def _start_hand(self):
        self.hand_no += 1
        if len(self.deck) < 15:                    # reshuffle a worn shoe
            self.deck = new_deck()
        self.bank -= BET
        self.player, self.dealer = [], []
        self.hidden = True
        self.phase = "deal"
        self.timer = 0.4
        self.deal_i = 0
        self.message = ""

    def _resolve(self, kind, msg):
        """Settle the hand: kind is win / blackjack / push / lose."""
        self.hidden = False
        self.message = msg
        self.phase = "result"
        if kind in ("win", "blackjack"):
            profit = 15 if kind == "blackjack" else BET
            self.bank += BET + profit              # stake back + winnings
            self.score += profit
            self.sparks.burst(self.width // 2, 372, GOLD, count=22, speed=300)
        elif kind == "push":
            self.bank += BET
        if self.bank < BET:                        # can't cover the next bet
            self.over = True
            self.status = (f"Out of chips after {self.hand_no} hands — "
                           f"{self.score} chips won along the way.")

    def _naturals(self):
        pv, _ = hand_value(self.player)
        dv, _ = hand_value(self.dealer)
        if pv == 21 or dv == 21:
            if pv == 21 and dv == 21:
                self._resolve("push", "Both have blackjack — push.")
            elif pv == 21:
                self._resolve("blackjack", "Blackjack! Pays 3 to 2.")
            else:
                self._resolve("lose", "Dealer has blackjack.")
        else:
            self.phase = "player"

    def _hit(self):
        if self.phase != "player":
            return
        self.player.append(self.deck.pop())
        v, _ = hand_value(self.player)
        if v > 21:
            self._resolve("lose", f"Bust with {v}!")
        elif v == 21:
            self._stand()

    def _stand(self):
        if self.phase != "player":
            return
        self.hidden = False
        self.phase = "dealer"
        self.timer = DEALER_STEP * 0.6

    def _double(self):
        if self.phase != "player" or len(self.player) != 2:
            return
        if self.bank < 2 * BET:
            return
        self.bank -= BET
        self.player.append(self.deck.pop())
        v, _ = hand_value(self.player)
        if v > 21:
            self._resolve("lose", f"Bust with {v} after doubling!")
        else:
            self.hidden = False
            self.phase = "dealer"
            self.timer = DEALER_STEP * 0.6

    # ------------------------------------------------------------- input
    def _buttons(self):
        """Clickable action buttons for the current phase."""
        out = []
        if self.phase == "player":
            dbl_ok = len(self.player) == 2 and self.bank >= 2 * BET
            specs = [("HIT", True, self._hit), ("STAND", True, self._stand),
                     ("DOUBLE", dbl_ok, self._double)]
            bw, gap = 132, 20
            x = self.width // 2 - (bw * 3 + gap * 2) // 2
            for label, ok, fn in specs:
                rect = pygame.Rect(x, 502, bw, 44)
                out.append((label, rect, ok, fn))
                x += bw + gap
        elif self.phase == "result" and not self.over:
            rect = pygame.Rect(self.width // 2 - 100, 502, 200, 44)
            out.append(("DEAL NEXT", rect, True, self._start_hand))
        return out

    def handle_event(self, event):
        if self.over:
            return
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_h:
                self._hit()
            elif event.key == pygame.K_s:
                self._stand()
            elif event.key == pygame.K_d:
                self._double()
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER,
                               pygame.K_SPACE) and self.phase == "result":
                self._start_hand()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for _, rect, ok, fn in self._buttons():
                if ok and rect.collidepoint(event.pos):
                    fn()

    # ------------------------------------------------------------------ demo
    def demo_update(self, dt):
        """Bot: tidy basic strategy — double 11s, stand on stiff totals
        against bust-prone dealers, hit everything else up to 17."""
        if self.over:
            return
        if self.phase == "player":
            react = getattr(self, "_react", 0.0) - dt
            if react > 0:
                self._react = react
                return
            self._react = random.uniform(0.35, 0.7)
            pv, soft = hand_value(self.player)
            up = self.dealer[0][0] if self.dealer else 10
            upv = 11 if up == 14 else min(up, 10)   # dealer's up-card value
            if pv == 11 and len(self.player) == 2 and self.bank >= 2 * BET:
                key = pygame.K_d
            elif pv >= 17 or (not soft and 12 <= pv <= 16 and upv <= 6):
                key = pygame.K_s
            else:
                key = pygame.K_h
            self.handle_event(pygame.event.Event(pygame.KEYDOWN, key=key))
        elif self.phase == "result":
            self.handle_event(pygame.event.Event(pygame.KEYDOWN,
                                                 key=pygame.K_SPACE))

    # ------------------------------------------------------------- update
    def update(self, dt):
        if self.over:
            return
        self.time += dt
        self.sparks.update(dt)
        if self.phase == "deal":
            self.timer -= dt
            if self.timer <= 0:
                hand = self.player if self.deal_i % 2 == 0 else self.dealer
                hand.append(self.deck.pop())
                self.deal_i += 1
                self.timer = DEAL_STEP
                if self.deal_i == 4:
                    self._naturals()
        elif self.phase == "dealer":
            self.timer -= dt
            if self.timer <= 0:
                v, soft = hand_value(self.dealer)
                if v < 17 or (HIT_SOFT_17[self.difficulty] and v == 17
                              and soft):
                    self.dealer.append(self.deck.pop())
                    self.timer = DEALER_STEP
                else:
                    pv, _ = hand_value(self.player)
                    if v > 21:
                        self._resolve("win", f"Dealer busts with {v} — you win!")
                    elif pv > v:
                        self._resolve("win", f"{pv} beats {v} — you win!")
                    elif pv < v:
                        self._resolve("lose", f"Dealer's {v} beats your {pv}.")
                    else:
                        self._resolve("push", f"Push at {pv}.")

    # ------------------------------------------------------------- render
    def _hand_row(self, screen, cards, top_y):
        """Draw a hand centred at *top_y*."""
        n = len(cards)
        if not n:
            return
        step = min(CARD_W + 10, 780 // n)
        x0 = self.width // 2 - step * (n - 1) // 2 - CARD_W // 2
        for i, card in enumerate(cards):
            rect = pygame.Rect(x0 + i * step, top_y, CARD_W, CARD_H)
            # The dealer's hole card is the second one dealt.
            face_down = self.hidden and i == 1
            draw_card(screen, rect, card, face_down=face_down)

    def draw(self, screen):
        screen.blit(vertical_gradient(self.width, self.height,
                                      FELT_TOP, FELT_BOTTOM), (0, 0))

        draw_text(screen, f"BANK {self.bank}", 26, GOLD, (120, 26), bold=True)
        draw_text(screen, f"WON {self.score}  ·  HAND {self.hand_no}", 18,
                  (170, 200, 185), (128, 56))

        # Dealer row (hole card hidden until the player stands).
        dv, _ = hand_value(self.dealer) if self.dealer else (0, False)
        label = "DEALER" if self.hidden else f"DEALER  {dv}"
        draw_text(screen, label, 22, (220, 235, 228), (self.width // 2, 88),
                  bold=True)
        self._hand_row(screen, self.dealer, 108)

        # Player row.
        pv, _ = hand_value(self.player) if self.player else (0, False)
        tag = f"YOU  {pv}" + ("  BUST" if pv > 21 else "")
        draw_text(screen, tag, 22, (220, 235, 228), (self.width // 2, 296),
                  bold=True)
        self._hand_row(screen, self.player, 316)

        if self.message:
            draw_text(screen, self.message, 24, (255, 240, 200),
                      (self.width // 2, 462))

        for label, rect, ok, _ in self._buttons():
            col = (58, 120, 92) if ok else (40, 52, 48)
            pygame.draw.rect(screen, col, rect, border_radius=12)
            pygame.draw.rect(screen, GOLD if ok else (90, 100, 96), rect,
                             width=2, border_radius=12)
            img = get_font(20, bold=True).render(label, True,
                                                 (12, 26, 20) if ok
                                                 else (130, 140, 136))
            screen.blit(img, img.get_rect(center=rect.center))

        draw_text(screen, "H hit · S stand · D double (first two cards)", 16,
                  (140, 170, 155), (self.width // 2, 574))
        self.sparks.draw(screen)
        self.draw_speed_badge(screen)

    @staticmethod
    def icon(surf, cx, cy, r):
        """Two fanned mini cards with a heart."""
        w, h = max(6, int(r * 1.3)), max(9, int(r * 1.9))
        for ang in (-16, 16):
            face = pygame.Surface((w, h), pygame.SRCALPHA)
            pygame.draw.rect(face, (244, 244, 252, 255), face.get_rect(),
                             border_radius=3)
            pygame.draw.rect(face, (236, 62, 96, 255), face.get_rect(),
                             width=1, border_radius=3)
            draw_suit(face, "H", (w // 2, h // 2), r * 0.38, (236, 62, 96))
            rot = pygame.transform.rotate(face, ang)
            surf.blit(rot, (cx - rot.get_width() // 2 + (3 if ang > 0 else -3),
                            cy - rot.get_height() // 2))