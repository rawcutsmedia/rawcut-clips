"""Blocky characters for the story videos: original figures built from boxes, with drawn faces,
hair, hats and accessories, and simple keyframe-free animation (walk, run, point, cheer...).

A character style is a dict, e.g.
  {"skin": "#f1c27d", "shirt": "#3a6fd8", "pants": "#2c2c38", "hair": "short", "hair_color": "#3b2416",
   "hat": "cap", "hat_color": "#c33", "extra": ["glasses"], "size": 1.0, "sleeves": true}
"""
import math

import numpy as np

from blockworld import RX, RY, RZ, S, T, hexrgb, shade

SKINS = ["#f6d1b0", "#f1c27d", "#e0ac69", "#c68642", "#8d5524", "#6b3f1f", "#ffdbac"]
HAIRS = ["short", "long", "spiky", "bun", "curly", "buzz", "ponytail", "swoop"]
HAIR_COLORS = ["#2b1b10", "#4a2f1d", "#6b4423", "#b8860b", "#1a1a1a", "#d9a441", "#8b3a1a", "#c0c0c0"]
SHIRTS = ["#3a6fd8", "#d84a3a", "#2eaa5c", "#f2b134", "#8e44ad", "#e67e22", "#1abc9c", "#e84393",
          "#34495e", "#ecf0f1", "#2c3e50", "#c0392b", "#16a085", "#f39c12"]
PANTS = ["#2c2c38", "#34495e", "#1f3a60", "#4b3b2a", "#222", "#5d6d7e", "#3d2b56"]

# ----------------------------------------------------------------------------- faces

EXPRESSIONS = ("neutral", "smile", "happy", "grin", "sad", "cry", "scared", "shocked", "angry", "smirk",
               "evil", "worried", "determined", "sleepy", "blank", "glow", "dead", "love", "nervous",
               "surprised", "talk", "laugh", "confused", "mask", "suspicious")


