#!/usr/bin/env python3
"""Animated 3D fact films: the smooth, glossy toy-3D look of the "How it really runs" reels (tools/explainer.py),
used for fact videos (the user's call, Dec 17, 2026: fact videos should be a short animated film, not pictures).

One continuous camera journey along a track, no hard cuts. A little guide germ floats along the track instead of
the video card; beside it stand animated toy props for the fact (a sponge with a face, a magnifier full of germs,
a microwave, a bin...). On top: the opening title (small spaced kicker over one huge word with a lime period),
labels with leader lines, fact badges, and 2-3 word captions with the key word in a blue box.
Everything is drawn by code on the workspace's software OpenGL: free, no AI pictures.

    python tools/fact_film.py check  <film.json>
    python tools/fact_film.py stills <film.json> --out <dir>
    python tools/fact_film.py make   <film.json> --out queue      # writes a fact sidecar (campaign facts, kind fact)

A film is JSON:
{"title": "...", "kicker": "FACT A DAY", "word": "Sponges", "topic": "home", "mood": "wholesome",
 "caption": "...", "caption_style": "tease",
 "track": [[x, z], ...],
 "stations": [{"id": "sp", "kind": "sponge", "at": 0.06, "mood": "smile"}, ...],
 "beats": [{"say": "One sentence with one *key* word.", "at": 0.05, "cam": "behind",
            "labels": [{"text": "USED SPONGE", "on": "sp"}], "badge": {"text": "54 BILLION", "color": "yellow"},
            "face": {"sp": "shock"}, "sfx": "pop@0.3", "fact": "the claim, checked"}],
 "facts": [{"claim": "...", "sources": ["https://...", "https://..."]}]}
Station kinds: model (build any object, below), sponge magnifier toilet zoo microwave bin, plus every explainer kind.
A model: {"id": "egg", "kind": "model", "at": 0.3, "scale": 1.0, "anim": "bob|hop|spin|wobble|pulse|pop|none",
          "parts": [{"shape": "rbox|box|sphere|cyl|wedge", "at": [x, y, z], "size": [w, h, d], "color": "#f5e6c8",
                     "rot": [rx, ry, rz] (degrees), "glow": 0..1}],
          "face": {"at": [x, y, z], "size": 1.0} (optional cartoon eyes and mouth on the +z front),
          "fx": "germs|sparkles|steam|bubbles|confetti|drops", "fx_at": [x, y, z], "mood": "smile"}
  Units: the base disc is about 5.6 x 4.4; keep a model about 4 wide and 1-5 tall, standing on y 0, its front
  facing +z (toward the camera in hero shots). Soft toy colours; a few big simple parts read best.
Faces (sponge, bin's new sponge): smile shock worried sad happy. A beat's "face" sets a station's face from then on.
Cameras: hero (or hero:<station id>: the prop framed from the front, centred) behind side front station high low wide.
"""
import argparse
import json
import math
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import explainer as ex  # noqa: E402  (track, camera journey, overlays, toy look)
import blockworld as bw  # noqa: E402
import block_story as bs  # noqa: E402

ROOT = ex.ROOT
T, item, box, smooth01 = ex.T, ex.item, ex.box, ex.smooth01
WHITE, SOFT, PALE, SKY, BLUE, NAVY, LIME = ex.WHITE, ex.SOFT, ex.PALE, ex.SKY, ex.BLUE, ex.NAVY, ex.LIME
YELLOW, SCRUB, PORE = (1.0, 0.82, 0.28), (0.3, 0.72, 0.42), (0.86, 0.66, 0.16)
INKC = (0.08, 0.09, 0.14)
GERM_COLS = [(0.55, 0.86, 0.25), (0.62, 0.42, 0.92), (0.25, 0.7, 0.95), (1.0, 0.55, 0.3), (0.95, 0.4, 0.62)]
NEW_KINDS = ("sponge", "magnifier", "toilet", "zoo", "microwave", "bin", "model")
SHAPES = ("box", "rbox", "sphere", "cyl", "wedge")
ANIMS = ("none", "bob", "hop", "spin", "wobble", "pulse", "pop")
FX = ("germs", "sparkles", "steam", "bubbles", "confetti", "drops")
KINDS = ex.KINDS + NEW_KINDS
FACES = ("smile", "shock", "worried", "sad", "happy")
TOPS = {"sponge": 3.4, "magnifier": 5.4, "toilet": 3.6, "zoo": 3.6, "microwave": 3.4, "bin": 3.4}


# ----------------------------------------------------------------------------- cartoon parts

def germ(F, x, y, z, r, col, t, seed=0, look=(0.0, 0.0), grow=1.0):
    """A cute round germ: a squishy body, a few nubs, two big eyes looking toward +z."""
    if grow <= 0.01:
        return []
    r = r * grow
    sq = 1 + 0.08 * math.sin(t * 6.0 + seed * 1.7)
    bob = 0.08 * r * math.sin(t * 3.1 + seed)
    G = F @ T(x, y + bob, z)
    out = [item("sphere", G @ bw.S(r * sq, r / sq, r * sq), col, gloss=0.7)]
    for k in range(5):
        a = seed * 0.9 + k * 2 * math.pi / 5
        out.append(item("sphere", G @ T(r * 0.95 * math.cos(a), r * 0.95 * math.sin(a) * 0.8, -0.2 * r) @ bw.S(r * 0.28),
                        tuple(c * 0.85 for c in col), gloss=0.6))
    for sx in (-1, 1):
        ex_, ey = sx * r * 0.36, r * 0.22
        out.append(item("sphere", G @ T(ex_, ey, r * 0.78) @ bw.S(r * 0.3, r * 0.34, r * 0.2), WHITE, gloss=0.8))
        out.append(item("sphere", G @ T(ex_ + look[0] * r * 0.08, ey + look[1] * r * 0.08, r * 0.92) @ bw.S(r * 0.15),
                        INKC, gloss=0.9))
    return out


