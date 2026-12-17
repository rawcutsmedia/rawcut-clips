"""Talking everyday objects for the block engine (cast entries with "kind": "object").

A phone, a pillow, a sponge, a hand dryer... drawn from rounded shapes, with a big expressive cartoon face
(white eyes, coloured irises, thick brows, a mouth with three openings for lip-sync), stubby cartoon arms
with white glove hands that gesture with the same acts as people, squash-and-stretch while talking, and
optional grime spots. Every object is sized so its face sits where a person's head would be for the camera
(cameras frame `face_y`), so all the usual shots (close:x, medium:x, two:a,b...) work.

Cast entry: {"kind": "object", "object": "phone", "voice": "am_michael", "color": "#1c1d22", "dirt": 0.6,
             "iris": "#7a4a22", "arms": true, "size": 1.0}
Presets: see OBJECTS (python tools/block_story.py objects lists them). Unknown names fall back to "block"
(a rounded box; set "w", "h", "d" and "color").
"""
import math

import numpy as np

from blockworld import RX, RY, RZ, S, T, hexrgb, shade

# w, h, d of the main body; face_y = face centre above the base; face = face size; base = height of the
# body's bottom above the floor (wall-mounted things); bg = colour behind the face (a phone's screen)
OBJECTS = {
    "phone": {"w": 3.0, "h": 5.8, "d": 0.45, "face_y": 3.6, "face": 2.5, "color": "#1c1d22", "screen": "#3d4b59"},
    "pillow": {"w": 5.4, "h": 3.0, "d": 2.0, "face_y": 1.55, "face": 2.2, "color": "#efe8d6"},
    "sponge": {"w": 3.6, "h": 2.0, "d": 2.4, "face_y": 0.95, "face": 1.7, "color": "#f3d34a", "accent": "#2f8f4e"},
    "hand_dryer": {"w": 3.4, "h": 3.6, "d": 1.8, "face_y": 2.15, "face": 2.4, "color": "#e9ecef", "base": 3.2, "arms": False},
    "toothbrush": {"w": 1.7, "h": 4.6, "d": 0.9, "face_y": 2.4, "face": 1.6, "color": "#3a8fd8"},
    "towel": {"w": 3.4, "h": 4.6, "d": 0.35, "face_y": 2.8, "face": 2.4, "color": "#86b6d8", "base": 1.0},
    "remote": {"w": 1.9, "h": 5.2, "d": 0.6, "face_y": 3.5, "face": 1.7, "color": "#2a2a30"},
    "mug": {"w": 2.6, "h": 3.0, "d": 2.6, "face_y": 1.6, "face": 1.9, "color": "#f4f1ea"},
    "water_bottle": {"w": 1.8, "h": 5.2, "d": 1.8, "face_y": 2.8, "face": 1.6, "color": "#7fc4e8"},
    "cutting_board": {"w": 3.6, "h": 5.2, "d": 0.35, "face_y": 3.0, "face": 2.6, "color": "#c8955c"},
    "money": {"w": 5.4, "h": 2.5, "d": 0.08, "face_y": 1.25, "face": 1.9, "color": "#86b97f"},
    "sneaker": {"w": 2.2, "h": 1.6, "d": 4.2, "face_y": 0.95, "face": 1.3, "color": "#f2f2f2", "accent": "#d84a3a"},
    "mattress": {"w": 7.5, "h": 2.0, "d": 5.0, "face_y": 1.0, "face": 1.7, "color": "#e6e9f2", "arms": False},
    "laptop": {"w": 4.6, "h": 3.3, "d": 3.2, "face_y": 1.95, "face": 2.2, "color": "#b9bec6", "screen": "#2c3440"},
    "keys": {"w": 1.6, "h": 3.4, "d": 0.3, "face_y": 1.9, "face": 1.3, "color": "#c9a24a"},
    "toilet_paper": {"w": 2.8, "h": 3.0, "d": 2.8, "face_y": 1.5, "face": 2.0, "color": "#fbfbf7"},
    "block": {"w": 3.0, "h": 4.0, "d": 1.5, "face_y": 2.5, "face": 2.2, "color": "#9aa3ad"},
}