def face_rgba(expr, blink=False, mouth_open=False, size=256, eye_col=(20, 20, 24)):
    """Draw a classic blocky-toy face: black oval eyes, simple brows and mouth."""
    import pygame
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    k = size / 256
    ink = (*eye_col, 255)

    def L(pts, w=7):
        pygame.draw.lines(s, ink, False, [(x * k, y * k) for x, y in pts], max(1, int(w * k)))

    def E(cx, cy, w, h, col=ink):
        pygame.draw.ellipse(s, col, pygame.Rect((cx - w / 2) * k, (cy - h / 2) * k, w * k, h * k))

    def arc(cx, cy, w, h, a0, a1, wd=8):
        pygame.draw.arc(s, ink, pygame.Rect((cx - w / 2) * k, (cy - h / 2) * k, w * k, h * k), a0, a1, max(1, int(wd * k)))

    if expr in ("blank", "mask"):
        return np.frombuffer(pygame.image.tobytes(s, "RGBA"), np.uint8).reshape(size, size, 4).copy()
    ex, ey, ew, eh = 78, 108, 30, 44  # eye centres at x=128±50
    big = expr in ("scared", "shocked", "surprised")
    if big:
        ew, eh = 36, 54
    if expr == "glow":
        for cx in (128 - 50, 128 + 50):
            E(cx, ey, 46, 30, (255, 40, 30, 255))
            E(cx, ey, 22, 14, (255, 220, 200, 255))
        L([(96, 162), (112, 172), (128, 162), (144, 172), (160, 162)], 6)
        return np.frombuffer(pygame.image.tobytes(s, "RGBA"), np.uint8).reshape(size, size, 4).copy()
    for side in (-1, 1):
        cx = 128 + side * 50
        if expr == "dead":
            L([(cx - 16, ey - 16), (cx + 16, ey + 16)], 8)
            L([(cx - 16, ey + 16), (cx + 16, ey - 16)], 8)
        elif expr == "love":
            pygame.draw.polygon(s, (225, 30, 60, 255), [((cx - 20) * k, (ey - 6) * k), (cx * k, (ey + 20) * k),
                                                         ((cx + 20) * k, (ey - 6) * k), ((cx + 10) * k, (ey - 18) * k),
                                                         (cx * k, (ey - 8) * k), ((cx - 10) * k, (ey - 18) * k)])
        elif expr == "suspicious" and not blink:
            pygame.draw.rect(s, ink, pygame.Rect((cx - 15) * k, (ey - 4) * k, 30 * k, 14 * k), border_radius=int(6 * k))
            L([(cx - 20, ey - 14 + (6 if side > 0 else 0)), (cx + 20, ey - 14 + (0 if side > 0 else 6))], 8)
        elif blink or expr == "sleepy" or expr == "laugh":
            if expr == "laugh":
                L([(cx - 16, ey + 6), (cx, ey - 8), (cx + 16, ey + 6)], 8)
            else:
                L([(cx - 16, ey + 4), (cx + 16, ey + 4)], 8)
        else:
            E(cx, ey, ew, eh)
            E(cx - 5, ey - eh * 0.2, ew * 0.32, eh * 0.26, (255, 255, 255, 235))  # shine
            if big:
                E(cx + 6, ey + 10, 7, 9, (255, 255, 255, 200))
        # brows
        if expr in ("angry", "evil", "determined"):
            L([(cx + side * 22, ey - 48), (cx - side * 18, ey - 32)], 9)
        elif expr in ("sad", "cry", "worried", "scared", "nervous"):
            L([(cx + side * 22, ey - 34), (cx - side * 18, ey - 48)], 8)
        elif expr in ("shocked", "surprised"):
            arc(cx, ey - 52, 40, 22, 0.3, 2.85, 7)
        elif expr == "confused":
            if side < 0:
                L([(cx - 20, ey - 40), (cx + 18, ey - 40)], 8)
            else:
                arc(cx, ey - 50, 40, 22, 0.3, 2.85, 7)
    my = 172
    if mouth_open and expr not in ("dead",):
        E(128, my + 4, 46 if expr not in ("happy", "laugh", "grin") else 62, 34, (40, 14, 14, 255))
        E(128, my + 12, 26, 12, (200, 70, 80, 255))
    elif expr in ("smile", "neutral_smile"):
        arc(128, my - 22, 70, 50, math.pi * 1.1, math.pi * 1.9, 8)
    elif expr in ("happy", "laugh"):
        pygame.draw.polygon(s, (40, 14, 14, 255), [(96 * k, 160 * k), (160 * k, 160 * k), (150 * k, 186 * k),
                                                  (128 * k, 196 * k), (106 * k, 186 * k)])
        pygame.draw.rect(s, (250, 250, 250, 255), pygame.Rect(102 * k, 160 * k, 52 * k, 8 * k))
    elif expr == "grin":
        pygame.draw.rect(s, (40, 14, 14, 255), pygame.Rect(92 * k, 158 * k, 72 * k, 26 * k), border_radius=int(10 * k))
        pygame.draw.rect(s, (250, 250, 250, 255), pygame.Rect(96 * k, 160 * k, 64 * k, 10 * k))
    elif expr in ("sad", "cry"):
        arc(128, my + 26, 60, 40, math.pi * 0.15, math.pi * 0.85, 8)
        if expr == "cry":
            for cx in (128 - 50, 128 + 50):
                pygame.draw.rect(s, (90, 170, 255, 255), pygame.Rect((cx - 6) * k, (ey + 22) * k, 12 * k, 60 * k),
                                 border_radius=int(6 * k))
    elif expr in ("scared", "shocked", "surprised"):
        E(128, my + 6, 30 if expr != "scared" else 40, 38 if expr != "scared" else 30, (40, 14, 14, 255))
    elif expr == "angry":
        L([(104, my + 6), (128, my - 2), (152, my + 6)], 8)
    elif expr in ("smirk", "evil"):
        L([(100, my + 2), (130, my + 2), (156, my - 14)], 8)
        if expr == "evil":
            pygame.draw.polygon(s, (250, 250, 250, 255), [(118 * k, (my + 3) * k), (124 * k, (my + 14) * k), (130 * k, (my + 3) * k)])
    elif expr in ("worried", "nervous", "confused"):
        L([(100, my + 4), (114, my - 4), (128, my + 4), (142, my - 4), (156, my + 4)], 6)
        if expr == "nervous":
            pygame.draw.ellipse(s, (120, 190, 255, 255), pygame.Rect(196 * k, 60 * k, 18 * k, 28 * k))
    elif expr in ("determined", "suspicious"):
        L([(104, my), (152, my - (6 if expr == "suspicious" else 0))], 8)
    elif expr == "sleepy":
        E(128, my + 4, 16, 16, (40, 14, 14, 255))
    elif expr == "dead":
        L([(104, my + 4), (152, my + 4)], 8)
    elif expr == "love":
        arc(128, my - 22, 70, 50, math.pi * 1.1, math.pi * 1.9, 8)
    else:  # neutral
        arc(128, my - 26, 50, 36, math.pi * 1.2, math.pi * 1.8, 7)
    return np.frombuffer(pygame.image.tobytes(s, "RGBA"), np.uint8).reshape(size, size, 4).copy()


