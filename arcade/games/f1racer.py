"""F1 Racer — three laps of a neon grand prix circuit.

Top-down time attack with an F1-style car: grip/drift physics, a five-light
start sequence, checkpoint-validated lap timing, a DRS zone on the home
straight and a live minimap. The circuit is one pre-rendered world surface;
the camera follows the car across it.
"""
import math
import random

import pygame

from ..base import Game, Sparks, draw_text

# --- circuit geometry ------------------------------------------------------
WORLD_W, WORLD_H = 3200, 2200
TRACK_W = 120                     # asphalt width (half = 60)
TRACK_HALF = TRACK_W // 2
GRAVEL_HALF = 88                  # runoff apron around the asphalt
N_PTS = 256                       # resampled centreline points
CP_EVERY = N_PTS // 8             # 8 checkpoints, #0 = start/finish
CP_R = 110                        # pass radius around a checkpoint
LAPS = 3
COUNT_TIME = 3.6                  # F1 light sequence before "lights out"
GO_FLASH = 0.8

# Control points of the circuit (clockwise). Catmull-Rom smoothing turns
# them into a flowing layout: home straight, long right T1, north section,
# chicane flicks, top-left hairpin, an S-block and the final corner.
CONTROL_POINTS = [
    (600, 1950), (1600, 1950),                # home straight (east)
    (2100, 1750), (2350, 1400), (2350, 1000),  # T1 sweeper up the right
    (2150, 700), (1850, 750), (1650, 550),     # chicane
    (1100, 500),                               # top straight (west)
    (650, 600), (450, 900), (650, 1150),       # hairpin, top-left
    (1000, 1250), (1300, 1100), (1550, 1250),  # S-block
    (1800, 1450), (1450, 1650),                # down to the final corner
]

# --- car tuning per level ----------------------------------------------------
TOP_SPEED = {"Beginner": 430, "Mid": 530, "Expert": 630}
ACCEL = {"Beginner": 300, "Mid": 380, "Expert": 470}
GRIP = {"Beginner": 5.0, "Mid": 6.5, "Expert": 8.0}       # lateral decay /s
TURN_RATE = {"Beginner": 2.4, "Mid": 2.8, "Expert": 3.2}  # rad/s at full bite

BRAKE = 520                  # shared braking deceleration
REVERSE_MAX = 110            # shared reverse speed cap
DRAG = 0.35                  # shared coast-down rate
KMH = 0.5                    # px/s → "km/h" display factor
DRS_MULT = 1.12              # top-speed boost inside the DRS zone
DRS_MIN_SPEED = 0.55         # …needs at least this fraction of top speed
GRASS = {"top": 0.45, "accel": 0.55, "grip": 0.5, "turn": 0.8}
START_IDX = 10               # grid slot: just past the start line


def fmt_time(t):
    """Race-timing format: m:ss.mmm (dashes before a time exists)."""
    if t is None:
        return "--:--.---"
    m = int(t // 60)
    return f"{m}:{t - 60 * m:06.3f}"


def _catmull_rom(pts, samples=16):
    """Closed Catmull-Rom spline through *pts* → dense point list."""
    out, n = [], len(pts)
    for i in range(n):
        p0, p1 = pts[(i - 1) % n], pts[i]
        p2, p3 = pts[(i + 1) % n], pts[(i + 2) % n]
        for s in range(samples):
            t = s / samples
            t2, t3 = t * t, t * t * t
            out.append((
                0.5 * (2 * p1[0] + (-p0[0] + p2[0]) * t
                       + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2
                       + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3),
                0.5 * (2 * p1[1] + (-p0[1] + p2[1]) * t
                       + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2
                       + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)))
    return out


def _resample(pts, n):
    """Walk the closed polyline by equal arc length → n evenly spaced pts."""
    m = len(pts)
    cum = [0.0]
    for i in range(m):
        cum.append(cum[-1] + math.dist(pts[i], pts[(i + 1) % m]))
    total = cum[m]
    step = total / n
    out, i = [], 0
    for k in range(n):
        target = k * step
        while cum[i + 1] < target:
            i += 1
        span = cum[i + 1] - cum[i]
        f = (target - cum[i]) / span if span > 0 else 0.0
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % m]
        out.append((x0 + (x1 - x0) * f, y0 + (y1 - y0) * f))
    return out