def spec(st):
    base = dict(OBJECTS.get(st.get("object", "block"), OBJECTS["block"]))
    for k in ("w", "h", "d", "face_y", "face", "color", "accent", "screen", "base", "arms"):
        if st.get(k) is not None:
            base[k] = st[k]
    base.setdefault("base", 0.0)
    base.setdefault("arms", True)
    return base


def face_height(st):
    """Where the face sits above the floor (cameras frame this like a person's head)."""
    s = spec(st)
    return (float(s["base"]) + float(s["face_y"])) * float(st.get("size", 1.0))


def frame(st):
    """(center height, extent) for the camera: the object's middle and how much frame it needs (portrait)."""
    s = spec(st)
    k = float(st.get("size", 1.0))
    h, w = float(s["h"]), float(s["w"])
    return (float(s["base"]) + h / 2) * k, max(h, w * 1.6) * k


# ----------------------------------------------------------------------------- the face

FACES = ("neutral", "smile", "happy", "grin", "sad", "cry", "scared", "shocked", "angry", "smirk", "evil",
         "worried", "determined", "sleepy", "blank", "love", "nervous", "surprised", "talk", "laugh", "confused",
         "suspicious", "disgusted", "proud")


def face_rgba(expr, blink=False, mouth=0, iris=(122, 74, 34), size=512, ss=3):
    """A big expressive cartoon face on a transparent background. mouth: 0 closed .. 4 wide open.
    Drawn at ss x the size and scaled down, so every edge is smooth (no jaggies on close-ups)."""
    import pygame
    out_size = size
    size = size * ss
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    k = size / 256
    ink = (24, 18, 20, 255)
    white = (252, 252, 250, 255)
    mouth_col = (58, 14, 22, 255)
    teeth = (250, 250, 246, 255)
    tongue = (222, 96, 108, 255)
    iris_c = (*iris, 255)

    def E(cx, cy, w, h, col):
        pygame.draw.ellipse(s, col, pygame.Rect((cx - w / 2) * k, (cy - h / 2) * k, w * k, h * k))

    def L(pts, w=9, col=ink):
        P = [(x * k, y * k) for x, y in pts]
        pygame.draw.lines(s, col, False, P, max(1, int(w * k)))
        for x, y in (P[0], P[-1]):
            pygame.draw.circle(s, col, (x, y), max(1, int(w * k / 2)))

    if expr == "blank":
        return np.zeros((out_size, out_size, 4), np.uint8)
    # eyes: big whites, irises looking slightly at the viewer, a highlight
    eye_y, ew, eh = 98, 66, 78
    if expr in ("shocked", "scared", "surprised"):
        eh = 90
    if expr in ("angry", "suspicious", "evil", "disgusted", "smirk", "determined"):
        eh = 58
    if expr in ("sleepy",):
        eh = 34
    for side in (-1, 1):
        cx = 128 + side * 46
        if blink or expr in ("laugh",):
            L([(cx - 26, eye_y + 4), (cx, eye_y - 8 if expr == "laugh" else eye_y + 10), (cx + 26, eye_y + 4)], 9)
            continue
        E(cx, eye_y, ew + 8, eh + 8, ink)
        E(cx, eye_y, ew, eh, white)
        ir = 26 if expr not in ("shocked", "scared") else 20
        ix = cx + (4 if side < 0 else -2)
        iy = eye_y + (6 if expr not in ("sad", "cry", "worried") else 10)
        E(ix, iy, ir * 2, ir * 2, iris_c)
        E(ix, iy, ir * 1.05, ir * 1.05, ink)
        E(ix - 8, iy - 9, 11, 11, white)
        if expr in ("angry", "evil", "suspicious", "disgusted", "determined", "smirk"):  # upper lid cuts the eye
            lid = [(cx - 40, eye_y - 50), (cx + 40, eye_y - 50), (cx + 40, eye_y - 10 + side * (-8)),
                   (cx - 40, eye_y - 10 - side * (-8))]
            pygame.draw.polygon(s, (0, 0, 0, 0), [(x * k, y * k) for x, y in lid])
        if expr in ("sad", "cry", "worried"):
            lid = [(cx - 40, eye_y - 50), (cx + 40, eye_y - 50), (cx + 40, eye_y - 16 - side * 10),
                   (cx - 40, eye_y - 16 + side * 10)]
            pygame.draw.polygon(s, (0, 0, 0, 0), [(x * k, y * k) for x, y in lid])
        if expr == "cry":
            E(cx + side * 6, eye_y + 50, 14, 26, (120, 190, 255, 255))
        if expr == "love":
            E(ix, iy, ir * 2, ir * 2, (226, 60, 90, 255))
    # brows: thick, the main expression
    brows = {
        "angry": (-22, 14), "evil": (-20, 18), "determined": (-14, 8), "suspicious": (-6, 10),
        "disgusted": (-12, 12), "sad": (16, -14), "cry": (16, -16), "worried": (14, -16), "scared": (18, -10),
        "shocked": (24, 0), "surprised": (24, 0), "confused": (4, -16), "smirk": (2, 10), "proud": (8, 4),
    }
    lift, tilt = brows.get(expr, (6, 0))
    for side in (-1, 1):
        cx = 128 + side * 46
        top = eye_y - (eh / 2) - 18 - lift * 0.5
        if expr == "confused" and side > 0:
            top -= 14
        inner = (cx - side * 30, top + tilt)
        outer = (cx + side * 30, top - tilt * 0.4)
        L([outer, ((inner[0] + outer[0]) / 2, min(inner[1], outer[1]) - 6), inner], 13)
    # mouth
    my = 186
    happy = expr in ("smile", "happy", "grin", "laugh", "proud", "love", "smirk", "evil")
    if mouth <= 0:
        if expr in ("shocked", "surprised", "scared"):
            E(128, my, 34, 40, mouth_col)
        elif expr in ("sad", "cry", "worried", "nervous", "disgusted"):
            L([(98, my + 12), (128, my - 2), (158, my + 12)], 10)
            if expr == "disgusted":
                E(150, my + 12, 18, 14, tongue)
        elif expr == "angry":
            L([(96, my + 6), (128, my), (160, my + 6)], 11)
        elif expr == "smirk":
            L([(104, my + 2), (138, my + 4), (160, my - 12)], 10)
        elif happy:
            pts = [(86, my - 12), (128, my + 20), (170, my - 12)]
            pygame.draw.polygon(s, mouth_col, [(x * k, y * k) for x, y in pts])
            pygame.draw.polygon(s, teeth, [(x * k, y * k) for x, y in [(92, my - 10), (164, my - 10), (156, my - 1), (100, my - 1)]])
            L(pts + [pts[0]], 7)
        else:
            L([(102, my + 2), (128, my + 8), (154, my + 2)], 10)
    else:
        m = min(4, int(mouth))
        w = (0, 56, 64, 72, 78)[m]
        h = (0, 16, 28, 42, 56)[m]
        if expr in ("shocked", "scared", "surprised"):
            w, h = w - 12, h + 14
        y0 = my - (6 if happy else 0)
        E(128, y0 + h / 2 - 10, w + 8, h + 8, ink)
        E(128, y0 + h / 2 - 10, w, h, mouth_col)
        pygame.draw.rect(s, teeth, pygame.Rect((128 - w * 0.34) * k, (y0 - 8) * k, w * 0.68 * k, max(4, h * 0.22) * k),
                         border_radius=int(4 * k))
        if m >= 3:
            E(128, y0 + h - 18, w * 0.5, h * 0.32, tongue)
    # premultiply before scaling down so the edges don't pick up dark fringes, then undo it
    a = np.frombuffer(pygame.image.tobytes(s, "RGBA"), dtype=np.uint8).reshape(size, size, 4).astype(np.float32)
    a[..., :3] *= a[..., 3:4] / 255.0
    a = a.reshape(out_size, ss, out_size, ss, 4).mean(axis=(1, 3))
    al = a[..., 3:4]
    a[..., :3] = np.where(al > 0.5, a[..., :3] * 255.0 / np.maximum(al, 1e-3), 0)
    return np.clip(a + 0.5, 0, 255).astype(np.uint8)


