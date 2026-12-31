"""Targeted logic tests: verify each game's core mechanics actually work."""
import os
import random

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

import arcade.games.flappy as flappy_mod
from arcade.games.blackjack import BANKROLL, BET, HIT_SOFT_17, BlackjackGame
from arcade.games.blackjack import hand_value
from arcade.games.breakout import BreakoutGame
from arcade.games.crazyeights import AI_SMART, AI_STEP, CrazyEightsGame
from arcade.games.dodgerain import DodgeRainGame
from arcade.games.flappy import FlappyGame
from arcade.games.game2048 import Game2048, Tile
from arcade.games.higherlower import LIVES, THINK_TIME, HigherLowerGame
from arcade.games.pong import PongGame
from arcade.games.simon import SimonGame, PAD_KEYS
from arcade.games.snake import SnakeGame
from arcade.games.spaceinvaders import SpaceInvadersGame
from arcade.games.stacktower import StackTowerGame
from arcade.games.whackamole import WhackAMoleGame

W, H = 960, 600
DT = 1 / 60
failures = []


def check(name, cond):
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}")
    if not cond:
        failures.append(name)


def key_event(key):
    return pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode="")


def mouse_event(pos, button=1):
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=button, pos=pos)


pygame.init()
screen = pygame.display.set_mode((W, H))
random.seed(7)  # reproducible runs

# ---------------------------------------------------------------- snake
print("Snake:")
g = SnakeGame(W, H)
head = g.snake[0]
g.food = (head[0] + 3, head[1])           # food straight ahead
for _ in range(4):                        # a few steps -> eats it
    g.update(g.interval * 1.2)            # ~one grid step per call
check("snake eats food and grows", g.score == 10 and len(g.snake) == 5)
check("food respawns off the body", g.food not in g.snake)
g.dir = g.pending = (-1, 0)               # now crash into the left wall
g.snake = [(0, 5), (1, 5), (2, 5)]
g._advance()
check("snake dies on wall", g.over)

# ----------------------------------------------------------------- pong
print("Pong:")
g = PongGame(W, H)
g.freeze = 0
g._serve()
g.vel = pygame.Vector2(-500, 120)         # shoot toward the player side
g.ball = pygame.Vector2(200, H / 2)
for _ in range(60 * 60):                  # up to 60 simulated seconds
    g.update(DT)
    if g.over:
        break
check("pong match finishes", g.over)
check("pong winner reaches 5 points", max(g.p_points, g.a_points) >= 5)

g2 = PongGame(W, H)                       # AI must be able to return balls
g2.freeze = 0
g2._serve()
g2.vel = pygame.Vector2(500, 0)
g2.ball = pygame.Vector2(W - 200, H / 2)
g2.ai_y = H / 2 - 46
returned = False
for _ in range(120):
    g2.update(DT)
    if g2.vel.x < 0:
        returned = True
        break
check("AI paddle returns the ball", returned)

g3 = PongGame(W, H)                       # win detection
g3.p_points = 4
g3._point("player")
check("match ends with a win message", g3.over and "win" in g3.status.lower())

# ------------------------------------------------------------- breakout
print("Breakout:")
g = BreakoutGame(W, H)
brick = g.bricks[0]
g.on_paddle = False
g.ball = pygame.Vector2(brick["rect"].centerx, brick["rect"].centery)
g.vel = pygame.Vector2(0, -300)
n_before = len(g.bricks)
g._bricks()
check("brick is destroyed on contact", len(g.bricks) == n_before - 1)
check("brick awards points", g.score == 10)
for _ in range(3):                        # drop three balls -> game over
    g.on_paddle = False
    g.vel = pygame.Vector2(0, 400)
    g.ball = pygame.Vector2(W / 2, H - 5)
    g._lose_ball()
check("breakout ends after 3 lost balls", g.over and g.lives == 0)

# --------------------------------------------------------------- flappy
print("Flappy:")
g = FlappyGame(W, H)
g.handle_event(key_event(pygame.K_SPACE))
check("flap impulse applied", g.vy == flappy_mod.FLAP)