def blink(t, seed=0.0):
    ph = (t + seed) % 3.4
    return 0.12 if ph < 0.12 else 1.0


def face(F, x, y, z, s, mood, t, seed=0.0):
    """Big cartoon eyes and a mouth on a flat front at z (facing +z)."""
    out = []
    b = blink(t, seed)
    look = 0.05 * math.sin(t * 0.7 + seed)
    for sx in (-1, 1):
        ex_ = x + sx * 0.42 * s
        eh = (0.36 if mood != "shock" else 0.44) * s
        out.append(item("sphere", F @ T(ex_, y, z) @ bw.S(0.3 * s, eh * b, 0.12 * s), WHITE, gloss=0.85))
        if b > 0.5:
            pr = (0.13 if mood != "shock" else 0.1) * s
            out.append(item("sphere", F @ T(ex_ + look * s, y - 0.04 * s, z + 0.08 * s) @ bw.S(pr, pr * 1.1, 0.06 * s),
                            INKC, gloss=0.9))
            out.append(item("sphere", F @ T(ex_ + look * s + 0.05 * s, y + 0.04 * s, z + 0.12 * s) @ bw.S(0.035 * s),
                            WHITE, emis=0.6))
        tilt = {"worried": 0.35, "sad": 0.3, "shock": -0.12, "happy": -0.15, "smile": -0.1}[mood] * -sx
        out.append(item("box", F @ T(ex_, y + 0.5 * s + (0.06 * s if mood == "shock" else 0), z + 0.04 * s) @ bw.RZ(tilt)
                        @ bw.S(0.32 * s, 0.07 * s, 0.05 * s), INKC))
    my = y - 0.55 * s
    if mood == "shock":
        out.append(item("sphere", F @ T(x, my, z) @ bw.S(0.17 * s, 0.22 * s, 0.06 * s), (0.35, 0.08, 0.12)))
    else:
        curve = {"smile": 1, "happy": 1.4, "worried": -0.5, "sad": -1}[mood]
        for k in range(7):  # a curved mouth from small beads
            u = (k - 3) / 3
            out.append(item("sphere", F @ T(x + u * 0.3 * s, my - curve * 0.12 * s * (1 - u * u), z) @ bw.S(0.06 * s),
                            INKC))
        if mood == "happy":
            out.append(item("sphere", F @ T(x, my - 0.1 * s, z - 0.01) @ bw.S(0.18 * s, 0.1 * s, 0.05 * s), (0.35, 0.08, 0.12)))
    for sx in (-1, 1):  # cheeks
        out.append(item("sphere", F @ T(x + sx * 0.72 * s, my + 0.18 * s, z - 0.02) @ bw.S(0.13 * s, 0.08 * s, 0.03 * s),
                        (1.0, 0.55, 0.5)))
    return out


def sponge(F, x, y, z, s, mood, t, dirt=0.0, seed=0.0, tilt=0.0):
    """A kitchen sponge with a face; dirt 0..1 darkens it a little."""
    G = F @ T(x, y, z) @ bw.RZ(tilt)
    col = tuple(c * (1 - 0.25 * dirt) for c in YELLOW)
    out = [item("rbox", G @ T(0, 0.75 * s, 0) @ bw.S(2.8 * s, 1.5 * s, 1.8 * s), col, gloss=0.35),
           item("rbox", G @ T(0, 1.68 * s, 0) @ bw.S(2.8 * s, 0.36 * s, 1.8 * s), SCRUB, gloss=0.3)]
    rng = np.random.default_rng(7)
    for k in range(12):  # pores on the sides and front corners
        px, py = rng.uniform(-1.25, 1.25), rng.uniform(0.15, 1.35)
        if abs(px) < 0.95 and py > 0.25:
            continue
        out.append(item("sphere", G @ T(px * s, py * s, 0.9 * s) @ bw.S(0.09 * s, 0.07 * s, 0.03 * s), PORE))
    out += face(G, 0, 0.92 * s, 0.92 * s, 0.75 * s, mood, t, seed)
    return out


def ring(F, cx, cy, cz, R, thick, col, n=28, **kw):
    out = []
    for k in range(n):
        a = k * 2 * math.pi / n
        out.append(item("rbox", F @ T(cx + R * math.cos(a), cy + R * math.sin(a), cz) @ bw.RZ(a)
                        @ bw.S(thick, 2 * math.pi * R / n * 1.15, thick), col, **kw))
    return out


def sparkle(F, x, y, z, t, seed):
    ph = (t * 1.3 + seed) % 1.6
    k = max(0.0, math.sin(ph / 1.6 * math.pi))
    if k < 0.05:
        return []
    return [item("box", F @ T(x, y, z) @ bw.RZ(0.785) @ bw.S(0.06 + 0.22 * k, 0.06 + 0.22 * k, 0.04), (1, 1, 0.85), emis=1.0)]