def face_layer(rend, expr, blink, mouth, iris_hex):
    expr = expr if expr in FACES else "neutral"
    if expr == "talk":
        expr = "neutral"
    iris = tuple(int(c * 255) for c in hexrgb(iris_hex))
    key = f"objface:{expr}:{int(blink)}:{int(mouth)}:{iris_hex}"
    return rend.layer(key, lambda: face_rgba(expr, blink, int(mouth), iris))


# ----------------------------------------------------------------------------- the body

def _p(items, mesh, M, col, emis=0.0, gloss=0.25, layer=-1, temis=0.0, surf=0.35):
    items.append((mesh, M, col, emis, gloss, layer, temis, surf))


def _dirt(items, B, sp, amount, seed):
    """Grime spots and crumbs on the front and sides (deterministic per object)."""
    if amount <= 0:
        return
    r = np.random.default_rng(seed)
    n = int(10 + 40 * amount)
    w, h, d = float(sp["w"]), float(sp["h"]), float(sp["d"])
    for _ in range(n):
        side = r.random()
        sz = r.uniform(0.06, 0.22) * (0.6 + amount)
        col = [(0.32, 0.27, 0.2), (0.42, 0.36, 0.26), (0.25, 0.3, 0.2), (0.5, 0.45, 0.35)][int(r.integers(4))]
        if side < 0.7:  # front
            x, y = r.uniform(-w / 2 * 0.9, w / 2 * 0.9), r.uniform(0.1, h * 0.95)
            fy, fr = float(sp["face_y"]), float(sp["face"]) * 0.5
            if abs(x) < fr * 0.95 and abs(y - fy) < fr * 0.85:  # keep the eyes and mouth clean
                continue
            M = B @ T(x, y, d / 2 + 0.03) @ S(sz, sz * r.uniform(0.6, 1.2), 0.03)
        else:  # a side
            sgn = 1 if r.random() < 0.5 else -1
            M = B @ T(sgn * (w / 2 + 0.03), r.uniform(0.1, h * 0.95), r.uniform(-d / 2 * 0.8, d / 2 * 0.8)) @ S(0.03, sz, sz)
        _p(items, "sphere", M, col, gloss=0.05, surf=0.9)


