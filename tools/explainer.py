#!/usr/bin/env python3
"""3D "How it really runs" explainers for the course-autopost campaign (Instagram @autopostmachine.ai).

One continuous camera journey, no hard cuts: the camera glides along a track through clean, soft,
slightly glossy toy-like 3D stations (calm blue/white), following one video card from start to end.
On top: an opening title (small spaced monospace kicker over one huge word with a lime period), small
monospace labels with thin leader lines pointing at objects, fact badges in the top half, and 2-3 word
captions with the key word in a blue box. The narrator is block_story.py's Kokoro pipeline (with its
speech-recognition retakes) on the smooth course voice profile (config block_story.profiles.explainer).
1080x1920; the course end card (course_reel.py) is added at the end.

    python tools/explainer.py check course/2026-12-14/04.json
    python tools/explainer.py stills course/2026-12-14/04.json --out <dir>     # one frame per beat
    python tools/explainer.py make course/2026-12-14/04.json --out queue

An episode is JSON ("style": "howitruns", "format": "explainer"):
{"title": "...", "kicker": "HOW IT REALLY RUNS", "word": "Auto-posting", "caption": "...", "mood": "wholesome",
 "track": [[x, z], ...],                      closed loop on the floor plan that the video card follows
 "stations": [{"id": "cloud", "kind": "server", "at": 0.05}, ...],   at = place along the track, 0..1
 "beats": [{"say": "One sentence with one *key* word.", "at": 0.05, "cam": "behind",
            "labels": [{"text": "SCHEDULED TASK", "on": "cloud"}], "badge": {"text": "3 AM", "color": "yellow"},
            "fact": "where this is true: a repo file or a source URL"}]}
Station kinds: server script renderer voice folder scheduler phones chart clock key lock laptop
(phones has "on": "phones:0..2").
Cameras: behind side front station high low wide (wide pulls up over the whole loop).
Every badge, label or line with a number needs "fact": check refuses it otherwise.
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

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import blockworld as bw  # noqa: E402
import block_story as bs  # noqa: E402  (voice, timeline, music, loudness)
import course_reel as cr  # noqa: E402  (honesty and skill-files checks, end card)

ROOT = Path(__file__).resolve().parent.parent
OUT_W, OUT_H, FPS = 1080, 1920, 30
MONO, HEAD = "SpaceMono-Bold.ttf", "SpaceGrotesk-Bold.ttf"
WHITE, SOFT, PALE, SKY, BLUE, NAVY, LIME = ((0.96, 0.97, 1.0), (0.86, 0.9, 0.96), (0.72, 0.83, 1.0), (0.55, 0.72, 1.0),
                                            (0.24, 0.48, 1.0), (0.09, 0.12, 0.22), (0.78, 0.96, 0.2))
INK, BADGE = (14, 18, 32), {"yellow": ((255, 216, 77), (14, 18, 32)), "blue": ((61, 123, 255), (255, 255, 255))}
KINDS = ("server", "script", "renderer", "voice", "folder", "scheduler", "phones", "chart", "clock", "key", "lock", "laptop")
CAMS = ("behind", "side", "front", "station", "high", "low", "wide")
CARD_Y = 1.7
LIGHT = bw.lighting("day", sky_top=(0.36, 0.55, 0.86), sky_bot=(0.74, 0.84, 0.97), sun_dir=(-0.4, -0.8, -0.45),
                    sun_col=(0.84, 0.84, 0.82), amb_sky=(0.46, 0.52, 0.64), amb_gnd=(0.28, 0.32, 0.4), fog=(140, 700),
                    fog_col=(0.74, 0.84, 0.97), shadow=0.5, sat=1.05, grade=(0.98, 1.0, 1.04), bloom=0.25, vignette=0.22,
                    grain=0.0, contrast=0.32, dof=0.8, rim=(0.45, 0.5, 0.62), horizon=0.25)


def T(x, y, z):
    return bw.T(x, y, z)


def item(mesh, M, col, emis=0.0, gloss=0.55, layer=-1, temis=0.0):
    return (mesh, M, tuple(col), emis, gloss, layer, temis, 0.04)  # 0.04: almost no surface grain


def box(F, x, y, z, w, h, d, col, mesh="rbox", **kw):
    """Box in a station's frame F, bottom centre at (x, y, z)."""
    return item(mesh, F @ T(x, y + h / 2, z) @ bw.S(w, h, d), col, **kw)


# ----------------------------------------------------------------------------- the track

class Track:
    """Closed Catmull-Rom loop through the floor-plan points, sampled by arc length."""

    def __init__(self, pts):
        P = np.array([[p[0], p[1]] for p in pts], float)
        n = len(P)
        dense = []
        for i in range(n):
            p0, p1, p2, p3 = P[(i - 1) % n], P[i], P[(i + 1) % n], P[(i + 2) % n]
            for u in np.linspace(0, 1, 60, endpoint=False):
                u2, u3 = u * u, u * u * u
                dense.append(0.5 * (2 * p1 + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u2 + (-p0 + 3 * p1 - 3 * p2 + p3) * u3))
        D = np.array(dense + [dense[0]])
        seg = np.linalg.norm(np.diff(D, axis=0), axis=1)
        self.D, self.cum = D, np.concatenate([[0], np.cumsum(seg)])
        self.length = self.cum[-1]
        self.centre = P.mean(axis=0)

    def xz(self, s):
        d = (s % 1.0) * self.length
        return np.array([np.interp(d, self.cum, self.D[:, 0]), np.interp(d, self.cum, self.D[:, 1])])

    def frame(self, s):
        """Position (x, 0, z), tangent, outward normal (away from the loop's centre), up."""
        p, q = self.xz(s), self.xz(s + 0.002)
        t = q - p
        t /= np.linalg.norm(t) or 1
        n = np.array([t[1], -t[0]])
        if np.dot(n, p - self.centre) < 0:
            n = -n
        return np.array([p[0], 0, p[1]]), np.array([t[0], 0, t[1]]), np.array([n[0], 0, n[1]]), np.array([0.0, 1, 0])


