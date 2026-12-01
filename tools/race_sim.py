#!/usr/bin/env python3
"""
Obstacle-course ball race ("marble race") format for sim_maker.py.

A pack of balls (country flags, team colours, brands) drops into a tall course built from random
stages: peg fields, zig-zag ramps, spinning bars, funnels, bumpers and sliding gates. The camera
follows the leader, a live top-3 leaderboard and a progress bar show the race, and the first ball
across the checkered finish line wins. With 2-3 sides it becomes a team race (several balls per
side; the first ball home wins it for its side).

Physics by pymunk. The seed and the physics decide everything: seeds are only re-rolled for length
and pacing (finish time, lead changes), never for who wins.
Called from sim_maker.py: simulate_race(), render_race(), race_audio().
"""
import math
import random
import subprocess
from pathlib import Path

import numpy as np
import pygame
import pymunk

import sim_maker as SM

W, H, FPS = SM.W, SM.H, SM.FPS
SUB = 4
WALL_L, WALL_R = 60.0, 1020.0
GRAVITY = 1500.0
WIN_RANGE = (14.0, 24.0)       # seconds until the first ball finishes
AFTER_WIN = 2.6                # seconds shown after the winner crosses
CAM_LEAD = 820                 # leader's screen y (keeps the action clear of the top panel and captions)
PANEL_H = 372

BALL, PEG, RAMP, SPIN, BUMP, SLIDE, WALL = 1, 2, 3, 4, 5, 6, 7

C_PEG = (232, 232, 255)
C_RAMP = (255, 79, 216)
C_SPIN = (255, 210, 63)
C_BUMP = (54, 226, 255)
C_SLIDE = (124, 255, 107)
C_FUNNEL = (255, 138, 61)
C_WALL = (74, 74, 122)


# ---------------------------------------------------------------- course
def build_course(space, rng, ball_r=35.0):
    """Adds static and moving obstacles to the space; returns the course description."""
    course = {"segs": [], "pegs": [], "bumps": [], "spins": [], "slides": [], "labels": []}

    def seg(a, b, kind, color, radius=7.0, elast=0.45, fric=0.5):
        s = pymunk.Segment(space.static_body, a, b, radius)
        s.elasticity, s.friction, s.collision_type = elast, fric, kind
        space.add(s)
        course["segs"].append((a[0], a[1], b[0], b[1], radius, color))

    def peg(x, y, r=10.0):
        c = pymunk.Circle(space.static_body, r, (x, y))
        c.elasticity, c.friction, c.collision_type = 0.5, 0.3, PEG
        space.add(c)
        course["pegs"].append((x, y, r))

    def bumper(x, y, r):
        c = pymunk.Circle(space.static_body, r, (x, y))
        c.elasticity, c.friction, c.collision_type = 1.05, 0.2, BUMP
        space.add(c)
        course["bumps"].append((x, y, r))

    def pegs(y0, rows=None):
        rows = rows or rng.choice([6, 7, 8])
        for row in range(rows):
            off = 60 if row % 2 else 0
            for k in range(8):
                x = 120 + off + k * 120
                if WALL_L + 30 < x < WALL_R - 30:
                    peg(x, y0 + 80 + row * 118)
        return 80 + rows * 118 + 40

    def zigzag(y0):
        n = rng.choice([3, 4])
        for k in range(n):
            y = y0 + 80 + k * 200
            if k % 2 == 0:
                seg((WALL_L, y), (WALL_R - 150, y + 110), RAMP, C_RAMP)
            else:
                seg((WALL_R, y), (WALL_L + 150, y + 110), RAMP, C_RAMP)
        return 80 + n * 200 + 80

    def spinners(y0):
        rows = [(y0 + 170, [240, 540, 840]), (y0 + 470, [390, 690])]
        for ry, xs in rows:
            for x in xs:
                b = pymunk.Body(body_type=pymunk.Body.KINEMATIC)
                b.position = (x, ry)
                b.angle = rng.uniform(0, math.pi)
                b.angular_velocity = rng.choice([-1, 1]) * rng.uniform(2.2, 3.4)
                L = 230
                s = pymunk.Segment(b, (-L / 2, 0), (L / 2, 0), 9)
                s.elasticity, s.friction, s.collision_type = 0.6, 0.4, SPIN
                space.add(b, s)
                course["spins"].append({"body": b, "len": L})
        return 650

    def funnel(y0):
        gap = 2 * ball_r + 26
        mid = rng.uniform(420, 660)
        seg((WALL_L, y0 + 40), (mid - gap / 2, y0 + 380), RAMP, C_FUNNEL, radius=8, elast=0.3)
        seg((WALL_R, y0 + 40), (mid + gap / 2, y0 + 380), RAMP, C_FUNNEL, radius=8, elast=0.3)
        return 480

    def bumpers(y0):
        for row in range(3):
            xs = [250, 540, 830] if row % 2 == 0 else [395, 685]
            for x in xs:
                bumper(x + rng.uniform(-30, 30), y0 + 130 + row * 190, rng.uniform(40, 52))
        return 130 + 3 * 190 + 40

    def sliders(y0):
        for k in range(2):
            y = y0 + 150 + k * 260
            b = pymunk.Body(body_type=pymunk.Body.KINEMATIC)
            L = 360
            b.position = (rng.uniform(WALL_L + L / 2, WALL_R - L / 2), y)
            b.velocity = (rng.choice([-1, 1]) * rng.uniform(260, 360), 0)
            s = pymunk.Segment(b, (-L / 2, 0), (L / 2, 0), 10)
            s.elasticity, s.friction, s.collision_type = 0.4, 0.5, SLIDE
            space.add(b, s)
            course["slides"].append({"body": b, "len": L})
        return 600

    stages = {"PEGS": pegs, "RAMPS": zigzag, "SPINNERS": spinners, "FUNNEL": funnel,
              "BUMPERS": bumpers, "SLIDERS": sliders}
    middle = ["RAMPS", "SPINNERS", "BUMPERS", "SLIDERS", "PEGS", "FUNNEL"]
    rng.shuffle(middle)
    order = ["PEGS"] + middle[:rng.choice([5, 6])] + ["FUNNEL"]
    for i in range(1, len(order)):          # never the same stage twice in a row
        if order[i] == order[i - 1]:
            order[i] = "BUMPERS" if order[i] != "BUMPERS" else "SPINNERS"
    y = 300.0
    for k, name in enumerate(order):
        course["labels"].append((y, f"STAGE {k + 1}: {name}"))
        y += stages[name](y)
    y_end = y + 120
    for x in (WALL_L, WALL_R):
        s = pymunk.Segment(space.static_body, (x, -400), (x, y_end + 900), 8)
        s.elasticity, s.friction, s.collision_type = 0.5, 0.3, WALL
        space.add(s)
    floor = pymunk.Segment(space.static_body, (WALL_L, y_end + 700), (WALL_R, y_end + 700), 10)
    floor.elasticity, floor.friction = 0.2, 0.8
    space.add(floor)
    course["y_end"] = y_end
    course["order"] = order
    return course