flappy_mod.GRAVITY = 0                    # freeze the bird for pipe tests
g.bird_y, g.vy = 300, 0
g.pipes = [{"x": 400.0, "gap_y": 120, "gap": 320, "scored": False}]
for _ in range(150):                      # ~2.5 s: pipe drifts past the bird
    g.update(DT)
    if g.over:
        break
check("bird survives inside a wide gap", not g.over)
check("passing a pipe scores a point", g.score >= 1)

g2 = FlappyGame(W, H)                     # bird outside the gap -> crash
g2.bird_y, g2.vy = 300, 0
g2.pipes = [{"x": 400.0, "gap_y": 0, "gap": 100, "scored": False}]
for _ in range(150):
    g2.update(DT)
    if g2.over:
        break
check("hitting a pipe ends the round", g2.over and g2.status == "Crashed!")

flappy_mod.GRAVITY = 1500                 # restore for the ground test
g3 = FlappyGame(W, H)
for _ in range(60 * 10):
    g3.update(DT)
    if g3.over:
        break
check("not flapping crashes into the ground", g3.over)

# --------------------------------------------------------- whack-a-mole
print("Whack-a-Mole:")
g = WhackAMoleGame(W, H)
mole = g.moles[4]                         # middle hole
mole.state, mole.t, mole.golden = "up", 0.0, False
g.handle_event(mouse_event((mole.hx, int(mole.head_y))))
check("clicking a mole scores +10", g.score == 10)
check("mole enters hit state", mole.state == "hit")

mole2 = g.moles[0]                        # golden bonus mole
mole2.state, mole2.t, mole2.golden = "up", 0.0, True
g.handle_event(mouse_event((mole2.hx, int(mole2.head_y))))
check("golden mole scores +50", g.score == 60)

g.remaining = 0.01                        # clock runs out
g.update(DT * 2)
check("round ends at time up", g.over and g.status == "Time's up!")

# ------------------------------------------------------- space invaders
print("Space Invaders:")
g = SpaceInvadersGame(W, H)
col0 = [i for i in g.invaders if i["x"] == g.invaders[0]["x"]]
inv = max(col0, key=lambda i: i["y"])      # bottom of column 0 — first in line
g.step_t = -100                            # freeze formation drift for the test
g.ship_x = inv["x"] + 18                   # line the ship up under it
g.handle_event(key_event(pygame.K_SPACE))
for _ in range(120):                      # bullet climbs into the invader
    g.update(DT)
    if not inv["alive"]:
        break
check("player shot destroys an invader (+10)",
      not inv["alive"] and g.score == 10)

g2 = SpaceInvadersGame(W, H)
full_interval = g2._step_interval()
for i in g2.invaders[:16]:                # kill half the fleet
    i["alive"] = False
check("formation speeds up as the fleet thins",
      g2._step_interval() < full_interval)

g3 = SpaceInvadersGame(W, H)              # leave one invader, then snipe it
col0 = [i for i in g3.invaders if i["x"] == g3.invaders[0]["x"]]
keep = max(col0, key=lambda i: i["y"])
for i in g3.invaders:
    i["alive"] = i is keep
g3.step_t = -100                          # freeze formation drift
g3.ship_x = keep["x"] + 18
g3.handle_event(key_event(pygame.K_SPACE))
for _ in range(120):
    g3.update(DT)
    if g3.wave == 2:
        break
check("clearing the fleet awards a wave bonus and rebuilds",
      g3.score == 110 and g3.wave == 2
      and all(i["alive"] for i in g3.invaders))

g4 = SpaceInvadersGame(W, H)
g4.enemy_bullets = [{"x": g4.ship_x, "y": 550}]
g4.update(DT)
check("enemy fire costs a life with brief invulnerability",
      g4.lives == 2 and g4.invuln > 0)
for _ in range(3):                        # drain the remaining lives
    g4.invuln = 0
    g4.enemy_bullets = [{"x": g4.ship_x, "y": 550}]
    g4.update(DT)