def effect(F, kind, cx, cy, cz, t, a, on):
    """Looping effects around a point: germs pop out, sparkles twinkle, steam/bubbles rise, confetti falls, drops drip."""
    out = []
    if on <= 0.01:
        return out
    if kind == "germs":
        for k in range(7):
            ang = k * 0.9 + t * 0.5
            g = pop_scale(smooth01(on * 7 - k))
            out += germ(F, cx + 1.6 * math.cos(ang), cy + 0.4 * math.sin(ang * 1.4), cz + 0.5 * math.sin(ang), 0.3,
                        GERM_COLS[k % 5], t, seed=k, grow=g)
    elif kind == "sparkles":
        for k in range(6):
            out += sparkle(F, cx + 1.5 * math.cos(k * 1.7), cy + 0.8 * math.sin(k * 2.3), cz + 0.4, t, k * 0.37)
    elif kind in ("steam", "bubbles"):
        for k in range(7):
            ph = (t * (0.6 if kind == "steam" else 0.45) + k / 7) % 1.0
            r = (0.22 + 0.35 * ph) if kind == "steam" else 0.16 + 0.06 * (k % 3)
            col = (1, 1, 1) if kind == "steam" else (0.75, 0.9, 1.0)
            out.append(item("sphere", F @ T(cx + 0.5 * math.sin(k * 2.1 + ph * 3), cy + ph * 2.6, cz + 0.2 * k % 0.6)
                            @ bw.S(r * on), col, emis=0.3, gloss=0.9 if kind == "bubbles" else 0.2))
    elif kind == "confetti":
        for k in range(18):
            ph = (t * 0.35 + k / 18) % 1.0
            out.append(item("box", F @ T(cx + 2.2 * math.sin(k * 2.7), cy + 2.5 - ph * 3.5, cz + 0.6 * math.cos(k))
                            @ bw.RZ(t * 3 + k) @ bw.RX(t * 2 + k) @ bw.S(0.16 * on, 0.08 * on, 0.02),
                            [LIME, (1, 0.85, 0.3), BLUE, (1, 0.5, 0.6)][k % 4], emis=0.3))
    elif kind == "drops":
        for k in range(5):
            ph = (t * 0.7 + k / 5) % 1.0
            out.append(item("sphere", F @ T(cx - 1 + 0.5 * k, cy - ph * 2.2, cz) @ bw.S(0.1 * on, 0.16 * on, 0.1 * on),
                            (0.45, 0.7, 1.0), gloss=0.95))
    return out


# ----------------------------------------------------------------------------- stations