# ---------------------------------------------------------------- simulation
def _balls_for(sides):
    """2-3 sides: a team race with several balls each. 4+ sides: one ball each."""
    if len(sides) <= 3:
        per = 4 if len(sides) == 2 else 3
        return [(i, s) for i, s in enumerate(sides) for _ in range(per)]
    return [(i, s) for i, s in enumerate(sides)]


def _one_race(sides, rng, max_s=WIN_RANGE[1] + AFTER_WIN + 1):
    space = pymunk.Space()
    space.gravity = (0, GRAVITY)
    space.damping = 0.82
    events = []
    clock = {"f": 0}

    def hit(kind):
        def cb(arb, sp, data):
            a, b = arb.shapes
            body = a.body if a.collision_type == BALL else b.body
            v = body.velocity.length
            if v > 120:
                p = arb.contact_point_set.points[0].point_a if arb.contact_point_set.points else body.position
                events.append((clock["f"], kind, {"x": p.x, "y": p.y, "v": v}))
        return cb
    for kind, name in ((PEG, "peg"), (RAMP, "ramp"), (SPIN, "spin"), (BUMP, "bump"), (SLIDE, "slide")):
        space.on_collision(BALL, kind, begin=hit(name))

    roster = _balls_for(sides)
    n = len(roster)
    r = 35.0 if n <= 8 else 31.0 if n <= 10 else 27.0
    course = build_course(space, rng, r)
    slots = list(range(n))
    rng.shuffle(slots)
    bodies = []
    for k, (side_i, side) in enumerate(roster):
        b = pymunk.Body(1.0, pymunk.moment_for_circle(1.0, 0, r))
        col, row = divmod(slots[k], 2)
        span = (WALL_R - WALL_L - 120) / max(1, math.ceil(n / 2) - 1) if n > 2 else 0
        b.position = (WALL_L + 60 + col * span + rng.uniform(-8, 8), 120 + row * 70 + rng.uniform(-5, 5))
        b.velocity = (rng.uniform(-60, 60), rng.uniform(0, 80))
        c = pymunk.Circle(b, r)
        c.elasticity, c.friction, c.collision_type = 0.55, 0.45, BALL
        space.add(b, c)
        bodies.append(b)

    y_end = course["y_end"]
    frames, finish = [], {}
    best = [b.position.y for b in bodies]
    last_gain = [0] * n
    leader, lead_since, lead_changes = None, 0, 0
    win_f = None
    dt = 1.0 / (FPS * SUB)
    f = 0
    while True:
        clock["f"] = f
        for _ in range(SUB):
            for s in course["slides"]:               # sliding gates bounce between the walls
                b, L = s["body"], s["len"]
                if b.position.x - L / 2 < WALL_L + 12 and b.velocity.x < 0 or \
                   b.position.x + L / 2 > WALL_R - 12 and b.velocity.x > 0:
                    b.velocity = (-b.velocity.x, 0)
            space.step(dt)
            for b in bodies:
                v = b.velocity
                if v.length > 1500:
                    b.velocity = v * (1500 / v.length)
        for k, b in enumerate(bodies):
            if k not in finish and b.position.y > y_end:
                finish[k] = f
                events.append((f, "finish", {"k": k, "place": len(finish), "x": b.position.x, "y": y_end}))
                if win_f is None:
                    win_f = f
            if b.position.y > best[k] + 25:
                best[k], last_gain[k] = b.position.y, f
            elif f - last_gain[k] > 2 * FPS and k not in finish:     # stuck: a fair nudge for anyone
                b.apply_impulse_at_local_point((rng.uniform(-260, 260), 220))
                last_gain[k] = f
        racing = [k for k in range(n) if k not in finish]
        order = sorted(finish, key=lambda k: finish[k]) + sorted(racing, key=lambda k: -bodies[k].position.y)
        if win_f is None and order[0] != leader:
            if leader is not None and f - lead_since > FPS // 2:
                lead_changes += 1
                events.append((f, "lead", {"k": order[0]}))
            leader, lead_since = order[0], f
        frames.append({"balls": [(b.position.x, b.position.y, b.angle) for b in bodies],
                       "spins": [(s["body"].position.x, s["body"].position.y, s["body"].angle) for s in course["spins"]],
                       "slides": [(s["body"].position.x, s["body"].position.y) for s in course["slides"]],
                       "order": order[:3], "finished": dict(finish)})
        f += 1
        if win_f is not None and f >= win_f + int(AFTER_WIN * FPS):
            break
        if f > max_s * FPS:
            return None
    for s in course["spins"]:
        s["len"] = s["len"]
    course["spins"] = [s["len"] for s in course["spins"]]
    course["slides"] = [s["len"] for s in course["slides"]]
    winner_ball = min(finish, key=lambda k: finish[k])
    return {"format": "race", "frames": frames, "events": events, "course": course, "r": r,
            "roster": [i for i, _ in roster], "winner_ball": winner_ball,
            "winner": roster[winner_ball][0], "win_frame": win_f, "lead_changes": lead_changes,
            "places": [roster[k][0] for k in sorted(finish, key=lambda k: finish[k])]}