def yaw_to(d):
    return math.atan2(d[0], d[2])


# ----------------------------------------------------------------------------- stations

def smooth01(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


class Station:
    """A small toy-like machine beside the track, facing it. at = place along the track; t_arr = when the
    card passes it (animations play around then)."""

    def __init__(self, spec, track):
        self.id, self.kind, self.at = spec["id"], spec["kind"], float(spec["at"])
        p, t, n, _ = track.frame(self.at)
        self.pos = p + n * 4.2
        self.F = T(*self.pos) @ bw.RY(yaw_to(-n)) @ bw.S(1.25)  # local +z faces the track; a little larger than life
        self.t_arr = 0.0

    def local(self, x, y, z):
        return (self.F @ np.array([x, y, z, 1.0]))[:3]

    def anchor(self, sub=None):
        tops = {"server": 6.4, "script": 5.0, "renderer": 3.6, "voice": 3.2, "folder": 3.8, "scheduler": 4.0,
                "phones": 3.0, "chart": 4.2, "clock": 4.6, "key": 3.0, "lock": 3.6, "laptop": 2.6}
        if self.kind == "phones" and sub is not None:
            return self.local((int(sub) - 1) * 2.4, 2.9, 0)
        return self.local(0, tops[self.kind], 0)

    def items(self, t):
        base = item("cyl", self.F @ T(0, -0.05, 0) @ bw.S(5.6, 0.18, 4.4), WHITE, gloss=0.35)
        return [base] + getattr(self, "build_" + self.kind)(t - self.t_arr, t)

    def build_server(self, a, t):
        F, out = self.F, []
        for k in range(3):
            out.append(box(F, 0, k * 1.25, 0, 2.6, 1.1, 2.2, WHITE))
            for j in range(4):
                on = 1.0 if (int(t * 3 + j + k) % 4) else 0.25
                out.append(box(F, -0.9 + j * 0.35, k * 1.25 + 0.45, 1.11, 0.18, 0.18, 0.05, LIME, mesh="box", emis=on))
        out.append(item("cyl", F @ T(0, 5.0, 0) @ bw.RX(math.pi / 2) @ bw.S(2.2, 0.25, 2.2), WHITE))
        out.append(item("cyl", F @ T(0, 5.0, 0.13) @ bw.RX(math.pi / 2) @ bw.S(0.22, 0.1, 0.22), NAVY))
        for ang, ln, w in ((math.pi / 2, 0.55, 0.12), (smooth01((a + 1.5) / 3) * 0.6, 0.85, 0.08)):  # 3 o'clock, minutes
            out.append(item("box", F @ T(0, 5.0, 0.16) @ bw.RZ(-ang) @ T(0, ln / 2, 0) @ bw.S(w, ln, 0.04), NAVY))
        return out

    def build_script(self, a, t):
        F = self.F @ bw.RX(-0.12)
        out = [box(F, 0, 1.0, 0, 2.6, 3.4, 0.14, WHITE)]
        lines = int(smooth01((a + 1.2) / 2.6) * 8)
        for k in range(lines):
            out.append(box(F, -0.2 + (0.25 if k % 3 == 2 else 0), 3.85 - k * 0.34, 0.09, 1.8 - (0.5 if k % 3 == 2 else 0), 0.1, 0.03,
                           SKY, mesh="box"))
        if lines < 8:
            out.append(box(F, 0.85, 3.85 - lines * 0.34, 0.09, 0.08, 0.2, 0.03, LIME, mesh="box", emis=1.0 if int(t * 4) % 2 else 0.2))
        return out

    def build_renderer(self, a, t):
        F, out = self.F, [box(self.F, 0, 0, 0, 3.6, 2.6, 3.0, PALE), box(self.F, 0, 1.0, 1.48, 2.4, 1.1, 0.06, NAVY, mesh="box")]
        for k in range(5):
            slide = smooth01((a + 1.5 - k * 0.35) / 1.2) * (2.2 + k * 0.32)
            out.append(box(F, 1.9 + slide, 0.4, 0.4 - k * 0.12, 0.08, 1.7, 1.0, WHITE, emis=0.15))
        for k in range(3):  # the window shows a rendering scene
            out.append(box(F, -0.7 + k * 0.7, 1.15, 1.52, 0.4, 0.3 + 0.25 * ((k + int(t * 2)) % 3), 0.04, SKY, mesh="box", emis=0.5))
        return out

    def build_voice(self, a, t):
        F = self.F
        out = [box(F, -1.6, 0, 0, 1.6, 2.4, 1.2, NAVY),
               item("cyl", F @ T(-1.6, 1.4, 0.62) @ bw.RX(math.pi / 2) @ bw.S(1.0, 0.08, 1.0), WHITE),
               item("cyl", F @ T(-1.6, 1.4, 0.68) @ bw.RX(math.pi / 2) @ bw.S(0.35, 0.06, 0.35), SOFT)]
        live = smooth01((a + 1.6) / 0.6) * (1 - smooth01((a - 3.0) / 1.0))
        for k in range(9):
            h = 0.25 + live * 1.6 * abs(math.sin(t * 5.2 + k * 0.9)) * (0.6 + 0.4 * math.sin(k))
            out.append(box(F, 0.2 + k * 0.42, 1.2 - h / 2, 0, 0.26, h, 0.26, BLUE if k % 3 else LIME, emis=0.15))
        return out

    def build_folder(self, a, t):
        F = self.F @ bw.RX(-0.1)
        out = [box(F, 0, 0.4, 0, 3.6, 2.8, 0.25, SKY), box(F, -1.1, 3.2, 0, 1.3, 0.4, 0.25, SKY)]
        n = 2 + int(smooth01((a + 0.4) / 0.8))
        for k in range(n):
            out.append(box(F, -0.8 + k * 0.8, 1.0 + (0.5 if k == n - 1 and n == 3 else 0) * (1 - smooth01((a + 0.4) / 0.8)),
                           0.2, 0.7, 1.9, 0.06, WHITE))
        out.append(item("rbox", F @ T(0, 1.4, 0.4) @ bw.RX(-0.18) @ bw.S(3.7, 2.0, 0.22), PALE))
        return out

    def build_scheduler(self, a, t):
        F = self.F
        out = [box(F, 0, 0.4, 0, 3.8, 3.4, 0.3, WHITE), box(F, 0, 3.3, 0.05, 3.8, 0.5, 0.3, BLUE)]
        lit = int(smooth01((a + 1.0) / 3.0) * 12)
        for k in range(12):
            r, c = divmod(k, 4)
            on = k < lit
            out.append(box(F, -1.35 + c * 0.9, 2.35 - r * 0.8, 0.17, 0.62, 0.52, 0.08, LIME if on else SOFT, mesh="rbox",
                           emis=0.6 if on else 0.0))
        return out

    def build_phones(self, a, t):
        F, out = self.F, []
        for k in range(3):
            x = (k - 1) * 2.4
            glow = smooth01((a + 0.6 - k * 0.45) / 0.4)
            out.append(box(F, x, 0, 0, 1.4, 0.3, 1.0, WHITE))
            out.append(box(F, x, 0.3, 0, 1.15, 2.2, 0.16, NAVY))
            col = tuple(SOFT[j] * (1 - glow) + (WHITE if k != 1 else PALE)[j] * glow for j in range(3))
            out.append(box(F, x, 0.42, 0.085, 0.98, 1.95, 0.02, col, mesh="box", emis=0.25 + 0.6 * glow))
            if glow > 0.05:  # the video now playing on it
                out.append(box(F, x, 0.95, 0.1, 0.5, 0.9 * glow, 0.02, LIME, mesh="box", emis=0.9))
        return out

    def build_clock(self, a, t):
        F = self.F
        out = [box(F, 0, 0, 0, 0.5, 1.2, 0.5, SOFT),
               item("cyl", F @ T(0, 2.6, 0) @ bw.RX(math.pi / 2) @ bw.S(3.0, 0.35, 3.0), WHITE),
               item("cyl", F @ T(0, 2.6, 0.18) @ bw.RX(math.pi / 2) @ bw.S(0.26, 0.1, 0.26), NAVY)]
        for k in range(12):
            ang = k * math.pi / 6
            out.append(item("box", F @ T(1.25 * math.sin(ang), 2.6 + 1.25 * math.cos(ang), 0.19) @ bw.S(0.1, 0.1, 0.03),
                            BLUE if k % 3 else NAVY))
        spin = smooth01((a + 1.5) / 3.0) * 2 * math.pi
        for ang, ln, w in ((spin / 12, 0.7, 0.14), (spin, 1.05, 0.08)):
            out.append(item("box", F @ T(0, 2.6, 0.22) @ bw.RZ(-ang) @ T(0, ln / 2, 0) @ bw.S(w, ln, 0.04), NAVY))
        return out

    def build_key(self, a, t):
        F = self.F @ T(0.5, 1.8 + 0.15 * math.sin(t * 1.6), 0) @ bw.RZ(0.25 * math.sin(t * 0.8))
        out = [item("cyl", F @ T(-1.2, 0, 0) @ bw.RX(math.pi / 2) @ bw.S(1.5, 0.3, 1.5), LIME, emis=0.2),
               item("cyl", F @ T(-1.2, 0, 0) @ bw.RX(math.pi / 2) @ bw.S(0.6, 0.34, 0.6), (0.5, 0.62, 0.84)),
               box(F, 0.6, -0.16, 0, 2.4, 0.32, 0.3, LIME, emis=0.2)]
        for k, h in enumerate((0.5, 0.3, 0.45)):
            out.append(box(F, 0.9 + k * 0.4, -0.16 - h, 0, 0.22, h, 0.3, LIME, emis=0.2))
        return out

    def build_lock(self, a, t):
        F = self.F
        lift = 0.6 * smooth01((a - 0.4) / 0.6)  # the shackle pops open as the card passes
        return [box(F, 0, 0.3, 0, 2.4, 2.0, 1.0, BLUE),
                item("cyl", F @ T(0, 1.3, 0.52) @ bw.RX(math.pi / 2) @ bw.S(0.4, 0.06, 0.4), NAVY),
                box(F, 0, 0.75, 0.52, 0.16, 0.5, 0.06, NAVY, mesh="box"),
                box(F, -0.8, 2.3 + lift, 0, 0.32, 1.1, 0.32, SOFT), box(F, 0.8, 2.3 + lift, 0, 0.32, 1.1, 0.32, SOFT),
                box(F, 0, 3.1 + lift, 0, 1.92, 0.32, 0.32, SOFT)]

    def build_laptop(self, a, t):
        F = self.F
        open_ = 0.25 + 1.15 * smooth01((a + 1.2) / 0.8)
        out = [box(F, 0, 0.1, 0, 3.2, 0.16, 2.2, SOFT),
               item("rbox", F @ T(0, 0.26, -1.1) @ bw.RX(-open_ + math.pi / 2) @ T(0, 1.0, 0) @ bw.S(3.2, 2.0, 0.12), SOFT)]
        out.append(item("box", F @ T(0, 0.26, -1.1) @ bw.RX(-open_ + math.pi / 2) @ T(0, 1.0, 0.065) @ bw.S(2.9, 1.75, 0.01),
                        PALE, emis=0.4 * smooth01((a + 0.8) / 0.6)))
        return out

    def build_chart(self, a, t):
        F = self.F
        out = [box(F, 0, 0, 0, 4.2, 0.25, 2.0, WHITE)]
        g = smooth01((a + 0.8) / 2.2)
        for k, h in enumerate((1.0, 1.5, 1.2, 2.2, 3.1)):
            out.append(box(F, -1.6 + k * 0.8, 0.25, 0, 0.55, max(0.05, h * g), 0.55, LIME if k == 4 else BLUE, emis=0.15))
        return out


# ----------------------------------------------------------------------------- world, card, camera

def static_items(track):
    out = [item("box", T(track.centre[0], -0.5, track.centre[1]) @ bw.S(700, 1, 700), (0.5, 0.62, 0.84), gloss=0.25)]
    D = track.D
    step = max(1, len(D) // 260)
    for i in range(0, len(D) - step, step):
        a, b = D[i], D[i + step]
        mid, d = (a + b) / 2, b - a
        ln = float(np.linalg.norm(d))
        out.append(item("cyl", T(mid[0], 0.2, mid[1]) @ bw.RY(math.atan2(d[0], d[1])) @ bw.RX(math.pi / 2)
                        @ bw.S(0.26, ln * 1.08, 0.26), (0.86, 0.91, 1.0), gloss=0.8))
    return out


def card_texture():
    """The video card's face: white, a lime play button and a progress bar (drawn for a 1.3 x 2.2 card)."""
    import pygame
    s = pygame.Surface((512, 512), pygame.SRCALPHA)
    s.fill((245, 248, 255, 255))
    kx = 2.2 / 1.3  # the square texture is stretched over a tall card: pre-squash x
    cx, cy, r = 256, 230, 150
    pygame.draw.ellipse(s, (198, 244, 50), (cx - r * kx / 1.69, cy - r / 1.69 * 1.0, 2 * r * kx / 1.69, 2 * r / 1.69))
    tri = [(cx - 30 * kx / 1.69 * 1.0, cy - 50), (cx - 30 * kx / 1.69, cy + 50), (cx + 55 * kx / 1.69, cy)]
    pygame.draw.polygon(s, (14, 18, 32), tri)
    pygame.draw.rect(s, (205, 215, 235), (60, 430, 392, 14), border_radius=7)
    pygame.draw.rect(s, (61, 123, 255), (60, 430, 230, 14), border_radius=7)
    return np.frombuffer(pygame.image.tobytes(s, "RGBA"), np.uint8).reshape(512, 512, 4)


def pchip(ts, vs):
    from scipy.interpolate import PchipInterpolator
    ts = np.asarray(ts, float)
    keep = np.concatenate([[True], np.diff(ts) > 1e-3])
    return PchipInterpolator(ts[keep], np.asarray(vs, float)[keep], axis=0, extrapolate=True)


CAM_LOCAL = {  # eye and target in the card's frame: (along the track, outward toward the stations, up)
    "behind": ((-9.0, -2.5, 4.0), (2.0, 3.0, 1.6)),
    "side": ((-1.5, -11.0, 3.4), (0.5, 3.0, 1.8)),
    "front": ((8.5, -3.0, 3.0), (-1.0, 2.0, 1.2)),
    "station": ((-3.0, -9.0, 4.8), (0.0, 4.6, 2.2)),
    "high": ((-9.0, -9.0, 15.0), (3.0, 2.0, 0.0)),
    "low": ((-5.0, -6.0, 1.2), (2.0, 3.0, 2.0)),
    "wide": ((-9.0, -9.0, 15.0), (3.0, 2.0, 0.0)),
}


class Journey:
    """Where the card is and where the camera looks at any time: monotone smooth curves through one
    keyframe per beat, so the motion never stops or jumps."""

    def __init__(self, ep, track, timeline, total):
        beats = ep["beats"]
        starts = [tl["start"] for tl in timeline]
        mids = [tl["start"] + 0.5 * (tl["end"] - tl["start"]) for tl in timeline]
        ats = [float(b["at"]) for b in beats]
        self.track, self.total = track, total
        self.s = pchip([0.0] + mids + [total], [ats[0] - 0.01] + ats + [ats[-1] + 0.006])
        eyes, tgts, wide = [], [], []
        for b in beats:
            e, g = CAM_LOCAL[b.get("cam", "behind")]
            eyes.append(e)
            tgts.append(g)
            wide.append(1.0 if b.get("cam") == "wide" else 0.0)
        kt = [0.0] + mids + [total]
        self.eye = pchip(kt, [eyes[0]] + eyes + [eyes[-1]])
        self.tgt = pchip(kt, [tgts[0]] + tgts + [tgts[-1]])
        self.wide = pchip(kt, [wide[0]] + wide + [wide[-1]])
        span = np.ptp(track.D, axis=0).max()
        c = track.centre
        self.wide_eye = np.array([c[0] + span * 0.1, span * 1.45, c[1] + span * 1.35])
        self.wide_tgt = np.array([c[0], 0.0, c[1]])

    def card(self, t):
        s = float(self.s(min(max(t, 0), self.total)))
        p, tan, n, up = self.track.frame(s)
        return s, p + up * (CARD_Y + 0.12 * math.sin(t * 2.1)), tan, n, up

    def camera(self, t):
        t = min(max(t, 0), self.total)
        _, p, tan, n, up = self.card(t)
        base = p - up * CARD_Y
        e, g = self.eye(t), self.tgt(t)
        eye = base + tan * e[0] + n * e[1] + up * e[2]
        tgt = base + tan * g[0] + n * g[1] + up * g[2]
        w = smooth01(float(self.wide(t)))
        eye = eye * (1 - w) + self.wide_eye * w
        tgt = tgt * (1 - w) + self.wide_tgt * w
        return {"eye": eye, "target": tgt, "fov": 46 + 4 * w, "dof": 0.35 * (1 - w)}


def project(cam, P, W, H):
    view = bw.look_at(np.asarray(cam["eye"], float), np.asarray(cam["target"], float))
    clip = bw.perspective(cam["fov"], W / H, 0.15, 700.0) @ view @ np.array([*P, 1.0])
    if clip[3] <= 0.1:
        return None
    nx, ny = clip[0] / clip[3], clip[1] / clip[3]
    if abs(nx) > 0.92 or abs(ny) > 0.92:
        return None
    return (nx + 1) / 2 * W, (1 - ny) / 2 * H


# ----------------------------------------------------------------------------- overlays

_fonts = {}


def font(name, size):
    import pygame
    if (name, size) not in _fonts:
        _fonts[(name, size)] = pygame.font.Font(str(ROOT / "fonts" / name), size)
    return _fonts[(name, size)]


def spaced(text, fname, size, col, spacing):
    import pygame
    f = font(fname, size)
    glyphs = [f.render(c, True, col) for c in text]
    w = sum(g.get_width() for g in glyphs) + spacing * (len(glyphs) - 1)
    s = pygame.Surface((max(1, w), f.get_height()), pygame.SRCALPHA)
    x = 0
    for g in glyphs:
        s.blit(g, (x, 0))
        x += g.get_width() + spacing
    return s


def soft_shadow(img, alpha=110, blur=6):
    import pygame
    sh = img.copy()
    sh.fill((0, 0, 0, 255), special_flags=pygame.BLEND_RGBA_MIN)
    sh.fill((0, 0, 0, alpha), special_flags=pygame.BLEND_RGBA_MIN)
    w, h = sh.get_size()
    return pygame.transform.smoothscale(pygame.transform.smoothscale(sh, (max(1, w // blur), max(1, h // blur))), (w, h))


def with_alpha(img, a):
    if a >= 1:
        return img
    img = img.copy()
    img.set_alpha(int(255 * max(0.0, a)))
    return img


class Overlay:
    def __init__(self, ep, timeline):
        import pygame
        self.ep, self.timeline = ep, timeline
        self.kicker = spaced(ep.get("kicker", "HOW IT REALLY RUNS"), MONO, 34, (70, 84, 112), 7)
        word = ep.get("word", "Auto-posting")
        f = font(HEAD, 160)
        a, dot = f.render(word, True, INK), f.render(".", True, (150, 196, 20))
        big = pygame.Surface((a.get_width() + dot.get_width(), a.get_height()), pygame.SRCALPHA)
        big.blit(a, (0, 0))
        big.blit(dot, (a.get_width(), 0))
        if big.get_width() > OUT_W - 120:
            k = (OUT_W - 120) / big.get_width()
            big = pygame.transform.smoothscale(big, (int(big.get_width() * k), int(big.get_height() * k)))
        self.big = big
        self.chunks = []  # (start, end, [(word, key)])
        for tl in timeline:
            words = tl["words"]
            group = []
            for k, w in enumerate(words):
                group.append(w)
                if len(group) == 3 or re.search(r"[.,!?:;]\*?$", w["w"]) or k == len(words) - 1 or (
                        len(group) == 2 and k + 1 < len(words) and "*" in words[k + 1]["w"] and len(words) - k > 2):
                    end = words[k + 1]["s"] if k + 1 < len(words) else tl["end"] - 0.05
                    self.chunks.append((group[0]["s"], end, [(x["w"].replace("*", ""), "*" in x["w"]) for x in group]))
                    group = []
        self.badges = {}
        for i, b in enumerate(ep["beats"]):
            if b.get("badge"):
                fill, fg = BADGE.get(b["badge"].get("color", "yellow"), BADGE["yellow"])
                txt = font(HEAD, 64).render(b["badge"]["text"], True, fg)
                s = pygame.Surface((txt.get_width() + 70, txt.get_height() + 34), pygame.SRCALPHA)
                pygame.draw.rect(s, (*fill, 255), s.get_rect(), border_radius=26)
                s.blit(txt, (35, 17))
                self.badges[i] = s

    def caption(self, words):
        import pygame
        f = font(HEAD, 88)
        parts = []
        for w, key in words:
            img = f.render(w, True, (255, 255, 255))
            if key:
                bg = pygame.Surface((img.get_width() + 36, img.get_height() + 8), pygame.SRCALPHA)
                pygame.draw.rect(bg, (61, 123, 255, 255), bg.get_rect(), border_radius=22)
                bg.blit(img, (18, 4))
                img = bg
            parts.append(img)
        gap = f.size(" ")[0]
        wsum = sum(p.get_width() for p in parts) + gap * (len(parts) - 1)
        s = pygame.Surface((wsum + 40, max(p.get_height() for p in parts) + 40), pygame.SRCALPHA)
        x = 20
        for p in parts:
            s.blit(p, (x, 20 + (s.get_height() - 40 - p.get_height()) // 2))
            x += p.get_width() + gap
        if s.get_width() > OUT_W - 60:
            k = (OUT_W - 60) / s.get_width()
            s = pygame.transform.smoothscale(s, (int(s.get_width() * k), int(s.get_height() * k)))
        return s

    def draw(self, surf, t, cam, stations):
        import pygame
        # opening title, top left, held for the first ~2.4 s
        a = smooth01(t / 0.35) * (1 - smooth01((t - 2.4) / 0.4))
        if a > 0:
            surf.blit(with_alpha(self.kicker, a), (64, 230))
            surf.blit(with_alpha(self.big, a), (58, 268 + int(20 * (1 - smooth01(t / 0.45)))))
        i = max([k for k, tl in enumerate(self.timeline) if tl["start"] <= t] or [0])
        tl, beat = self.timeline[i], self.ep["beats"][i]
        lt, left = t - tl["start"], tl["end"] - t
        fade = smooth01((lt - 0.25) / 0.3) * smooth01(left / 0.25)
        for k, lab in enumerate(beat.get("labels", [])):
            sid, _, sub = lab["on"].partition(":")
            st = stations.get(sid)
            if not st or fade <= 0:
                continue
            p = project(cam, st.anchor(sub or None), OUT_W, OUT_H)
            if not p:
                continue
            txt = spaced(lab["text"].upper(), MONO, 38, INK, 4)
            right = p[0] < OUT_W * 0.55
            dx, dy = (120 if right else -120), -110 - 90 * k
            end = (p[0] + dx * fade, p[1] + dy * fade)
            col = (*INK, int(255 * fade))
            ln = pygame.Surface((OUT_W, OUT_H), pygame.SRCALPHA)
            pygame.draw.circle(ln, (255, 255, 255, int(255 * fade)), (int(p[0]), int(p[1])), 11)
            pygame.draw.circle(ln, col, (int(p[0]), int(p[1])), 7)
            pygame.draw.line(ln, col, p, end, 3)
            pygame.draw.line(ln, col, end, (end[0] + (24 if right else -24), end[1]), 3)
            surf.blit(ln, (0, 0))
            bx = end[0] + 30 if right else end[0] - 30 - txt.get_width() - 20
            back = pygame.Surface((txt.get_width() + 28, txt.get_height() + 12), pygame.SRCALPHA)
            pygame.draw.rect(back, (255, 255, 255, int(225 * fade)), back.get_rect(), border_radius=12)
            back.blit(with_alpha(txt, fade), (14, 6))
            surf.blit(back, (int(bx), int(end[1] - back.get_height() / 2)))
        if i in self.badges and fade > 0:
            img = self.badges[i]
            k = cr.pop(lt - 0.25)
            sc = pygame.transform.smoothscale(img, (int(img.get_width() * k), int(img.get_height() * k)))
            surf.blit(with_alpha(sc, fade), ((OUT_W - sc.get_width()) // 2, 600 - sc.get_height() // 2))
        for s0, e0, words in self.chunks:
            if s0 <= t < e0:
                img = self.caption(words)
                img = pygame.transform.smoothscale(img, (int(img.get_width() * cr.pop(t - s0, 0.08)),
                                                         int(img.get_height() * cr.pop(t - s0, 0.08))))
                x, y = (OUT_W - img.get_width()) // 2, 1240 - img.get_height() // 2
                sh = soft_shadow(img, alpha=170, blur=5)
                for dx, dy in ((0, 8), (0, 3), (-2, 2), (2, 2)):
                    surf.blit(sh, (x + dx, y + dy))
                surf.blit(img, (x, y))
                break


# ----------------------------------------------------------------------------- episode

def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def check(ep):
    errs, warns = [], []
    spec_view = {"title": ep.get("title", ""), "beats": [{"say": b.get("say", ""), "title": " ".join(
        [x.get("text", "") for x in b.get("labels", [])] + [b.get("badge", {}).get("text", "")])} for b in ep.get("beats", [])]}
    e2, _, _ = cr.check_spec({**spec_view, "style": "explainer"})
    errs += e2
    ids = {s["id"]: s for s in ep.get("stations", [])}
    for s in ep.get("stations", []):
        if s.get("kind") not in KINDS:
            errs.append(f"station {s.get('id')}: unknown kind {s.get('kind')} (use {', '.join(KINDS)})")
    if len(ep.get("track", [])) < 4:
        errs.append("track needs at least 4 points")
    words, last = 0, -1.0
    for i, b in enumerate(ep.get("beats", [])):
        n = len(b.get("say", "").split())
        words += n
        if not b.get("say"):
            errs.append(f"beat {i + 1}: no say")
        if n > 20:
            warns.append(f"beat {i + 1}: {n} words; short sentences (20 or fewer)")
        if b.get("cam", "behind") not in CAMS:
            errs.append(f"beat {i + 1}: unknown cam {b.get('cam')} (use {', '.join(CAMS)})")
        if float(b.get("at", -1)) < last:
            errs.append(f"beat {i + 1}: at {b.get('at')} goes backwards (the card only moves forward)")
        last = float(b.get("at", last))
        for lab in b.get("labels", []):
            if lab.get("on", "").partition(":")[0] not in ids:
                errs.append(f"beat {i + 1}: label on unknown station {lab.get('on')}")
        shown = " ".join([b.get("say", "")] + [x.get("text", "") for x in b.get("labels", [])] + [b.get("badge", {}).get("text", "")])
        if (b.get("badge") or re.search(r"\d", shown)) and not b.get("fact"):
            errs.append(f"beat {i + 1}: a badge or number with no \"fact\" (say where it's true; if unsure, cut it)")
        if "*" not in b.get("say", ""):
            warns.append(f"beat {i + 1}: no *key* word for the blue caption box")
    if not 95 <= words <= 150:
        warns.append(f"{words} words; aim for 100-140 (40-55 s)")
    return errs, warns, words


def voice(ep):
    """Narration through block_story's Kokoro pipeline (smooth 'explainer' profile, speech-checked retakes)."""
    bs._FORMAT["name"] = "explainer"
    story = {"beats": [{"say": b["say"]} for b in ep["beats"]], "cast": {}, "tail": 0.3}
    narr, sm = bs.get_voice_engine()
    voiced = bs.voice_beats(story, narr, sm)
    timeline, total = bs.build_timeline(story, voiced)
    return story, voiced, timeline, total


def silent(ep):
    bs._FORMAT["name"] = "explainer"
    story = {"beats": [{"say": b["say"]} for b in ep["beats"]], "cast": {}, "tail": 0.3}
    voiced = []
    for b in ep["beats"]:
        ws = b["say"].split()
        dur = len(ws) / 2.6
        voiced.append({"audio": np.zeros(int(bs.SR * dur), np.float32),
                       "words": [{"w": w, "s": k * dur / len(ws), "e": (k + 1) * dur / len(ws)} for k, w in enumerate(ws)]})
    timeline, total = bs.build_timeline(story, voiced)
    return story, voiced, timeline, total


class Scene:
    def __init__(self, ep, res, timeline, total):
        import pygame
        pygame.init()
        rw = int(res)
        rh = int(round(rw * 16 / 9 / 2) * 2)
        self.rend = bw.Renderer(rw, rh, samples=1, layers=8)
        self.card_layer = self.rend.layer("card", card_texture)
        self.track = Track(ep["track"])
        self.stations = {s["id"]: Station(s, self.track) for s in ep["stations"]}
        self.journey = Journey(ep, self.track, timeline, total)
        ss = np.linspace(0, total, 600)
        svals = np.array([float(self.journey.s(x)) for x in ss])
        for st in self.stations.values():  # when the card passes each station
            st.t_arr = float(ss[np.argmin(np.abs(svals - st.at))])
        self.static = [self.rend.pack(static_items(self.track))]
        self.overlay = Overlay(ep, timeline)

    def frame(self, t):
        import pygame
        cam = self.journey.camera(t)
        _, p, tan, n, up = self.journey.card(t)
        yaw = yaw_to(cam["eye"] - p)
        items = [item("rbox", T(*p) @ bw.RY(yaw) @ bw.RZ(0.05 * math.sin(t * 1.3)) @ bw.S(1.0, 1.7, 0.12), WHITE,
                      emis=0.1, gloss=0.8, layer=self.card_layer, temis=0.35)]
        for st in self.stations.values():
            items += st.items(t)
        dist = float(np.linalg.norm(cam["eye"] - cam["target"]))
        light = dict(LIGHT, shadow_span=max(26.0, dist * 0.9))
        buf = self.rend.render(items, cam, light, static=self.static)
        rw, rh = self.rend.W, self.rend.H
        arr = np.frombuffer(buf, np.uint8).reshape(rh, rw, 3)[::-1]
        surf = pygame.transform.smoothscale(pygame.image.frombuffer(np.ascontiguousarray(arr).tobytes(), (rw, rh), "RGB"),
                                            (OUT_W, OUT_H))
        self.overlay.draw(surf, t, cam, self.stations)
        return surf


def mix(ep, voiced, timeline, total):
    n = int(total * bs.SR) + bs.SR
    v = np.zeros(n, np.float32)
    for a, tl in zip(voiced, timeline):
        s0 = int(tl["start"] * bs.SR)
        v[s0:s0 + len(a["audio"])] += a["audio"][:n - s0]
    v = bs.voice_chain(v)
    inten = np.full(int(total * bs.INTEN_RES) + 2 * bs.INTEN_RES, 0.7, np.float32)
    mus = bs.music(ep.get("mood", "wholesome"), total + 1, bs.seed_of(ep["title"]), inten)[:n]
    mus = np.pad(mus, (0, n - len(mus)))
    win = int(0.05 * bs.SR)
    env = np.sqrt(np.convolve(v ** 2, np.ones(win) / win, mode="same"))
    env = np.convolve(env / (env.max() or 1), np.ones(int(0.25 * bs.SR)) / int(0.25 * bs.SR), mode="same")
    mus = mus * (1 - 0.7 * np.clip(env * 2.2, 0, 1)) * 0.22
    fx = np.zeros(n, np.float32)
    rng = np.random.default_rng(bs.seed_of(ep["title"]))
    for i, (b, tl) in enumerate(zip(ep["beats"], timeline)):
        if b.get("badge"):
            x = bs.sfx("pop", rng) * 0.25
            a = int((tl["start"] + 0.25) * bs.SR)
            fx[a:a + len(x)] += x[:max(0, n - a)]
    out = v * 0.9 + mus + fx
    return (np.tanh(out * 1.05) / math.tanh(1.05)).astype(np.float32)


def cmd_check(a):
    errs, warns, words = check(load(a.episode))
    print(json.dumps({"ok": not errs, "errors": errs, "warnings": warns, "words": words}, indent=1))
    sys.exit(1 if errs else 0)


def cmd_stills(a):
    import pygame
    ep = load(a.episode)
    errs, warns, _ = check(ep)
    if errs:
        sys.exit("episode has errors:\n" + "\n".join(errs))
    _, _, timeline, total = (voice if a.voice else silent)(ep)
    sc = Scene(ep, a.res, timeline, total)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    times = [1.2] + [tl["start"] + 0.6 * (tl["end"] - tl["start"]) for tl in timeline[1:]]
    for i, t in enumerate(times):
        p = out / f"b{i + 1:02d}.png"
        pygame.image.save(pygame.transform.smoothscale(sc.frame(t), (OUT_W // 3, OUT_H // 3)), str(p))
        paths.append(str(p))
    print(json.dumps({"stills": paths, "duration": round(total, 1), "warnings": warns}, indent=1))


def cmd_make(a):
    import pygame
    t0 = time.time()
    ep = load(a.episode)
    errs, warns, words = check(ep)
    if errs:
        sys.exit("episode has errors:\n" + "\n".join(errs))
    story, voiced, timeline, total = voice(ep)
    sc = Scene(ep, a.res, timeline, total)
    work = Path(os.environ.get("CLIPKIT_WORK", Path.home() / "rawcut-work")) / "explainer"
    work.mkdir(parents=True, exist_ok=True)
    tag = bs.slug(ep["title"])
    wav = work / f"{tag}.wav"
    bs.write_loud_wav(wav, mix(ep, voiced, timeline, total), -13.0)
    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-{tag}.mp4"
    proc = subprocess.Popen([cr.ffmpeg(), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{OUT_W}x{OUT_H}",
                             "-r", str(FPS), "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", a.preset, "-crf", "20",
                             "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-shortest",
                             "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    nfr, last = int(total * FPS), time.time()
    for k in range(nfr):
        proc.stdin.write(pygame.image.tobytes(sc.frame(k / FPS), "RGB"))
        if time.time() - last > 30:
            last = time.time()
            print(f"  frame {k}/{nfr} ({(time.time() - t0) / 60:.1f} min)", flush=True)
    proc.stdin.close()
    if proc.wait() != 0:
        sys.exit("ffmpeg failed")
    try:
        rel = Path(a.episode).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        rel = str(a.episode)
    side = {"title": ep["title"], "campaign": cr.CAMPAIGN, "kind": "course", "style": "howitruns", "look": "info",
            "format": "explainer", "series": "How it really runs", "spec": rel,
            "hook": bs.spoken_text(ep["beats"][0]["say"]), "theme": ep.get("theme", ""), "caption_hint": ep.get("caption", ""),
            "duration": round(total, 2), "words": words, "voice": "kokoro:" + bs.load_cfg().get("narrator", "af_heart"),
            "transcript": " ".join(bs.spoken_text(b["say"]) for b in ep["beats"]),
            "facts": [b["fact"] for b in ep["beats"] if b.get("fact")], "ai_generated": True,
            "render_minutes": round((time.time() - t0) / 60, 1)}
    out.with_suffix(".json").write_text(json.dumps(side, indent=1), encoding="utf-8")
    if not a.no_endcard:
        cr.cmd_endcard(argparse.Namespace(video=str(out), dur=2.6))
    print(json.dumps({"video": str(out), "duration": round(total, 1), "words": words, "warnings": warns,
                      "minutes": round((time.time() - t0) / 60, 1)}, indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("episode")
    c.set_defaults(fn=cmd_check)
    s = sub.add_parser("stills")
    s.add_argument("episode")
    s.add_argument("--out", required=True)
    s.add_argument("--res", default=360)
    s.add_argument("--voice", action="store_true", help="voice it first for exact timings (slower)")
    s.set_defaults(fn=cmd_stills)
    m = sub.add_parser("make")
    m.add_argument("episode")
    m.add_argument("--out", default=str(ROOT / "queue"))
    m.add_argument("--res", default=720)
    m.add_argument("--preset", default="veryfast")
    m.add_argument("--no-endcard", action="store_true")
    m.set_defaults(fn=cmd_make)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