class Station(ex.Station):
    def __init__(self, spec, track):
        super().__init__(spec, track)
        self.mood = spec.get("mood", "smile")
        self.spec = spec
        self.moods = []  # (time, mood) set by beats
        self.events = []  # start times of the beats that show this station (its animation runs on these)

    def ev(self, k):
        if not self.events:
            return self.t_arr + 2.5 * k
        return self.events[k] if k < len(self.events) else self.events[-1] + 2.5 * (k - len(self.events) + 1)

    def items(self, t):
        base = item("cyl", self.F @ T(0, -0.05, 0) @ bw.S(5.6, 0.18, 4.4), WHITE, gloss=0.35)
        return [base] + getattr(self, "build_" + self.kind)(t - (self.events[0] if self.events else self.t_arr), t)

    def mood_at(self, t):
        m = self.mood
        for t0, mm in self.moods:
            if t >= t0:
                m = mm
        return m

    def anchor(self, sub=None):
        if self.kind == "model":
            return self.local(0, self.top(), 0)
        if self.kind in TOPS:
            return self.local(0, TOPS[self.kind], 0)
        return super().anchor(sub)

    def build_sponge(self, a, t):
        F, out = self.F, []
        hop = 0.25 * max(0.0, math.sin(min(max(a + 0.6, 0), 1.2) / 1.2 * math.pi))
        out += sponge(F, 0, 0.18 + hop, 0, 1.0, self.mood_at(t), t, dirt=0.6, seed=self.at * 10)
        n = int(smooth01((a + 0.2) / 2.2) * 8)  # germs pop out around it
        spots = [(-1.7, 2.3, 0.6), (1.6, 2.5, 0.7), (-0.9, 3.1, 0.2), (0.8, 3.3, 0.3), (2.1, 1.1, 0.9),
                 (-2.2, 1.0, 0.8), (0.0, 3.8, -0.2), (-1.4, 3.7, -0.4)]
        for k in range(8):
            g = smooth01((a + 0.2 - k * 0.28) / 0.25)
            if k < n + 1 and g > 0:
                x, y, z = spots[k]
                out += germ(F, x, y, z, 0.34, GERM_COLS[k % 5], t, seed=k, grow=pop_scale(g))
        return out

    def build_magnifier(self, a, t):
        F = self.F @ T(0, 0, 0)
        out = sponge(F, -0.4, 0.18, -0.6, 0.55, "worried", t, dirt=0.6, seed=3)
        sw = 0.25 * math.sin(t * 0.9)
        G = F @ T(0.5, 3.3 + 0.12 * math.sin(t * 1.4), 0.6) @ bw.RZ(sw * 0.3)
        out += ring(G, 0, 0, 0, 1.75, 0.32, NAVY, gloss=0.8)
        out.append(item("rbox", G @ bw.RZ(0.7) @ T(0, -2.65, 0) @ bw.S(0.42, 1.6, 0.42), NAVY, gloss=0.7))
        out.append(item("cyl", G @ T(0, 0, -0.08) @ bw.RX(math.pi / 2) @ bw.S(3.4, 0.08, 3.4), (0.84, 0.94, 1.0), emis=0.25,
                        gloss=0.95))
        fill = smooth01((a + 0.6) / 1.8)
        rng = np.random.default_rng(11)
        pts = [(rng.uniform(-1.3, 1.3), rng.uniform(-1.3, 1.3)) for _ in range(40)]
        pts = [p for p in pts if p[0] ** 2 + p[1] ** 2 < 1.35 ** 2][:22]
        for k, (px, py) in enumerate(pts):
            g = smooth01((fill * len(pts) - k) / 1.5)
            jx, jy = 0.06 * math.sin(t * 2.3 + k), 0.06 * math.cos(t * 2.0 + k * 1.3)
            out += germ(G, px + jx, py + jy, 0.15 + 0.02 * (k % 3), 0.27, GERM_COLS[k % 5], t, seed=k, grow=g)
        return out

    def build_toilet(self, a, t):
        F, out = self.F, []
        X = 1.35
        out += [item("cyl", F @ T(X, 0.6, 0) @ bw.S(1.6, 1.2, 2.0), WHITE, gloss=0.8),
                item("cyl", F @ T(X, 1.25, 0.15) @ bw.S(2.1, 0.18, 2.5), WHITE, gloss=0.85),
                item("cyl", F @ T(X, 1.33, 0.15) @ bw.S(1.5, 0.06, 1.85), (0.62, 0.8, 0.98), emis=0.15),
                box(F, X, 1.0, -1.25, 2.0, 2.0, 0.7, WHITE, gloss=0.8),
                item("rbox", F @ T(X, 2.3, -1.0) @ bw.RX(-0.25) @ bw.S(2.1, 0.16, 1.0), SOFT, gloss=0.8)]
        out += sponge(F, -1.45, 0.18, 0.2, 0.62, self.mood_at(t), t, dirt=0.6, seed=5)
        for k, sx in enumerate((-0.45, 0.45)):  # an "=" between them
            out.append(box(F, 0, 1.25 + sx * 0.6, 0.6, 0.9, 0.22, 0.22, LIME, emis=0.35))
        g = smooth01((a + 0.3) / 1.4)
        for k in range(5):
            for side, cx in ((0, -1.45), (1, X)):
                ang = t * 0.9 + k * 1.256 + side
                out += germ(F, cx + 1.25 * math.cos(ang), 2.6 + 0.35 * math.sin(ang * 1.3), 0.4 + 0.4 * math.sin(ang), 0.24,
                            GERM_COLS[(k + side) % 5], t, seed=k + side * 5, grow=smooth01((g * 5 - k) / 1.2))
        return out

    def build_zoo(self, a, t):
        """A shelf of many different germs popping in one after another: the variety."""
        F, out = self.F, [box(self.F, 0, 0.0, -0.4, 5.0, 0.3, 1.6, WHITE), box(self.F, 0, 1.75, -0.4, 5.0, 0.22, 1.6, WHITE)]
        g = smooth01((a + 0.5) / 2.2) * 10
        for k in range(10):
            row, col = divmod(k, 5)
            x, y = -2.0 + col * 1.0, 0.75 + row * 1.75
            r = 0.3 + 0.08 * ((k * 7) % 3)
            out += germ(F, x, y, -0.2, r, GERM_COLS[(k * 3) % 5] if k % 2 else tuple(0.6 * c + 0.4 * w for c, w in
                        zip(GERM_COLS[k % 5], (1, 1, 1))), t, seed=k, grow=pop_scale(smooth01(g - k)))
        return out

    def build_microwave(self, a, t):
        """Beat 1: door open, sponge inside, then the door shuts and it runs (glow, spin). Beat 2: ding, the door
        opens, steam. Beat 3: the tough germs grow back."""
        F, out = self.F, []
        e0, e1, e2 = self.ev(0), self.ev(1), self.ev(2)
        on = smooth01((t - e0 - 1.0) / 0.3) * (1 - smooth01((t - e1 - 0.1) / 0.3))
        door = 1.7 * (1 - smooth01((t - e0 - 0.5) / 0.5)) + 1.7 * smooth01((t - e1 - 0.3) / 0.5)
        glow = (1.0, 0.78, 0.42)
        out += [box(F, -0.5, 0, 0, 3.4, 0.25, 2.6, WHITE, gloss=0.6), box(F, -0.5, 2.55, 0, 3.4, 0.25, 2.6, WHITE, gloss=0.6),
                box(F, -2.1, 0, 0, 0.2, 2.8, 2.6, WHITE, gloss=0.6), box(F, 1.7, 0, 0, 1.0, 2.8, 2.6, WHITE, gloss=0.6),
                box(F, 1.7, 0.25, 1.3, 0.85, 2.3, 0.08, SOFT, mesh="box"),
                item("cyl", F @ T(1.7, 1.9, 1.36) @ bw.RX(math.pi / 2) @ bw.S(0.42, 0.08, 0.42), NAVY)]
        for k in range(3):
            out.append(box(F, 1.7, 0.5 + k * 0.32, 1.36, 0.5, 0.14, 0.04, LIME if on > 0.5 and k == int(t * 3) % 3 else PALE,
                           mesh="box", emis=0.6 if on > 0.5 else 0.0))
        inner = tuple(0.55 + 0.4 * on * c for c in glow)
        out.append(box(F, -0.5, 0.25, -1.2, 3.2, 2.3, 0.2, inner, mesh="box", emis=0.2 + 0.5 * on))
        out.append(box(F, -0.5, 0.2, 0, 3.2, 0.06, 2.4, inner, mesh="box", emis=0.1 + 0.4 * on))
        hinge = F @ T(-2.15, 1.4, 1.32) @ bw.RY(door)
        out.append(item("rbox", hinge @ T(1.55, 0, 0.05) @ bw.S(3.1, 2.5, 0.14), PALE, gloss=0.8))
        out.append(item("box", hinge @ T(1.55, 0, 0.13) @ bw.S(2.4, 1.8, 0.02), tuple(0.3 + 0.55 * on * c for c in glow),
                        emis=0.1 + 0.45 * on, gloss=0.95))
        out.append(item("cyl", F @ T(-0.5, 0.32, 0.3) @ bw.S(1.9, 0.06, 1.9), WHITE, gloss=0.9))
        S = F @ T(-0.5, 0.36, 0.3) @ bw.RY(math.sin(t * 2.0) * 0.5 * on)
        dirt = 0.6 * (1 - smooth01((t - e1) / 0.5)) + 0.6 * smooth01((t - e2 - 0.3) / 1.5)
        out += sponge(S, 0, 0, 0, 0.55, self.mood_at(t), t, dirt=dirt, seed=8)
        steam = smooth01((t - e1 - 0.4) / 0.3) * (1 - smooth01((t - e1 - 3.0) / 0.8))
        for k in range(6):
            ph = (t * 0.7 + k / 6) % 1.0
            if steam > 0.05:
                out.append(item("sphere", F @ T(-0.5 + 0.5 * math.sin(k * 2.1 + ph * 3), 1.4 + ph * 2.6, 1.4 + ph * 0.8)
                                @ bw.S((0.25 + 0.35 * ph) * steam), (1, 1, 1), emis=0.35, gloss=0.2))
        back = smooth01((t - e2 - 0.2) / 2.2) * 7
        spots = [(-1.3, 1.7, 1.0), (0.4, 1.8, 1.1), (-0.5, 2.0, 1.3), (-1.0, 0.9, 1.3), (0.2, 0.8, 1.3), (-1.6, 2.4, 1.6),
                 (0.7, 2.5, 1.6)]
        for k, (x, y, z) in enumerate(spots):
            out += germ(F, x, y, z, 0.28, GERM_COLS[(k + 2) % 5], t, seed=k + 20, grow=pop_scale(smooth01(back - k)))
        return out

    def top(self):
        tops = [p["at"][1] + p["size"][1] / 2 for p in self.spec.get("parts", [])] or [2.0]
        return max(tops) * self.spec.get("scale", 1.0) + 0.3

    def build_model(self, a, t):
        """Any object, built in the JSON from parts (see the docstring), with an optional face, a motion and an
        effect that starts when its first line starts."""
        sp, sc = self.spec, float(self.spec.get("scale", 1.0))
        anim, k = sp.get("anim", "bob"), pop_scale(smooth01((a + 0.4) / 0.5)) if sp.get("anim") == "pop" else 1.0
        M = self.F @ bw.S(sc)
        if anim == "bob":
            M = M @ T(0, 0.12 * math.sin(t * 2.0), 0)
        elif anim == "hop":
            M = M @ T(0, 0.35 * abs(math.sin(t * 3.2)), 0)
        elif anim == "spin":
            M = M @ bw.RY(t * 0.8)
        elif anim == "wobble":
            M = M @ bw.RZ(0.08 * math.sin(t * 3.0))
        elif anim == "pulse":
            M = M @ bw.S(1 + 0.04 * math.sin(t * 4.0))
        M = M @ bw.S(max(0.001, k))
        out = []
        for part in sp.get("parts", []):
            x, y, z = part["at"]
            w, h, d = part["size"]
            rx, ry, rz = [math.radians(v) for v in part.get("rot", [0, 0, 0])]
            col = bw.hexrgb(part.get("color", "#ffffff"))
            mesh = part.get("shape", "rbox")
            out.append(item(mesh, M @ T(x, y, z) @ bw.RY(ry) @ bw.RX(rx) @ bw.RZ(rz) @ bw.S(w, h, d), col,
                            emis=float(part.get("glow", 0)), gloss=float(part.get("gloss", 0.6))))
        if sp.get("face"):
            fx_, fy, fz = sp["face"]["at"]
            out += face(M, fx_, fy, fz, float(sp["face"].get("size", 1.0)), self.mood_at(t), t, self.at * 10)
        eff = sp.get("fx")
        if eff:
            cx, cy, cz = sp.get("fx_at", [0, self.top() / sc, 0.6])
            on = smooth01((a + 0.2) / 0.6)
            out += effect(self.F @ bw.S(sc), eff, cx, cy, cz, t, a, on)
        return out

    def build_bin(self, a, t):
        F, out = self.F, []
        X = -1.6
        out += [item("cyl", F @ T(X, 1.1, 0) @ bw.S(2.0, 2.2, 2.0), (0.55, 0.66, 0.86), gloss=0.6),
                item("cyl", F @ T(X, 2.25, 0) @ bw.S(2.2, 0.15, 2.2), (0.45, 0.56, 0.78), gloss=0.6),
                item("cyl", F @ T(X, 2.33, 0) @ bw.S(1.7, 0.03, 1.7), NAVY)]
        u = smooth01((a + 0.9) / 1.1)  # the old sponge arcs into the bin
        if u < 0.98:
            px, py = 2.2 * (1 - u) + X * u, 0.4 + 3.6 * math.sin(u * math.pi) + 2.3 * u
            out += sponge(F, px, py, 0.2, 0.5, "worried", t, dirt=0.8, seed=1, tilt=u * 3.0)
        g = pop_scale(smooth01((a - 0.1) / 0.5))
        if g > 0.01:
            out += sponge(F, 1.7, 0.18, 0.4, 0.75 * g, self.mood_at(t), t, seed=2)
            for k in range(4):
                out += sparkle(F, 1.7 + 1.3 * math.cos(k * 1.6), 1.2 + 0.9 * math.sin(k * 2.3), 1.2, t, k * 0.4)
        return out