def simulate_race(sides, seed, tries=40):
    """Re-roll only for length and pacing (finish time, at least 3 lead changes); never for the winner."""
    for k in range(tries):
        s = seed + k * 7919
        out = _one_race(sides, random.Random(s))
        if out is None:
            continue
        secs = out["win_frame"] / FPS
        if WIN_RANGE[0] <= secs <= WIN_RANGE[1] and out["lead_changes"] >= 3:
            out["seed"] = s
            return out
    raise RuntimeError("no seed gave a race in range")


def replay_race(sides, seed):
    out = _one_race(sides, random.Random(seed))
    if out is not None:
        out["seed"] = seed
    return out


# ---------------------------------------------------------------- ball skins (flags, team colours)
def _cols(spec):
    return [SM.hex2rgb(c) for c in spec.split(":", 1)[1].split(",")]


def paint_skin(surf, spec, d):
    """Draws a flag or team pattern filling a d x d square."""
    kind = spec.split(":", 1)[0]
    if kind in ("v", "h", "hw", "v2", "hc"):
        cols = _cols(spec)
        weights = {"hw": [1, 2, 1], "v2": [2, 3], "hc": [2, 1, 1]}.get(kind, [1] * len(cols))
        tot, pos = sum(weights), 0
        for c, wgt in zip(cols, weights):
            size = d * wgt / tot
            rect = (pos, 0, math.ceil(size) + 1, d) if kind in ("v", "v2") else (0, pos, d, math.ceil(size) + 1)
            pygame.draw.rect(surf, c, rect)
            pos += size
    elif kind == "nordic":
        cols = _cols(spec)
        surf.fill(cols[0])
        t = d * 0.2
        pygame.draw.rect(surf, cols[1], (d * 0.32, 0, t, d))
        pygame.draw.rect(surf, cols[1], (0, d / 2 - t / 2, d, t))
        if len(cols) > 2:
            t2 = t * 0.5
            pygame.draw.rect(surf, cols[2], (d * 0.32 + t / 4, 0, t2, d))
            pygame.draw.rect(surf, cols[2], (0, d / 2 - t2 / 2, d, t2))
    elif kind == "disc":
        cols = _cols(spec)
        surf.fill(cols[0])
        pygame.draw.circle(surf, cols[1], (d / 2, d / 2), d * 0.26)
    elif kind == "cross":
        cols = _cols(spec)
        surf.fill(cols[0])
        pygame.draw.rect(surf, cols[1], (d * 0.42, 0, d * 0.16, d))
        pygame.draw.rect(surf, cols[1], (0, d * 0.42, d, d * 0.16))
    elif kind == "stripe":
        cols = _cols(spec)
        surf.fill(cols[0])
        pygame.draw.rect(surf, cols[1], (0, d * 0.38, d, d * 0.24))
    elif kind == "half":
        cols = _cols(spec)
        surf.fill(cols[0])
        pygame.draw.rect(surf, cols[1], (0, d / 2, d, d / 2))
    elif kind == "usa":
        for i in range(7):
            pygame.draw.rect(surf, (178, 34, 52) if i % 2 == 0 else (255, 255, 255), (0, i * d / 7, d, d / 7 + 1))
        pygame.draw.rect(surf, (60, 59, 110), (0, 0, d * 0.48, d * 0.54))
        for yy in range(3):
            for xx in range(3):
                pygame.draw.circle(surf, (255, 255, 255), (d * (0.08 + xx * 0.16), d * (0.1 + yy * 0.17)), max(1, d * 0.03))
    elif kind == "uk":
        surf.fill((1, 33, 105))
        w = d * 0.18
        pygame.draw.line(surf, (255, 255, 255), (0, 0), (d, d), int(w))
        pygame.draw.line(surf, (255, 255, 255), (d, 0), (0, d), int(w))
        pygame.draw.line(surf, (200, 16, 46), (0, 0), (d, d), int(w / 3))
        pygame.draw.line(surf, (200, 16, 46), (d, 0), (0, d), int(w / 3))
        pygame.draw.rect(surf, (255, 255, 255), (d / 2 - w * 0.9, 0, w * 1.8, d))
        pygame.draw.rect(surf, (255, 255, 255), (0, d / 2 - w * 0.9, d, w * 1.8))
        pygame.draw.rect(surf, (200, 16, 46), (d / 2 - w / 2, 0, w, d))
        pygame.draw.rect(surf, (200, 16, 46), (0, d / 2 - w / 2, d, w))
    elif kind == "brazil":
        surf.fill((0, 155, 58))
        pygame.draw.polygon(surf, (254, 223, 0), [(d * 0.06, d / 2), (d / 2, d * 0.12), (d * 0.94, d / 2), (d / 2, d * 0.88)])
        pygame.draw.circle(surf, (0, 39, 118), (d / 2, d / 2), d * 0.21)
    elif kind == "canada":
        surf.fill((255, 255, 255))
        pygame.draw.rect(surf, (216, 6, 33), (0, 0, d * 0.25, d))
        pygame.draw.rect(surf, (216, 6, 33), (d * 0.75, 0, d * 0.25, d))
        pygame.draw.polygon(surf, (216, 6, 33), [(d * 0.5, d * 0.2), (d * 0.62, d * 0.45), (d * 0.7, d * 0.4),
                                                (d * 0.66, d * 0.62), (d * 0.52, d * 0.6), (d * 0.52, d * 0.78),
                                                (d * 0.48, d * 0.78), (d * 0.48, d * 0.6), (d * 0.34, d * 0.62),
                                                (d * 0.3, d * 0.4), (d * 0.38, d * 0.45)])
    elif kind == "mexico":
        for k, c in enumerate([(0, 104, 71), (255, 255, 255), (206, 17, 38)]):
            pygame.draw.rect(surf, c, (k * d / 3, 0, d / 3 + 1, d))
        pygame.draw.circle(surf, (140, 90, 40), (d / 2, d / 2), d * 0.1)
    elif kind == "argentina":
        for k, c in enumerate([(116, 172, 223), (255, 255, 255), (116, 172, 223)]):
            pygame.draw.rect(surf, c, (0, k * d / 3, d, d / 3 + 1))
        pygame.draw.circle(surf, (246, 180, 14), (d / 2, d / 2), d * 0.09)
    elif kind == "india":
        for k, c in enumerate([(255, 153, 51), (255, 255, 255), (19, 136, 8)]):
            pygame.draw.rect(surf, c, (0, k * d / 3, d, d / 3 + 1))
        pygame.draw.circle(surf, (0, 0, 128), (d / 2, d / 2), d * 0.11, max(1, int(d * 0.025)))
    elif kind == "swiss":
        surf.fill((213, 43, 30))
        pygame.draw.rect(surf, (255, 255, 255), (d * 0.42, d * 0.2, d * 0.16, d * 0.6))
        pygame.draw.rect(surf, (255, 255, 255), (d * 0.2, d * 0.42, d * 0.6, d * 0.16))
    else:
        surf.fill(SM.hex2rgb(spec) if spec.startswith("#") else (200, 200, 200))


