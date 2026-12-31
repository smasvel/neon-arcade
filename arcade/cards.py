"""Shared playing-card helpers for the card-game trio.

A card is a ``(rank, suit)`` tuple with rank 2-14 (11=J, 12=Q, 13=K,
14=A) and suit one of ``"SHDC"``. The bundled font has no card-suit
glyphs, so suits are drawn as vector shapes — which also suits the neon
art style better than text anyway.
"""
import random

import pygame

from .base import get_font

SUITS = ("S", "H", "D", "C")          # spades, hearts, diamonds, clubs
RED = ("H", "D")
CARD_W, CARD_H = 72, 104              # on-screen card size

_RANK_LABEL = {11: "J", 12: "Q", 13: "K", 14: "A"}


def rank_label(rank):
    """Display text for a rank number."""
    return _RANK_LABEL.get(rank, str(rank))


def suit_color(suit):
    """Neon red-pink for the red suits, deep indigo for the black ones."""
    return (236, 62, 96) if suit in RED else (58, 66, 128)


def new_deck():
    """A fresh shuffled 52-card deck."""
    deck = [(r, s) for r in range(2, 15) for s in SUITS]
    random.shuffle(deck)
    return deck


def draw_suit(surf, suit, center, size, color):
    """Vector-draw one suit glyph centred at *center*."""
    cx, cy = center
    s = size
    if suit == "D":                                        # diamond
        pygame.draw.polygon(surf, color, [
            (cx, cy - s), (cx + s * 0.62, cy), (cx, cy + s), (cx - s * 0.62, cy)])
    elif suit == "H":                                      # heart
        r = int(s * 0.46)
        pygame.draw.circle(surf, color, (int(cx - r * 0.62), int(cy - s * 0.28)), r)
        pygame.draw.circle(surf, color, (int(cx + r * 0.62), int(cy - s * 0.28)), r)
        pygame.draw.polygon(surf, color, [
            (cx - s * 0.88, cy - s * 0.06), (cx + s * 0.88, cy - s * 0.06),
            (cx, cy + s)])
    elif suit == "S":                                      # spade
        r = int(s * 0.46)
        pygame.draw.circle(surf, color, (int(cx - r * 0.62), int(cy + s * 0.16)), r)
        pygame.draw.circle(surf, color, (int(cx + r * 0.62), int(cy + s * 0.16)), r)
        pygame.draw.polygon(surf, color, [
            (cx - s * 0.88, cy + s * 0.38), (cx + s * 0.88, cy + s * 0.38),
            (cx, cy - s)])
        stem = pygame.Rect(0, 0, max(2, int(s * 0.26)), max(3, int(s * 0.6)))
        stem.center = (int(cx), int(cy + s * 0.62))
        pygame.draw.rect(surf, color, stem, border_radius=2)
    else:                                                  # club
        r = int(s * 0.34)
        pygame.draw.circle(surf, color, (int(cx), int(cy - s * 0.42)), r)
        pygame.draw.circle(surf, color, (int(cx - r * 0.95), int(cy + s * 0.16)), r)
        pygame.draw.circle(surf, color, (int(cx + r * 0.95), int(cy + s * 0.16)), r)
        stem = pygame.Rect(0, 0, max(2, int(s * 0.24)), max(3, int(s * 0.8)))
        stem.center = (int(cx), int(cy + s * 0.5))
        pygame.draw.rect(surf, color, stem, border_radius=2)


def draw_card(surf, rect, card=None, face_down=False):
    """Draw one neon playing card into *rect* (a pygame.Rect).

    ``card=None`` with ``face_down=False`` draws a blank face; pass a
    ``(rank, suit)`` tuple for a real card, or ``face_down=True`` for the
    patterned back. All detail scales with the rect, so the same renderer
    serves 72×104 hand cards and oversized reveal cards.
    """
    rect = pygame.Rect(rect)
    w, h = rect.size
    radius = max(4, w // 8)
    if face_down:
        pygame.draw.rect(surf, (28, 24, 62), rect, border_radius=radius)
        pygame.draw.rect(surf, (122, 92, 224), rect, width=max(2, w // 36),
                         border_radius=radius)
        inner = rect.inflate(-w // 4, -h // 6)
        pygame.draw.rect(surf, (70, 56, 140), inner, width=1,
                         border_radius=max(3, radius - 3))
        draw_suit(surf, "S", rect.center, min(w, h) * 0.16, (122, 92, 224))
        return

    col = suit_color(card[1]) if card else (120, 120, 160)
    pygame.draw.rect(surf, (244, 244, 252), rect, border_radius=radius)
    pygame.draw.rect(surf, col, rect, width=max(2, w // 36),
                     border_radius=radius)

    if not card:
        return
    rank, suit = card
    pad = max(4, int(w * 0.1))
    fs = max(12, int(h * 0.21))
    font = get_font(fs, bold=True)
    label = rank_label(rank)
    img = font.render(label, True, col)
    back = pygame.transform.rotate(img, 180)
    small = max(3, int(h * 0.07))
    gap = max(2, int(h * 0.05))

    # Top-left corner: rank over a small suit glyph.
    surf.blit(img, (rect.x + pad, rect.y + pad // 2))
    draw_suit(surf, suit,
              (rect.x + pad + img.get_width() // 2,
               rect.y + pad // 2 + img.get_height() + gap + small), small, col)
    # Big centre glyph.
    draw_suit(surf, suit, (rect.centerx, rect.centery + h // 16),
              min(w, h) * 0.21, col)
    # Mirrored corner, bottom-right.
    surf.blit(back, (rect.right - pad - back.get_width(),
                     rect.bottom - pad // 2 - back.get_height()))
    draw_suit(surf, suit,
              (rect.right - pad - back.get_width() // 2,
               rect.bottom - pad // 2 - back.get_height() - gap - small),
              small, col)