# ----------------------------------------------------------------------------- scene

def pop_scale(g):
    """0..1 -> a springy pop: overshoots to 1.12, settles at 1."""
    if g <= 0:
        return 0.0
    if g >= 1:
        return 1.0
    return min(1.12, g * 1.25) if g < 0.7 else 1.12 - 0.12 * (g - 0.7) / 0.3



class Journey(ex.Journey):
    """The explainer's camera journey plus a "hero" camera (cam "hero" or "hero:<station id>") that frames a prop
    from the front, centred, with a slow drift; the camera glides between heroes and the other shots."""

    def __init__(self, ep, track, timeline, total, stations):
        ep2 = dict(ep, beats=[dict(b, cam="behind" if b.get("cam", "").startswith("hero") else b.get("cam", "behind"))
                              for b in ep["beats"]])
        super().__init__(ep2, track, timeline, total)
        eyes, tgts, w, kt = [], [], [], []
        for b, tl in zip(ep["beats"], timeline):
            cam = b.get("cam", "behind")
            sid = cam.partition(":")[2] or min(stations, key=lambda k: abs(stations[k].at - float(b["at"])))
            st = stations[sid]
            top = TOPS.get(st.kind, 4.0)
            dist = {"toilet": 14.5, "bin": 14.5, "microwave": 13.0}.get(st.kind, 11.5)
            e, g, h = st.local(0, 0.5 * top + 1.0, dist), st.local(0, 0.22 * top, 0), 1.0 if cam.startswith("hero") else 0.0
            # hold on the prop for the whole line, glide to the next one across the gap between lines
            a0, a1 = tl["start"] + 0.35, max(tl["start"] + 0.5, tl["end"] - 0.3)
            for tk, push in ((a0, 0.0), (a1, 1.0)):
                if kt and tk <= kt[-1] + 1e-3:
                    continue
                kt.append(tk)
                eyes.append(e + (g - e) * 0.08 * push)  # a slow push-in while it holds
                tgts.append(g)
                w.append(h)
        kt = [0.0] + kt + [total]
        self.h_eye = ex.pchip(kt, [eyes[0]] + eyes + [eyes[-1]])
        self.h_tgt = ex.pchip(kt, [tgts[0]] + tgts + [tgts[-1]])
        self.h_w = ex.pchip(kt, [w[0]] + w + [w[-1]])

    def camera(self, t):
        c = super().camera(t)
        t = min(max(t, 0), self.total)
        w = smooth01(float(self.h_w(t)))
        if w <= 0:
            return c
        eye = np.asarray(self.h_eye(t)) + np.array([1.2 * math.sin(t * 0.35), 0.3 * math.sin(t * 0.5), 0])
        c["eye"] = c["eye"] * (1 - w) + eye * w
        c["target"] = c["target"] * (1 - w) + np.asarray(self.h_tgt(t)) * w
        c["fov"] = c["fov"] * (1 - w) + 44 * w
        c["dof"] = c["dof"] * (1 - w) + 0.25 * w
        return c