check("three hits end the run", g4.over)

# ----------------------------------------------------------------- 2048
print("2048:")
g = Game2048(W, H)
g.tiles = [Tile(2, 2, 0), Tile(2, 2, 1), Tile(4, 2, 2), Tile(4, 2, 3)]
g.handle_event(key_event(pygame.K_LEFT))
row2 = sorted(t.value for t in g.tiles if t.row == 2 and t.col <= 1)
check("pairs merge without cascading ([2,2,4,4] -> [4,8])", row2 == [4, 8])

g2 = Game2048(W, H)
g2.tiles = [Tile(2, 0, 0), Tile(2, 0, 1), Tile(2, 0, 2)]
g2.handle_event(key_event(pygame.K_LEFT))
row0 = sorted(t.value for t in g2.tiles if t.row == 0 and t.col <= 1)
check("triple merges as pair + leftover ([2,2,2] -> [4,2])", row0 == [2, 4])

g3 = Game2048(W, H)
g3.tiles = [Tile(2, 0, 1), Tile(2, 1, 1)]
g3.handle_event(key_event(pygame.K_UP))
check("vertical merge works", any(t.value == 4 and t.row == 0 and t.col == 1
                                  for t in g3.tiles))

g4 = Game2048(W, H)                       # win banner at 2048, play continues
g4.tiles = [Tile(1024, 0, 0), Tile(1024, 0, 1)]
g4.handle_event(key_event(pygame.K_LEFT))
check("reaching 2048 flags the win but not game over",
      g4.won and not g4.over and g4.score >= 2048)

pat = [[2, 4, 2, 4], [4, 2, 4, 2], [2, 4, 2, 4], [4, 2, 4, 2]]
g5 = Game2048(W, H)
g5.tiles = [Tile(pat[r][c], r, c) for r in range(4) for c in range(4)]
g5.handle_event(key_event(pygame.K_LEFT))
check("stuck board ends the game", g5.over and "no moves" in g5.status.lower())

g6 = Game2048(W, H)                       # no-op move on an open board
g6.tiles = [Tile(2, 0, 0), Tile(4, 0, 1), Tile(8, 0, 2), Tile(16, 0, 3)]
n_before = len(g6.tiles)
g6.handle_event(key_event(pygame.K_LEFT))
check("useless move neither spawns nor ends the game",
      len(g6.tiles) == n_before and not g6.over)

# ------------------------------------------------------------ simon says
print("Simon Says:")
g = SimonGame(W, H)
for _ in range(2000):                     # wait for the input phase
    g.update(DT)
    if g.phase == "input":
        break
check("sequence plays then hands over control", g.phase == "input")
g.handle_event(key_event(PAD_KEYS[g.seq[0]]))
check("correct press registers and completes round 1",
      g.round == 2 and g.score == 10 and len(g.seq) == 2)

g2 = SimonGame(W, H)
for _ in range(2000):
    g2.update(DT)
    if g2.phase == "input":
        break
wrong = (g2.seq[0] + 1) % 4
g2.handle_event(key_event(PAD_KEYS[wrong]))
check("wrong press ends the run", g2.over and "broke" in g2.status.lower())

g3 = SimonGame(W, H)                      # mouse clicks work too
for _ in range(2000):
    g3.update(DT)
    if g3.phase == "input":
        break
g3.handle_event(mouse_event(g3.pads[g3.seq[0]].center))
check("clicking a pad works like its key", g3.round == 2)

# ----------------------------------------------------------- dodge rain
print("Dodge Rain:")
g = DodgeRainGame(W, H)
g.drops = [{"x": g.ship_x, "y": 552.0, "vx": 0, "vy": 0}]   # direct hit
g.update(DT)
check("a drop costs a life and grants invulnerability",
      g.lives == 2 and g.invuln > 0)
for _ in range(3):
    g.invuln = 0
    g.drops = [{"x": g.ship_x, "y": 552.0, "vx": 0, "vy": 0}]
    g.update(DT)
