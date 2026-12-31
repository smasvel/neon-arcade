"""Snake — the classic, rainbow edition."""
import math
import random

import pygame

from ..base import Game, Sparks, draw_text, get_font, rainbow, vertical_gradient

CELL = 24
COLS, ROWS = 40, 25

# Seconds per snake step (smaller = faster) and the floor it shrinks to
# as the snake eats. Beginner crawls, expert sprints.
START_INTERVAL = {"Beginner": 0.22, "Mid": 0.14, "Expert": 0.10}
MIN_INTERVAL = {"Beginner": 0.12, "Mid": 0.08, "Expert": 0.06}


class SnakeGame(Game):
    name = "Snake"
    tagline = "Eat, grow, don't bite yourself"
    color = (120, 255, 130)
    howto = "Steer with arrows/WASD — eat food to grow; walls and your own tail end the run"

    def reset(self):
        cx, cy = COLS // 2, ROWS // 2
        self.snake = [(cx - i, cy) for i in range(4)]  # head first
        self.dir = (1, 0)
        self.pending = (1, 0)
        self.step = 0.0
        self.interval = START_INTERVAL[self.difficulty]
        self.food = self._spawn_food()
        self.sparks = Sparks()
        super().reset()

    # ------------------------------------------------------------------ input
    def handle_event(self, event):
        if event.type != pygame.KEYDOWN:
            return
        keys = {pygame.K_UP: (0, -1), pygame.K_w: (0, -1),
                pygame.K_DOWN: (0, 1), pygame.K_s: (0, 1),
                pygame.K_LEFT: (-1, 0), pygame.K_a: (-1, 0),
                pygame.K_RIGHT: (1, 0), pygame.K_d: (1, 0)}
        d = keys.get(event.key)
        if d and (d[0] != -self.dir[0] or d[1] != -self.dir[1]):
            self.pending = d

    # ------------------------------------------------------------------ logic
    def _spawn_food(self):
        free = [(x, y) for x in range(COLS) for y in range(ROWS)
                if (x, y) not in self.snake]
        if not free:
            self.over = True
            self.status = "You filled the whole board!"
            return (COLS // 2, ROWS // 2)
        return random.choice(free)

    def _advance(self):
        self.dir = self.pending
        hx, hy = self.snake[0]
        nx, ny = hx + self.dir[0], hy + self.dir[1]
        if not (0 <= nx < COLS and 0 <= ny < ROWS):
            self.over = True
            self.status = "You crashed into the wall!"
            self.sparks.burst(hx * CELL + CELL // 2, hy * CELL + CELL // 2,
                              (255, 90, 90), count=26, speed=340)
            return
        body = self.snake[:-1] if (nx, ny) != self.food else self.snake
        if (nx, ny) in body:
            self.over = True
            self.status = "You bit yourself!"
            self.sparks.burst(nx * CELL + CELL // 2, ny * CELL + CELL // 2,
                              (255, 90, 90), count=26, speed=340)
            return
        self.snake.insert(0, (nx, ny))
        if (nx, ny) == self.food:
            self.score += 10
            self.interval = max(MIN_INTERVAL[self.difficulty],
                                self.interval * 0.982)
            self.sparks.burst(nx * CELL + CELL // 2, ny * CELL + CELL // 2,
                              (255, 210, 80), count=16)
            self.food = self._spawn_food()
        else:
            self.snake.pop()

    def update(self, dt):
        if self.over:
            return
        self.time += dt
        self.sparks.update(dt)
        self.step += dt
        while self.step >= self.interval and not self.over:
            self.step -= self.interval
            self._advance()

    # ------------------------------------------------------------------ demo
    def _press(self, key):
        """Feed a synthetic key press through the normal input path."""
        self.handle_event(pygame.event.Event(pygame.KEYDOWN, key=key))

    def demo_update(self, dt):
        """Bot: BFS to the food, avoiding body; any safe move if cornered."""
        if self.over:
            return
        head = self.snake[0]
        blocked = set(self.snake[:-1])          # tail cell frees up next step
        target = self.food
        # Breadth-first search over free cells for the shortest safe route.
        queue = [(head, [])]
        seen = {head}
        path = None
        while queue and not path:
            (x, y), moves = queue.pop(0)
            for key, (dx, dy) in ((pygame.K_UP, (0, -1)),
                                  (pygame.K_DOWN, (0, 1)),
                                  (pygame.K_LEFT, (-1, 0)),
                                  (pygame.K_RIGHT, (1, 0))):
                nx, ny = x + dx, y + dy
                if not (0 <= nx < COLS and 0 <= ny < ROWS):
                    continue
                if (nx, ny) in blocked or (nx, ny) in seen:
                    continue
                moves = moves + [key]
                if (nx, ny) == target:
                    path = moves
                    break
                seen.add((nx, ny))
                queue.append(((nx, ny), moves))
        if path:
            self._press(path[0])
            return
        # No route to the food: survive — pick any safe direction, preferring
        # the one with the most open space (simple flood fill).
        best, best_room = None, -1
        for key, (dx, dy) in ((pygame.K_UP, (0, -1)), (pygame.K_DOWN, (0, 1)),
                              (pygame.K_LEFT, (-1, 0)), (pygame.K_RIGHT, (1, 0))):
            nx, ny = head[0] + dx, head[1] + dy
            if not (0 <= nx < COLS and 0 <= ny < ROWS) or (nx, ny) in blocked:
                continue
            # Flood-fill reachable area from the candidate cell.
            room, stack, local = 0, [(nx, ny)], {(nx, ny)}
            while stack:
                cx, cy = stack.pop()
                room += 1
                for ddx, ddy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
                    ax, ay = cx + ddx, cy + ddy
                    if (0 <= ax < COLS and 0 <= ay < ROWS
                            and (ax, ay) not in blocked and (ax, ay) not in local):
                        local.add((ax, ay))
                        stack.append((ax, ay))
            if room > best_room:
                best, best_room = key, room
        if best is not None:
            self._press(best)

    # ------------------------------------------------------------------ render
    def draw(self, screen):
        screen.blit(vertical_gradient(self.width, self.height,
                                      (16, 14, 44), (28, 20, 60)), (0, 0))
        grid = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        for x in range(0, self.width, CELL):
            pygame.draw.line(grid, (255, 255, 255, 10), (x, 0), (x, self.height))
        for y in range(0, self.height, CELL):
            pygame.draw.line(grid, (255, 255, 255, 10), (0, y), (self.width, y))
        screen.blit(grid, (0, 0))

        # Pulsing food.
        fx, fy = self.food
        r = 8 + int(2.5 * (0.5 + 0.5 * math.sin(self.time * 6)))
        fcx, fcy = fx * CELL + CELL // 2, fy * CELL + CELL // 2
        pygame.draw.circle(screen, (255, 70, 90), (fcx, fcy), r + 3)
        pygame.draw.circle(screen, (255, 120, 130), (fcx, fcy), r)
        pygame.draw.circle(screen, (255, 230, 230), (fcx - r // 3, fcy - r // 3), 2)

        # Rainbow snake body.
        for i, (x, y) in enumerate(self.snake):
            col = rainbow(i * 0.045 + self.time * 0.25, sat=0.8, val=0.95)
            rect = pygame.Rect(x * CELL + 1, y * CELL + 1, CELL - 2, CELL - 2)
            pygame.draw.rect(screen, col, rect, border_radius=7)
        hx, hy = self.snake[0]
        hr = pygame.Rect(hx * CELL + 1, hy * CELL + 1, CELL - 2, CELL - 2)
        pygame.draw.rect(screen, (255, 255, 255), hr, width=2, border_radius=7)
        # Eyes follow the direction of travel.
        ex, ey = self.dir
        cx, cy = hx * CELL + CELL // 2, hy * CELL + CELL // 2
        for s in (-1, 1):
            px = cx + ex * 5 + (-ey) * s * 5
            py = cy + ey * 5 + ex * s * 5
            pygame.draw.circle(screen, (20, 20, 30), (px, py), 3)

        self.sparks.draw(screen)
        draw_text(screen, f"SCORE {self.score}", 28, (255, 255, 255),
                  (90, 24), bold=True)
        draw_text(screen, f"length {len(self.snake)}", 20, (170, 170, 210),
                  (self.width - 90, 24))
        self.draw_speed_badge(screen)

    def badge_center(self):
        return (self.width / 2, 24)  # top-center is free; corners aren't

    @staticmethod
    def icon(surf, cx, cy, r):
        s = max(4, r // 3)
        for i, col in enumerate([(120, 255, 130), (90, 220, 255), (255, 205, 70)]):
            pygame.draw.rect(surf, col, (cx - r + 2 + i * (s + 2), cy - s // 2,
                                         s, s), border_radius=2)
        pygame.draw.circle(surf, (255, 90, 110), (cx + r - 4, cy + r // 2), 3)