class Scene(ex.Scene):
    def __init__(self, ep, res, timeline, total):
        import pygame
        pygame.init()
        rw = int(res)
        rh = int(round(rw * 16 / 9 / 2) * 2)
        self.rend = bw.Renderer(rw, rh, samples=1, layers=8)
        self.track = ex.Track(ep["track"])
        self.stations = {s["id"]: Station(s, self.track) for s in ep["stations"]}
        self.journey = Journey(ep, self.track, timeline, total, self.stations)
        ss = np.linspace(0, total, 600)
        svals = np.array([float(self.journey.s(x)) for x in ss])
        for st in self.stations.values():
            st.t_arr = float(ss[np.argmin(np.abs(svals - st.at))])
        for b, tl in zip(ep["beats"], timeline):
            cam = b.get("cam", "")
            sid = cam.partition(":")[2] if cam.startswith("hero") else ""
            sid = sid or min(self.stations, key=lambda k: abs(self.stations[k].at - float(b["at"])))
            self.stations[sid].events.append(tl["start"])
            for sid, mood in (b.get("face") or {}).items():
                if sid in self.stations:
                    self.stations[sid].moods.append((tl["start"], mood))
        self.static = [self.rend.pack(ex.static_items(self.track))]
        self.overlay = ex.Overlay(ep, timeline)

    def frame(self, t):
        import pygame
        cam = self.journey.camera(t)
        _, p, tan, n, up = self.journey.card(t)
        yaw = ex.yaw_to(cam["eye"] - p)
        G = T(*p) @ bw.RY(yaw)
        hide = smooth01(float(self.journey.h_w(min(max(t, 0), self.journey.total))))
        items = germ(G, 0, 0, 0, 0.75, LIME, t, seed=0.5, look=(0.0, 0.3), grow=1 - hide)
        for st in self.stations.values():
            items += st.items(t)
        dist = float(np.linalg.norm(cam["eye"] - cam["target"]))
        light = dict(ex.LIGHT, shadow_span=max(26.0, dist * 0.9))
        buf = self.rend.render(items, cam, light, static=self.static)
        rw, rh = self.rend.W, self.rend.H
        arr = np.frombuffer(buf, np.uint8).reshape(rh, rw, 3)[::-1]
        surf = pygame.transform.smoothscale(pygame.image.frombuffer(np.ascontiguousarray(arr).tobytes(), (rw, rh), "RGB"),
                                            (ex.OUT_W, ex.OUT_H))
        self.overlay.draw(surf, t, cam, self.stations)
        return surf