check("three soaks end the run", g.over and "soaked" in g.status.lower())

g2 = DodgeRainGame(W, H)                  # a drop that slips past scores
g2.drops = [{"x": 100, "y": 615.0, "vx": 0, "vy": 500}]
g2.update(DT)
check("dodged drops earn points", g2.score == 5 and not g2.drops)

g3 = DodgeRainGame(W, H)
ramp0 = g3.ramp
for _ in range(60 * 30):                  # half a minute of storm
    g3.time += DT
check("the storm ramps up over time", g3.ramp > ramp0)

# ---------------------------------------------------------- stack tower
print("Stack Tower:")
g = StackTowerGame(W, H)
g.mover["x"] = g.stack[0]                 # dead-centre drop
g.handle_event(key_event(pygame.K_SPACE))
check("perfect drop snaps flush and builds a combo",
      g.score == 6 and g.combo == 1 and g.stack[1] == 200 and g.levels == 2)

g.mover["x"] = g.stack[0] + 20            # 20px overhang on the right
g.handle_event(key_event(pygame.K_SPACE))
check("sloppy drop slices the overhang",
      abs(g.stack[1] - 180) < 0.01 and g.combo == 0 and len(g.debris) >= 1)

g.mover["x"] = 900                        # nowhere near the tower
g.handle_event(key_event(pygame.K_SPACE))
check("a total miss crumbles the tower", g.over)

g2 = StackTowerGame(W, H)                 # mover bounces off both edges
xs = []
for _ in range(1200):
    g2.update(DT)
    xs.append(g2.mover["x"])
check("mover sweeps the full width and bounces",
      min(xs) <= 1 and max(xs) >= W - 201 and not g2.over)


# ------------------------------------------------------------- f1 racer
print("F1 Racer:")
import math

import arcade.games.f1racer as f1_mod
from arcade.games.f1racer import F1RacerGame, fmt_time

