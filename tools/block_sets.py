"""Prefab sets and props for the blocky story videos.

A set is built once per scene: static parts, named spots where characters stand, camera bounds,
a default lighting preset, point lights and animated extras (flickering screens, water, fire).
Every set keeps its open side toward +z, where the camera usually is; characters face +z (yaw 0).

    b = build_set(rend, "street", seed=3, opts={"time": "night", "sign": "NO RUNNING"})
    b.items, b.spots["center"], b.light

Story JSON can add props anywhere: {"type": "sign", "text": "FLOOR 0", "at": [0, -6], "y": 6}.
"""
import math

import numpy as np

from blockworld import RX, RY, RZ, S, T, hexrgb, lighting, mix, shade
from block_cast import character, random_style, text_rgba

SET_NAMES = ("street", "town_square", "city", "wall_town", "room", "living_room", "classroom", "hallway",
             "stairwell", "lobby", "tower", "control_room", "forest", "beach", "park", "castle", "lab",
             "void", "stage", "store", "hospital", "cell", "cave", "snow", "desert", "space", "sky_island",
             "underwater", "cafeteria", "office", "farm", "graveyard", "bathroom", "kitchen")


class Builder:
    def __init__(self, rend, seed, opts):
        self.rend, self.opts = rend, opts or {}
        self.rng = np.random.default_rng(seed)
        self.items, self.anim, self.points = [], [], []
        self.spots = {"center": (0, 2, 0), "left": (-4, 2, 0.25), "right": (4, 2, -0.25), "back": (0, -4, 0),
                      "front": (0, 6, 0)}
        self.bounds = (-60, 60, 0.6, 80, -80, 80)
        self.light_name = "day"
        self.floor_y = 0.0

    # --- primitives
    def add(self, mesh, M, col, emis=0.0, gloss=0.1, layer=-1, temis=0.0):
        self.items.append((mesh, M, hexrgb(col) if isinstance(col, str) else tuple(col), emis, gloss, layer, temis))

    def box(self, x, y, z, w, h, d, col, mesh="box", yaw=0.0, emis=0.0, gloss=0.1, layer=-1, temis=0.0):
        """Box whose bottom centre sits at (x, y, z)."""
        self.add(mesh, T(x, y + h / 2, z) @ RY(yaw) @ S(w, h, d), col, emis, gloss, layer, temis)

    def textured(self, key, make):
        return self.rend.layer(key, make)

    def sign(self, x, y, z, w, h, text, fg="#ffffff", bg="#b3261e", yaw=0.0, emis=0.0, border=None):
        lay = self.textured(f"sign:{text}:{fg}:{bg}:{border}", lambda: text_rgba(
            text, fg=tuple(int(v * 255) for v in hexrgb(fg)),
            bg=tuple(int(v * 255) for v in hexrgb(bg)), border=tuple(int(v * 255) for v in hexrgb(border)) if border else None))
        self.add("box", T(x, y + h / 2, z) @ RY(yaw) @ S(w, h, 0.15), hexrgb(bg), emis, 0.2, lay, 1.0 if emis else 0.0)

    def screen(self, x, y, z, w, h, text="", yaw=0.0, col="#9fd3ff", bg="#0b1a2a"):
        lay = self.textured(f"screen:{text}:{col}:{bg}", lambda: text_rgba(
            text, fg=tuple(int(v * 255) for v in hexrgb(col)), bg=tuple(int(v * 255) for v in hexrgb(bg)))) if text else -1
        self.add("box", T(x, y + h / 2, z) @ RY(yaw) @ S(w + 0.3, h + 0.3, 0.3), "#1b1b1f", 0, 0.5)
        self.add("box", T(x, y + h / 2, z) @ RY(yaw) @ T(0, 0, 0.16) @ S(w, h, 0.02), hexrgb(bg), 0.95, 0.6, lay, 1.0)

    def ground(self, col, size=240, y=0.0):
        self.add("box", T(0, y - 0.5, 0) @ S(size, 1, size), hexrgb(col), 0, 0.03)

    def floor(self, x0, x1, z0, z1, col, y=0.0, tiles=None, surf=3.55):
        self.items.append(("box", T((x0 + x1) / 2, y - 0.23, (z0 + z1) / 2) @ S(x1 - x0, 0.5, z1 - z0), hexrgb(col), 0, 0.12,
                           -1, 0.0, surf))
        if tiles and surf < 3.0:  # old-style checker only when the floor isn't tiled already
            c2 = hexrgb(tiles)
            n = 4
            for i in range(int(x0), int(x1), n):
                for j in range(int(z0), int(z1), n):
                    if ((i // n) + (j // n)) % 2 == 0:
                        self.add("box", T(i + n / 2, y + 0.035, j + n / 2) @ S(n, 0.02, n), c2, 0, 0.15)

    def walls(self, x0, x1, z0, h, col, side_depth=None, trim=None):
        """Back wall at z0 and two side walls going from z0 to z0+side_depth (open toward +z)."""
        c = hexrgb(col)
        d = side_depth or 18
        self.box((x0 + x1) / 2, 0, z0 - 0.5, x1 - x0 + 1, h, 1, c, gloss=0.05)
        self.box(x0 - 0.5, 0, z0 + d / 2, 1, h, d, shade(c, 0.95), gloss=0.05)
        self.box(x1 + 0.5, 0, z0 + d / 2, 1, h, d, shade(c, 0.95), gloss=0.05)
        if trim:
            t = hexrgb(trim)
            self.box((x0 + x1) / 2, 0, z0 + 0.05, x1 - x0, 0.6, 0.15, t)
            self.box(x0 + 0.05, 0, z0 + d / 2, 0.15, 0.6, d, t)
            self.box(x1 - 0.05, 0, z0 + d / 2, 0.15, 0.6, d, t)
        self.bounds = (x0 + 1.2, x1 - 1.2, 0.8, h - 0.8, z0 + 1.2, 80)

    def ceiling(self, x0, x1, z0, z1, y, col):
        self.add("box", T((x0 + x1) / 2, y + 0.25, (z0 + z1) / 2) @ S(x1 - x0 + 2, 0.5, z1 - z0), hexrgb(col))

    def window(self, x, y, z, w, h, yaw=0.0, night=False, frame="#f2f2f2"):
        glass = (1.0, 0.85, 0.45) if night else (0.62, 0.8, 0.95)
        self.add("box", T(x, y + h / 2, z) @ RY(yaw) @ S(w + 0.3, h + 0.3, 0.2), hexrgb(frame))
        self.add("box", T(x, y + h / 2, z) @ RY(yaw) @ T(0, 0, 0.06) @ S(w, h, 0.14), glass, 0.9 if night else 0.35, 0.9)
        self.add("box", T(x, y + h / 2, z) @ RY(yaw) @ T(0, 0, 0.14) @ S(0.15, h, 0.05), hexrgb(frame))

    def door(self, x, z, yaw=0.0, col="#7a4b2a", h=7.0, w=3.6, frame="#f0ebe2", knob=True):
        M = T(x, 0, z) @ RY(yaw)
        self.add("box", M @ T(0, h / 2 + 0.15, 0) @ S(w + 0.5, h + 0.3, 0.3), hexrgb(frame))
        self.add("box", M @ T(0, h / 2, 0.12) @ S(w, h, 0.2), hexrgb(col), 0, 0.2)
        if knob:
            self.add("sphere", M @ T(w * 0.35, h * 0.47, 0.3) @ S(0.3), (0.9, 0.75, 0.3), 0, 0.9)

    def tree(self, x, z, s=1.0, kind="round", leaf=None):
        trunk = (0.42, 0.28, 0.16)
        rng = self.rng
        if kind == "pine":
            self.box(x, 0, z, 0.8 * s, 3 * s, 0.8 * s, trunk, mesh="rbox")
            lc = hexrgb(leaf) if leaf else (0.13, 0.38, 0.22)
            for k in range(4):
                w = (5.2 - k * 1.15) * s
                self.box(x, (2.2 + k * 1.7) * s, z, w, 1.9 * s, w, shade(lc, 1 + 0.05 * k), mesh="rbox", yaw=0.4 * k)
        elif kind == "palm":
            for k in range(6):
                self.box(x + 0.25 * k * s, k * 1.3 * s, z, 0.8 * s, 1.35 * s, 0.8 * s, shade(trunk, 1.2), mesh="rbox")
            lc = hexrgb(leaf) if leaf else (0.2, 0.6, 0.25)
            for k in range(5):
                a = k * 2 * math.pi / 5
                self.add("box", T(x + 1.5 * s, 7.8 * s, z) @ RY(a) @ RZ(-0.35) @ T(2.2 * s, 0, 0) @ S(4.5 * s, 0.25 * s, 1.2 * s), lc)
        else:
            h = (3 + rng.random() * 1.5) * s
            self.box(x, 0, z, 1.0 * s, h, 1.0 * s, trunk, mesh="rbox")
            lc = hexrgb(leaf) if leaf else [(0.2, 0.55, 0.25), (0.25, 0.6, 0.22), (0.16, 0.48, 0.2)][rng.integers(3)]
            self.box(x, h - 0.5 * s, z, 4.6 * s, 3.6 * s, 4.6 * s, lc, mesh="rbox", yaw=rng.random())
            self.box(x + 0.6 * s, h + 2.6 * s, z - 0.3 * s, 3.0 * s, 2.0 * s, 3.0 * s, shade(lc, 1.08), mesh="rbox", yaw=rng.random())

    def bush(self, x, z, s=1.0, col=None):
        self.box(x, 0, z, 2.2 * s, 1.5 * s, 2.0 * s, hexrgb(col) if col else (0.2, 0.5, 0.22), mesh="rbox", yaw=self.rng.random())

    def rock(self, x, z, s=1.0, col="#7f8389"):
        self.box(x, -0.2, z, 2.4 * s, 1.6 * s, 2.0 * s, hexrgb(col), mesh="rbox", yaw=self.rng.random() * 3)

    def lamp_post(self, x, z, night=False):
        self.box(x, 0, z, 0.35, 8, 0.35, (0.18, 0.18, 0.2), mesh="cyl")
        self.box(x, 8, z, 1.0, 0.7, 1.0, (1.0, 0.92, 0.65) if night else (0.85, 0.85, 0.8), emis=1.0 if night else 0.2)
        if night and len(self.points) < 3:
            self.points.append({"pos": (x, 7.5, z), "col": (1.0, 0.8, 0.5), "power": 1.4, "radius": 16})

    def house(self, x, z, w=10, d=9, h=7, col=None, roof=None, night=False, yaw=0.0, door_col=None):
        rng = self.rng
        col = hexrgb(col) if col else hexrgb(["#e8d8c3", "#c9dbe8", "#f2e2a8", "#d7e8c9", "#e8c9c9", "#ffffff"][rng.integers(6)])
        roof = hexrgb(roof) if roof else hexrgb(["#8b3a2b", "#3d4f6b", "#5b4636", "#2f5b3d"][rng.integers(4)])
        M = T(x, 0, z) @ RY(yaw)
        self.add("box", M @ T(0, h / 2, 0) @ S(w, h, d), col, 0, 0.05)
        self.add("wedge", M @ T(0, h + 1.6, -d / 4 - 0.2) @ S(w + 0.8, 3.2, d / 2 + 0.6), roof)
        self.add("wedge", M @ T(0, h + 1.6, d / 4 + 0.2) @ RY(math.pi) @ S(w + 0.8, 3.2, d / 2 + 0.6), roof)
        glass = (1.0, 0.85, 0.45) if night else (0.55, 0.72, 0.9)
        for wx in (-w / 3, w / 3):
            self.add("box", M @ T(wx, h * 0.55, d / 2 + 0.05) @ S(1.9, 1.9, 0.12), glass, 0.9 if night else 0.3, 0.8)
        dc = hexrgb(door_col) if door_col else shade(roof, 1.1)
        self.add("box", M @ T(0, 1.75, d / 2 + 0.05) @ S(1.8, 3.5, 0.14), dc)

    def building(self, x, z, w, d, h, col, night=False, win="#9fc3e6", yaw=0.0, rows=None):
        M = T(x, 0, z) @ RY(yaw)
        c = hexrgb(col)
        self.add("box", M @ T(0, h / 2, 0) @ S(w, h, d), c, 0, 0.1)
        g = (1.0, 0.86, 0.5) if night else hexrgb(win)
        nx = max(1, int(w // 3))
        ny = rows or max(1, int(h // 3.2))
        for i in range(nx):
            for j in range(ny):
                if night and self.rng.random() < 0.35:
                    continue
                wx = -w / 2 + (i + 0.5) * w / nx
                self.add("box", M @ T(wx, 2 + j * (h - 2) / ny, d / 2 + 0.03) @ S(w / nx * 0.55, 1.5, 0.06),
                         g, 0.9 if night else 0.25, 0.9)

    def fence(self, x0, x1, z, col="#f4f4f4"):
        c = hexrgb(col)
        for x in np.arange(x0, x1 + 0.01, 1.5):
            self.box(x, 0, z, 0.3, 2.2, 0.3, c)
        self.box((x0 + x1) / 2, 1.5, z, x1 - x0, 0.25, 0.15, c)
        self.box((x0 + x1) / 2, 0.7, z, x1 - x0, 0.25, 0.15, c)

    def bench(self, x, z, yaw=0.0, col="#8a5a35"):
        M = T(x, 0, z) @ RY(yaw)
        self.add("box", M @ T(0, 1.2, 0) @ S(4, 0.3, 1.3), hexrgb(col))
        self.add("box", M @ T(0, 2.2, -0.6) @ S(4, 1.4, 0.25), hexrgb(col))
        for sx in (-1.6, 1.6):
            self.add("box", M @ T(sx, 0.55, 0) @ S(0.3, 1.1, 1.1), (0.2, 0.2, 0.22))

    def table(self, x, z, w=5, d=3, h=2.6, col="#8a5a35", yaw=0.0):
        M = T(x, 0, z) @ RY(yaw)
        self.add("box", M @ T(0, h, 0) @ S(w, 0.3, d), hexrgb(col), 0, 0.3)
        for sx in (-w / 2 + 0.3, w / 2 - 0.3):
            for sz in (-d / 2 + 0.3, d / 2 - 0.3):
                self.add("box", M @ T(sx, h / 2, sz) @ S(0.3, h, 0.3), shade(hexrgb(col), 0.8))

    def chair(self, x, z, yaw=0.0, col="#5b6b7a"):
        M = T(x, 0, z) @ RY(yaw)
        self.add("box", M @ T(0, 1.4, 0) @ S(1.8, 0.25, 1.8), hexrgb(col))
        self.add("box", M @ T(0, 2.5, -0.8) @ S(1.8, 2.0, 0.25), hexrgb(col))
        for sx in (-0.75, 0.75):
            for sz in (-0.75, 0.75):
                self.add("box", M @ T(sx, 0.7, sz) @ S(0.2, 1.4, 0.2), (0.2, 0.2, 0.22))

    def bed(self, x, z, yaw=0.0, col="#4a78c2"):
        M = T(x, 0, z) @ RY(yaw)
        self.add("box", M @ T(0, 0.7, 0) @ S(4.2, 1.4, 7.5), (0.45, 0.3, 0.2))
        self.add("box", M @ T(0, 1.6, 0.4) @ S(4.0, 0.5, 6.4), hexrgb(col), 0, 0.1)
        self.add("rbox", M @ T(0, 1.9, -2.8) @ S(2.8, 0.6, 1.3), (0.96, 0.96, 0.96))
        self.add("box", M @ T(0, 1.8, -3.7) @ S(4.2, 3.6, 0.4), (0.45, 0.3, 0.2))

    def shelf(self, x, z, w=6, h=7, yaw=0.0, items=True):
        M = T(x, 0, z) @ RY(yaw)
        self.add("box", M @ T(0, h / 2, 0) @ S(w, h, 1.6), (0.55, 0.38, 0.24))
        cols = [(0.85, 0.2, 0.2), (0.2, 0.5, 0.85), (0.95, 0.75, 0.2), (0.3, 0.7, 0.35), (0.75, 0.35, 0.8), (0.95, 0.5, 0.2)]
        for j in range(3):
            yy = 0.6 + j * (h - 1) / 3
            self.add("box", M @ T(0, yy, 0.1) @ S(w - 0.3, 0.2, 1.5), (0.45, 0.3, 0.18))
            if items:
                for i in range(int(w // 0.9)):
                    c = cols[self.rng.integers(len(cols))]
                    hh = 0.8 + self.rng.random() * 0.9
                    self.add("box", M @ T(-w / 2 + 0.6 + i * 0.9, yy + 0.1 + hh / 2, 0.2) @ S(0.7, hh, 0.9), c, 0, 0.3)

    def car(self, x, z, yaw=0.0, col=None):
        col = hexrgb(col) if col else hexrgb(["#c0392b", "#2980b9", "#f1c40f", "#ecf0f1", "#27ae60", "#2c3e50"][self.rng.integers(6)])
        M = T(x, 0, z) @ RY(yaw)
        self.add("rbox", M @ T(0, 1.4, 0) @ S(4.2, 1.6, 8.5), col, 0, 0.7)
        self.add("rbox", M @ T(0, 2.9, -0.5) @ S(3.8, 1.6, 4.5), col, 0, 0.7)
        self.add("box", M @ T(0, 2.9, -0.5) @ S(3.9, 1.1, 4.0), (0.25, 0.35, 0.45), 0, 1.0)
        for sx in (-2.0, 2.0):
            for sz in (-2.8, 2.8):
                self.add("cyl", M @ T(sx, 0.8, sz) @ RZ(math.pi / 2) @ S(1.6, 0.6, 1.6), (0.1, 0.1, 0.1))
        self.add("box", M @ T(0, 1.6, 4.27) @ S(3.4, 0.4, 0.05), (1, 0.95, 0.8), 0.8)

    def crowd(self, n, x0, x1, z0, z1, yaw=0.0, act="idle", expr="neutral", style=None):
        """Static background people (they still breathe and blink when rendered as cast)."""
        out = []
        for k in range(n):
            st = random_style(self.rng, **(style or {}))
            out.append({"style": st, "x": float(self.rng.uniform(x0, x1)), "z": float(self.rng.uniform(z0, z1)),
                        "yaw": yaw + float(self.rng.uniform(-0.3, 0.3)), "act": act, "expr": expr,
                        "phase": float(self.rng.random() * 6)})
        return out

    def stars_field(self):
        pass


# ----------------------------------------------------------------------------- prefabs

def _night(o):
    return o.get("time") in ("night", "horror", "void", "alarm", "storm")


def set_street(b, o):
    night = _night(o)
    b.ground("#5d9b4f" if not o.get("ground") else o["ground"])
    b.floor(-80, 80, -9, 0, "#3b3d42", surf=0.5)
    for x in range(-78, 80, 8):
        b.box(x, 0.01, -4.6, 3.5, 0.02, 0.4, "#f2d15b")
    b.floor(-80, 80, 0, 3.5, "#bfbdb6", y=0.3)
    b.floor(-80, 80, -12.5, -9, "#bfbdb6", y=0.3)
    for i, x in enumerate(range(-48, 49, 16)):
        b.house(x, -20, w=11, d=9, h=7, night=night)
        b.tree(x + 8, -14, 0.9)
        if i % 2 == 0:
            b.lamp_post(x + 4, -11, night)
    for x in (-30, 6, 34):
        b.lamp_post(x, 2.8, night)
    b.car(14, -6.5, yaw=math.pi / 2)
    b.fence(-60, 60, 9.5)
    b.spots.update(center=(0, 1.8, 0), left=(-4, 1.8, 0.3), right=(4, 1.8, -0.3), road=(0, -4.5, 0), car=(14, -6.5, 0, 3.7),
                   door=(0, -14.5, 0), far=(0, -14, 0), back=(0, -11, 0))
    b.light_name = "night" if night else "day"


def set_town_square(b, o):
    night = _night(o)
    b.ground("#6aa35a")
    b.floor(-30, 30, -30, 16, "#c9b79c", tiles="#bba88b")
    b.box(0, 0, -10, 9, 1.2, 9, "#9aa5b1", mesh="cyl")
    b.box(0, 1.2, -10, 7.6, 0.2, 7.6, "#4aa3df", mesh="cyl", emis=0.2, gloss=1)
    b.box(0, 1.2, -10, 1.2, 4.5, 1.2, "#9aa5b1", mesh="cyl")
    b.box(0, 5.4, -10, 3.2, 0.6, 3.2, "#9aa5b1", mesh="cyl")
    if o.get("statue", True):
        character(b.items, b.rend, {"skin": "#a9aeb4", "shirt": "#a9aeb4", "pants": "#a9aeb4", "hair": "short",
                                    "hair_color": "#a9aeb4", "shoes": "#a9aeb4"}, 0, -10, 0, "point", 0, "determined", y=6.0)
    names = o.get("shops", ["BAKERY", "TOYS", "BANK", "CAFE", "BOOKS", "MARKET"])
    cols = ["#e8b4a0", "#a0c8e8", "#e8dca0", "#b4e8a0", "#d0a0e8", "#e8c0a0"]
    for i, x in enumerate(range(-25, 26, 10)):
        b.building(x, -30, 9.5, 8, 13 + (i % 3) * 3, cols[i % 6], night)
        b.sign(x, 5.6, -25.9, 7, 1.6, names[i % len(names)], fg="#ffffff", bg=["#c0392b", "#2c3e50", "#16a085", "#8e44ad"][i % 4])
    for x in (-14, 14):
        b.tree(x, -4, 1.0)
        b.bench(x, 4, yaw=0)
        b.lamp_post(x * 1.5, 0, night)
    b.spots.update(center=(0, 2, 0), fountain=(0, -4.5, 0), left=(-5, 2, 0.3), right=(5, 2, -0.3), back=(0, -18, 0))
    b.light_name = "night" if night else "golden"


def set_city(b, o):
    night = _night(o)
    b.ground("#555")
    b.floor(-80, 80, -9, 3, "#2f3136", surf=0.5)
    for x in range(-78, 80, 9):
        b.box(x, 0.01, -3, 4, 0.02, 0.35, "#f5f5f5")
    b.floor(-80, 80, 3, 10, "#a8a8a8", y=0.3)
    b.floor(-80, 80, -16, -9, "#a8a8a8", y=0.3)
    cols = ["#4b5563", "#6b7280", "#7c5c4a", "#3f4d63", "#5a6e7f", "#8a8f99"]
    for i, x in enumerate(range(-60, 61, 13)):
        h = 25 + (i * 37) % 40
        b.building(x, -26, 12, 18, h, cols[i % 6], night)
        b.building(x + 6, 44, 12, 12, 18 + (i * 13) % 20, cols[(i + 2) % 6], night, yaw=math.pi)
    for x in (-20, 0, 20):
        b.lamp_post(x, 8.5, night)
    b.car(-10, -5.5, yaw=math.pi / 2)
    b.car(18, 0, yaw=-math.pi / 2)
    if o.get("billboard"):
        b.sign(0, 18, -16.9, 16, 7, o["billboard"], bg="#111", fg="#ffd400", emis=1.0 if night else 0.4)
    b.spots.update(center=(0, 6, 0), left=(-4, 6, 0.3), right=(4, 6, -0.3), road=(0, -3, 0), back=(0, -13, 0))
    b.light_name = "night" if night else "day"


def set_wall_town(b, o):
    """A town split by a giant wall: the camera side is the poor side, rich towers rise behind the wall."""
    night = _night(o)
    b.ground("#7d8a5a")
    b.floor(-80, 80, -12, 20, o.get("poor_ground", "#8a7b62"))
    b.box(0, 0, -14, 160, o.get("wall_height", 24), 3, o.get("wall_color", "#8d8f94"))
    for x in range(-78, 80, 6):
        b.box(x, o.get("wall_height", 24), -14, 3, 1.4, 3.6, "#7a7c80")
    b.box(0, 0, -12.4, 7, 9, 0.4, "#4a3a2a")
    for i, x in enumerate(range(-60, 61, 14)):
        b.building(x, -34 - (i % 2) * 8, 11, 10, 34 + (i % 3) * 12, o.get("rich_color", "#f4f1ea"), night, win="#bfe3ff")
    for i, x in enumerate((-26, -14, 14, 26)):
        b.house(x, -4 - (i % 2) * 2, 8, 7, 5, col="#8b7d6b", roof="#5a4a3a", night=night)
    for x in (-8, 9):
        b.rock(x, 6, 0.7)
    b.lamp_post(-6, -9, night)
    b.spots.update(center=(0, 4, 0), left=(-4, 4, 0.3), right=(4, 4, -0.3), wall=(0, -10, 0), gate=(0, -11.5, math.pi),
                   back=(0, -8, 0))
    b.light_name = "night" if night else "golden"


def set_room(b, o):
    night = _night(o)
    wall = o.get("wall", "#c9d6e8")
    b.floor(-9, 9, -8, 14, o.get("floor", "#b08a64"))
    b.walls(-9, 9, -8, 11, wall, side_depth=22, trim="#f4f4f4")
    b.ceiling(-9, 9, -8, 14, 11, "#f2f2f2")
    b.window(0, 4, -7.9, 4.5, 3.5, night=night)
    b.bed(-5.4, -3.2, col=o.get("bed", "#4a78c2"))
    b.table(5.4, -6, w=5, d=2.4, h=2.9, col="#8a5a35")
    b.chair(5.4, -3.8, yaw=math.pi)
    b.box(6.6, 3.05, -6.4, 0.8, 1.2, 0.8, "#f2e9a0", mesh="cyl", emis=0.9 if night else 0.2)
    b.box(0, 0.02, 0, 6, 0.06, 4.5, o.get("rug", "#c0504d"))
    b.sign(-8.35, 5, 0, 3, 3.8, o.get("poster", "★"), fg="#ffffff", bg="#2d6cdf", yaw=math.pi / 2)
    b.door(8.4, 3, yaw=-math.pi / 2)
    b.points.append({"pos": (0, 9.5, 0), "col": (1.0, 0.9, 0.7), "power": 0.8 if night else 0.4, "radius": 22})
    b.spots.update(center=(0, 2, 0), bed=(-5.4, 0.0, 0, 1.5), bed_l=(-6.45, 0.0, 0, 1.5), bed_r=(-4.35, 0.0, 0, 1.5), bedside=(-2.2, -1.0, -1.2), desk=(5.4, -3.8, math.pi), door=(6.5, 3, -math.pi / 2),
                   window=(0, -5.5, math.pi), left=(-3.5, 2, 0.3), right=(3.5, 2, -0.3), back=(0, -4.5, 0))
    b.light_name = "indoor_dark" if night else "indoor"


def set_living_room(b, o):
    night = _night(o)
    b.floor(-12, 12, -9, 14, o.get("floor", "#9c7a56"))
    b.walls(-12, 12, -9, 11, o.get("wall", "#e8dcc8"), side_depth=23, trim="#ffffff")
    b.ceiling(-12, 12, -9, 14, 11, "#f4f4f4")
    sofa = hexrgb(o.get("sofa", "#5b7db1"))
    b.box(0, 0, -6.6, 10, 2.0, 3.2, sofa, mesh="rbox")
    b.box(0, 2.0, -7.8, 10, 2.4, 0.9, sofa, mesh="rbox")
    for sx in (-5.3, 5.3):
        b.box(sx, 0, -6.6, 0.9, 3.0, 3.2, shade(sofa, 0.9), mesh="rbox")
    b.table(0, -2.5, w=5, d=2.4, h=1.4, col="#6b4a2f")
    b.screen(-11.3, 3.5, 3, 6, 3.4, o.get("tv", ""), yaw=math.pi / 2)
    b.window(6, 4, -8.9, 4, 3.5, night=night)
    b.window(-6, 4, -8.9, 4, 3.5, night=night)
    b.box(9.5, 0, -6, 1.4, 1.6, 1.4, "#b5651d", mesh="cyl")
    b.box(9.5, 1.6, -6, 2.2, 3.0, 2.2, "#3c8d40", mesh="sphere")
    b.door(11.4, 4, yaw=-math.pi / 2)
    b.points.append({"pos": (0, 9.5, 0), "col": (1.0, 0.88, 0.7), "power": 0.8 if night else 0.35, "radius": 24})
    b.spots.update(center=(0, 3, 0), sofa=(0, -6.2, 0), left=(-4, 3, 0.3), right=(4, 3, -0.3), door=(9.5, 4, -math.pi / 2),
                   tv=(-8, 3, math.pi / 2), back=(0, -4, 0))
    b.light_name = "indoor_dark" if night else "indoor"


def set_classroom(b, o):
    b.floor(-14, 14, -12, 14, o.get("floor", "#c8b08a"))
    b.walls(-14, 14, -12, 12, o.get("wall", "#e9e4c9"), side_depth=26, trim="#6b8e6b")
    b.ceiling(-14, 14, -12, 14, 12, "#f6f6f6")
    b.add("box", T(0, 6, -11.85) @ S(16, 6, 0.2), (0.12, 0.3, 0.2))
    lay = b.textured(f"board:{o.get('board', '')}", lambda: text_rgba(o.get("board", ""), fg=(240, 240, 230), bg=None))
    b.add("box", T(0, 6, -11.7) @ S(15, 5.5, 0.05), (0.12, 0.3, 0.2), 0, 0.1, lay, 0.6)
    b.table(-8, -8, w=5, d=2.6, h=2.8, col="#7a5230")
    for i, x in enumerate((-7, 0, 7)):
        for j, z in enumerate((-3, 2, 7)):
            b.table(x, z, w=3.4, d=2.2, h=2.4, col="#c79a5b")
            b.chair(x, z + 2.0, yaw=math.pi, col="#3d6fb6")
            b.spots[f"desk{j * 3 + i + 1}"] = (x, z + 2.0, math.pi)
    for z in (-6, 2):
        b.window(-13.9, 4, z, 4.5, 4, yaw=math.pi / 2)
    b.door(13.4, -6, yaw=-math.pi / 2)
    b.spots.update(center=(0, -6.5, 0), teacher=(-3, -9, 0), board=(4, -9.5, 0), door=(11.5, -6, -math.pi / 2),
                   left=(-4, -6.5, 0.3), right=(4, -6.5, -0.3), back=(0, -9.5, 0))
    b.light_name = "indoor"


def set_hallway(b, o):
    night = _night(o)
    L = 60
    b.floor(-5, 5, -L, 14, o.get("floor", "#d7d2c8"), tiles=o.get("tiles", "#c9c3b7"))
    b.box(-5.5, 0, -L / 2 + 7, 1, 10, L + 14, o.get("wall", "#e6e1d6"))
    b.box(5.5, 0, -L / 2 + 7, 1, 10, L + 14, o.get("wall", "#e6e1d6"))
    b.box(0, 0, -L - 0.5, 12, 10, 1, shade(hexrgb(o.get("wall", "#e6e1d6")), 0.9))
    b.ceiling(-5, 5, -L, 14, 10, "#f0f0f0")
    for k, z in enumerate(range(-4, -L, -9)):
        b.door(-4.9, z, yaw=math.pi / 2, col=o.get("doors", "#6d8fb3"))
        b.door(4.9, z - 4, yaw=-math.pi / 2, col=o.get("doors", "#6d8fb3"))
        b.box(0, 9.7, z, 3, 0.25, 1.4, (1, 1, 0.95), emis=1.0 if not night or k % 3 else 0.0)
        if o.get("lockers"):
            for dz in (-2.5, -1.5, 1.5, 2.5):
                b.box(-4.6, 0, z + dz, 0.8, 6.5, 0.95, o.get("locker", "#3d6fb6"), gloss=0.5)
    b.bounds = (-4, 4, 0.8, 9.2, -L + 1, 30)
    b.spots.update(center=(0, 0, 0), near=(0, 4, 0), mid=(0, -12, 0), far=(0, -30, 0), left=(-2, 0, 0.3),
                   right=(2, 0, -0.3), back=(0, -8, 0), door=(-3.2, -4, math.pi / 2))
    b.light_name = "indoor_dark" if night else "indoor"


def set_stairwell(b, o):
    wall = o.get("wall", "#5c6470")
    b.floor(-10, 10, -30, 14, o.get("floor", "#3f454d"))
    b.walls(-10, 10, -30, 30, wall, side_depth=44)
    steps = 14
    for k in range(steps):
        b.box(0, 0, -3 - k * 1.3, 8, 0.65 * (k + 1), 1.3, shade(hexrgb(o.get("stairs", "#8b929c")), 1 - 0.01 * k))
    b.box(0, 0, -3 - steps * 1.3 - 5, 20, 0.65 * steps, 10, "#7b838c")
    for side in (-4.3, 4.3):
        for k in range(0, steps, 2):
            b.box(side, 0.65 * (k + 1), -3 - k * 1.3, 0.2, 3.0, 0.2, "#c9a227")
        b.add("box", T(side, 0.65 * steps / 2 + 3, -3 - steps * 1.3 / 2) @ RX(math.atan2(0.65, 1.3)) @ S(0.25, 0.25, steps * 1.46),
              (0.79, 0.64, 0.15), 0, 0.8)
    b.sign(0, 13, -24.8, 9, 3, o.get("sign", "NO ASCENT"), fg="#ffffff", bg="#d0342c")
    b.box(-7, 0, 0, 0.6, 0.1, 0.6, "#000")
    for z in (-3, -15):
        b.box(0, 29.4, z, 4, 0.4, 1.2, (1, 1, 0.9), emis=1.0)
    for k in range(6):
        b.box(-9.2, 0, -26 + k * 6, 0.4, 2.4, 3.6, "#e2b93b" if k % 2 == 0 else "#2b2b2b")
    b.spots.update(center=(0, 2.5, 0), bottom=(0, 1, 0), guard=(3.2, -1.2, 0), top=(0, -26, 0),
                   left=(-4, 2.5, 0.3), right=(4, 2.5, -0.3), back=(0, -1, 0))
    b.top_y = 0.65 * steps
    b.light_name = "indoor_dark"


def set_lobby(b, o):
    """Elevator lobby: elevator doors on the back wall with a floor number above them."""
    b.floor(-12, 12, -10, 14, o.get("floor", "#5a5f66"), tiles=o.get("tiles", "#63686f"))
    b.walls(-12, 12, -10, 14, o.get("wall", "#8a919b"), side_depth=24)
    b.ceiling(-12, 12, -10, 14, 14, "#3a3e44")
    for x in (-5, 5):
        b.box(x, 0, -9.7, 6.4, 9.2, 0.6, "#9aa3ad", gloss=0.9)
        b.box(x - 1.45, 0, -9.3, 2.8, 8.6, 0.3, "#c7ccd2", gloss=1.0)
        b.box(x + 1.45, 0, -9.3, 2.8, 8.6, 0.3, "#c7ccd2", gloss=1.0)
        b.screen(x, 9.8, -9.6, 2.4, 1.6, o.get("number", "1"), col="#ff3b30", bg="#120404")
    b.box(-11.6, 0, 4, 0.6, 0.1, 0.6, "#000")
    for x in (-8, 0, 8):
        b.box(x, 13.6, 0, 3, 0.25, 1.6, (1, 1, 0.92), emis=1.0)
    b.spots.update(center=(0, 1, 0), doors=(-5, -6, math.pi), doors2=(5, -6, math.pi), left=(-4, 1, 0.3),
                   right=(4, 1, -0.3), back=(0, -6, 0))
    b.light_name = "indoor"


def set_tower(b, o):
    """A giant tower seen from outside (good for 'everyone lives in one building' worlds)."""
    night = _night(o)
    b.ground("#5f8f52")
    b.floor(-40, 40, -60, 30, "#b8b2a6")
    tw = 46
    b.add("box", T(0, 210, -60) @ S(tw, 420, tw), hexrgb(o.get("tower_color", "#5c6773")), 0, 0.2)
    rng = b.rng
    for j in range(60):
        for i in range(9):
            if rng.random() < (0.55 if night else 0.2):
                continue
            b.add("box", T(-tw / 2 + 3 + i * 5, 3 + j * 7, -60 + tw / 2 + 0.05) @ S(3.4, 3.2, 0.06),
                  (1.0, 0.88, 0.55) if night else (0.68, 0.82, 0.95), 0.9 if night else 0.25, 0.9)
    for k, x in enumerate((-34, -22, 22, 34)):
        b.house(x, -8 - (k % 2) * 6, 8, 7, 5, night=night)
    for x in (-12, 12):
        b.tree(x, 4, 1.0)
    for k in range(7):
        x, y, z = rng.uniform(-90, 90), rng.uniform(60, 160), rng.uniform(-160, -40)
        b.box(x, y, z, rng.uniform(16, 30), 4, rng.uniform(8, 14), (0.96, 0.97, 1.0), mesh="rbox", emis=0.2)
    b.spots.update(center=(0, 6, 0), left=(-4, 6, 0.3), right=(4, 6, -0.3), base=(0, -30, 0), back=(0, -20, 0))
    b.tall = True
    b.light_name = "night" if night else "golden"


def set_control_room(b, o):
    b.floor(-16, 16, -12, 14, "#1d2026")
    b.walls(-16, 16, -12, 16, "#262a31", side_depth=26)
    b.ceiling(-16, 16, -12, 14, 16, "#16181c")
    texts = o.get("screens", ["LIVE", "CAM 01", "CAM 02", "LIVE", "CAM 07", "FLOOR 1", "LIVE", "CAM 12"])
    k = 0
    for j in range(4):
        for i in range(8):
            b.screen(-12.25 + i * 3.5, 1.5 + j * 2.6, -11.6, 3.1, 2.1, texts[k % len(texts)],
                     col="#8fd3ff" if k % 3 else "#ff6b6b", bg="#0d1b26" if k % 2 else "#14232f")
            k += 1
    b.box(0, 0, -6, 18, 2.6, 2.6, "#3a3f47", gloss=0.6)
    for x in range(-7, 8, 2):
        b.box(x, 2.6, -6.4, 1.2, 0.12, 0.8, ["#e74c3c", "#2ecc71", "#f1c40f"][x % 3], emis=1.0)
    b.points.append({"pos": (0, 6, -8), "col": (0.45, 0.75, 1.0), "power": 1.2, "radius": 26})
    if o.get("hooks"):
        for i in range(10):
            for side in (-15.4, 15.4):
                x0 = side
                b.box(x0, 7, -8 + i * 2.4, 0.4, 0.4, 0.4, "#777")
                b.add("head", T(x0 - 0.6 * np.sign(side), 6.2, -8 + i * 2.4) @ RY(-np.sign(side) * math.pi / 2) @ S(1.3, 1.3, 1.3),
                      hexrgb(o.get("hook_color", "#8c9196")), 0, 0.35)
    b.spots.update(center=(0, 1, 0), console=(0, -3.6, math.pi), left=(-5, 1, 0.3), right=(5, 1, -0.3), back=(0, -9, 0))
    b.light_name = "indoor_dark"


def set_forest(b, o):
    night = _night(o)
    b.ground(o.get("ground", "#3f6b35"))
    b.floor(-2.5, 2.5, -80, 20, "#7a5c3e", y=0.02, surf=0.6)
    rng = b.rng
    for k in range(70):
        x = rng.uniform(-60, 60)
        z = rng.uniform(-90, 4)
        if abs(x) < 5 or (abs(x) < 9 and z > -6):
            continue
        b.tree(x, z, rng.uniform(0.9, 1.6), kind="pine" if rng.random() < 0.55 else "round")
    for k in range(14):
        b.bush(rng.uniform(-25, 25), rng.uniform(-40, 6), rng.uniform(0.7, 1.3))
        b.rock(rng.uniform(-30, 30), rng.uniform(-50, 2), rng.uniform(0.5, 1.2))
    b.spots.update(center=(0, 2, 0), left=(-3.5, 2, 0.3), right=(3.5, 2, -0.3), deep=(0, -22, 0), back=(0, -9, 0))
    b.light_name = "horror" if o.get("time") == "horror" else ("night" if night else "golden")


def set_beach(b, o):
    night = _night(o)
    b.ground("#e9d7a4")
    water = hexrgb(o.get("water", "#2fd3c6"))
    b.add("box", T(0, -0.3, -70) @ S(300, 0.6, 120), water, 0.3, 1.0)
    b.anim.append(lambda items, t: [items.append(("box", T(-60 + ((k * 23 + t * 2.5) % 120), 0.05, -12 - k * 6) @ S(14, 0.06, 0.5),
                                                  (0.85, 0.93, 1.0), 0.6, 0.5, -1, 0)) for k in range(8)])
    for z in range(-10, -40, -3):
        b.box(10, 0, z, 4, 1.2, 2.6, "#8b6b4a")
    b.box(10, 0, -42, 4, 2, 4, "#8b6b4a")
    b.add("rbox", T(18, 0.8, -30) @ RY(0.3) @ S(4, 1.6, 9), (0.85, 0.3, 0.25), 0, 0.4)
    b.box(-22, 0, -14, 4, 16, 4, "#f2f2f2", mesh="cyl")
    for k in range(4):
        b.box(-22, 3 + k * 4, -14, 4.2, 1.2, 4.2, "#d63a2f", mesh="cyl")
    b.box(-22, 16, -14, 3, 2.4, 3, (1, 0.95, 0.7), mesh="cyl", emis=1.0 if night else 0.3)
    b.tree(-10, 2, 1.0, kind="palm")
    b.tree(14, 8, 1.1, kind="palm")
    b.spots.update(center=(0, 2, 0), shore=(0, -6, 0), dock=(10, -36, 0), left=(-4, 2, 0.3), right=(4, 2, -0.3),
                   back=(0, -7, 0))
    b.light_name = "night" if night else ("sunset" if o.get("time") == "sunset" else "golden")


def set_park(b, o):
    night = _night(o)
    b.ground("#5fa04e")
    b.floor(-3, 3, -60, 20, "#c9b28a", y=0.02, surf=0.6)
    for x in (-14, -7):
        b.box(x, 0, -12, 0.4, 8, 0.4, "#c0392b")
    b.box(-10.5, 7.6, -12, 7.4, 0.4, 0.4, "#c0392b")
    for x in (-12, -9):
        b.box(x, 3.0, -12, 0.12, 4.6, 0.12, "#999")
        b.box(x, 2.5, -12, 1.6, 0.25, 1.0, "#333")
    b.add("box", T(12, 3.2, -14) @ RX(0.6) @ S(2.2, 0.3, 9), (0.95, 0.75, 0.15), 0, 0.6)
    b.box(12, 0, -19, 3, 6, 3, "#2e86c1")
    b.add("cyl", T(-18, 0.05, 6) @ S(14, 0.1, 10), (0.25, 0.55, 0.85), 0.2, 1.0)
    for x, z in ((-25, -25), (22, -28), (28, 2), (-30, -2), (5, -35)):
        b.tree(x, z, 1.2)
    b.bench(6, 6, yaw=-0.3)
    b.lamp_post(-5, 4, night)
    b.spots.update(center=(0, 3, 0), swings=(-10.5, -9.5, 0), slide=(12, -8, 0), slide_top=(12, -19, 0, 6.0),
                   swing_l=(-12, -12, 0, 1.75), swing_r=(-9, -12, 0, 1.75), bench=(6, 6.6, -0.3),
                   left=(-4, 3, 0.3), right=(4, 3, -0.3), back=(0, -10, 0))
    b.light_name = "night" if night else "day"


def set_castle(b, o):
    b.floor(-16, 16, -26, 14, "#8d8a85", tiles="#7f7c77")
    b.walls(-16, 16, -26, 22, "#76726b", side_depth=40)
    b.box(0, 0.02, -6, 6, 0.06, 40, "#a3162a")
    b.box(0, 0, -24, 10, 2, 5, "#6d6a65")
    b.box(0, 2, -24, 4.2, 2.2, 3.4, "#b8860b", gloss=0.9)
    b.box(0, 4.2, -25.4, 4.2, 6, 0.8, "#b8860b", gloss=0.9)
    b.box(0, 4.6, -24.8, 3, 4.6, 0.3, "#7a0f1f")
    for z in (-18, -8, 2):
        for x in (-11, 11):
            b.box(x, 0, z, 2.6, 22, 2.6, "#9a968f", mesh="cyl")
            b.box(x - np.sign(x) * 3.6, 7, z - 3, 0.4, 0.8, 0.4, "#5a4632")
            b.box(x - np.sign(x) * 3.6, 7.8, z - 3, 0.7, 0.9, 0.7, (1.0, 0.6, 0.15), emis=1.0)
    for x in (-7, 7):
        b.add("box", T(x, 12, -25.3) @ S(4, 9, 0.2), (0.62, 0.08, 0.12))
    b.points.append({"pos": (-7, 8, -10), "col": (1.0, 0.6, 0.25), "power": 1.3, "radius": 22})
    b.points.append({"pos": (7, 8, -10), "col": (1.0, 0.6, 0.25), "power": 1.3, "radius": 22})
    b.spots.update(center=(0, -6, 0), throne=(0, -24.2, 0), left=(-5, -10, 0.3), right=(5, -10, -0.3),
                   guard_l=(-8, -18, 0.6), guard_r=(8, -18, -0.6), back=(0, -18, 0))
    b.spots["throne"] = (0, -23.6, 0, 2.2)
    b.light_name = "indoor_dark"


def set_lab(b, o):
    b.floor(-16, 16, -14, 14, "#dfe4ea", tiles="#d2d8df")
    b.walls(-16, 16, -14, 14, "#cfd6de", side_depth=28)
    b.ceiling(-16, 16, -14, 14, 14, "#eef1f4")
    for x in (-8, 8):
        b.table(x, -2, w=6, d=3, h=3.0, col="#e8ecef")
        for k in range(4):
            c = [(0.2, 0.9, 0.4), (0.3, 0.6, 1.0), (1.0, 0.4, 0.8), (1.0, 0.8, 0.2)][k]
            b.box(x - 2.2 + k * 1.4, 3.15, -2, 0.6, 1.2, 0.6, c, mesh="cyl", emis=0.7, gloss=1.0)
    b.box(0, 0, -11, 5, 1, 5, "#7f8c8d", mesh="cyl")
    b.box(0, 1, -11, 4, 8, 4, o.get("tube", "#7fe0ff"), mesh="cyl", emis=0.6, gloss=1.0)
    b.box(0, 9, -11, 5, 1.2, 5, "#7f8c8d", mesh="cyl")
    b.screen(-10, 6, -13.5, 7, 4, o.get("screen", "EXPERIMENT 7"), col="#7fffb0", bg="#082015")
    b.points.append({"pos": (0, 5, -9), "col": hexrgb(o.get("tube", "#7fe0ff")), "power": 1.4, "radius": 20})
    b.spots.update(center=(0, 2, 0), tube=(0, -11, 0), machine=(0, -7.5, 0), left=(-4, 2, 0.3), right=(4, 2, -0.3),
                   back=(0, -7, 0))
    b.light_name = "indoor"


def set_void(b, o):
    b.floor(-60, 60, -60, 60, o.get("floor", "#111114"))
    b.points.append({"pos": (0, 12, 2), "col": hexrgb(o.get("spot", "#fff4dd")), "power": 2.2, "radius": 18})
    b.add("cyl", T(0, 0.02, 1) @ S(9, 0.04, 9), (0.32, 0.31, 0.3))
    b.spots.update(center=(0, 1, 0), left=(-3, 1, 0.3), right=(3, 1, -0.3), back=(0, -3, 0))
    b.light_name = "void"


def set_stage(b, o):
    b.floor(-30, 30, -30, 30, "#2b2024")
    b.box(0, 0, -12, 30, 3, 14, "#5a3a28", gloss=0.4)
    b.box(0, 0, -19.5, 34, 22, 1, "#8b0f1a")
    for x in (-15.5, 15.5):
        b.box(x, 3, -12, 4, 19, 1, "#a01422")
    b.box(0, 19, -12, 34, 3, 1, "#a01422")
    if o.get("banner"):
        b.sign(0, 15, -18.8, 18, 3, o["banner"], fg="#ffd34d", bg="#3b0a10")
    for j in range(5):
        for i in range(-6, 7):
            b.chair(i * 2.6, 4 + j * 3.2, yaw=math.pi, col="#7a1020")
    b.points.append({"pos": (0, 14, -6), "col": (1.0, 0.95, 0.8), "power": 2.0, "radius": 20})
    b.points.append({"pos": (-10, 12, -4), "col": (0.8, 0.5, 1.0), "power": 0.8, "radius": 18})
    b.spots.update(center=(0, -9, 0), stage_left=(-6, -10, 0.3), stage_right=(6, -10, -0.3), left=(-4, -9, 0.3),
                   right=(4, -9, -0.3), audience=(0, 4.6, math.pi), back=(0, -15, 0))
    for k in ("center", "stage_left", "stage_right", "left", "right", "back"):
        b.spots[k] = (*b.spots[k][:3], 3.0)
    b.light_name = "indoor_dark"


def set_bathroom(b, o):
    """A public-restroom / home bathroom: tiled walls, sinks with a mirror, a stall, a hand dryer spot."""
    tile = o.get("wall", "#cfe0dc")
    b.floor(-12, 12, -8, 14, o.get("floor", "#9aa7a4"))
    b.walls(-12, 12, -8, 11, tile, side_depth=22, trim="#e8eeec")
    b.ceiling(-12, 12, -8, 14, 11, "#f2f4f3")
    for i in range(-11, 12, 2):  # tile grout lines
        b.box(i, 0, -7.95, 0.05, 11, 0.02, shade(hexrgb(tile), 0.86))
    for j in range(1, 11, 2):
        b.box(0, j, -7.95, 24, 0.05, 0.02, shade(hexrgb(tile), 0.86))
    b.box(-4, 0, -6.6, 9, 3.4, 2.6, "#e9ecee", mesh="rbox")  # vanity
    for sx in (-6.2, -1.8):
        b.box(sx, 3.25, -6.4, 2.6, 0.3, 1.8, "#ffffff", mesh="rbox", gloss=0.8)
        b.box(sx, 3.6, -7.4, 0.25, 1.0, 0.25, "#b9c0c6", mesh="cyl", gloss=0.9)
    b.box(-4, 4.6, -7.9, 8, 4.2, 0.1, "#bcd3e0", gloss=0.95)  # mirror
    b.box(7.5, 0, -6, 5, 8, 0.25, "#7f9fb3")  # stall walls and door
    b.box(5.1, 0, -3.5, 0.25, 8, 5, "#7f9fb3")
    b.points.append({"pos": (0, 9.8, 0), "col": (0.92, 1.0, 0.96), "power": 0.55, "radius": 24})
    b.spots.update(center=(0, 2, 0), sink=(-4, -4.6, 0, 3.4), counter=(-4, -5.6, 0, 3.4), wall=(2.2, -7.0, 0),
                   stall=(7.5, -3, 0), left=(-4, 2, 0.3), right=(4, 2, -0.3), back=(0, -4.5, 0))
    b.light_name = "indoor"


def set_kitchen(b, o):
    """A home kitchen: counter with a sink, upper cabinets, a fridge, a window."""
    night = _night(o)
    b.floor(-12, 12, -8, 14, o.get("floor", "#d9cbb2"))
    b.walls(-12, 12, -8, 11, o.get("wall", "#f1e6d2"), side_depth=22, trim="#ffffff")
    b.ceiling(-12, 12, -8, 14, 11, "#f6f4ef")
    b.box(-1, 0, -6.5, 16, 3.4, 3.0, o.get("cabinets", "#6f8fa8"), mesh="rbox")
    b.box(-1, 3.4, -6.5, 16.4, 0.3, 3.2, o.get("counter", "#e8e2d8"), mesh="box", gloss=0.6)
    b.box(-3, 3.45, -6.3, 3.4, 0.1, 2.0, "#a9b2b8", gloss=0.9)  # sink
    b.box(-3, 3.7, -7.6, 0.3, 1.6, 0.3, "#b9c0c6", mesh="cyl", gloss=0.9)
    b.box(-1, 6.8, -7.4, 16, 3.0, 1.3, o.get("cabinets", "#6f8fa8"), mesh="rbox")
    b.window(3.5, 4.6, -7.9, 4, 2.2, night=night)
    b.box(9.5, 0, -5.8, 3.6, 8.4, 3.4, "#eef1f3", mesh="rbox", gloss=0.6)  # fridge
    b.box(8.3, 3.0, -4.05, 0.2, 2.2, 0.2, "#9aa3ad")
    b.points.append({"pos": (0, 9.5, 0), "col": (1.0, 0.94, 0.82), "power": 0.8 if night else 0.45, "radius": 24})
    b.spots.update(center=(0, 2, 0), counter=(1.5, -5.6, 0, 3.7), sink=(-3, -5.2, 0, 3.7), fridge=(9.5, -3.5, 0),
                   left=(-4, 2, 0.3), right=(4, 2, -0.3), back=(0, -4.5, 0))
    b.light_name = "indoor_dark" if night else "indoor"


def set_store(b, o):
    b.floor(-16, 16, -14, 14, "#e9e6df", tiles="#dcd8cf")
    b.walls(-16, 16, -14, 12, o.get("wall", "#f2efe6"), side_depth=28)
    b.ceiling(-16, 16, -14, 14, 12, "#ffffff")
    for x in (-10, -3.5, 3.5):
        b.shelf(x, -8, w=5.5, h=6.5)
        b.shelf(x, -3, w=5.5, h=6.5, yaw=math.pi)
    b.box(11, 0, -2, 4, 3.2, 8, "#c0392b")
    b.box(11, 3.2, -2, 4.2, 0.2, 8.2, "#ecf0f1")
    b.box(11, 3.4, -4, 1.6, 1.2, 1.4, "#2c3e50")
    b.sign(0, 9, -13.8, 12, 2.4, o.get("sign", "SUPER MART"), fg="#ffffff", bg="#27ae60")
    for x in (-8, 0, 8):
        b.box(x, 11.6, 0, 6, 0.25, 1.2, (1, 1, 1), emis=1.0)
    b.spots.update(center=(0, 3, 0), counter=(11, 3.5, math.pi / 2), cashier=(13.8, -2, -math.pi / 2),
                   aisle=(-6.8, -5.5, 0), left=(-4, 3, 0.3), right=(4, 3, -0.3), back=(0, 0, 0))
    b.light_name = "indoor"


def set_hospital(b, o):
    b.floor(-14, 14, -12, 14, "#e3eef0", tiles="#d6e3e6")
    b.walls(-14, 14, -12, 12, "#d4ebe7", side_depth=26, trim="#9fc9c2")
    b.ceiling(-14, 14, -12, 14, 12, "#ffffff")
    for x in (-7, 7):
        b.bed(x, -6.5, col="#dfe9f5")
        b.box(x + 3.4, 0, -9.5, 0.2, 6, 0.2, "#aaa")
        b.screen(x + 3.4, 5.4, -9.3, 2.2, 1.6, "♥ 72", col="#55ff88", bg="#041208")
        b.add("box", T(x + 5.2, 4, -4) @ S(0.15, 8, 7), (0.6, 0.8, 0.85))
    b.spots.update(center=(0, 3, 0), bed=(-7, -3.3, 0, 1.5), bed2=(7, -3.3, 0, 1.5), left=(-3, 2, 0.3), right=(3, 2, -0.3),
                   back=(0, -4, 0))
    b.light_name = "indoor"


def set_cell(b, o):
    b.floor(-12, 12, -10, 14, "#6c6f73")
    b.walls(-12, 12, -10, 12, "#83878c", side_depth=24)
    b.ceiling(-12, 12, -10, 14, 12, "#5f6266")
    for x in np.arange(-11.5, 11.6, 1.15):
        b.box(x, 0, 6, 0.28, 12, 0.28, "#3b3d40", mesh="cyl", gloss=0.8)
    b.box(0, 11, 6, 24, 0.6, 0.4, "#3b3d40")
    b.box(-7, 0, -7, 6, 1.6, 3, "#555")
    b.box(-7, 1.6, -7, 5.6, 0.4, 2.6, "#a9a9a9")
    b.window(0, 7, -9.9, 2.5, 2, frame="#3b3d40")
    b.points.append({"pos": (0, 9, -6), "col": (0.9, 0.95, 1.0), "power": 0.8, "radius": 16})
    b.bounds = (-11, 11, 0.8, 11, -9, 40)
    b.spots.update(center=(0, 1, 0), bunk=(-7, -6.6, 0), bars=(0, 4.8, 0), outside=(0, 9, math.pi), left=(-4, 1, 0.3),
                   right=(4, 1, -0.3), back=(0, -6, 0))
    b.light_name = "indoor_dark"


def set_cave(b, o):
    b.ground("#3b3532")
    rng = b.rng
    for k in range(40):
        a = rng.uniform(0, math.pi)
        r = rng.uniform(16, 26)
        b.box(math.cos(a) * r * 1.3, -2, -math.sin(a) * r - 4, rng.uniform(5, 10), rng.uniform(8, 26), rng.uniform(5, 10),
              "#4a423d", mesh="rbox", yaw=rng.random() * 3)
    for k in range(10):
        c = hexrgb(o.get("crystal", "#7fdcff"))
        x, z = rng.uniform(-14, 14), rng.uniform(-18, -4)
        b.add("box", T(x, 1.4, z) @ RZ(rng.uniform(-0.4, 0.4)) @ RY(rng.random() * 3) @ S(0.9, 3.2, 0.9), c, 0.9, 1.0)
    b.points.append({"pos": (0, 4, -10), "col": hexrgb(o.get("crystal", "#7fdcff")), "power": 1.6, "radius": 24})
    b.spots.update(center=(0, 2, 0), deep=(0, -14, 0), left=(-4, 2, 0.3), right=(4, 2, -0.3), back=(0, -8, 0))
    b.light_name = "horror"


def set_snow(b, o):
    night = _night(o)
    b.ground("#f2f5f8")
    rng = b.rng
    for k in range(30):
        x, z = rng.uniform(-60, 60), rng.uniform(-70, -6)
        if abs(x) > 6:
            b.tree(x, z, rng.uniform(0.9, 1.5), kind="pine", leaf="#2f5d47")
            b.box(x, 2.0, z, 3.4, 0.5, 3.4, "#ffffff", mesh="rbox")
    for k, (r, y) in enumerate(((2.6, 1.2), (2.0, 3.4), (1.5, 5.2))):
        b.add("sphere", T(-9, y, -4) @ S(r), (0.98, 0.98, 1.0))
    b.box(-9, 5.2, -3.2, 0.3, 0.3, 1.2, "#e67e22")
    b.house(14, -14, 10, 8, 6, col="#8b5a3c", roof="#ffffff", night=night)
    b.anim.append(lambda items, t: [items.append(("box", T(((k * 37.3) % 80) - 40 + math.sin(t + k) * 0.8,
                                                           (30 - (t * 3 + k * 7.7) % 30), ((k * 19.1) % 40) - 30) @ S(0.18),
                                                  (1, 1, 1), 0.8, 0, -1, 0)) for k in range(160)])
    b.spots.update(center=(0, 2, 0), snowman=(-6, -1.5, 0), cabin=(14, -8, 0), left=(-4, 2, 0.3), right=(4, 2, -0.3),
                   back=(0, -8, 0))
    b.light_name = "night" if night else "day"


def set_desert(b, o):
    b.ground("#e3c07a")
    rng = b.rng
    for k in range(10):
        b.add("sphere", T(rng.uniform(-120, 120), -6, rng.uniform(-160, -40)) @ S(rng.uniform(40, 70), 18, rng.uniform(30, 50)),
              (0.88, 0.72, 0.45))
    for k in range(4):
        w = 40 - k * 10
        b.box(-40, k * 7, -80, w, 7, w, "#d9b26a")
    for k in range(6):
        x, z = rng.uniform(-30, 30), rng.uniform(-30, -6)
        if abs(x) > 5:
            b.box(x, 0, z, 1.2, 5, 1.2, "#3e8e41", mesh="rbox")
            b.box(x + 1.1, 2, z, 1.4, 0.8, 0.8, "#3e8e41", mesh="rbox")
            b.box(x + 1.5, 2, z, 0.8, 2.2, 0.8, "#3e8e41", mesh="rbox")
    b.spots.update(center=(0, 2, 0), left=(-4, 2, 0.3), right=(4, 2, -0.3), back=(0, -8, 0))
    b.light_name = "golden"


def set_space(b, o):
    b.ground("#9a9a9e")
    rng = b.rng
    for k in range(18):
        x, z = rng.uniform(-60, 60), rng.uniform(-80, 0)
        r = rng.uniform(3, 9)
        b.add("cyl", T(x, 0.02, z) @ S(r, 0.06, r * 0.9), (0.62, 0.62, 0.65))
        b.add("cyl", T(x, 0.05, z) @ S(r * 0.75, 0.06, r * 0.7), (0.52, 0.52, 0.55))
    b.add("sphere", T(60, 70, -220) @ S(60), (0.25, 0.5, 0.9), 0.55, 0.4)
    b.add("sphere", T(58, 75, -190) @ S(30, 10, 20), (0.95, 0.97, 1.0), 0.5)
    if o.get("flag", True):
        b.box(6, 0, -6, 0.2, 6, 0.2, "#ddd")
        b.box(7.4, 4.4, -6, 2.6, 1.6, 0.06, o.get("flag_color", "#e74c3c"))
    b.spots.update(center=(0, 2, 0), left=(-4, 2, 0.3), right=(4, 2, -0.3), back=(0, -8, 0))
    b.light_name = "space"


def set_sky_island(b, o):
    b.add("rbox", T(0, -4, -6) @ S(44, 8, 40), (0.36, 0.66, 0.32))
    b.add("rbox", T(0, -11, -6) @ RY(0.5) @ S(34, 10, 30), (0.5, 0.36, 0.24))
    b.add("rbox", T(0, -19, -6) @ RY(0.9) @ S(18, 10, 16), (0.45, 0.32, 0.22))
    for x, z in ((-14, -16), (12, -18), (16, 2)):
        b.tree(x, z, 1.1)
    b.house(-2, -18, 9, 7, 6)
    rng = b.rng
    clouds = [(rng.uniform(-120, 120), rng.uniform(-40, 30), rng.uniform(-160, 40), rng.uniform(14, 30)) for _ in range(16)]
    b.anim.append(lambda items, t: [items.append(("rbox", T(x + t * 1.2, y, z) @ S(w, 5, w * 0.6), (0.98, 0.98, 1.0), 0.35, 0, -1, 0))
                                    for x, y, z, w in clouds if abs(z) > 30 or abs(x) > 30])
    b.ground_none = True
    b.spots.update(center=(0, 2, 0), edge=(0, 12, 0), left=(-4, 2, 0.3), right=(4, 2, -0.3), back=(0, -10, 0))
    b.light_name = "day"


def set_underwater(b, o):
    b.ground("#c2b280")
    rng = b.rng
    for k in range(40):
        x, z = rng.uniform(-50, 50), rng.uniform(-60, 0)
        if abs(x) < 5:
            continue
        h = rng.uniform(3, 9)
        b.box(x, 0, z, 0.6, h, 0.6, (0.2, 0.6, 0.3), emis=0.1)
    for k in range(8):
        b.rock(rng.uniform(-30, 30), rng.uniform(-40, -4), rng.uniform(0.8, 2.0), col="#6b6f5a")
    fish = [(rng.uniform(-30, 30), rng.uniform(3, 14), rng.uniform(-40, -6), rng.uniform(1, 3), rng.integers(4)) for _ in range(18)]
    cols = [(1.0, 0.55, 0.1), (1.0, 0.85, 0.2), (0.3, 0.7, 1.0), (1.0, 0.4, 0.6)]
    b.anim.append(lambda items, t: [items.append(("rbox", T(((x + t * sp * 3 + 50) % 100) - 50, y + math.sin(t * 2 + x) * 0.4, z)
                                                  @ S(1.4, 0.8, 0.5), cols[c], 0.2, 0.5, -1, 0)) for x, y, z, sp, c in fish])
    b.spots.update(center=(0, 2, 0), left=(-4, 2, 0.3), right=(4, 2, -0.3), back=(0, -8, 0))
    b.light_name = "underwater"


def set_cafeteria(b, o):
    b.floor(-18, 18, -14, 14, "#e5ddd0", tiles="#d8cfbf")
    b.walls(-18, 18, -14, 12, "#f0e1c0", side_depth=28, trim="#d35400")
    b.ceiling(-18, 18, -14, 14, 12, "#ffffff")
    for x in (-9, 0, 9):
        for z in (-6, 1):
            b.table(x, z, w=6, d=2.6, h=2.4, col="#5d8aa8")
            for dz in (-1.9, 1.9):
                b.box(x, 0, z + dz, 6, 1.4, 1.0, "#3d5a6c")
    b.box(0, 0, -12, 24, 3.2, 2.4, "#bdc3c7", gloss=0.8)
    b.sign(0, 7, -13.8, 10, 2.2, o.get("sign", "LUNCH"), fg="#ffffff", bg="#d35400")
    b.spots.update(center=(0, 4, 0), table=(0, -3.2, math.pi), left=(-4, 4, 0.3), right=(4, 4, -0.3), back=(0, -9, 0))
    b.light_name = "indoor"


def set_office(b, o):
    b.floor(-16, 16, -14, 14, "#8e9aa6")
    b.walls(-16, 16, -14, 12, "#e9ecef", side_depth=28)
    b.ceiling(-16, 16, -14, 14, 12, "#f8f9fa")
    for x in (-9, 0, 9):
        for z in (-8, -1):
            b.table(x, z, w=5, d=2.6, h=2.7, col="#f4f4f4")
            b.screen(x, 2.85, z - 0.6, 1.8, 1.2, "", bg="#1d3557")
            b.chair(x, z + 1.8, yaw=math.pi, col="#2d3436")
    for x in (-10, 0, 10):
        b.window(x, 4, -13.9, 6, 5)
    b.spots.update(center=(0, 4, 0), desk=(0, 0.8, math.pi), boss=(0, -11.5, 0), left=(-4, 4, 0.3), right=(4, 4, -0.3),
                   back=(0, -11, 0))
    b.light_name = "indoor"


def set_farm(b, o):
    night = _night(o)
    b.ground("#6aa84f")
    b.box(-14, 0, -18, 14, 9, 12, "#b03a2e")
    b.add("wedge", T(-14, 11.5, -21.2) @ S(14.8, 5, 6.6), (0.35, 0.3, 0.3))
    b.add("wedge", T(-14, 11.5, -14.8) @ RY(math.pi) @ S(14.8, 5, 6.6), (0.35, 0.3, 0.3))
    b.box(-14, 0, -11.9, 5, 6, 0.2, "#f4f4f4")
    for k in range(6):
        b.box(10 + (k % 3) * 3, 0, -10 - (k // 3) * 6, 2.6, 1.2, 4.5, "#e1b84c")
    b.fence(-30, 30, -2)
    for x, z in ((24, -24), (-30, -30)):
        b.tree(x, z, 1.2)
    b.spots.update(center=(0, 3, 0), barn=(-14, -9, 0), field=(13, -6, 0), left=(-4, 3, 0.3), right=(4, 3, -0.3),
                   back=(0, -8, 0))
    b.light_name = "night" if night else "golden"


def set_graveyard(b, o):
    b.ground("#3d4a35")
    rng = b.rng
    for i in range(-3, 4):
        for j in range(4):
            x, z = i * 5 + rng.uniform(-0.5, 0.5), -6 - j * 6
            if abs(x) < 2:
                continue
            b.add("rbox", T(x, 1.4, z) @ RZ(rng.uniform(-0.12, 0.12)) @ S(2.2, 2.8, 0.6), (0.55, 0.56, 0.58))
    b.fence(-25, 25, -32, col="#222")
    for x in (-18, 18):
        b.tree(x, -36, 1.4, leaf="#2b2b2b")
    b.spots.update(center=(0, 2, 0), left=(-3, 2, 0.3), right=(3, 2, -0.3), back=(0, -10, 0))
    b.light_name = "horror"


PREFABS = {name: globals()[f"set_{name}"] for name in SET_NAMES}


# ----------------------------------------------------------------------------- extra props

def add_prop(b, p):
    """Story props: {"type": ..., "at": spot name or [x, z], "y": 0, "yaw": 0, "size": 1, "text": ..., "color": ...}"""
    at = p.get("at", "back")
    if isinstance(at, str) and "," in at:
        x, z = (float(v) for v in at.split(",")[:2])
    elif isinstance(at, str):
        x, z = b.spots.get(at, b.spots["back"])[:2]
    else:
        x, z = float(at[0]), float(at[1])
    y = float(p.get("y", 0))
    yaw = float(p.get("yaw", 0))
    s = float(p.get("size", 1))
    col = p.get("color")
    t = p.get("type", "box")
    if t == "sign":
        b.sign(x, y or 6, z, 6 * s, 2.2 * s, p.get("text", ""), fg=p.get("fg", "#ffffff"), bg=col or "#b3261e", yaw=yaw,
               emis=0.6 if p.get("glow") else 0.0)
    elif t == "screen":
        b.screen(x, y or 5, z, 5 * s, 3 * s, p.get("text", ""), yaw=yaw, col=p.get("fg", "#8fd3ff"), bg=col or "#0b1a2a")
    elif t == "door":
        b.door(x, z, yaw=yaw, col=col or "#7a4b2a")
    elif t == "portal":
        c = hexrgb(col or "#9b59b6")
        b.anim.append(lambda items, tt, x=x, y=y, z=z, c=c, s=s: [
            items.append(("cyl", T(x, y + 4 * s, z) @ RX(math.pi / 2) @ RY(tt * (1.5 + k)) @ S((6 - k * 1.3) * s, 0.2, (8 - k * 1.6) * s),
                          mix(c, (1, 1, 1), k * 0.2), 1.0, 0.5, -1, 0)) for k in range(4)])
        b.points.append({"pos": (x, y + 4 * s, z + 2), "col": c, "power": 1.6, "radius": 18})
    elif t == "orb":
        c = hexrgb(col or "#7fd8ff")
        b.anim.append(lambda items, tt, x=x, y=y, z=z, c=c, s=s: items.append(
            ("sphere", T(x, (y or 3) + 0.3 * math.sin(tt * 2), z) @ S(1.4 * s * (1 + 0.05 * math.sin(tt * 6))), c, 1.0, 1.0, -1, 0)))
        b.points.append({"pos": (x, (y or 3) + 1, z + 1), "col": c, "power": 1.4, "radius": 14})
    elif t == "chest":
        b.box(x, y, z, 3 * s, 2 * s, 2 * s, col or "#8b5a2b", yaw=yaw)
        b.box(x, y + 2 * s, z, 3.1 * s, 0.8 * s, 2.1 * s, "#a0682f", yaw=yaw, mesh="rbox")
        b.box(x, y + 1.6 * s, z + 1.02 * s, 0.5 * s, 0.7 * s, 0.1, "#f1c40f", yaw=yaw, gloss=1)
    elif t == "cage":
        for k in range(12):
            a = k * math.pi / 6
            b.box(x + math.cos(a) * 2.6 * s, y, z + math.sin(a) * 2.6 * s, 0.2, 7 * s, 0.2, "#444", mesh="cyl", gloss=0.8)
        b.box(x, y + 7 * s, z, 5.6 * s, 0.4, 5.6 * s, "#444", mesh="cyl")
        b.box(x, y, z, 5.6 * s, 0.3, 5.6 * s, "#444", mesh="cyl")
    elif t == "money":
        for k in range(int(10 * s)):
            b.box(x + b.rng.uniform(-2, 2) * s, y + k * 0.25, z + b.rng.uniform(-1, 1) * s, 1.6, 0.25, 0.8, "#3faa55",
                  yaw=b.rng.random() * 3)
    elif t == "cake":
        b.box(x, y, z, 3 * s, 1.4 * s, 3 * s, col or "#f7c6d9", mesh="cyl")
        b.box(x, y + 1.4 * s, z, 2.2 * s, 1.2 * s, 2.2 * s, "#ffffff", mesh="cyl")
        for k in range(5):
            b.box(x - 0.8 * s + k * 0.4 * s, y + 2.6 * s, z, 0.12, 0.7, 0.12, "#5dade2")
            b.box(x - 0.8 * s + k * 0.4 * s, y + 3.3 * s, z, 0.16, 0.25, 0.16, (1, 0.8, 0.3), emis=1.0)
    elif t == "trophy":
        b.box(x, y, z, 1.6 * s, 0.6 * s, 1.6 * s, "#5d4037")
        b.box(x, y + 0.6 * s, z, 0.4 * s, 1.4 * s, 0.4 * s, "#f1c40f", gloss=1)
        b.box(x, y + 2.0 * s, z, 1.8 * s, 1.8 * s, 1.8 * s, "#f1c40f", mesh="cyl", gloss=1)
    elif t == "statue":
        character(b.items, b.rend, {"skin": col or "#d4af37", "shirt": col or "#d4af37", "pants": col or "#d4af37",
                                    "hair": p.get("hair", "short"), "hair_color": col or "#d4af37", "shoes": col or "#d4af37",
                                    "size": s}, x, z, yaw, p.get("pose", "point"), 0, p.get("face", "determined"), y=y + 1.5)
        b.box(x, y, z, 4 * s, 1.5, 3 * s, "#9a968f")
    elif t == "tree":
        b.tree(x, z, s, kind=p.get("kind", "round"))
    elif t == "house":
        b.house(x, z, 10 * s, 8 * s, 6 * s, col=col, yaw=yaw)
    elif t == "car":
        b.car(x, z, yaw=yaw, col=col)
    elif t == "rock":
        b.rock(x, z, s)
    elif t == "crate":
        b.box(x, y, z, 2.5 * s, 2.5 * s, 2.5 * s, col or "#b9844f", yaw=yaw)
    elif t == "table":
        b.table(x, z, col=col or "#8a5a35", yaw=yaw)
    elif t == "bed":
        b.bed(x, z, yaw=yaw, col=col or "#4a78c2")
    elif t == "chair":
        b.chair(x, z, yaw=yaw, col=col or "#5b6b7a")
    elif t == "bench":
        b.bench(x, z, yaw=yaw)
    elif t == "lamp":
        b.lamp_post(x, z, True)
    elif t == "fire":
        b.anim.append(lambda items, tt, x=x, y=y, z=z, s=s: [items.append(
            ("box", T(x + 0.3 * math.sin(tt * 9 + k), y + 0.5 + k * 0.7 * s, z) @ RY(tt * 3 + k) @ S((1.6 - k * 0.35) * s),
             (1.0, 0.75 - k * 0.15, 0.2), 1.0, 0, -1, 0)) for k in range(4)])
        b.points.append({"pos": (x, y + 2, z + 1), "col": (1.0, 0.55, 0.2), "power": 1.6, "radius": 16})
    elif t == "boat":
        b.add("rbox", T(x, y + 0.8, z) @ RY(yaw) @ S(4 * s, 1.6 * s, 9 * s), hexrgb(col or "#c0392b"), 0, 0.4)
    elif t == "wall":
        b.box(x, y, z, 30 * s, 14 * s, 1.5, col or "#8d8f94", yaw=yaw)
    elif t == "phone_big":
        b.box(x, y, z, 3 * s, 5.5 * s, 0.4, "#111", yaw=yaw, gloss=1)
        b.box(x, y + 0.3, z + 0.21, 2.6 * s, 4.9 * s, 0.02, col or "#5dade2", yaw=yaw, emis=0.9)
    elif t == "light":
        b.points.append({"pos": (x, y or 6, z), "col": hexrgb(col or "#ffffff"), "power": float(p.get("power", 1.5)),
                         "radius": float(p.get("radius", 18))})
    elif t == "text3d":
        b.sign(x, y or 8, z, 10 * s, 3 * s, p.get("text", ""), fg=p.get("fg", "#ffffff"), bg=col or "#000000", yaw=yaw,
               emis=0.8)
    else:
        b.box(x, y, z, 2 * s, 2 * s, 2 * s, col or "#999999", yaw=yaw, mesh="rbox")


def build_set(rend, name, seed=0, opts=None):
    b = Builder(rend, seed, opts)
    fn = PREFABS.get(name, set_void)
    fn(b, b.opts)
    for p in b.opts.get("props", []):
        add_prop(b, p)
    if b.opts.get("lava"):  # the floor is lava: a glowing sheet over the ground with slow bubbles
        x0, x1, _, _, z0, z1 = b.bounds
        x0, x1, z0, z1 = max(x0, -70), min(x1, 70), max(z0, -70), min(z1, 40)
        b.nonsolid = getattr(b, "nonsolid", set()) | {len(b.items)}  # you can't stand on lava
        b.lava_top = 0.5
        b.items.append(("box", T((x0 + x1) / 2, 0.25, (z0 + z1) / 2) @ S(x1 - x0 + 4, 0.5, z1 - z0 + 4), (0.9, 0.22, 0.04),
                        0.42, 0.6, -1, 0.0, 0.9))
        rng = np.random.default_rng(7)
        bub = [(rng.uniform(x0, x1), rng.uniform(z0, z1), rng.uniform(0, 3)) for _ in range(60)]
        b.anim.append(lambda items, t: [items.append(("sphere", T(x, 0.5, z) @ S(0.3 + 0.9 * ((t + ph) % 1.6) / 1.6),
                                                      (1.0, 0.6, 0.15), 0.8, 0.3, -1, 0)) for x, z, ph in bub])
        b.points.append({"pos": (0, 2.5, 0), "col": (1.0, 0.4, 0.1), "power": 1.8, "radius": 40})
    for k, v in (b.opts.get("spots") or {}).items():
        b.spots[k] = (float(v[0]), float(v[1]), float(v[2]) if len(v) > 2 else 0.0)
    lt = b.opts.get("time")
    if lt in ("day", "golden", "sunset", "night", "horror", "alarm", "magic", "void", "white", "underwater", "space",
              "indoor", "indoor_dark", "overcast", "storm"):
        if lt in ("day", "golden", "sunset") and b.light_name.startswith("indoor"):
            pass
        elif lt == "night" and b.light_name.startswith("indoor"):
            b.light_name = "indoor_dark"
        else:
            b.light_name = lt
    if b.opts.get("light"):
        b.light_name = b.opts["light"]
    return b