class Skins:
    """A circular, outlined ball image per side, rotated in 6-degree steps and cached."""
    def __init__(self, sides, r):
        self.r, self.base, self.cache = r, [], {}
        d = int(2 * r)
        for s in sides:
            sq = pygame.Surface((d, d))
            paint_skin(sq, s.get("skin") or s["color"], d)
            img = pygame.Surface((d + 6, d + 6), pygame.SRCALPHA)
            mask = pygame.Surface((d, d), pygame.SRCALPHA)
            pygame.draw.circle(mask, (255, 255, 255, 255), (d / 2, d / 2), d / 2)
            sq = sq.convert_alpha() if pygame.display.get_init() and pygame.display.get_surface() else sq
            tmp = pygame.Surface((d, d), pygame.SRCALPHA)
            tmp.blit(sq, (0, 0))
            tmp.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
            img.blit(tmp, (3, 3))
            pygame.draw.circle(img, (255, 255, 255), ((d + 6) / 2, (d + 6) / 2), d / 2 + 1, 3)
            hl = pygame.Surface((d + 6, d + 6), pygame.SRCALPHA)
            pygame.draw.circle(hl, (255, 255, 255, 70), ((d + 6) * 0.36, (d + 6) * 0.34), d * 0.16)
            self.base.append((img, hl))

    def get(self, i, angle):
        step = int(round(math.degrees(angle) / 6)) % 60
        key = (i, step)
        if key not in self.cache:
            img, hl = self.base[i]
            rot = pygame.transform.rotozoom(img, -step * 6, 1.0)
            rot.blit(hl, ((rot.get_width() - hl.get_width()) // 2, (rot.get_height() - hl.get_height()) // 2))
            self.cache[key] = rot
        return self.cache[key]


# ---------------------------------------------------------------- sound
def race_audio(sim, wav_path, seed):
    import wave
    rng = np.random.default_rng(seed)
    buf = np.zeros(int(len(sim["frames"]) / FPS * SM.SR) + SM.SR, np.float32)
    root = 261.63 * 2 ** (random.Random(seed).choice([-3, -2, 0, 2, 3, 5]) / 12)
    phrase = random.Random(seed + 1).choice(SM.PHRASES)
    note, last = 0, -10
    for f, typ, d in sim["events"]:
        at = int(f / FPS * SM.SR)
        if typ in ("peg", "ramp", "slide"):
            if f - last < 3:
                continue
            last = f
            SM.add(buf, at, SM.tone_pluck(SM.scale_freq(root, phrase[note % len(phrase)]), min(0.32, 0.1 + d["v"] / 4000)))
            note += 1
        elif typ == "bump":
            SM.add(buf, at, SM.tone_bell(SM.scale_freq(root, 7 + (note % 3)), 0.28, 0.6))
        elif typ == "spin":
            if f - last < 3:
                continue
            last = f
            SM.add(buf, at, SM.tone_thump(min(0.55, 0.2 + d["v"] / 3000), rng))
        elif typ == "lead":
            SM.add(buf, at, SM.tone_bell(SM.scale_freq(root, 9), 0.22, 0.5))
        elif typ == "finish":
            if d["place"] == 1:
                for k, step in enumerate((5, 7, 9, 10, 12)):
                    SM.add(buf, at + int(k * 0.11 * SM.SR), SM.tone_bell(SM.scale_freq(root, step), 0.42, 2.2))
            elif d["place"] <= 3:
                SM.add(buf, at, SM.tone_bell(SM.scale_freq(root, 5), 0.3, 1.0))
    buf = np.tanh(buf * 1.1) * 0.9
    with wave.open(str(wav_path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SM.SR)
        w.writeframes((buf * 32767).astype(np.int16).tobytes())


# ---------------------------------------------------------------- drawing
def thick_line(surf, color, a, b, w):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    ln = math.hypot(dx, dy) or 1
    nx, ny = -dy / ln * w / 2, dx / ln * w / 2
    pts = [(ax + nx, ay + ny), (bx + nx, by + ny), (bx - nx, by - ny), (ax - nx, ay - ny)]
    pygame.draw.polygon(surf, color, pts)
    pygame.draw.aalines(surf, color, True, pts)
    pygame.draw.aacircle(surf, color, a, w / 2)
    pygame.draw.aacircle(surf, color, b, w / 2)


def glow_line(surf, color, a, b, w):
    thick_line(surf, SM.mix(SM.BG_BOT, color, 0.25), a, b, w + 10)
    thick_line(surf, color, a, b, w)


def render_race(sim, meta, out_mp4, wav):
    pygame.init()
    txt = SM.Text()
    surf = pygame.Surface((W, H))
    bg = SM.background()
    sides = meta["sides"]
    course, frames = sim["course"], sim["frames"]
    roster, r = sim["roster"], sim["r"]
    skins = Skins(sides, r)
    colors = [SM.hex2rgb(s["color"]) for s in sides]
    y_end, win_f = course["y_end"], sim["win_frame"]
    ev_by_f = {}
    for f, typ, d in sim["events"]:
        ev_by_f.setdefault(f, []).append((typ, d))
    rng = random.Random(sim["seed"])
    panel = pygame.Surface((W, PANEL_H), pygame.SRCALPHA)
    for yy in range(PANEL_H):
        a = 235 if yy < PANEL_H - 40 else int(235 * (PANEL_H - yy) / 40)
        pygame.draw.line(panel, (8, 8, 16, a), (0, yy), (W, yy))
    shade = pygame.Surface((W, H), pygame.SRCALPHA)
    shade.fill((0, 0, 0, 205))
    team = len(sides) <= 3
    title = txt.fit(meta["title"].upper(), 980, 96, outline=6)
    question = txt.render(meta["question"].upper(), 56, color=(255, 214, 64), outline=5)
    mode = "FIRST BALL HOME WINS IT FOR ITS TEAM" if team else "FIRST ACROSS THE FINISH WINS"
    subline = txt.fit(f"{mode}  ·  ROUND {meta['round']}", 960, 34, color=(200, 200, 215), outline=3)
    note_img = txt.render(meta["note"].upper(), 30, color=(170, 170, 190), outline=3) if meta.get("note") else None
    parts, ripples, floats, trails = [], [], [], [[] for _ in roster]
    cam = 0.0
    ff = SM.ffmpeg_exe()
    tmp_v = Path(out_mp4).with_suffix(".video.mp4")
    proc = subprocess.Popen([ff, "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo",
                             "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                             "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                             "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(tmp_v)], stdin=subprocess.PIPE)
    win_img = None
    for f, st in enumerate(frames):
        lead = st["order"][0]
        target = st["balls"][lead][1] - CAM_LEAD
        target = max(-PANEL_H + 40, min(target, y_end + 420 - H))
        cam = target if f == 0 else cam + (target - cam) * 0.14
        sy = lambda y: y - cam
        surf.blit(bg, (0, 0))
        # world grid for a sense of speed
        g0 = int((cam // 160) * 160)
        for gy in range(g0, int(cam + H) + 160, 160):
            pygame.draw.line(surf, (26, 26, 46), (WALL_L, sy(gy)), (WALL_R, sy(gy)), 1)
        # (stage names stay in course["labels"] for logs only; viewers never see them)
        # events -> effects
        for typ, d in ev_by_f.get(f, []):
            if typ in ("peg", "bump", "ramp", "spin", "slide") and len(ripples) < 50:
                c = {"peg": C_PEG, "bump": C_BUMP, "ramp": C_RAMP, "spin": C_SPIN, "slide": C_SLIDE}[typ]
                ripples.append([d["x"], d["y"], c, 0])
            elif typ == "finish":
                k = d["k"]
                if d["place"] <= 3:
                    floats.append([d["x"], y_end - 60, ["1ST!", "2ND", "3RD"][d["place"] - 1], 50, 50])
                if d["place"] == 1:
                    for _ in range(110):
                        a, v = rng.uniform(-math.pi, 0), rng.uniform(8, 22)
                        parts.append([d["x"], y_end, v * math.cos(a), v * math.sin(a), 80, 80,
                                      rng.choice([colors[roster[k]], (255, 214, 64), (255, 255, 255)]), rng.uniform(5, 10)])
        # walls
        for x in (WALL_L, WALL_R):
            thick_line(surf, C_WALL, (x, -10), (x, H + 10), 10)
        # static obstacles
        for (x1, y1, x2, y2, rad, c) in course["segs"]:
            if max(y1, y2) + 40 > cam and min(y1, y2) - 40 < cam + H:
                glow_line(surf, c, (x1, sy(y1)), (x2, sy(y2)), 2 * rad)
        for (x, y, pr) in course["pegs"]:
            if cam - 30 < y < cam + H + 30:
                pygame.draw.aacircle(surf, SM.mix(SM.BG_BOT, C_PEG, 0.25), (x, sy(y)), pr + 6)
                pygame.draw.aacircle(surf, C_PEG, (x, sy(y)), pr)
        for (x, y, br) in course["bumps"]:
            if cam - 80 < y < cam + H + 80:
                pygame.draw.aacircle(surf, SM.mix(SM.BG_BOT, C_BUMP, 0.2), (x, sy(y)), br + 10)
                pygame.draw.aacircle(surf, C_BUMP, (x, sy(y)), br)
                pygame.draw.aacircle(surf, SM.mix(C_BUMP, (255, 255, 255), 0.6), (x, sy(y)), br * 0.55, 4)
        for (L, (x, y, ang)) in zip(course["spins"], st["spins"]):
            if cam - 150 < y < cam + H + 150:
                dx, dy = math.cos(ang) * L / 2, math.sin(ang) * L / 2
                glow_line(surf, C_SPIN, (x - dx, sy(y - dy)), (x + dx, sy(y + dy)), 18)
                pygame.draw.aacircle(surf, (40, 40, 60), (x, sy(y)), 7)
        for (L, (x, y)) in zip(course["slides"], st["slides"]):
            if cam - 40 < y < cam + H + 40:
                glow_line(surf, C_SLIDE, (x - L / 2, sy(y)), (x + L / 2, sy(y)), 20)
        # finish line
        fy = sy(y_end)
        if -40 < fy < H + 40:
            sq = 30
            for i in range(int((WALL_R - WALL_L) // sq) + 1):
                for row in range(2):
                    c = (255, 255, 255) if (i + row) % 2 == 0 else (20, 20, 20)
                    pygame.draw.rect(surf, c, (WALL_L + i * sq, fy - sq + row * sq, sq, sq))
            blit_center(surf, txt.render("FINISH", 64, color=(255, 214, 64), outline=5), W / 2, fy + 70)
        # ripples
        for rp in ripples:
            rp[3] += 1
            a = 1 - rp[3] / 14
            if a > 0:
                pygame.draw.aacircle(surf, SM.mix(SM.BG_BOT, rp[2], a), (rp[0], sy(rp[1])), 6 + rp[3] * 3.5, max(2, int(5 * a)))
        ripples[:] = [rp for rp in ripples if rp[3] < 14]
        # trails + balls
        for k, (x, y, ang) in enumerate(st["balls"]):
            tr = trails[k]
            tr.append((x, y))
            del tr[:-8]
            for m, (tx, ty) in enumerate(tr[:-1]):
                a = (m + 1) / len(tr)
                pygame.draw.aacircle(surf, SM.mix(SM.BG_BOT, colors[roster[k]], 0.3 * a), (tx, sy(ty)), r * (0.3 + 0.5 * a))
        for k, (x, y, ang) in enumerate(st["balls"]):
            if -60 < sy(y) < H + 60:
                img = skins.get(roster[k], ang)
                surf.blit(img, (x - img.get_width() / 2, sy(y) - img.get_height() / 2))
        tagged = set(st["order"][:3])
        for k, (x, y, ang) in enumerate(st["balls"]):
            if -60 < sy(y) < H + 60 and (k in tagged or not team):
                size = 30 if k in tagged else 24
                blit_center(surf, txt.render(sides[roster[k]]["name"], size, outline=3), x, sy(y) - r - 20)
        # particles + floats
        for p in parts:
            p[0] += p[2]
            p[1] += p[3]
            p[3] += 0.4
            p[4] -= 1
            a = max(0.0, p[4] / p[5])
            pygame.draw.aacircle(surf, SM.mix(SM.BG_BOT, p[6], a), (p[0], sy(p[1])), max(1, p[7] * (0.5 + a / 2)))
        parts[:] = [p for p in parts if p[4] > 0]
        for fl in floats:
            fl[1] -= 1.5
            fl[3] -= 1
            a = max(0.0, fl[3] / fl[4])
            blit_center(surf, txt.render(fl[2], 54, color=SM.mix((40, 40, 40), (255, 214, 64), a), outline=4), fl[0], sy(fl[1]))
        floats[:] = [fl for fl in floats if fl[3] > 0]
        # progress bar on the right
        bx, b0, b1 = 1050, 470, 1500
        pygame.draw.line(surf, (60, 60, 90), (bx, b0), (bx, b1), 4)
        pygame.draw.aacircle(surf, (255, 214, 64), (bx, b1), 8)
        for k, (x, y, ang) in enumerate(st["balls"]):
            p = max(0.0, min(1.0, y / y_end))
            pygame.draw.aacircle(surf, colors[roster[k]], (bx, b0 + (b1 - b0) * p), 9)
            pygame.draw.aacircle(surf, (255, 255, 255), (bx, b0 + (b1 - b0) * p), 9, 2)
        # top panel: title, question, live top 3
        surf.blit(panel, (0, 0))
        blit_center(surf, title, W / 2, 140)
        blit_center(surf, question, W / 2, 232)
        blit_center(surf, subline, W / 2, 290)
        if note_img is not None:
            blit_center(surf, note_img, W / 2, H - 470)
        xs = [190, 540, 890]
        for place, k in enumerate(st["order"][:3]):
            name = sides[roster[k]]["name"]
            lbl = txt.fit(f"{place + 1}. {name}", 300, 38, color=(255, 255, 255) if place else (255, 214, 64), outline=3)
            img = skins.get(roster[k], 0)
            sc = pygame.transform.smoothscale(img, (34, 34))
            total = 40 + lbl.get_width()
            x0 = xs[place] - total / 2
            surf.blit(sc, (x0, 336 - 17))
            surf.blit(lbl, (x0 + 40, 336 - lbl.get_height() / 2))
        # winner card
        if f >= win_f + int(0.55 * FPS):
            k = f - (win_f + int(0.55 * FPS))
            surf.blit(shade, (0, 0))
            wi = sim["winner"]
            if win_img is None:
                name = txt.fit(sides[wi]["name"].upper(), 960, 170, color=colors[wi] if SM.lum(colors[wi]) > 60 else (255, 255, 255), outline=8)
                big = pygame.transform.smoothscale(skins.base[wi][0], (200, 200))
                big.blit(pygame.transform.smoothscale(skins.base[wi][1], (200, 200)), (0, 0))
                places = []
                for p in sim["places"]:
                    if p not in places:
                        places.append(p)
                podium = "  ·  ".join(f"{['2ND', '3RD'][i]}: {sides[p]['name'].upper()}" for i, p in enumerate(places[1:3]))
                win_img = (txt.render("WINNER", 100, color=(255, 214, 64), outline=7), name, big,
                           txt.fit(podium, 960, 44, color=(220, 220, 235), outline=4) if podium else None)
            sc = min(1.0, 0.55 + k / 14 * 0.45)
            for img, yy in ((win_img[0], 640), (win_img[1], 800)):
                im = pygame.transform.smoothscale(img, (int(img.get_width() * sc), int(img.get_height() * sc)))
                blit_center(surf, im, W / 2, yy)
            surf.blit(win_img[2], (W / 2 - 100, 960 + 10 * math.sin(k / 7)))
            if win_img[3] is not None:
                blit_center(surf, win_img[3], W / 2, 1230)
            if meta.get("series_line"):
                blit_center(surf, txt.render(meta["series_line"], 44, color=(255, 214, 64), outline=4), W / 2, 1300)
        proc.stdin.write(pygame.image.tobytes(surf, "RGB"))
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg (video) failed")
    rr = subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-i", str(tmp_v), "-i", str(wav),
                         "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                         "-ar", "44100", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
                         str(out_mp4)], capture_output=True, text=True)
    tmp_v.unlink(missing_ok=True)
    if rr.returncode != 0:
        raise RuntimeError("ffmpeg (mux) failed: " + rr.stderr[-400:])


def blit_center(surf, img, x, y):
    surf.blit(img, (int(x - img.get_width() / 2), int(y - img.get_height() / 2)))
