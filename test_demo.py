"""Headless demo-mode test: every game auto-plays with its built-in bot
for a stretch of frames, checking the bots run cleanly and each game
carries a how-to line for the demo banner.

Usage:  python test_demo.py
"""
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from arcade.base import draw_demo_banner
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

WIDTH, HEIGHT = 960, 600
GAMES = [SnakeGame, PongGame, BreakoutGame, FlappyGame, WhackAMoleGame,
         SpaceInvadersGame, Game2048, SimonGame, DodgeRainGame, StackTowerGame,
         F1RacerGame, BlackjackGame, HigherLowerGame, CrazyEightsGame]
DT = 1 / 60
DEMO_SECONDS = 45               # simulated demo time per game


def test_game(cls):
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    game = cls(WIDTH, HEIGHT, "Mid")
    assert game.howto, f"{cls.name} is missing its how-to line"
    game.demo = True
    frames = 0
    limit = int(DEMO_SECONDS / DT)
    while frames < limit and not game.over:
        t = frames * DT
        game.demo_update(DT)          # bot acts first, then physics runs
        game.update(DT)
        draw_demo_banner(screen, game, t)
        game.draw(screen)
        frames += 1
    note = ", ended early" if game.over else ""
    print(f"  {cls.name}: demo OK ({frames / 60:.0f}s simulated, "
          f"score={game.score}{note})")


def main():
    pygame.init()
    print("Running demo-mode tests...")
    for cls in GAMES:
        test_game(cls)
    pygame.quit()
    print("All demo tests passed.")


if __name__ == "__main__":
    main()