# ----------------------------------------------------------------------------- film

def check(ep):
    errs, warns = [], []
    ids = {s["id"] for s in ep.get("stations", [])}
    for s in ep.get("stations", []):
        if s.get("kind") not in KINDS:
            errs.append(f"station {s.get('id')}: unknown kind {s.get('kind')} (use {', '.join(KINDS)})")
        if s.get("kind") == "model":
            if not s.get("parts"):
                errs.append(f"station {s.get('id')}: a model needs parts")
            for j, part in enumerate(s.get("parts", [])):
                if part.get("shape", "rbox") not in SHAPES or len(part.get("at", [])) != 3 or len(part.get("size", [])) != 3:
                    errs.append(f"station {s.get('id')} part {j + 1}: needs shape ({', '.join(SHAPES)}), at [x,y,z], size [w,h,d]")
            if s.get("anim", "bob") not in ANIMS:
                errs.append(f"station {s.get('id')}: anim one of {', '.join(ANIMS)}")
            if s.get("fx") and s["fx"] not in FX:
                errs.append(f"station {s.get('id')}: fx one of {', '.join(FX)}")
        if s.get("mood", "smile") not in FACES:
            errs.append(f"station {s.get('id')}: unknown mood {s.get('mood')} (use {', '.join(FACES)})")
    if len(ep.get("track", [])) < 4:
        errs.append("track needs at least 4 points")
    if not ep.get("facts") or any(len(f.get("sources", [])) < 2 for f in ep.get("facts", [])):
        errs.append("facts: every fact needs 2+ sources opened this run")
    words, last = 0, -1.0
    for i, b in enumerate(ep.get("beats", [])):
        n = len(b.get("say", "").split())
        words += n
        if not b.get("say"):
            errs.append(f"beat {i + 1}: no say")
        if n > 18:
            warns.append(f"beat {i + 1}: {n} words; keep lines short (18 or fewer)")
        cam = b.get("cam", "behind")
        if cam.startswith("hero"):
            if cam.partition(":")[2] and cam.partition(":")[2] not in ids:
                errs.append(f"beat {i + 1}: hero on unknown station {cam}")
        elif cam not in ex.CAMS:
            errs.append(f"beat {i + 1}: unknown cam {b.get('cam')} (use {', '.join(ex.CAMS)})")
        if float(b.get("at", -1)) < last:
            errs.append(f"beat {i + 1}: at {b.get('at')} goes backwards")
        last = float(b.get("at", last))
        for lab in b.get("labels", []):
            if lab.get("on", "").partition(":")[0] not in ids:
                errs.append(f"beat {i + 1}: label on unknown station {lab.get('on')}")
        for sid, mood in (b.get("face") or {}).items():
            if sid not in ids or mood not in FACES:
                errs.append(f"beat {i + 1}: face {sid}:{mood} (stations {sorted(ids)}, moods {FACES})")
        shown = " ".join([b.get("say", "")] + [x.get("text", "") for x in b.get("labels", [])] + [b.get("badge", {}).get("text", "")])
        if (b.get("badge") or re.search(r"\d", shown)) and not b.get("fact"):
            errs.append(f"beat {i + 1}: a badge or number with no \"fact\"")
        if "*" not in b.get("say", ""):
            warns.append(f"beat {i + 1}: no *key* word for the blue caption box")
        if re.search(r"\b(course|link in bio|skill files)\b", b.get("say", ""), re.I):
            errs.append(f"beat {i + 1}: fact videos never mention the course")
    if not 55 <= words <= 120:
        warns.append(f"{words} words; aim for 60-110 (25-45 s)")
    return errs, warns, words


def voice(ep):
    bs._FORMAT["name"] = "fact"
    story = {"beats": [{"say": b["say"]} for b in ep["beats"]], "cast": {}, "tail": 0.5}
    narr, sm = bs.get_voice_engine()
    voiced = bs.voice_beats(story, narr, sm)
    timeline, total = bs.build_timeline(story, voiced)
    return story, voiced, timeline, total