g = F1RacerGame(W, H, "Mid")
check("f1: circuit closes with evenly spaced checkpoints",
      len(g._track["pts"]) == f1_mod.N_PTS
      and len(g._track["cps"]) == f1_mod.N_PTS // f1_mod.CP_EVERY)

for _ in range(int(f1_mod.COUNT_TIME / DT) + 2):
    g.update(DT)
check("f1: start lights freeze the car, then release it",
      g.countdown <= 0 and math.hypot(*g.vel) < 1)

g.sim_input = {"throttle": 1, "brake": 0, "steer": 0}
h0 = g.heading
for _ in range(120):
    g.update(DT)
sp = math.hypot(*g.vel)
check("f1: throttle accelerates toward the level's top speed",
      200 < sp <= f1_mod.TOP_SPEED["Mid"] * f1_mod.DRS_MULT + 1
      and abs(g.heading - h0) < 1e-9)

g.sim_input = {"throttle": 1, "brake": 0, "steer": 1}
for _ in range(30):
    g.update(DT)
check("f1: steering turns the car", g.heading > h0 + 0.2)

g.sim_input = {"throttle": 0, "brake": 1, "steer": 0}
v_before = math.hypot(*g.vel)
for _ in range(30):
    g.update(DT)
check("f1: braking sheds speed", math.hypot(*g.vel) < v_before - 100)

g.sim_input = {"throttle": 0, "brake": 0, "steer": 0}
g.next_cp = 1
cx, cy = g._track["cps"][1]
g.car_x, g.car_y, g.vel = cx, cy, [0.0, 0.0]
s0 = g.score
g.update(DT)
check("f1: passing a sector checkpoint scores and advances",
      g.score == s0 + 10 and g.next_cp == 2)

g.next_cp = 0                          # all sectors done → the line counts
g.car_x, g.car_y = g._track["cps"][0]
g.race_time, g.lap_start = 30.0, 10.0
g.update(DT)
check("f1: crossing the line completes and times a lap",
      g.laps_done == 1 and abs(g.lap_times[0] - 20.0) < 0.05
      and g.best_lap == g.lap_times[0] and g.score >= s0 + 510)

g.laps_done = f1_mod.LAPS - 1
g.next_cp = 0
g.car_x, g.car_y = g._track["cps"][0]
g.update(DT)
check("f1: three laps finish the race with a bonus",
      g.over and "Race complete" in g.status and g.score >= s0 + 1600)

check("f1: lap-time formatter", fmt_time(None) == "--:--.---"
      and fmt_time(83.5) == "1:23.500")

g2 = F1RacerGame(W, H, "Mid")
while g2.countdown > 0:
    g2.update(DT)
g2.sim_input = {"throttle": 1, "brake": 0, "steer": 0}
g2.car_x, g2.car_y = 100, 100          # deep in the grass
for _ in range(240):
    g2.update(DT)
check("f1: grass caps speed and flags the car off-track",
      g2.off_track and math.hypot(*g2.vel) < f1_mod.TOP_SPEED["Mid"] * 0.5)

g3 = F1RacerGame(W, H, "Expert")
while g3.countdown > 0:
    g3.update(DT)
i_drs = next(i for i, d in enumerate(g3._track["drs"]) if d)
g3.car_x, g3.car_y = g3._track["pts"][i_drs]
g3.track_idx = i_drs
g3.vel = [f1_mod.TOP_SPEED["Expert"] * 0.8, 0.0]
g3.sim_input = {"throttle": 0, "brake": 0, "steer": 0}
g3.update(DT)
check("f1: DRS opens on the home straight at speed", g3.drs)


# ---------------------------------------------------------------- blackjack
print("Blackjack:")
check("bj: hand values incl. soft aces",
      hand_value([(14, "S"), (10, "H")]) == (21, True)
      and hand_value([(14, "S"), (14, "H")]) == (12, True)
      and hand_value([(13, "S"), (12, "H"), (14, "C")]) == (21, False)
      and hand_value([(14, "S"), (14, "H"), (14, "D")]) == (13, True))

g = BlackjackGame(W, H, "Mid")
for _ in range(20):
    g.update(0.3)
    if g.phase != "deal":
        break
check("bj: opener deals two cards each",
      len(g.player) == 2 and len(g.dealer) == 2 and g.phase != "deal")

if g.phase == "player":
    bank_before = g.bank
    g._stand()
    for _ in range(60):
        g.update(0.6)
        if g.phase == "result" or g.over:
            break
    check("bj: standing settles with a legal payout delta",
          g.bank - bank_before in (0, BET, 2 * BET))

g2 = BlackjackGame(W, H, "Beginner")
for _ in range(20):
    g2.update(0.3)
    if g2.phase != "deal":
        break
g2.player = [(10, "S"), (10, "H"), (9, "D")]
g2.phase = "player"
g2._hit()
check("bj: busting loses the stake only",
      g2.phase == "result" and "Bust" in g2.message
      and g2.bank == BANKROLL["Beginner"] - BET)

g3 = BlackjackGame(W, H, "Expert")
for _ in range(20):
    g3.update(0.3)
    if g3.phase != "deal":
        break
g3.player = [(14, "S"), (10, "H")]
g3.dealer = [(9, "D"), (8, "C")]
g3._naturals()
check("bj: natural pays 3 to 2", g3.score == 15
      and g3.bank == BANKROLL["Expert"] + BET + 5)
check("bj: only Expert dealers hit soft 17",
      not HIT_SOFT_17["Beginner"] and not HIT_SOFT_17["Mid"]
      and HIT_SOFT_17["Expert"])
check("bj: bankroll tightens with difficulty",
      BANKROLL["Beginner"] > BANKROLL["Mid"] > BANKROLL["Expert"])


# ---------------------------------------------------------- higher or lower
print("Higher or Lower:")


def _run_reveal(hg):
    for _ in range(10):
        hg.update(0.2)
        if hg.phase == "guess":
            return True
    return False


hg = HigherLowerGame(W, H, "Mid")
check("hl: starts with a full timer and lives",
      hg.timer == THINK_TIME["Mid"] and hg.lives == LIVES)
hg.current = (5, "S")
hg.deck = [(6, "D")]
hg._guess(True)
_run_reveal(hg)
hg.current = (7, "H")
hg.deck = [(8, "C")]
hg._guess(True)
_run_reveal(hg)
check("hl: correct guesses build a streak score of 10+20",
      hg.streak == 2 and hg.score == 30)

hg.current = (13, "H")
hg.deck = [(4, "C")]
hg._guess(True)
_run_reveal(hg)
check("hl: wrong guess costs a life and the streak",
      hg.lives == LIVES - 1 and hg.streak == 0 and not hg.over)

before = (hg.score, hg.lives, hg.streak)
hg.current = (9, "D")
hg.reveal = (9, "C")
hg.outcome = "push"
hg.phase = "reveal"
hg.timer = 0.0
hg.update(0.1)
check("hl: equal rank pushes without cost",
      hg.phase == "guess" and (hg.score, hg.lives, hg.streak) == before)

hg.timer = 0.0
hg.update(0.1)
_run_reveal(hg)
check("hl: timeout costs a life", hg.lives == LIVES - 2)

hg.lives = 1
hg.current = (3, "C")
hg.deck = [(9, "H")]
hg._guess(False)
_run_reveal(hg)
check("hl: last life lost ends the run", hg.over and "streak" in hg.status)

hg2 = HigherLowerGame(W, H, "Beginner")
hg2.deck = []
hg2._draw()
check("hl: exhausted deck reshuffles", len(hg2.deck) == 51)
check("hl: think time tightens with difficulty",
      THINK_TIME["Beginner"] > THINK_TIME["Mid"] > THINK_TIME["Expert"])


# ------------------------------------------------------------- crazy eights
print("Crazy Eights:")
random.seed(7)
ce = CrazyEightsGame(W, H, "Mid")
check("ce: five cards each and a non-eight opener",
      len(ce.hand) == 5 and len(ce.ai_hand) == 5 and ce.pile[0][0] != 8
      and ce.suit == ce.pile[0][1])

ce.pile = [(9, "H")]
ce.suit = "H"
check("ce: rank, suit and wild eights are playable",
      ce._can_play((9, "S")) and ce._can_play((4, "H"))
      and ce._can_play((8, "D")) and not ce._can_play((4, "S")))

ce.hand = [(9, "S"), (2, "D"), (8, "C")]
ce.cursor = 0
ce._try_play_cursor()
check("ce: playing a card passes the turn to the AI",
      ce.phase == "ai" and ce.pile[-1] == (9, "S") and ce.suit == "S")

ce2 = CrazyEightsGame(W, H, "Beginner")
ce2.hand = [(8, "D"), (2, "H")]
ce2.pile = [(5, "S")]
ce2.suit = "S"
ce2.cursor = 0
ce2._try_play_cursor()
ce2.choose_suit("H")
check("ce: an eight opens suit choice, then plays",
      ce2.phase == "ai" and ce2.pile[-1] == (8, "D") and ce2.suit == "H")

ce3 = CrazyEightsGame(W, H, "Expert")
ce3.ai_hand = [(9, "H"), (8, "S")]
ce3.pile = [(9, "D")]
ce3.suit = "D"
ce3.phase = "ai"
ce3.timer = 0.0
for _ in range(5):
    ce3.update(0.1)
check("ce: AI turn resolves back to the player",
      ce3.phase == "player" and not ce3.over)

ce4 = CrazyEightsGame(W, H, "Mid")
ce4.hand = [(9, "H")]
ce4.pile = [(9, "S")]
ce4.suit = "S"
ce4.cursor = 0
ce4._try_play_cursor()
check("ce: emptying your hand wins with a bonus",
      ce4.over and ce4.score > 0 and "emptied" in ce4.status)

ce5 = CrazyEightsGame(W, H, "Mid")
ce5.ai_hand = [(9, "H")]
ce5.pile = [(9, "S")]
ce5.suit = "S"
ce5.phase = "ai"
ce5.timer = 0.0
for _ in range(5):
    ce5.update(0.1)
check("ce: AI emptying its hand ends the run",
      ce5.over and "AI" in ce5.status)
check("ce: AI paces up and sharpens with difficulty",
      AI_STEP["Beginner"] > AI_STEP["Mid"] > AI_STEP["Expert"]
      and AI_SMART["Beginner"] < AI_SMART["Mid"] < AI_SMART["Expert"])


# ---------------------------------------------------- difficulty levels
print("Difficulty:")
from arcade.difficulty import DEFAULT, LEVELS, normalize
from arcade.menu import Menu

check("three speed levels exist", LEVELS == ("Beginner", "Mid", "Expert"))
check("normalize falls back to default",
      normalize("Turbo") == DEFAULT and normalize("expert") == "Expert"
      and normalize("mid") == "Mid")

menu = Menu(W, H, [SnakeGame])
r = menu.handle_event(key_event(pygame.K_RIGHT))
check("right arrow selects Mid", r is False and menu.difficulty == "Mid")
menu.handle_event(key_event(pygame.K_RIGHT))
check("right arrow again selects Expert", menu.difficulty == "Expert")
menu.handle_event(key_event(pygame.K_LEFT))
check("left arrow cycles back to Mid", menu.difficulty == "Mid")
menu.handle_event(key_event(pygame.K_LEFT))
check("left arrow reaches Beginner", menu.difficulty == "Beginner")
launch = menu.handle_event(key_event(pygame.K_RETURN))
check("menu launches (class, difficulty)", launch == (SnakeGame, "Beginner"))

sb, sm, se = (SnakeGame(W, H, lv) for lv in LEVELS)
check("snake: steps slow down as the level drops",
      sb.interval > sm.interval > se.interval)
check("unknown level falls back to default",
      SnakeGame(W, H, "Turbo").difficulty == DEFAULT)

pb, pm, pe = (PongGame(W, H, lv) for lv in LEVELS)
for g in (pb, pm, pe):
    g.freeze = 0
    g._serve()
check("pong: serves speed up with the level",
      pb.vel.length() < pm.vel.length() < pe.vel.length())

bb, bm, be = (BreakoutGame(W, H, lv) for lv in LEVELS)
check("breakout: ball speed rises with the level",
      bb.speed < bm.speed < be.speed)

fb, fm, fe = (FlappyGame(W, H, lv) for lv in LEVELS)
for g in (fb, fm, fe):
    g._spawn_pipe()
check("flappy: pipe gaps tighten with the level",
      fb.pipes[0]["gap"] > fm.pipes[0]["gap"] > fe.pipes[0]["gap"])
check("flappy: world scrolls faster with the level",
      fb.speed < fm.speed < fe.speed)

mb, mm, me = (WhackAMoleGame(W, H, lv) for lv in LEVELS)
for g in (mb, mm, me):
    g.spawn_timer = -1.0     # force one spawn each
    g.update(DT)
check("mole: every level spawns moles",
      all(any(m.state == "rising" for m in g.moles) for g in (mb, mm, me)))
from arcade.games.whackamole import SPAWN_SCALE, UP_SCALE
check("mole: spawn delay and up-time scale with the level",
      SPAWN_SCALE["Beginner"] > SPAWN_SCALE["Mid"] > SPAWN_SCALE["Expert"]
      and UP_SCALE["Beginner"] > UP_SCALE["Mid"] > UP_SCALE["Expert"])

import arcade.games.dodgerain as rain_mod
import arcade.games.game2048 as g2048_mod
import arcade.games.simon as simon_mod
import arcade.games.spaceinvaders as si_mod
import arcade.games.stacktower as stack_mod

si_b, si_m, si_e = (SpaceInvadersGame(W, H, lv) for lv in LEVELS)
check("invaders: fleet steps and fires faster with the level",
      si_mod.STEP_INTERVAL["Beginner"] > si_mod.STEP_INTERVAL["Mid"]
      > si_mod.STEP_INTERVAL["Expert"]
      and si_mod.FIRE_INTERVAL["Beginner"] > si_mod.FIRE_INTERVAL["Mid"]
      > si_mod.FIRE_INTERVAL["Expert"]
      and si_mod.BULLET_SPEED["Beginner"] < si_mod.BULLET_SPEED["Mid"]
      < si_mod.BULLET_SPEED["Expert"]
      and si_mod.MAX_BULLETS["Beginner"] < si_mod.MAX_BULLETS["Mid"]
      < si_mod.MAX_BULLETS["Expert"])

check("2048: fours get likelier and slides speed up with the level",
      g2048_mod.FOUR_CHANCE["Beginner"] < g2048_mod.FOUR_CHANCE["Mid"]
      < g2048_mod.FOUR_CHANCE["Expert"]
      and g2048_mod.ANIM_TIME["Beginner"] > g2048_mod.ANIM_TIME["Mid"]
      > g2048_mod.ANIM_TIME["Expert"])

check("simon: flashes shorten with the level",
      simon_mod.FLASH["Beginner"] > simon_mod.FLASH["Mid"]
      > simon_mod.FLASH["Expert"]
      and simon_mod.GAP["Beginner"] > simon_mod.GAP["Mid"]
      > simon_mod.GAP["Expert"])

check("rain: drops fall faster and thicker with the level",
      rain_mod.DROP_SPEED["Beginner"] < rain_mod.DROP_SPEED["Mid"]
      < rain_mod.DROP_SPEED["Expert"]
      and rain_mod.SPAWN_EVERY["Beginner"] > rain_mod.SPAWN_EVERY["Mid"]
      > rain_mod.SPAWN_EVERY["Expert"])

stack_b, stack_m, stack_e = (StackTowerGame(W, H, lv) for lv in LEVELS)
check("stack: blocks slide faster with the level",
      stack_b.speed < stack_m.speed < stack_e.speed)
check("stack: perfect-drop tolerance tightens with the level",
      stack_mod.PERFECT_TOL["Beginner"] > stack_mod.PERFECT_TOL["Mid"]
      > stack_mod.PERFECT_TOL["Expert"])

check("f1: the car gets faster and grippier with the level",
      f1_mod.TOP_SPEED["Beginner"] < f1_mod.TOP_SPEED["Mid"]
      < f1_mod.TOP_SPEED["Expert"]
      and f1_mod.ACCEL["Beginner"] < f1_mod.ACCEL["Mid"]
      < f1_mod.ACCEL["Expert"]
      and f1_mod.GRIP["Beginner"] < f1_mod.GRIP["Mid"]
      < f1_mod.GRIP["Expert"]
      and f1_mod.TURN_RATE["Beginner"] < f1_mod.TURN_RATE["Mid"]
      < f1_mod.TURN_RATE["Expert"])

# ------------------------------------------------------- app integration
print("App shell:")
import pathlib
import tempfile

import arcade.scores as scores_mod
import main as main_mod

with tempfile.TemporaryDirectory() as td:
    scores_mod.SCORE_FILE = pathlib.Path(td) / "hs.json"
    ok_new = scores_mod.submit("TestGame", 100) is True
    ok_old = scores_mod.submit("TestGame", 50) is False
    ok_best = scores_mod.best_for("TestGame") == 100
    check("high scores persist & guard records", ok_new and ok_old and ok_best)


class StubGame:
    name = "TestGame"
    status = "Test over"
    score = 42
    color = (255, 80, 80)
    difficulty = "Expert"


try:
    main_mod.draw_game_over(screen, StubGame(), True)
    main_mod.draw_game_over(screen, StubGame(), False)
    check("game-over overlay draws", True)
except Exception as exc:  # noqa: BLE001 - test harness
    print(f"    overlay error: {exc}")
    check("game-over overlay draws", False)

pygame.quit()
print()
if failures:
    print(f"{len(failures)} FAILURES: {failures}")
    raise SystemExit(1)
print("All logic tests passed.")