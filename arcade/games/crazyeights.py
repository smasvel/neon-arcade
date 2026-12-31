"""Crazy Eights — shed your hand before the AI does; 8s are wild."""
import random

import pygame

from ..base import Game, Sparks, draw_text, get_font, vertical_gradient
from ..cards import (CARD_H, CARD_W, draw_card, draw_suit, new_deck,
                     rank_label)

AI_STEP = {"Beginner": 1.6, "Mid": 1.1, "Expert": 0.7}   # seconds per AI play
AI_SMART = {"Beginner": 0.35, "Mid": 0.65, "Expert": 0.9}  # chance of best card


class CrazyEightsGame(Game):
    name = "Crazy Eights"
    tagline = "Match suit or rank, 8s are wild"
    color = (255, 120, 200)
    howto = "Match suit or rank · 8s are wild · P draws when stuck"

    def reset(self):
        super().reset()
        self.deck = new_deck()
        random.shuffle(self.deck)
        self.hand, self.ai_hand = [], []
        for _ in range(5):
            self.hand.append(self.deck.pop())
            self.ai_hand.append(self.deck.pop())
        self.pile = [self.deck.pop()]          # first discard starts the pile
        while self.pile[-1][0] == 8:           # an opening 8 is awkward; redeal
            self.deck.insert(0, self.pile.pop())
            random.shuffle(self.deck)
            self.pile = [self.deck.pop()]
        self.suit = self.pile[-1][1]           # active suit (8s can change it)
        self.phase = "player"                  # player -> ai -> player ...
        self.timer = AI_STEP[self.difficulty]
        self.message = ""
        self.cursor = 0                        # selected card in the hand
        self.passes = 0                        # consecutive passes by the player
        self.suit_boxes = []                   # click targets during suit pick
        self.sparks = Sparks()

    # ------------------------------------------------------------- rules
    @property
    def top(self):
        return self.pile[-1]

    def _can_play(self, card):
        return card[0] == 8 or card[1] == self.suit or card[0] == self.top[0]

    def _draw_up(self, hand):
        """Draw until a playable card is found (or the deck runs dry)."""
        while self.deck and not any(self._can_play(c) for c in hand):
            hand.append(self.deck.pop())

    def _play(self, hand, i, chosen_suit=None):
        """Play card *i* from *hand*; returns the played card."""
        card = hand.pop(i)
        self.pile.append(card)
        if card[0] == 8:
            self.suit = chosen_suit or self._best_suit(hand)
        else:
            self.suit = card[1]
        return card

    @staticmethod
    def _best_suit(hand):
        """Most common suit in *hand* (a decent 8-discard heuristic)."""
        counts = {s: 0 for s in "SHDC"}
        for _, s in hand:
            counts[s] += 1
        return max(counts, key=lambda s: (counts[s], "SHDC".index(s)))

    def _playable(self):
        return [i for i, c in enumerate(self.hand) if self._can_play(c)]

    # ------------------------------------------------------------- input
    def handle_event(self, event):
        if self.over:
            return
        if self.phase == "choose":
            if event.type == pygame.KEYDOWN and event.key in (
                    pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4):
                idx = event.key - pygame.K_1
                self.choose_suit("SHDC"[idx])
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for suit, box in self.suit_boxes:
                    if box.collidepoint(event.pos):
                        self.choose_suit(suit)
            return
        if self.phase != "player":
            return
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_LEFT, pygame.K_a):
                self.cursor = max(0, getattr(self, "cursor", 0) - 1)
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                self.cursor = min(len(self.hand) - 1,
                                  getattr(self, "cursor", 0) + 1)
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self._try_play_cursor()
            elif event.key == pygame.K_p:
                self._pass()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, rect in enumerate(self._hand_rects()):
                if rect.collidepoint(event.pos):
                    self.cursor = i
                    self._try_play_cursor()

    def _hand_rects(self):
        """Screen rects for the player's hand (fanned, centred)."""
        n = len(self.hand)
        if not n:
            return []
        step = min(CARD_W + 8, 820 // n)
        x0 = self.width // 2 - step * (n - 1) // 2 - CARD_W // 2
        return [pygame.Rect(x0 + i * step, 470, CARD_W, CARD_H)
                for i in range(n)]

    def _try_play_cursor(self):
        i = getattr(self, "cursor", 0)
        if 0 <= i < len(self.hand) and self._can_play(self.hand[i]):
            card = self.hand[i]
            if card[0] == 8:
                self.phase = "choose"          # wait for a suit pick
                self.message = "Choose a suit for your 8"
                return
            self._commit_play(i)
        elif self.hand:
            self.cursor = max(0, min(getattr(self, "cursor", 0),
                                     len(self.hand) - 1))

    def _commit_play(self, i, chosen_suit=None):
        card = self._play(self.hand, i, chosen_suit)
        self.cursor = min(self.cursor, max(0, len(self.hand) - 1))
        self.passes = 0
        if not self.hand:
            self._win()
            return
        self.phase = "ai"
        self.timer = AI_STEP[self.difficulty]
        self.message = ""
        rects = self._hand_rects()
        spot = rects[min(i, len(rects) - 1)].center if rects \
            else (self.width // 2, 500)
        self.sparks.burst(spot[0], spot[1], (255, 120, 200), count=10,
                          speed=220)

    def _pass(self):
        """Draw a card; after two dry passes in a row the pile flips."""
        if self.deck:
            self.hand.append(self.deck.pop())
            self.cursor = min(getattr(self, "cursor", 0), len(self.hand) - 1)
        self.passes += 1
        if self.passes >= 2 and not self.deck:
            self._flip_pile()
        self.phase = "ai"
        self.timer = AI_STEP[self.difficulty]

    def _flip_pile(self):
        """No one can play and the deck is empty — reverse the discard."""
        top = self.pile.pop()
        self.pile.reverse()
        self.pile.append(top)
        self.suit = self.top[1]
        self.passes = 0
        self.message = "Deck dry — pile flipped!"

    def choose_suit(self, suit):
        if self.phase == "choose":
            self._commit_play(self.cursor, chosen_suit=suit)

    # ------------------------------------------------------------- AI turn
    def _ai_turn(self):
        self._draw_up(self.ai_hand)
        playable = [i for i, c in enumerate(self.ai_hand)
                    if self._can_play(c)]
        if not playable:
            if self.deck:
                self.ai_hand.append(self.deck.pop())
                playable = [i for i, c in enumerate(self.ai_hand)
                            if self._can_play(c)]
            if not playable:
                if not self.deck:
                    self._flip_pile()
                    playable = [i for i, c in enumerate(self.ai_hand)
                                if self._can_play(c)]
                if not playable:
                    return                      # AI passes too
        # Smart AI dumps its highest non-8 card first; a rookie plays any.
        if random.random() < AI_SMART[self.difficulty]:
            eights = [i for i in playable if self.ai_hand[i][0] == 8]
            rest = [i for i in playable if self.ai_hand[i][0] != 8]
            pick = (max(rest, key=lambda i: self.ai_hand[i][0]) if rest
                    else min(eights))
        else:
            pick = random.choice(playable)
        card = self._play(self.ai_hand, pick)
        self.message = f"AI played {rank_label(card[0])}{card[1]}" + \
                       (f", calls {self.suit}" if card[0] == 8 else "")
        if not self.ai_hand:
            self.over = True
            self.status = (f"The AI emptied its hand first — you scored "
                           f"{self.score}.")
            return
        self.phase = "player"
        self.cursor = max(0, min(getattr(self, "cursor", 0),
                                 len(self.hand) - 1))

    def _win(self):
        bonus = 50 + 5 * len(self.deck)
        self.score += bonus
        self.over = True
        self.status = (f"Hand emptied with {len(self.deck)} cards left — "
                       f"+{bonus} bonus, {self.score} total.")
        self.sparks.burst(self.width // 2, 300, (255, 205, 70), count=40,
                          speed=380)

    # ------------------------------------------------------------------ demo
    def demo_update(self, dt):
        """Bot: dumps its highest playable card (saving 8s for later),
        calls its strongest suit on a wild eight, draws when stuck."""
        if self.over:
            return
        if self.phase == "choose":
            suit = self._best_suit(self.hand)
            key = pygame.K_1 + "SHDC".index(suit)
            self.handle_event(pygame.event.Event(pygame.KEYDOWN, key=key))
            return
        if self.phase != "player":
            return
        react = getattr(self, "_react", 0.0) - dt
        if react > 0:
            self._react = react
            return
        self._react = random.uniform(0.3, 0.6)
        playable = self._playable()
        if playable:
            rest = [i for i in playable if self.hand[i][0] != 8]
            pick = (max(rest, key=lambda i: self.hand[i][0]) if rest
                    else playable[0])
            self.cursor = pick
            self.handle_event(pygame.event.Event(pygame.KEYDOWN,
                                                 key=pygame.K_RETURN))
        else:
            self.handle_event(pygame.event.Event(pygame.KEYDOWN,
                                                 key=pygame.K_p))

    # ------------------------------------------------------------- update
    def update(self, dt):
        if self.over:
            return
        self.time += dt
        self.sparks.update(dt)
        if self.phase == "ai":
            self.timer -= dt
            if self.timer <= 0:
                self._ai_turn()

    # ------------------------------------------------------------- render
    def draw(self, screen):
        screen.blit(vertical_gradient(self.width, self.height,
                                      (40, 16, 44), (22, 10, 30)), (0, 0))

        draw_text(screen, f"SCORE {self.score}", 26, (255, 255, 255),
                  (110, 26), bold=True)
        draw_text(screen, f"SUIT {self.suit}   DECK {len(self.deck)}", 18,
                  (230, 190, 220), (self.width - 130, 56))
        draw_text(screen, f"AI HAND  {len(self.ai_hand)}", 18, (230, 190, 220),
                  (110, 56))

        # AI's face-down fan.
        n = len(self.ai_hand)
        step = min(CARD_W + 8, 500 // max(1, n))
        x0 = self.width // 2 - step * (n - 1) // 2 - CARD_W // 2
        for i in range(n):
            draw_card(screen, pygame.Rect(x0 + i * step, 96, CARD_W, CARD_H),
                      face_down=True)

        # Discard pile + active suit badge.
        pile_rect = pygame.Rect(0, 0, CARD_W, CARD_H)
        pile_rect.center = (self.width // 2, 280)
        draw_card(screen, pile_rect, self.top)
        badge = pygame.Rect(pile_rect.right - 26, pile_rect.y - 14, 40, 40)
        pygame.draw.circle(screen, (20, 12, 26), badge.center, 20)
        draw_suit(screen, self.suit, badge.center, 13,
                  (236, 62, 96) if self.suit in "HD" else (150, 160, 255))

        if self.message:
            draw_text(screen, self.message, 20, (255, 220, 240),
                      (self.width // 2, 372))
        elif self.phase == "player":
            hint = ("Pick a card — playable ones glow" if self._playable()
                    else "Nothing playable — press P to draw")
            draw_text(screen, hint, 18, (200, 170, 200),
                      (self.width // 2, 372))

        # Player's hand with a playable glow + cursor frame.
        for i, rect in enumerate(self._hand_rects()):
            card = self.hand[i]
            ok = self._can_play(card)
            draw_card(screen, rect, card)
            if ok:
                pygame.draw.rect(screen, (140, 255, 170), rect, width=2,
                                 border_radius=9)
            if i == getattr(self, "cursor", 0) and self.phase == "player":
                glow = rect.inflate(8, 8)
                pygame.draw.rect(screen, (255, 205, 70), glow, width=3,
                                 border_radius=12)

        # Suit-choose overlay.
        if self.phase == "choose":
            overlay = pygame.Surface((self.width, self.height),
                                     pygame.SRCALPHA)
            overlay.fill((10, 6, 18, 200))
            screen.blit(overlay, (0, 0))
            draw_text(screen, "CHOOSE YOUR SUIT", 28, (255, 205, 70),
                      (self.width // 2, 220), bold=True)
            self.suit_boxes = []
            for k, s in enumerate("SHDC"):
                cx = self.width // 2 - 135 + k * 90
                box = pygame.Rect(cx - 32, 260, 64, 64)
                col = (236, 62, 96) if s in "HD" else (150, 160, 255)
                pygame.draw.rect(screen, (30, 20, 40), box, border_radius=12)
                pygame.draw.rect(screen, col, box, width=2, border_radius=12)
                draw_suit(screen, s, box.center, 20, col)
                self.suit_boxes.append((s, box))
            draw_text(screen, "keys 1-4 or click", 16, (200, 170, 200),
                      (self.width // 2, 356))

        draw_text(screen, "←→ pick · Enter play · P draw", 16,
                  (190, 160, 190), (self.width // 2, 574))
        self.sparks.draw(screen)
        self.draw_speed_badge(screen)

    @staticmethod
    def icon(surf, cx, cy, r):
        """A fanned pair of cards with an 8."""
        w, h = max(8, int(r * 1.1)), max(12, int(r * 1.6))
        for dx, ang in ((-w // 3, -12), (w // 3, 12)):
            face = pygame.Surface((w, h), pygame.SRCALPHA)
            pygame.draw.rect(face, (244, 244, 252, 255), face.get_rect(),
                             border_radius=3)
            pygame.draw.rect(face, (255, 120, 200, 255), face.get_rect(),
                             width=1, border_radius=3)
            img = get_font(max(8, int(h * 0.4)), bold=True).render(
                "8", True, (255, 120, 200))
            face.blit(img, img.get_rect(center=(w // 2, h // 2)))
            rot = pygame.transform.rotate(face, ang)
            surf.blit(rot, (cx - rot.get_width() // 2 + dx,
                            cy - rot.get_height() // 2))