def _build_track():
    """Centreline data + the pre-rendered world and minimap surfaces."""
    dense = _resample(_catmull_rom(CONTROL_POINTS), N_PTS)
    n = len(dense)
    # Unit tangents by central difference (closed loop).
    tang = []
    for i in range(n):
        x0, y0 = dense[(i - 1) % n]
        x1, y1 = dense[(i + 1) % n]
        d = math.hypot(x1 - x0, y1 - y0) or 1.0
        tang.append(((x1 - x0) / d, (y1 - y0) / d))
    cps = [dense[i * CP_EVERY] for i in range(n // CP_EVERY)]
    drs = [dense[i][1] > 1860 for i in range(n)]   # home straight only

    world = pygame.Surface((WORLD_W, WORLD_H))
    world.fill((22, 54, 34))
    rnd = random.Random(7)                    # fixed grass speckle pattern
    for _ in range(5000):
        c = (30, 66, 42) if rnd.random() < 0.5 else (16, 44, 28)
        world.set_at((rnd.randrange(WORLD_W), rnd.randrange(WORLD_H)), c)

    def ribbon(half, color):
        """Thick polyline + joint circles → one smooth asphalt/gravel band."""
        for i in range(n):
            x0, y0 = dense[i]
            x1, y1 = dense[(i + 1) % n]
            pygame.draw.line(world, color, (int(x0), int(y0)),
                             (int(x1), int(y1)), half * 2)
            pygame.draw.circle(world, color, (int(x0), int(y0)), half)

    ribbon(GRAVEL_HALF, (139, 120, 86))       # gravel runoff apron
    ribbon(TRACK_HALF, (44, 44, 58))          # asphalt

    # DRS zone: dashed green line down the middle of the home straight.
    for i in range(n):
        if drs[i] and i % 4 == 0:
            x0, y0 = dense[i]
            x1, y1 = dense[(i + 1) % n]
            pygame.draw.line(world, (60, 150, 95), (int(x0), int(y0)),
                             (int(x1), int(y1)), 3)

    # Curbs on quick sections, white edge lines elsewhere.
    for i in range(n):
        x0, y0 = dense[i]
        x1, y1 = dense[(i + 1) % n]
        t0, t1 = tang[i], tang[(i + 1) % n]
        bend = abs(math.atan2(t0[0] * t1[1] - t0[1] * t1[0],
                              t0[0] * t1[0] + t0[1] * t1[1]))
        nx0, ny0 = -t0[1], t0[0]
        nx1, ny1 = -t1[1], t1[0]
        if bend > 0.07:
            col = (235, 60, 70) if (i // 2) % 2 == 0 else (240, 240, 245)
            for side in (1, -1):
                pygame.draw.polygon(world, col, [
                    (x0 + side * nx0 * 48, y0 + side * ny0 * 48),
                    (x1 + side * nx1 * 62, y1 + side * ny1 * 62),
                    (x1 + side * nx1 * 48, y1 + side * ny1 * 48),
                    (x0 + side * nx0 * 62, y0 + side * ny0 * 62)])
        else:
            for side in (1, -1):
                pygame.draw.line(world, (225, 228, 240),
                                 (x0 + side * nx0 * 55, y0 + side * ny0 * 55),
                                 (x1 + side * nx1 * 55, y1 + side * ny1 * 55), 3)

    # Start/finish: chequered band across the track at index 0.
    t = tang[0]
    nx, ny = -t[1], t[0]
    px, py = dense[0]
    for r in range(2):
        for c in range(10):
            col = (245, 245, 250) if (r + c) % 2 == 0 else (25, 25, 32)
            o0, o1 = -55 + c * 11, -55 + (c + 1) * 11
            a0, a1 = -12 + r * 12, -12 + (r + 1) * 12
            pygame.draw.polygon(world, col, [
                (px + t[0] * a0 + nx * o0, py + t[1] * a0 + ny * o0),
                (px + t[0] * a1 + nx * o0, py + t[1] * a1 + ny * o0),
                (px + t[0] * a1 + nx * o1, py + t[1] * a1 + ny * o1),
                (px + t[0] * a0 + nx * o1, py + t[1] * a0 + ny * o1)])

    # Thin sector lines at the other checkpoints.
    for k in range(1, len(cps)):
        i = k * CP_EVERY
        cx, cy = cps[k]
        t = tang[i]
        pygame.draw.line(world, (120, 130, 175),
                         (cx + t[1] * 55, cy - t[0] * 55),
                         (cx - t[1] * 55, cy + t[0] * 55), 3)

    # Minimap: the whole circuit scaled into a small panel.
    mm = 200 / WORLD_W
    mini = pygame.Surface((200, 138), pygame.SRCALPHA)
    mini.fill((12, 10, 30, 190))
    pygame.draw.rect(mini, (70, 75, 120), mini.get_rect(), 2, border_radius=8)
    path = [(x * mm, y * mm) for x, y in dense]
    pygame.draw.lines(mini, (150, 160, 210), True, path, 3)
    pygame.draw.circle(mini, (255, 255, 255),
                       (int(dense[0][0] * mm), int(dense[0][1] * mm)), 3)

    return {"pts": dense, "tang": tang, "cps": cps, "drs": drs,
            "world": world, "mini": mini, "mm": mm}

class F1RacerGame(Game):
    name = "F1 Racer"
    tagline = "Three laps of the neon grand prix"
    color = (255, 70, 90)
    howto = "W/↑ throttle · S/↓ brake · A/D steer — three laps, DRS on the straight"

    _TRACK = None        # built once on first use, shared by all instances

    def reset(self):
        super().reset()
        if F1RacerGame._TRACK is None:
            F1RacerGame._TRACK = _build_track()
        tr = self._track = F1RacerGame._TRACK
        self.car_x, self.car_y = tr["pts"][START_IDX]
        tx, ty = tr["tang"][START_IDX]
        self.heading = math.atan2(ty, tx)
        self.vel = [0.0, 0.0]
        self.steer_val = 0.0
        self.braking = False
        self.track_idx = START_IDX
        self.off_track = False
        self.drs = False
        self.countdown = COUNT_TIME
        self.go_timer = 0.0
        self.race_time = 0.0
        self.lap_start = 0.0
        self.laps_done = 0
        self.lap_times = []
        self.best_lap = None
        self.next_cp = 1
        self.sim_input = None    # test hook: {"throttle","brake","steer"}
        self.smoke = Sparks()
        self.cam_x = min(WORLD_W - self.width,
                         max(0.0, self.car_x - self.width / 2))
        self.cam_y = min(WORLD_H - self.height,
                         max(0.0, self.car_y - self.height / 2))

    # ------------------------------------------------------------------ demo
    def demo_update(self, dt):
        """Bot: pure-pursuit driver — aims at a point on the centreline
        ahead of the car and lifts off / brakes before big bends."""
        if self.over or self.countdown > 0:
            return
        tr = self._track
        pts, n = tr["pts"], len(tr["pts"])
        speed = math.hypot(self.vel[0], self.vel[1])
        # Aim point further ahead the faster we go.
        i2 = (self.track_idx + 5 + int(speed / 55)) % n
        want = math.atan2(pts[i2][1] - self.car_y, pts[i2][0] - self.car_x)
        diff = (want - self.heading + math.pi) % (2 * math.pi) - math.pi
        steer = max(-1.0, min(1.0, diff * 2.4))
        # Upcoming bend: tangent swing over the next ~26 points decides how
        # fast the corner can be taken.
        t0 = tr["tang"][self.track_idx]
        t1 = tr["tang"][(self.track_idx + 26) % n]
        bend = abs(math.atan2(t0[0] * t1[1] - t0[1] * t1[0],
                              t0[0] * t1[0] + t0[1] * t1[1]))
        corner_speed = TOP_SPEED[self.difficulty] * max(0.42, 1.0 - bend * 1.15)
        corner_speed *= 1.0 - min(0.45, abs(diff))     # wide lines → slower
        if speed > corner_speed * 1.04:
            thr, brk = 0, 1
        else:
            thr, brk = 1, 0
        self.sim_input = {"throttle": thr, "brake": brk, "steer": steer}

    # ------------------------------------------------------------- logic
    def _nearest_track_point(self):
        """Local-window search keeps the car glued to its bit of circuit."""
        pts = self._track["pts"]
        n = len(pts)
        best, best_d = self.track_idx, float("inf")
        for k in range(-14, 15):
            i = (self.track_idx + k) % n
            d = (pts[i][0] - self.car_x) ** 2 + (pts[i][1] - self.car_y) ** 2
            if d < best_d:
                best, best_d = i, d
        self.track_idx = best
        self.off_track = math.sqrt(best_d) > TRACK_HALF

    def _checkpoints(self):
        cps = self._track["cps"]
        cx, cy = cps[self.next_cp]
        if math.hypot(cx - self.car_x, cy - self.car_y) > CP_R:
            return
        if self.next_cp == 0:
            # Crossed the line with every sector behind us → lap complete.
            lap_t = self.race_time - self.lap_start
            self.lap_times.append(lap_t)
            if self.best_lap is None or lap_t < self.best_lap:
                self.best_lap = lap_t
            self.laps_done += 1
            self.score += 500
            self.lap_start = self.race_time
            self.smoke.burst(self.car_x, self.car_y, (120, 255, 150),
                             count=26, speed=300, life=0.7, gravity=120)
            if self.laps_done >= LAPS:
                self.over = True
                self.score += 1000
                self.status = f"Race complete! Best lap {fmt_time(self.best_lap)}"
                return
            self.next_cp = 1
        else:
            self.score += 10
            self.next_cp = (self.next_cp + 1) % len(cps)

    def _update_camera(self, dt):
        tx = min(WORLD_W - self.width, max(0.0, self.car_x - self.width / 2))
        ty = min(WORLD_H - self.height, max(0.0, self.car_y - self.height / 2))
        k = min(1.0, dt * 6)
        self.cam_x += (tx - self.cam_x) * k
        self.cam_y += (ty - self.cam_y) * k

    def update(self, dt):
        if self.over:
            return
        # Start lights: the world is frozen until they go out.
        if self.countdown > 0:
            self.countdown -= dt
            if self.countdown <= 0:
                self.go_timer = GO_FLASH
            self._update_camera(dt)
            return
        self.go_timer = max(0.0, self.go_timer - dt)
        self.race_time += dt

        if self.sim_input is not None:
            inp = self.sim_input
        else:
            keys = pygame.key.get_pressed()
            inp = {
                "throttle": 1 if (keys[pygame.K_UP] or keys[pygame.K_w]) else 0,
                "brake": 1 if (keys[pygame.K_DOWN] or keys[pygame.K_s]) else 0,
                "steer": ((1 if (keys[pygame.K_RIGHT] or keys[pygame.K_d]) else 0)
                          - (1 if (keys[pygame.K_LEFT] or keys[pygame.K_a]) else 0)),
            }

        self._nearest_track_point()
        base_top = TOP_SPEED[self.difficulty]
        speed = math.hypot(self.vel[0], self.vel[1])
        # DRS: open the second wind gate on the home straight when quick.
        self.drs = (not self.off_track and self._track["drs"][self.track_idx]
                    and speed > DRS_MIN_SPEED * base_top)
        top = base_top * (DRS_MULT if self.drs else 1.0)
        accel = ACCEL[self.difficulty]
        grip = GRIP[self.difficulty]
        turn = TURN_RATE[self.difficulty]
        if self.off_track:
            top *= GRASS["top"]
            accel *= GRASS["accel"]
            grip *= GRASS["grip"]
            turn *= GRASS["turn"]

        cos_a, sin_a = math.cos(self.heading), math.sin(self.heading)
        fwd = self.vel[0] * cos_a + self.vel[1] * sin_a
        if inp["throttle"] and fwd < top:
            self.vel[0] += cos_a * accel * dt
            self.vel[1] += sin_a * accel * dt
        self.braking = False
        if inp["brake"]:
            if fwd > 1:
                dec = min(BRAKE * dt, fwd)
                self.vel[0] -= cos_a * dec
                self.vel[1] -= sin_a * dec
                self.braking = True
            elif fwd > -REVERSE_MAX:          # stuck? creep backwards
                self.vel[0] -= cos_a * accel * 0.35 * dt
                self.vel[1] -= sin_a * accel * 0.35 * dt

        drag = max(0.0, 1.0 - DRAG * dt)      # coast-down
        self.vel[0] *= drag
        self.vel[1] *= drag

        # Steering needs speed to bite, and flips when reversing.
        self.steer_val += (inp["steer"] - self.steer_val) * min(1.0, dt * 12)
        bite = min(1.0, abs(fwd) / 140.0)
        self.heading += self.steer_val * turn * bite \
            * (1 if fwd >= 0 else -1) * dt

        # Grip: bleed lateral slide away — low grip drifts, high grip bites.
        cos_a, sin_a = math.cos(self.heading), math.sin(self.heading)
        fwd = self.vel[0] * cos_a + self.vel[1] * sin_a
        lat_x = self.vel[0] - cos_a * fwd
        lat_y = self.vel[1] - sin_a * fwd
        keep = math.exp(-grip * dt)
        self.vel[0] = cos_a * fwd + lat_x * keep
        self.vel[1] = sin_a * fwd + lat_y * keep

        speed = math.hypot(self.vel[0], self.vel[1])
        if speed > top:                       # top-speed cap
            self.vel[0] *= top / speed
            self.vel[1] *= top / speed

        self.car_x += self.vel[0] * dt
        self.car_y += self.vel[1] * dt
        self.car_x = min(WORLD_W - 30, max(30, self.car_x))
        self.car_y = min(WORLD_H - 30, max(30, self.car_y))

        # Tyre smoke when sliding sideways or churning on the grass.
        slip = math.hypot(lat_x, lat_y)
        if speed > 60 and (slip > 130 or (self.off_track and speed > 90)):
            if random.random() < dt * 30:
                self.smoke.burst(
                    self.car_x - cos_a * 16, self.car_y - sin_a * 16,
                    (150, 140, 120) if self.off_track else (170, 170, 185),
                    count=2, speed=26, life=0.55, gravity=0)
        self.smoke.update(dt)

        self._checkpoints()
        self._update_camera(dt)

    # ------------------------------------------------------------- render
    def _draw_car(self, screen, x, y):
        c, s = math.cos(self.heading), math.sin(self.heading)

        def tp(lx, ly):                       # local → screen point
            return (x + lx * c - ly * s, y + lx * s + ly * c)

        for wx, wy in ((13, -10), (13, 10), (-12, -11), (-12, 11)):
            pygame.draw.polygon(screen, (18, 18, 24), [
                tp(wx - 5, wy - 3), tp(wx + 5, wy - 3),
                tp(wx + 5, wy + 3), tp(wx - 5, wy + 3)])
        pygame.draw.polygon(screen, (35, 35, 48), [   # rear wing
            tp(-24, -12), tp(-19, -12), tp(-19, 12), tp(-24, 12)])
        pygame.draw.polygon(screen, (35, 35, 48), [   # front wing
            tp(19, -13), tp(24, -13), tp(24, 13), tp(19, 13)])
        body = [tp(22, 0), tp(10, -6), tp(-14, -7), tp(-18, -4),
                tp(-18, 4), tp(-14, 7), tp(10, 6)]
        pygame.draw.polygon(screen, (235, 45, 70), body)
        pygame.draw.polygon(screen, (255, 120, 140), body, 1)
        if self.braking:                      # brake glow behind the car
            gx, gy = tp(-22, 0)
            pygame.draw.circle(screen, (255, 60, 60), (int(gx), int(gy)), 6)
        hx, hy = tp(0, 0)                     # helmet
        pygame.draw.circle(screen, (240, 245, 255), (int(hx), int(hy)), 4)

    def _draw_hud(self, screen):
        draw_text(screen, f"LAP {min(self.laps_done + 1, LAPS)}/{LAPS}", 30,
                  (255, 255, 255), (96, 26), bold=True)
        draw_text(screen, f"LAP TIME {fmt_time(self.race_time - self.lap_start)}",
                  22, (200, 205, 240), (160, 58))
        draw_text(screen, f"BEST {fmt_time(self.best_lap)}", 20,
                  (170, 175, 215), (120, 86))
        kmh = int(math.hypot(self.vel[0], self.vel[1]) * KMH)
        draw_text(screen, f"{kmh} KM/H", 30, (255, 220, 120),
                  (self.width - 90, 66), bold=True)
        if self.drs:
            draw_text(screen, "DRS", 26, (90, 255, 140),
                      (self.width - 190, 66), bold=True)

        if self.countdown > 0:                # five red lights, then go
            lit = min(5, int((COUNT_TIME - self.countdown) / 0.6))
            cx = self.width // 2
            for i in range(5):
                x = cx - 72 + i * 36
                if i < lit:
                    pygame.draw.circle(screen, (255, 60, 70), (x, 96), 13)
                    glow = pygame.Surface((44, 44), pygame.SRCALPHA)
                    pygame.draw.circle(glow, (255, 60, 70, 70), (22, 22), 20)
                    screen.blit(glow, (x - 22, 74),
                                special_flags=pygame.BLEND_ADD)
                else:
                    pygame.draw.circle(screen, (60, 55, 80), (x, 96), 13, 2)
            draw_text(screen, "W/UP throttle · S/DOWN brake · A D steer",
                      22, (190, 195, 230), (self.width // 2, self.height - 40))
        elif self.go_timer > 0:
            draw_text(screen, "GO!", 64, (120, 255, 150),
                      (self.width // 2, self.height // 2 - 40), bold=True)

    def draw(self, screen):
        tr = self._track
        ox, oy = int(self.cam_x), int(self.cam_y)
        screen.blit(tr["world"], (-ox, -oy))
        for p in self.smoke.particles:        # tyre smoke, world space
            t = 1.0 - p["age"] / p["life"]
            pygame.draw.circle(screen, p["color"],
                               (int(p["x"] - ox), int(p["y"] - oy)),
                               max(1, int(p["size"] * t) + 2))
        self._draw_car(screen, self.car_x - ox, self.car_y - oy)

        screen.blit(tr["mini"], (16, self.height - 154))
        mx = int(16 + self.car_x * tr["mm"])
        my = int(self.height - 154 + self.car_y * tr["mm"])
        pygame.draw.circle(screen, (255, 80, 100), (mx, my), 4)
        pygame.draw.circle(screen, (255, 255, 255), (mx, my), 4, 1)

        self._draw_hud(screen)
        self.draw_speed_badge(screen)

    @staticmethod
    def icon(surf, cx, cy, r):
        pygame.draw.line(surf, (220, 225, 240),      # chequered flag
                         (cx - r // 2, cy - r), (cx - r // 2, cy + r), 2)
        cell = max(3, r // 3)
        for i in range(2):
            for j in range(3):
                col = (245, 245, 250) if (i + j) % 2 == 0 else (35, 35, 48)
                pygame.draw.rect(surf, col, pygame.Rect(
                    cx - r // 2 + 2 + i * cell, cy - r + j * cell, cell, cell))