def silent(ep):
    bs._FORMAT["name"] = "fact"
    _, voiced, timeline, total = ex.silent(ep)
    return None, voiced, timeline, total


def mix(ep, voiced, timeline, total):
    out = ex.mix(ep, voiced, timeline, total)
    n = len(out)
    rng = np.random.default_rng(bs.seed_of(ep["title"]) + 1)
    fx = np.zeros(n, np.float32)
    for b, tl in zip(ep["beats"], timeline):
        for spec in filter(None, re.split(r"[,\s]+", b.get("sfx", ""))):
            name, _, at = spec.partition("@")
            x = bs.sfx(name, rng) * 0.3
            a = int((tl["start"] + float(at or 0)) * bs.SR)
            fx[a:a + len(x)] += x[:max(0, n - a)]
    return np.clip(out + fx, -1, 1).astype(np.float32)


def cmd_check(a):
    errs, warns, words = check(ex.load(a.film))
    print(json.dumps({"ok": not errs, "errors": errs, "warnings": warns, "words": words}, indent=1))
    sys.exit(1 if errs else 0)


def cmd_stills(a):
    import pygame
    ep = ex.load(a.film)
    errs, warns, _ = check(ep)
    if errs:
        sys.exit("film has errors:\n" + "\n".join(errs))
    _, _, timeline, total = (voice if a.voice else silent)(ep)
    sc = Scene(ep, a.res, timeline, total)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    times = [1.2] + [tl["start"] + 0.6 * (tl["end"] - tl["start"]) for tl in timeline[1:]]
    for i, t in enumerate(times):
        p = out / f"b{i + 1:02d}.png"
        pygame.image.save(pygame.transform.smoothscale(sc.frame(t), (ex.OUT_W // 3, ex.OUT_H // 3)), str(p))
        paths.append(str(p))
    print(json.dumps({"stills": paths, "duration": round(total, 1), "warnings": warns}, indent=1))


def cmd_make(a):
    import pygame
    t0 = time.time()
    ep = ex.load(a.film)
    errs, warns, words = check(ep)
    if errs:
        sys.exit("film has errors:\n" + "\n".join(errs))
    _, voiced, timeline, total = voice(ep)
    sc = Scene(ep, a.res, timeline, total)
    work = Path(os.environ.get("CLIPKIT_WORK", Path.home() / "rawcut-work")) / "fact_film"
    work.mkdir(parents=True, exist_ok=True)
    tag = bs.slug(ep["title"])
    wav = work / f"{tag}.wav"
    bs.write_loud_wav(wav, mix(ep, voiced, timeline, total), -13.0)
    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-{tag}.mp4"
    proc = subprocess.Popen([ex.cr.ffmpeg(), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s",
                             f"{ex.OUT_W}x{ex.OUT_H}", "-r", str(ex.FPS), "-i", "-", "-i", str(wav), "-c:v", "libx264",
                             "-preset", a.preset, "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                             "-ar", "44100", "-af", "alimiter=limit=0.78:level=false", "-shortest",
                             "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    nfr, last = int(total * ex.FPS), time.time()
    for k in range(nfr):
        proc.stdin.write(pygame.image.tobytes(sc.frame(k / ex.FPS), "RGB"))
        if time.time() - last > 30:
            last = time.time()
            print(f"  frame {k}/{nfr} ({(time.time() - t0) / 60:.1f} min)", flush=True)
    proc.stdin.close()
    if proc.wait() != 0:
        sys.exit("ffmpeg failed")
    try:
        rel = Path(a.film).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        rel = str(a.film)
    side = {"title": ep["title"], "campaign": "facts", "kind": "fact", "format": "film", "look": "film3d",
            "spec": rel, "topic": ep.get("topic", ""), "hook": bs.spoken_text(ep["beats"][0]["say"]),
            "caption_hint": ep.get("caption", ""), "caption_style": ep.get("caption_style", "tease"),
            "accent": "film3d", "duration": round(total, 2), "words": words,
            "voice": "kokoro:" + bs.load_cfg().get("narrator", "af_heart"),
            "transcript": " ".join(bs.spoken_text(b["say"]) for b in ep["beats"]),
            "facts": [f["claim"] for f in ep["facts"]],
            "sources": sorted({u for f in ep["facts"] for u in f["sources"]}),
            "ai_generated": True, "render_minutes": round((time.time() - t0) / 60, 1)}
    out.with_suffix(".json").write_text(json.dumps(side, indent=1), encoding="utf-8")
    print(json.dumps({"video": str(out), "duration": round(total, 1), "words": words, "warnings": warns,
                      "minutes": round((time.time() - t0) / 60, 1)}, indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("film")
    c.set_defaults(fn=cmd_check)
    s = sub.add_parser("stills")
    s.add_argument("film")
    s.add_argument("--out", required=True)
    s.add_argument("--res", default=360)
    s.add_argument("--voice", action="store_true")
    s.set_defaults(fn=cmd_stills)
    m = sub.add_parser("make")
    m.add_argument("film")
    m.add_argument("--out", default=str(ROOT / "queue"))
    m.add_argument("--res", default=720)
    m.add_argument("--preset", default="veryfast")
    m.set_defaults(fn=cmd_make)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
