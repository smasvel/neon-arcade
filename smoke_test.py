"""Headless smoke test: runs the menu and every game for a few hundred
frames with randomized input, checking nothing crashes.

Usage:  python smoke_test.py
"""
import os
import random

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from arcade.games.breakout import BreakoutGame
from arcade.games.blackjack import BlackjackGame
from arcade.games.crazyeights import CrazyEightsGame
from arcade.games.dodgerain import DodgeRainGame
from arcade.games.flappy import FlappyGame
from arcade.games.f1racer import F1RacerGame
from arcade.games.game2048 import Game2048
from arcade.games.higherlower import HigherLowerGame
from arcade.games.pong import PongGame
from arcade.games.simon import SimonGame
from arcade.games.snake import SnakeGame
from arcade.games.spaceinvaders import SpaceInvadersGame
from arcade.games.stacktower import StackTowerGame
from arcade.games.whackamole import WhackAMoleGame
from arcade.menu import Menu

WIDTH, HEIGHT = 960, 600
GAMES = [SnakeGame, PongGame, BreakoutGame, FlappyGame, WhackAMoleGame,
         SpaceInvadersGame, Game2048, SimonGame, DodgeRainGame, StackTowerGame,
         F1RacerGame, BlackjackGame, HigherLowerGame, CrazyEightsGame]
DT = 1 / 60


def random_event():
    r = random.random()
    if r < 0.35:
        key = random.choice([pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT,
                             pygame.K_RIGHT, pygame.K_w, pygame.K_a,
                             pygame.K_s, pygame.K_d, pygame.K_SPACE,
                             pygame.K_RETURN, pygame.K_p,
                             pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4])
        return pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode="")
    if r < 0.7:
        return pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(
            random.randint(0, WIDTH), random.randint(0, HEIGHT)))
    if r < 0.9:
        return pygame.event.Event(pygame.MOUSEMOTION, pos=(
            random.randint(0, WIDTH), random.randint(0, HEIGHT)), rel=(0, 0))
    return None


def test_menu():
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    menu = Menu(WIDTH, HEIGHT, GAMES)
    for frame in range(120):
        ev = random_event()
        if ev is not None:
            result = menu.handle_event(ev)
            if result is None or result is not False:
                # Simulated launch/quit — just keep testing the menu.
                pass
        menu.update(DT)
        menu.draw(screen)
    print("  menu OK")


def test_game(cls):
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    game = cls(WIDTH, HEIGHT)
    frames = 0
    while frames < 900 and not game.over:
        for _ in range(random.randint(0, 2)):
            ev = random_event()
            if ev is not None:
                game.handle_event(ev)
        game.update(DT)
        game.draw(screen)
        frames += 1
    # Keep drawing a bit after game over too (exercises the over path).
    final_score = game.score
    for _ in range(30):
        game.update(DT)
        game.draw(screen)
    # reset() must produce a fresh playable round.
    game.reset()
    for _ in range(60):
        game.update(DT)
        game.draw(screen)
    print(f"  {cls.name}: OK ({frames} frames played, "
          f"final score={final_score})")


def main():
    pygame.init()
    random.seed(42)
    print("Running smoke tests...")
    test_menu()
    for cls in GAMES:
        test_game(cls)
    pygame.quit()
    print("All smoke tests passed.")


if __name__ == "__main__":
    main()