def face_layer(rend, expr, blink=False, mouth_open=False):
    expr = expr if expr in EXPRESSIONS else "neutral"
    if expr == "talk":
        expr, mouth_open = "neutral", True
    key = f"face:{expr}:{int(blink)}:{int(mouth_open)}"
    return rend.layer(key, lambda: face_rgba(expr, blink, mouth_open))


def text_rgba(text, fg=(255, 255, 255), bg=(30, 30, 36), size=512, font=None, border=None, bold_scale=1.0):
    """A sign/screen texture: centred text that fills the square, optional border."""
    import pygame
    pygame.font.init()
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    if bg is not None:
        s.fill((*bg, 255))
    if border:
        pygame.draw.rect(s, (*border, 255), s.get_rect(), int(size * 0.04))
    lines = [ln for ln in str(text).upper().split("\n")] if "\n" in str(text) else _wrap(str(text).upper(), 14)
    fs = int(size * 0.7 / max(1, len(lines)) * bold_scale)
    while fs > 12:
        f = pygame.font.Font(font, fs)
        w = max(f.size(ln)[0] for ln in lines)
        if w < size * 0.88:
            break
        fs = int(fs * 0.9)
    f = pygame.font.Font(font, fs)
    total = len(lines) * f.get_linesize()
    y = (size - total) / 2
    for ln in lines:
        img = f.render(ln, True, fg)
        s.blit(img, ((size - img.get_width()) / 2, y))
        y += f.get_linesize()
    return np.frombuffer(pygame.image.tobytes(s, "RGBA"), np.uint8).reshape(size, size, 4).copy()


