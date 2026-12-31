"""Neon Arcade — fourteen colorful mini-games in one pygame window.

Run with:  python main.py
Controls:  see each game's card in the menu; Esc returns to the menu,
           P pauses during a game.
"""
import sys

import pygame

from arcade.base import draw_demo_banner, draw_text
from arcade.difficulty import COLORS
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
from arcade.scores import best_for, submit

WIDTH, HEIGHT = 960, 600
FPS = 60

GAMES = [SnakeGame, PongGame, BreakoutGame, FlappyGame, WhackAMoleGame,
         SpaceInvadersGame, Game2048, SimonGame, DodgeRainGame, StackTowerGame,
         F1RacerGame, BlackjackGame, HigherLowerGame, CrazyEightsGame]


def make_window_icon():
    """A tiny rainbow 'A' icon so the window doesn't look bare."""
    surf = pygame.Surface((64, 64), pygame.SRCALPHA)
    pygame.draw.rect(surf, (24, 20, 56), surf.get_rect(), border_radius=14)
    from arcade.base import rainbow
    for i in range(64):
        pygame.draw.line(surf, rainbow(i / 64), (i, 58), (i, 62))
    font = pygame.font.Font(None, 52)
    img = font.render("A", True, (255, 255, 255))
    surf.blit(img, img.get_rect(center=(32, 30)))
    return surf


def draw_game_over(screen, game, new_best):
    """Overlay shown after a round ends: score, best, and next-step keys."""
    dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    dim.fill((8, 6, 24, 170))
    screen.blit(dim, (0, 0))

    panel = pygame.Rect(0, 0, 560, 300)
    panel.center = (WIDTH // 2, HEIGHT // 2)
    pygame.draw.rect(screen, (26, 22, 58), panel, border_radius=22)
    pygame.draw.rect(screen, game.color, panel, width=3, border_radius=22)

    draw_text(screen, game.status or "Game over", 40, (255, 255, 255),
              (panel.centerx, panel.centery - 92), bold=True)
    draw_text(screen, f"Score:  {game.score}", 32, (255, 220, 120),
              (panel.centerx, panel.centery - 34))
    best = best_for(game.name)
    if new_best:
        draw_text(screen, "NEW HIGH SCORE!", 28, (120, 255, 150),
                  (panel.centerx, panel.centery + 12), bold=True)
    else:
        draw_text(screen, f"Best:  {best}", 26, (170, 175, 215),
                  (panel.centerx, panel.centery + 12))
    draw_text(screen, f"Speed:  {game.difficulty}", 24,
              COLORS.get(game.difficulty, (200, 200, 230)),
              (panel.centerx, panel.centery + 48), bold=True)
    draw_text(screen, "Enter / R — play again        Esc — back to menu",
              24, (200, 205, 240), (panel.centerx, panel.centery + 92))


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Neon Arcade — 14 colorful games in one screen")
    pygame.display.set_icon(make_window_icon())
    clock = pygame.time.Clock()

    menu = Menu(WIDTH, HEIGHT, GAMES)
    state = "menu"          # menu | playing | over
    game = None
    paused = False
    new_best = False
    over_time = 0.0
    demo_t = 0.0            # seconds the current demo has been running

    running = True
    while running:
        dt = min(clock.tick(FPS) / 1000.0, 1 / 20)
        events = pygame.event.get()
        for event in events:
            if event.type == pygame.QUIT:
                running = False

        # ---------------------------------------------------------- menu
        if state == "menu":
            menu.update(dt)
            for event in events:
                result = menu.handle_event(event)
                if result is None:
                    running = False
                elif result is not False:
                    game_cls, difficulty = result[0], result[1]
                    game = game_cls(WIDTH, HEIGHT, difficulty)
                    game.demo = len(result) > 2 and result[2]
                    demo_t = 0.0
                    state = "playing"
                    paused = False
            if state == "menu":
                menu.draw(screen)

        # -------------------------------------------------------- playing
        elif state == "playing":
            for event in events:
                if event.type == pygame.KEYDOWN and event.key == pygame.K_p:
                    paused = not paused
                elif event.type == pygame.KEYDOWN and event.key == pygame.K_t:
                    # Toggle the auto-play demo bot on / off mid-round.
                    game.demo = not game.demo
                    demo_t = 0.0
                    if not game.demo and hasattr(game, "sim_input"):
                        game.sim_input = None    # hand control back to keys
                elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    state = "menu"
                    break
                elif not paused:
                    game.handle_event(event)
            if state == "playing":
                if not paused:
                    if game.demo:
                        game.demo_update(dt)
                    game.update(dt)
                game.draw(screen)
                if game.demo:
                    draw_demo_banner(screen, game, demo_t)
                    demo_t += dt
                if paused:
                    dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
                    dim.fill((8, 6, 24, 150))
                    screen.blit(dim, (0, 0))
                    draw_text(screen, "PAUSED", 56, (255, 255, 255),
                              (WIDTH // 2, HEIGHT // 2 - 20), bold=True)
                    draw_text(screen, "press P to resume", 26, (190, 195, 230),
                              (WIDTH // 2, HEIGHT // 2 + 34))
                    draw_text(screen, f"speed: {game.difficulty}", 22,
                              COLORS.get(game.difficulty, (200, 200, 230)),
                              (WIDTH // 2, HEIGHT // 2 + 70), bold=True)
                if game.over:
                    # Demo rounds never touch the high-score table.
                    new_best = False if game.demo else submit(game.name,
                                                           game.score)
                    state = "over"
                    over_time = 0.0

        # ----------------------------------------------------------- over
        elif state == "over":
            over_time += dt
            game.draw(screen)
            draw_game_over(screen, game, new_best)
            if game.demo and over_time > 3.5:
                state = "menu"          # attract mode: loop back to the menu
            for event in events:
                if event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER,
                                     pygame.K_r):
                        game.reset()
                        state = "playing"
                        paused = False
                    elif event.key in (pygame.K_ESCAPE, pygame.K_m):
                        state = "menu"
                elif (event.type == pygame.MOUSEBUTTONDOWN
                      and event.button == 1 and over_time > 0.8):
                    # Small delay so excited clicking doesn't skip the panel.
                    state = "menu"

        pygame.display.flip()

    pygame.quit()
    sys.exit(0)


if __name__ == "__main__":
    main()