def draw(items, rend, st, x, z, yaw, p, t, expr, blink, mouth, phase=0.0, y=0.0):
    """Append one talking object. p = pose_for(act...) (arms, bob, jump, shake, lean)."""
    sp = spec(st)
    size = float(st.get("size", 1.0))
    col = hexrgb(sp["color"])
    acc = hexrgb(sp.get("accent") or "#ffffff")
    w, h, d = float(sp["w"]), float(sp["h"]), float(sp["d"])
    lvl = int(mouth) if not isinstance(mouth, bool) else (2 if mouth else 0)
    # squash and stretch while talking, a little breathing when not
    sy = 1.0 + (0.035 if lvl == 2 else 0.018 if lvl == 1 else 0.008 * math.sin(t * 2.4 + phase))
    sx = 1.0 / math.sqrt(sy)
    shake = p.get("shake", 0.0)
    ox = math.sin(t * 61 + phase * 7) * shake * 0.6
    hop = p.get("jump", 0.0) + max(0.0, p.get("bob", 0.0)) * 0.6
    base_y = y + float(sp["base"]) * size
    B0 = T(x + ox, base_y + hop, z) @ RY(yaw + p.get("yaw_off", 0.0) + p.get("spin", 0.0)) @ S(size)
    B = B0 @ RZ(p.get("lean", 0.0) * 0.25) @ S(sx, sy, sx)
    name = st.get("object", "block")
    gl = 0.35
    if name == "phone":
        _p(items, "rbox", B @ T(0, h / 2, 0) @ S(w, h, d), col, gloss=0.6, surf=0.0)
        scr = hexrgb(sp.get("screen", "#3d4b59"))
        _p(items, "box", B @ T(0, h / 2, d / 2 + 0.01) @ S(w * 0.9, h * 0.93, 0.03), scr, gloss=0.95, surf=0.0)
        _p(items, "sphere", B @ T(0, h * 0.94, d / 2 + 0.03) @ S(0.16), (0.05, 0.05, 0.06), gloss=0.9, surf=0.0)
        face_bg = scr
    elif name == "pillow":
        _p(items, "rbox", B @ T(0, h / 2, 0) @ S(w, h, d), col, gloss=0.12, surf=1.6)
        for cx in (-1, 1):
            for cy in (0, 1):
                _p(items, "sphere", B @ T(cx * w * 0.47, 0.25 + cy * (h - 0.5), 0) @ S(0.55, 0.55, d * 0.55), shade(col, 0.95), surf=1.6)
        face_bg = col
    elif name == "sponge":
        _p(items, "rbox", B @ T(0, h / 2, 0) @ S(w, h, d), col, gloss=0.08, surf=0.95)
        _p(items, "rbox", B @ T(0, h + 0.28, 0) @ S(w, 0.56, d), acc, gloss=0.05, surf=1.7)
        face_bg = col
    elif name == "hand_dryer":
        _p(items, "box", B @ T(0, h / 2, -d / 2 - 0.05) @ S(w + 0.4, h + 0.4, 0.1), shade(col, 0.85), surf=0.0)
        _p(items, "rbox", B @ T(0, h / 2, 0) @ S(w, h, d), col, gloss=0.7, surf=0.0)
        _p(items, "box", B @ T(0, 0.15, d * 0.15) @ S(w * 0.5, 0.35, d * 0.6), (0.12, 0.12, 0.14), surf=0.0)
        face_bg = col
    elif name == "toothbrush":
        _p(items, "rbox", B @ T(0, h / 2, 0) @ S(w, h, d), col, gloss=0.7, surf=0.0)
        _p(items, "rbox", B @ T(0, h + 0.5, 0) @ S(w * 0.55, 1.0, d * 0.8), col, gloss=0.7, surf=0.0)
        _p(items, "box", B @ T(0, h + 1.5, 0.1) @ S(w * 0.7, 1.4, d * 0.9), (0.96, 0.96, 0.98), gloss=0.1, surf=2.6)
        face_bg = col
    elif name == "towel":
        _p(items, "cyl", B @ T(0, h + 0.15, -0.2) @ RZ(math.pi / 2) @ S(0.28, w + 1.6, 0.28), (0.75, 0.75, 0.78), gloss=0.8)
        _p(items, "rbox", B @ T(0, h / 2, 0) @ S(w, h, d), col, gloss=0.05, surf=1.8)
        face_bg = col
    elif name == "remote":
        _p(items, "rbox", B @ T(0, h / 2, 0) @ S(w, h, d), col, gloss=0.4, surf=0.0)
        for j in range(3):
            for i in (-1, 0, 1):
                _p(items, "sphere", B @ T(i * 0.45, 0.7 + j * 0.5, d / 2 + 0.02) @ S(0.26, 0.2, 0.08), (0.75, 0.75, 0.8))
        _p(items, "sphere", B @ T(0, h - 0.5, d / 2 + 0.02) @ S(0.35, 0.35, 0.1), (0.85, 0.15, 0.15))
        face_bg = col
    elif name == "mug":
        _p(items, "cyl", B @ T(0, h / 2, 0) @ S(w, h, d), col, gloss=0.8, surf=0.0)
        _p(items, "rbox", B @ T(w / 2 + 0.35, h * 0.55, 0) @ S(0.45, h * 0.55, 0.45), col, gloss=0.8)
        face_bg = col
    elif name == "water_bottle":
        _p(items, "cyl", B @ T(0, h / 2, 0) @ S(w, h, d), col, gloss=0.9, surf=0.0)
        _p(items, "cyl", B @ T(0, h + 0.35, 0) @ S(w * 0.55, 0.7, d * 0.55), (0.2, 0.35, 0.8), gloss=0.5)
        face_bg = col
    elif name == "sneaker":
        _p(items, "rbox", B @ T(0, 0.15, 0) @ S(w * 1.05, 0.3, d * 1.02), (0.95, 0.95, 0.95), gloss=0.2)
        _p(items, "rbox", B @ T(0, h / 2 + 0.2, -0.2) @ S(w, h, d * 0.92), col, gloss=0.2, surf=1.0)
        _p(items, "box", B @ T(0, h * 0.6, 0.6) @ S(w * 1.02, 0.18, 1.4), acc)
        face_bg = col
    elif name == "laptop":
        _p(items, "rbox", B @ T(0, 0.15, 0) @ S(w, 0.3, d), col, gloss=0.6)
        _p(items, "rbox", B @ T(0, 0.3 + h / 2 - 0.15, -d / 2 + 0.2) @ RX(-0.12) @ S(w, h - 0.3, 0.2), col, gloss=0.6)
        scr = hexrgb(sp.get("screen", "#2c3440"))
        _p(items, "box", B @ T(0, 0.3 + h / 2 - 0.15, -d / 2 + 0.32) @ RX(-0.12) @ S(w * 0.9, h * 0.82, 0.02), scr, gloss=0.9)
        face_bg = scr
        d = -d + 0.85  # the face goes on the screen, set back on the base
    elif name == "toilet_paper":
        _p(items, "cyl", B @ T(0, h / 2, 0) @ S(w, h, d), col, gloss=0.05, surf=1.4)
        _p(items, "cyl", B @ T(0, h + 0.01, 0) @ S(w * 0.35, 0.04, d * 0.35), (0.7, 0.6, 0.45))
        face_bg = col
    else:  # money, mattress, cutting board, keys, block: a rounded slab in its colour
        mesh = "box" if name == "money" else "rbox"
        _p(items, mesh, B @ T(0, h / 2, 0) @ S(w, h, d), col, gloss=gl, surf=1.4 if name == "mattress" else 0.5)
        if name == "money":
            _p(items, "box", B @ T(0, h / 2, d / 2 + 0.01) @ S(w * 0.92, h * 0.86, 0.01), shade(col, 0.85))
        face_bg = col
    # the face, on a plane just in front of the body's front surface
    fs = float(sp["face"])
    fy = float(sp["face_y"])
    fz = (abs(d) / 2 + 0.05) if name != "laptop" else (-float(sp["d"]) / 2 + 0.36)
    lay = face_layer(rend, expr, blink, lvl, st.get("iris", "#7a4a22"))
    F = B @ T(0, fy, fz) @ (RX(-0.12) if name == "laptop" else np.eye(4)) @ S(fs, fs, 0.02)
    # the face plane copies the finish of the surface behind it, so only the face shows (no visible square)
    fg, fsurf = 0.5, 0.0
    for it in reversed(items):
        if tuple(it[2]) == tuple(face_bg):
            fg, fsurf = it[4], (it[7] if len(it) > 7 else 0.35)
            break
    _p(items, "box", F, face_bg, gloss=fg, layer=lay, temis=-1.0, surf=fsurf)  # a decal: only the face shows
    if name in ("mug", "water_bottle", "toilet_paper"):  # round fronts: push the face plane out to the curve
        pass
    _dirt(items, B, sp, float(st.get("dirt", 0.0)), sum(map(ord, name)) * 7 + int(phase * 100))
    # stubby cartoon arms with white glove hands
    if sp["arms"] and st.get("arms", True):
        arm_col = hexrgb(st.get("arm_color")) if st.get("arm_color") else shade(col, 0.55)
        ay = min(h * 0.45, fy) if name not in ("laptop",) else 0.8
        for side, ang, roll in ((-1, p.get("la", 0.0), p.get("lar", 0.2)), (1, p.get("ra", 0.0), p.get("rar", 0.2))):
            sh = B @ T(side * (w / 2 + 0.05), ay, 0)
            A = sh @ RZ(side * (0.5 + roll)) @ RX(-ang)
            _p(items, "body", A @ T(0, -0.75, 0) @ S(0.26, 1.5, 0.26), arm_col, gloss=0.3, surf=0.0)
            _p(items, "sphere", A @ T(0, -1.55, 0) @ S(0.62), (0.97, 0.97, 0.96), gloss=0.35, surf=0.0)
    return B0