def _wrap(text, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    return lines or [""]


# ----------------------------------------------------------------------------- styles

def random_style(rng, **over):
    st = {"skin": SKINS[rng.integers(len(SKINS))], "shirt": SHIRTS[rng.integers(len(SHIRTS))],
          "pants": PANTS[rng.integers(len(PANTS))], "hair": HAIRS[rng.integers(len(HAIRS))],
          "hair_color": HAIR_COLORS[rng.integers(len(HAIR_COLORS))], "sleeves": bool(rng.random() < 0.5)}
    st.update(over)
    return st


def normalize_style(st):
    st = dict(st or {})
    st.setdefault("skin", "#f1c27d")
    st.setdefault("shirt", "#3a6fd8")
    st.setdefault("pants", "#2c2c38")
    st.setdefault("hair", "short")
    st.setdefault("hair_color", "#3b2416")
    st.setdefault("size", 1.0)
    st.setdefault("sleeves", False)
    st.setdefault("extra", [])
    if isinstance(st["extra"], str):
        st["extra"] = [st["extra"]]
    return st


# ----------------------------------------------------------------------------- poses

def pose_for(act, t, phase=0.0, speed=1.0):
    """Joint angles for an action at local time t (seconds).
    Returns dict: la, ra (arm pitch, + = forward/up), lar, rar (arm roll outwards), ll, rl (leg pitch),
    head_yaw, head_pitch, lean, bob, yaw_off, lie (0..1 lying down), sit, shake."""
    p = dict(la=0, ra=0, lar=0.05, rar=0.05, ll=0, rl=0, head_yaw=0, head_pitch=0, lean=0, bob=0,
             lie=0, sit=0, shake=0, jump=0, spin=0)
    w = t * speed + phase
    br = math.sin(w * 2.0)
    p["bob"] = 0.025 * br
    p["la"] = 0.04 * br
    p["ra"] = -0.04 * br
    if act in ("walk", "sneak"):
        a = 0.55 if act == "walk" else 0.3
        s = math.sin(w * (7.5 if act == "walk" else 5))
        p.update(la=-a * s, ra=a * s, ll=a * s, rl=-a * s, bob=0.07 * abs(s))
        if act == "sneak":
            p.update(lean=0.25, bob=p["bob"] - 0.25)
    elif act == "run":
        s = math.sin(w * 11)
        p.update(la=-1.0 * s, ra=1.0 * s, ll=0.9 * s, rl=-0.9 * s, bob=0.18 * abs(s), lean=0.18)
    elif act == "talk":
        p.update(head_pitch=0.06 * math.sin(w * 6), ra=0.5 + 0.25 * math.sin(w * 4), rar=0.15)
    elif act == "point":
        p.update(ra=1.45, rar=0.0, head_pitch=-0.05)
    elif act == "wave":
        p.update(ra=2.7, rar=0.35 + 0.35 * math.sin(w * 10))
    elif act == "cheer":
        b = abs(math.sin(w * 6))
        p.update(la=2.8, ra=2.8, lar=0.25, rar=0.25, bob=0.35 * b, head_pitch=-0.15)
    elif act == "dance":
        s = math.sin(w * 7)
        p.update(la=1.4 + 0.8 * s, ra=1.4 - 0.8 * s, lar=0.4, rar=0.4, bob=0.12 * abs(s), yaw_off=0.35 * s,
                 ll=0.25 * s, rl=-0.25 * s)
    elif act == "scared":
        p.update(la=2.2, ra=2.2, lar=-0.35, rar=-0.35, shake=0.06, lean=-0.12, head_pitch=0.1)
    elif act == "shocked":
        p.update(la=0.6, ra=0.6, lar=0.7, rar=0.7, lean=-0.15, head_pitch=-0.05)
    elif act == "sad":
        p.update(head_pitch=0.45, la=0.05, ra=0.05, lar=0.0, rar=0.0, lean=0.12, bob=p["bob"] - 0.05)
    elif act == "cry":
        p.update(head_pitch=0.4, la=2.3, ra=2.3, lar=-0.45, rar=-0.45, shake=0.025, lean=0.15)
    elif act == "angry":
        p.update(la=0.25, ra=0.25, lar=0.35, rar=0.35, shake=0.03, lean=0.1, head_pitch=0.1)
    elif act == "stomp":
        s = abs(math.sin(w * 8))
        p.update(la=0.3, ra=0.3, lar=0.4, rar=0.4, rl=0.8 * s, shake=0.02)
    elif act == "think":
        p.update(ra=2.2, rar=-0.55, head_pitch=0.08, head_yaw=0.15, la=0.4, lar=-0.4)
    elif act == "shrug":
        p.update(la=0.5, ra=0.5, lar=0.9, rar=0.9, head_yaw=0.15)
    elif act == "look_around":
        p.update(head_yaw=0.7 * math.sin(w * 2.2))
    elif act == "sit":
        p.update(ll=1.5, rl=1.5, sit=1, la=0.4, ra=0.4)
    elif act in ("lie", "sleep", "dead"):
        p.update(lie=1)
    elif act == "fall":
        p.update(lie=min(1.0, t / 0.45), la=1.5, ra=1.5)
    elif act == "jump":
        ph = (w * 1.3) % 1.0
        p.update(jump=4 * ph * (1 - ph) * 2.2, la=2.6, ra=2.6, ll=0.4 * (1 - ph), rl=0.4 * (1 - ph))
    elif act == "float":
        p.update(bob=0.6 + 0.25 * math.sin(w * 2), la=0.5, ra=0.5, lar=0.6, rar=0.6, ll=0.2, rl=0.1)
    elif act == "fly":
        p.update(bob=2.5 + 0.3 * math.sin(w * 2), la=3.0, ra=0.2, lean=0.5)
    elif act == "push":
        p.update(la=1.5, ra=1.5, lean=0.25, ll=0.35, rl=-0.3)
    elif act == "grab":
        p.update(la=1.3 + 0.1 * math.sin(w * 8), ra=1.3 + 0.1 * math.sin(w * 8 + 1), lean=0.12)
    elif act == "hold":
        p.update(la=1.0, ra=1.0, lar=-0.15, rar=-0.15)
    elif act == "spin":
        p.update(spin=w * 9, la=1.5, ra=1.5, lar=1.2, rar=1.2)
    elif act == "kneel":
        p.update(sit=0.55, ll=1.5, rl=0.0, head_pitch=0.3)
    elif act == "facepalm":
        p.update(ra=2.5, rar=-0.6, head_pitch=0.35)
    elif act == "laugh":
        p.update(head_pitch=-0.25 + 0.08 * math.sin(w * 14), la=0.4, ra=0.4, lar=0.3, rar=0.3,
                 bob=0.05 * abs(math.sin(w * 14)))
    elif act == "type":
        p.update(la=1.2 + 0.1 * math.sin(w * 20), ra=1.2 + 0.1 * math.sin(w * 20 + 2), head_pitch=0.2)
    elif act == "eat":
        p.update(ra=2.0 + 0.4 * math.sin(w * 7), rar=-0.4)
    elif act == "salute":
        p.update(ra=2.6, rar=-0.9)
    elif act == "tpose":
        p.update(la=0.0, ra=0.0, lar=1.57, rar=1.57)
    return p


# ----------------------------------------------------------------------------- build

def part(items, mesh, M, color, emis=0.0, gloss=0.25, layer=-1, temis=0.0):
    items.append((mesh, M, color, emis, gloss, layer, temis))


def character(items, rend, st, x, z, yaw, act="idle", t=0.0, expr="neutral", blink=False, mouth=False,
              phase=0.0, y=0.0, speed=1.0, hold=None):
    """Append one character's parts. Feet at (x, y, z), facing yaw (0 = +z, toward the default camera)."""
    st = normalize_style(st)
    p = pose_for(act, t, phase, speed)
    sz = float(st.get("size", 1.0))
    skin, shirt, pants = hexrgb(st["skin"]), hexrgb(st["shirt"]), hexrgb(st["pants"])
    body_col = hexrgb(st.get("body")) if st.get("body") else None
    if st.get("kind") == "robot":
        skin = hexrgb(st.get("skin", "#9aa3ad"))
    arm_col = shirt if st.get("sleeves") else skin
    shake = p["shake"]
    sx = math.sin(t * 61 + phase * 7) * shake
    sz_ = math.cos(t * 53 + phase * 5) * shake
    yaw_total = yaw + p.get("yaw_off", 0) + p.get("spin", 0)
    base = T(x + sx, y + p["bob"] * sz + p["jump"], z + sz_) @ RY(yaw_total) @ S(sz)
    if p["lie"] > 0:
        # tip over backwards around the feet, then lie flat (raised a little so the body sits on the floor)
        a = p["lie"] * (math.pi / 2)
        base = base @ T(0, 0.5 * p["lie"], 0) @ RX(-a)
    if p["sit"] > 0:
        base = base @ T(0, -1.0 * p["sit"], 0)
    lean = RX(p["lean"])
    hip = base @ T(0, 2.0, 0)
    torso = hip @ lean
    # legs
    shoe = hexrgb(st.get("shoes", "#2a2a2a"))
    for side, ang in ((-1, p["ll"]), (1, p["rl"])):
        L = hip @ T(0.5 * side, 0, 0) @ RX(-ang)
        part(items, "rbox", L @ T(0, -0.85, 0) @ S(0.96, 1.7, 1.0), body_col or pants, gloss=0.15)
        part(items, "rbox", L @ T(0, -1.82, 0.06) @ S(0.98, 0.36, 1.1), shoe, gloss=0.3)
    # torso
    part(items, "rbox", torso @ T(0, 1.0, 0) @ S(2.0, 2.0, 1.0), body_col or shirt, gloss=0.18,
         layer=rend.layer(f"shirt:{st['shirt_text']}", lambda: text_rgba(st["shirt_text"], fg=(255, 255, 255), bg=None))
         if st.get("shirt_text") else -1)
    if "tie" in st["extra"]:
        part(items, "box", torso @ T(0, 1.15, 0.52) @ S(0.3, 1.4, 0.05), hexrgb(st.get("tie_color", "#b22")))
    if "belt" in st["extra"]:
        part(items, "box", torso @ T(0, 0.12, 0) @ S(2.04, 0.22, 1.04), (0.12, 0.1, 0.08))
    if "cape" in st["extra"]:
        part(items, "box", torso @ T(0, 0.2, -0.6) @ RX(0.12) @ S(2.1, 3.4, 0.08), hexrgb(st.get("cape_color", "#b0122b")))
    if "backpack" in st["extra"]:
        part(items, "rbox", torso @ T(0, 1.0, -0.75) @ S(1.5, 1.6, 0.6), hexrgb(st.get("pack_color", "#d35400")))
    if "wings" in st["extra"]:
        wc = hexrgb(st.get("wing_color", "#f5f5f5"))
        for side in (-1, 1):
            flap = 0.25 * math.sin(t * 5 + phase)
            part(items, "box", torso @ T(0.4 * side, 1.4, -0.6) @ RY(side * (0.5 + flap)) @ T(1.3 * side, 0, 0)
                 @ S(2.6, 1.6, 0.08), wc, emis=0.15)
    if "badge" in st["extra"]:
        part(items, "box", torso @ T(0.55, 1.45, 0.51) @ S(0.35, 0.4, 0.05), (0.95, 0.78, 0.2), gloss=0.9)
    # arms
    for side, ang, roll in ((-1, p["la"], p["lar"]), (1, p["ra"], p["rar"])):
        A = torso @ T(1.5 * side, 1.95, 0) @ RZ(side * roll) @ RX(-ang)
        part(items, "rbox", A @ T(0, -0.95, 0) @ S(0.96, 1.9, 0.96), arm_col if st.get("sleeves") else skin,
             gloss=0.2)
        if st.get("sleeves"):
            part(items, "rbox", A @ T(0, -1.72, 0) @ S(0.98, 0.42, 0.98), skin, gloss=0.2)
        if hold and side == 1:
            _held(items, rend, hold, A @ T(0, -2.05, 0.35))
    # head
    H = torso @ T(0, 2.0, 0) @ RY(p["head_yaw"]) @ RX(p["head_pitch"])
    hcol = skin
    is_mask = "mask" in st["extra"]
    flayer = face_layer(rend, "blank" if is_mask else expr, blink, mouth)
    part(items, "head", H @ T(0, 0.62, 0) @ S(1.25, 1.2, 1.2), hcol, gloss=0.25, layer=flayer)
    _hair(items, H, st)
    _hat(items, rend, H, st)
    if is_mask:  # full head cover with a dark visor slit and a small red camera light
        mc = hexrgb(st.get("mask_color", "#8c9196"))
        part(items, "head", H @ T(0, 0.66, 0) @ S(1.4, 1.36, 1.36), mc, gloss=0.35)
        part(items, "box", H @ T(0, 0.74, 0.66) @ S(1.04, 0.2, 0.06), (0.06, 0.06, 0.08), gloss=0.9)
        if st.get("mask_light", True):
            part(items, "sphere", H @ T(0.36, 1.0, 0.66) @ S(0.16), (1.0, 0.08, 0.06), emis=1.0)
    if "sunglasses" in st["extra"]:
        for side in (-1, 1):
            part(items, "box", H @ T(0.3 * side, 0.73, 0.62) @ S(0.42, 0.3, 0.04), (0.05, 0.05, 0.06), gloss=0.9)
        part(items, "box", H @ T(0, 0.78, 0.62) @ S(0.2, 0.06, 0.04), (0.1, 0.1, 0.1))
    elif "glasses" in st["extra"]:  # thin frames around the eyes
        fc = (0.1, 0.1, 0.12)
        for side in (-1, 1):
            cx = 0.39 * side
            part(items, "box", H @ T(cx, 0.88, 0.62) @ S(0.4, 0.05, 0.03), fc)
            part(items, "box", H @ T(cx, 0.6, 0.62) @ S(0.4, 0.05, 0.03), fc)
            part(items, "box", H @ T(cx - 0.18, 0.74, 0.62) @ S(0.05, 0.3, 0.03), fc)
            part(items, "box", H @ T(cx + 0.18, 0.74, 0.62) @ S(0.05, 0.3, 0.03), fc)
        part(items, "box", H @ T(0, 0.82, 0.62) @ S(0.4, 0.05, 0.03), fc)
    if "beard" in st["extra"]:
        part(items, "rbox", H @ T(0, 0.18, 0.42) @ S(1.1, 0.55, 0.42), hexrgb(st["hair_color"]))
    if "horns" in st["extra"]:
        for side in (-1, 1):
            part(items, "box", H @ T(0.42 * side, 1.35, 0) @ RZ(-side * 0.35) @ S(0.18, 0.45, 0.18), (0.75, 0.1, 0.1))
    if "halo" in st["extra"]:
        part(items, "cyl", H @ T(0, 1.65, 0) @ S(1.1, 0.06, 1.1), (1.0, 0.9, 0.4), emis=1.0)
    if "antenna" in st["extra"]:
        part(items, "box", H @ T(0, 1.45, 0) @ S(0.08, 0.5, 0.08), (0.6, 0.6, 0.65))
        part(items, "sphere", H @ T(0, 1.75, 0) @ S(0.22), (1.0, 0.3, 0.2), emis=1.0)
    if "headphones" in st["extra"]:
        part(items, "box", H @ T(0, 1.28, 0) @ S(1.4, 0.15, 0.3), (0.1, 0.1, 0.12))
        for side in (-1, 1):
            part(items, "rbox", H @ T(0.68 * side, 0.65, 0) @ S(0.22, 0.5, 0.5), (0.1, 0.1, 0.12))
    return H


def _held(items, rend, hold, M):
    kind = hold if isinstance(hold, str) else hold.get("type", "box")
    if kind == "phone":
        part(items, "box", M @ S(0.5, 0.9, 0.1), (0.08, 0.08, 0.1), gloss=0.9)
        part(items, "box", M @ T(0, 0, 0.06) @ S(0.42, 0.78, 0.02), (0.5, 0.75, 1.0), emis=0.9)
    elif kind == "sword":
        part(items, "box", M @ T(0, 0, 0.4) @ RX(1.57) @ T(0, 1.4, 0) @ S(0.16, 2.6, 0.06), (0.85, 0.88, 0.92), gloss=1.0)
        part(items, "box", M @ T(0, 0, 0.4) @ S(0.7, 0.14, 0.14), (0.6, 0.45, 0.1))
    elif kind == "money":
        part(items, "box", M @ S(0.8, 0.12, 0.45), (0.35, 0.7, 0.35))
    elif kind == "torch" or kind == "flashlight":
        part(items, "cyl", M @ RX(1.57) @ S(0.25, 0.8, 0.25), (0.2, 0.2, 0.22))
        part(items, "sphere", M @ T(0, 0, 0.45) @ S(0.3), (1.0, 0.95, 0.7), emis=1.0)
    elif kind == "orb":
        part(items, "sphere", M @ T(0, 0, 0.2) @ S(0.7), (0.5, 0.85, 1.0), emis=1.0)
    elif kind == "key":
        part(items, "box", M @ S(0.15, 0.7, 0.08), (0.95, 0.8, 0.25), gloss=0.9)
    elif kind == "book":
        part(items, "box", M @ S(0.7, 0.9, 0.25), (0.55, 0.15, 0.15))
    elif kind == "cup":
        part(items, "cyl", M @ S(0.45, 0.6, 0.45), (0.95, 0.95, 0.95))
    elif kind == "flower":
        part(items, "box", M @ T(0, 0.4, 0) @ S(0.06, 0.8, 0.06), (0.2, 0.6, 0.2))
        part(items, "sphere", M @ T(0, 0.85, 0) @ S(0.35), (0.95, 0.3, 0.5))
    elif kind == "letter":
        part(items, "box", M @ S(0.8, 0.55, 0.05), (0.96, 0.94, 0.88))
    elif kind == "candy":
        part(items, "sphere", M @ S(0.5), (0.95, 0.25, 0.55), gloss=0.9)
    else:
        part(items, "rbox", M @ S(0.6), hexrgb(hold.get("color", "#c8a165")) if isinstance(hold, dict) else (0.78, 0.63, 0.4))


def _hair(items, H, st):
    hc = hexrgb(st["hair_color"])
    h = st.get("hair", "short")
    if h in (None, "none", "bald") or st.get("hat") in ("helmet", "hood", "astronaut") or "mask" in st["extra"]:
        return
    if h == "short":
        part(items, "rbox", H @ T(0, 1.18, -0.05) @ S(1.34, 0.36, 1.3), hc, gloss=0.2)
        part(items, "rbox", H @ T(0, 0.85, -0.5) @ S(1.34, 0.8, 0.34), hc, gloss=0.2)
        part(items, "rbox", H @ T(0, 1.08, 0.56) @ S(1.3, 0.2, 0.18), hc, gloss=0.2)
    elif h == "buzz":
        part(items, "rbox", H @ T(0, 1.13, -0.08) @ S(1.3, 0.22, 1.26), hc, gloss=0.1)
    elif h == "swoop":
        part(items, "rbox", H @ T(0, 1.2, -0.05) @ S(1.36, 0.4, 1.32), hc, gloss=0.2)
        part(items, "rbox", H @ T(-0.15, 1.05, 0.55) @ RZ(0.35) @ S(1.1, 0.32, 0.3), hc, gloss=0.2)
        part(items, "rbox", H @ T(0, 0.85, -0.5) @ S(1.34, 0.8, 0.34), hc, gloss=0.2)
    elif h == "spiky":
        part(items, "rbox", H @ T(0, 1.15, -0.05) @ S(1.32, 0.3, 1.28), hc)
        for k, (dx, dz) in enumerate(((-0.4, 0.3), (0, 0.35), (0.4, 0.3), (-0.3, -0.25), (0.3, -0.25), (0, -0.05))):
            part(items, "box", H @ T(dx, 1.45, dz) @ RZ(dx * 0.8) @ RX(-dz * 0.8) @ S(0.32, 0.55, 0.32), hc)
    elif h in ("long", "ponytail", "bun"):
        part(items, "rbox", H @ T(0, 1.17, -0.05) @ S(1.36, 0.36, 1.32), hc, gloss=0.25)
        part(items, "rbox", H @ T(0, 1.02, 0.56) @ S(1.3, 0.24, 0.18), hc, gloss=0.25)
        if h == "long":
            part(items, "rbox", H @ T(0, 0.35, -0.5) @ S(1.4, 1.9, 0.38), hc, gloss=0.25)
            for side in (-1, 1):
                part(items, "rbox", H @ T(0.66 * side, 0.45, -0.05) @ S(0.16, 1.5, 1.05), hc, gloss=0.25)
        else:
            part(items, "rbox", H @ T(0, 0.85, -0.52) @ S(1.36, 0.8, 0.32), hc, gloss=0.25)
            if h == "bun":
                part(items, "sphere", H @ T(0, 1.5, -0.45) @ S(0.62), hc, gloss=0.25)
            else:
                part(items, "rbox", H @ T(0, 0.55, -0.85) @ RX(0.3) @ S(0.42, 1.2, 0.42), hc, gloss=0.25)
    elif h == "curly" or h == "afro":
        big = 1.0 if h == "curly" else 1.35
        part(items, "sphere", H @ T(0, 1.15, -0.1) @ S(1.6 * big, 0.95 * big, 1.5 * big), hc, gloss=0.05)
    elif h == "mohawk":
        part(items, "box", H @ T(0, 1.42, -0.05) @ S(0.3, 0.6, 1.3), hc)


def _hat(items, rend, H, st):
    hat = st.get("hat")
    if not hat:
        return
    c = hexrgb(st.get("hat_color", "#c0392b"))
    if hat == "cap":
        part(items, "rbox", H @ T(0, 1.25, -0.02) @ S(1.36, 0.42, 1.32), c)
        part(items, "box", H @ T(0, 1.1, 0.8) @ S(1.2, 0.08, 0.7), c)
    elif hat == "beanie":
        part(items, "rbox", H @ T(0, 1.25, -0.02) @ S(1.38, 0.55, 1.34), c)
        part(items, "sphere", H @ T(0, 1.6, 0) @ S(0.35), shade(c, 1.2))
    elif hat == "top_hat":
        part(items, "cyl", H @ T(0, 1.25, 0) @ S(1.7, 0.08, 1.7), c, gloss=0.4)
        part(items, "cyl", H @ T(0, 1.75, 0) @ S(1.1, 1.0, 1.1), c, gloss=0.4)
    elif hat == "crown":
        gold = (0.98, 0.78, 0.2)
        part(items, "box", H @ T(0, 1.32, 0) @ S(1.3, 0.3, 1.26), gold, gloss=1.0)
        for dx in (-0.5, 0, 0.5):
            for dz in (-0.5, 0.5):
                part(items, "box", H @ T(dx, 1.6, dz) @ RY(0.785) @ S(0.22, 0.32, 0.22), gold, gloss=1.0)
        part(items, "sphere", H @ T(0, 1.34, 0.64) @ S(0.22), (0.9, 0.1, 0.2), emis=0.4)
    elif hat == "helmet" or hat == "astronaut":
        part(items, "head", H @ T(0, 0.72, -0.02) @ S(1.55, 1.5, 1.5), c if hat == "helmet" else (0.95, 0.95, 0.97), gloss=0.6)
        if hat == "astronaut":
            part(items, "box", H @ T(0, 0.68, 0.72) @ S(1.1, 0.8, 0.06), (0.15, 0.2, 0.3), gloss=1.0, emis=0.1)
        else:
            part(items, "box", H @ T(0, 0.7, 0.72) @ S(1.1, 0.35, 0.06), (0.1, 0.1, 0.12), gloss=1.0)
    elif hat == "hood":
        part(items, "head", H @ T(0, 0.78, -0.12) @ S(1.55, 1.5, 1.45), c)
    elif hat == "chef":
        part(items, "cyl", H @ T(0, 1.55, 0) @ S(1.25, 0.8, 1.25), (0.97, 0.97, 0.97))
        part(items, "sphere", H @ T(0, 2.0, 0) @ S(1.5, 0.6, 1.5), (0.97, 0.97, 0.97))
    elif hat == "wizard":
        for k in range(5):
            w = 1.6 - k * 0.32
            part(items, "box", H @ T(0.05 * k, 1.3 + k * 0.42, -0.05 * k) @ S(w, 0.42, w), c)
    elif hat == "police":
        part(items, "rbox", H @ T(0, 1.3, 0) @ S(1.4, 0.45, 1.4), c)
        part(items, "box", H @ T(0, 1.14, 0.75) @ S(1.2, 0.08, 0.5), (0.08, 0.08, 0.1), gloss=0.8)
        part(items, "box", H @ T(0, 1.32, 0.71) @ S(0.3, 0.3, 0.04), (0.95, 0.8, 0.25), gloss=1.0)
    elif hat == "headband":
        part(items, "box", H @ T(0, 1.02, 0) @ S(1.32, 0.2, 1.28), c)
    elif hat == "party":
        for k in range(4):
            w = 0.8 - k * 0.2
            part(items, "box", H @ T(0, 1.4 + k * 0.3, 0) @ S(w, 0.3, w), c if k % 2 == 0 else (1, 1, 1))
