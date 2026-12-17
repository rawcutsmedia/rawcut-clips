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

EXPRESSIONS = ("disgusted", "proud", "neutral", "smile", "happy", "grin", "sad", "cry", "scared", "shocked", "angry", "smirk",
               "evil", "worried", "determined", "sleepy", "blank", "glow", "dead", "love", "nervous",
               "surprised", "talk", "laugh", "confused", "mask", "suspicious")


def face_rgba(expr, blink=False, mouth_open=False, size=256, eye_col=(18, 16, 20)):
    """Bold toy-figure face: big glossy oval eyes, thick brows, chunky mouth shapes."""
    import pygame
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    k = size / 256
    ink = (*eye_col, 255)
    dark_mouth = (36, 10, 14, 255)
    teeth = (250, 250, 248, 255)
    tongue = (214, 84, 96, 255)

    def P(pts):
        return [(x * k, y * k) for x, y in pts]

    def L(pts, w=7):
        pygame.draw.lines(s, ink, False, P(pts), max(1, int(w * k)))
        for x, y in (pts[0], pts[-1]):  # round caps
            pygame.draw.circle(s, ink, (x * k, y * k), max(1, int(w * k / 2)))

    def E(cx, cy, w, h, col=ink):
        pygame.draw.ellipse(s, col, pygame.Rect((cx - w / 2) * k, (cy - h / 2) * k, w * k, h * k))

    def poly(pts, col=ink):
        pygame.draw.polygon(s, col, P(pts))

    def arc(cx, cy, w, h, a0, a1, wd=7):
        pygame.draw.arc(s, ink, pygame.Rect((cx - w / 2) * k, (cy - h / 2) * k, w * k, h * k), a0, a1, max(1, int(wd * k)))

    def brow(cx, side, inner_y, outer_y, thick=8):
        ix, ox = cx - side * 22, cx + side * 24
        poly([(ix, inner_y), (ox, outer_y), (ox, outer_y - thick), (ix, inner_y - thick * 0.8)])

    def out():  # features drawn on a 256 canvas, then enlarged ~1.3x about the face centre
        big_s = pygame.transform.smoothscale(s, (int(size * 1.02), int(size * 1.02)))
        o = pygame.Surface((size, size), pygame.SRCALPHA)
        o.blit(big_s, (-(big_s.get_width() - size) // 2, -(big_s.get_height() - size) // 2 - int(size * 0.05)))
        return np.frombuffer(pygame.image.tobytes(o, "RGBA"), np.uint8).reshape(size, size, 4).copy()
    if expr in ("blank", "mask"):
        return out()
    ey = 112
    ew, eh = 24, 40
    big = expr in ("scared", "shocked", "surprised")
    if big:
        ew, eh = 32, 50
    if expr == "glow":
        for cx in (128 - 46, 128 + 46):
            E(cx, ey, 48, 30, (255, 40, 30, 255))
            E(cx, ey, 22, 14, (255, 225, 205, 255))
        L([(94, 168), (110, 178), (128, 168), (146, 178), (162, 168)], 7)
        return out()
    for side in (-1, 1):
        cx = 128 + side * 40
        if expr == "dead":
            L([(cx - 16, ey - 16), (cx + 16, ey + 16)], 7)
            L([(cx - 16, ey + 16), (cx + 16, ey - 16)], 7)
        elif expr == "love":
            poly([(cx - 22, ey - 6), (cx, ey + 22), (cx + 22, ey - 6), (cx + 11, ey - 19), (cx, ey - 9), (cx - 11, ey - 19)],
                 (230, 30, 64, 255))
        elif expr == "suspicious" and not blink:
            pygame.draw.rect(s, ink, pygame.Rect((cx - 17) * k, (ey - 5) * k, 34 * k, 16 * k), border_radius=int(7 * k))
        elif blink or expr in ("sleepy", "laugh"):
            if expr == "laugh" or expr == "happy" and not blink:
                L([(cx - 17, ey + 7), (cx, ey - 9), (cx + 17, ey + 7)], 7)
            else:
                L([(cx - 17, ey + 4), (cx + 17, ey + 4)], 7)
        else:
            E(cx, ey, ew, eh)
            E(cx - 3, ey - eh * 0.24, ew * 0.24, eh * 0.16, (255, 255, 255, 150))
        # brows (filled, chunky)
        if expr in ("angry", "evil", "determined"):
            brow(cx, side, ey - 26, ey - 40, 12)
        elif expr in ("sad", "cry", "worried", "scared", "nervous"):
            brow(cx, side, ey - 40, ey - 28, 11)
        elif expr in ("shocked", "surprised"):
            arc(cx, ey - 50, 44, 24, 0.25, 2.9, 10)
        elif expr == "confused":
            if side < 0:
                brow(cx, side, ey - 40, ey - 40, 10)
            else:
                arc(cx, ey - 48, 44, 24, 0.25, 2.9, 10)
        elif expr == "suspicious":
            brow(cx, side, ey - 26 if side < 0 else ey - 38, ey - 30 if side < 0 else ey - 44, 10)
        elif expr in ("happy", "smile", "grin", "laugh", "love"):
            arc(cx, ey - 44, 40, 18, 0.35, 2.8, 8)
    my = 176
    if mouth_open and expr != "dead":
        w_ = 66 if expr in ("happy", "laugh", "grin") else 50
        E(128, my + 2, w_, 40, dark_mouth)
        E(128, my + 12, w_ * 0.55, 14, tongue)
        pygame.draw.rect(s, teeth, pygame.Rect((128 - w_ * 0.36) * k, (my - 16) * k, w_ * 0.72 * k, 9 * k), border_radius=int(4 * k))
    elif expr in ("smile", "neutral_smile", "love"):
        arc(128, my - 24, 76, 52, math.pi * 1.12, math.pi * 1.88, 8)
    elif expr in ("happy", "laugh"):
        poly([(90, 158), (166, 158), (156, 188), (128, 200), (100, 188)], dark_mouth)
        pygame.draw.rect(s, teeth, pygame.Rect(96 * k, 158 * k, 64 * k, 10 * k))
        E(128, 190, 30, 10, tongue)
    elif expr == "grin":
        pygame.draw.rect(s, dark_mouth, pygame.Rect(86 * k, 156 * k, 84 * k, 32 * k), border_radius=int(12 * k))
        pygame.draw.rect(s, teeth, pygame.Rect(91 * k, 159 * k, 74 * k, 12 * k), border_radius=int(4 * k))
        pygame.draw.rect(s, teeth, pygame.Rect(91 * k, 176 * k, 74 * k, 9 * k), border_radius=int(4 * k))
    elif expr in ("sad", "cry"):
        arc(128, my + 26, 64, 42, math.pi * 0.15, math.pi * 0.85, 8)
        if expr == "cry":
            for cx in (128 - 46, 128 + 46):
                pygame.draw.rect(s, (80, 165, 255, 255), pygame.Rect((cx - 7) * k, (ey + 26) * k, 14 * k, 70 * k),
                                 border_radius=int(7 * k))
    elif expr in ("scared", "shocked", "surprised"):
        # big open mouth with a white top row of teeth, like a gasp
        w_, h_ = (40, 50) if expr != "scared" else (54, 40)
        E(128, my + 6, w_, h_, dark_mouth)
        pygame.draw.rect(s, teeth, pygame.Rect((128 - w_ * 0.32) * k, (my + 6 - h_ * 0.42) * k, w_ * 0.64 * k, h_ * 0.3 * k),
                         border_radius=int(5 * k))
    elif expr == "angry":
        poly([(100, my + 8), (128, my - 4), (156, my + 8), (156, my + 16), (128, my + 6), (100, my + 16)])
    elif expr in ("smirk", "evil"):
        L([(98, my + 4), (130, my + 4), (158, my - 14)], 7)
        if expr == "evil":
            poly([(116, my + 6), (123, my + 19), (130, my + 6)], teeth)
    elif expr in ("worried", "nervous", "confused"):
        L([(98, my + 4), (113, my - 5), (128, my + 4), (143, my - 5), (158, my + 4)], 6)
        if expr == "nervous":
            pygame.draw.ellipse(s, (120, 190, 255, 255), pygame.Rect(200 * k, 58 * k, 20 * k, 30 * k))
    elif expr in ("determined", "suspicious"):
        L([(104, my), (152, my - (7 if expr == "suspicious" else 0))], 7)
    elif expr == "sleepy":
        E(128, my + 4, 18, 18, dark_mouth)
    elif expr == "dead":
        L([(104, my + 4), (152, my + 4)], 7)
    else:  # neutral
        arc(128, my - 28, 54, 38, math.pi * 1.22, math.pi * 1.78, 9)
    return out()


def face_layer(rend, expr, blink=False, mouth_open=False):
    expr = expr if expr in EXPRESSIONS else "neutral"
    if expr == "talk":
        expr, mouth_open = "neutral", True
    key = f"face:{expr}:{int(blink)}:{int(mouth_open)}"
    return rend.layer(key, lambda: face_rgba(expr, blink, mouth_open))


OUTFITS = ("hoodie", "tee", "jacket", "shirt", "sweater", "suit", "uniform", "plain")


def _c255(rgb, k=1.0):
    return tuple(int(max(0, min(255, v * 255 * k))) for v in rgb)


def outfit_rgba(outfit, shirt, accent=(0.95, 0.95, 0.95), text=None, size=256):
    """Front of the torso, drawn like a game avatar's shirt: pocket, drawstrings, collar, zip, buttons."""
    import pygame
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    k = size / 256
    dark, darker, light = _c255(shirt, 0.86), _c255(shirt, 0.7), _c255(shirt, 1.12)
    acc = _c255(accent)

    def R(x, y, w, h, col, r=0):
        pygame.draw.rect(s, (*col, 255), pygame.Rect(x * k, y * k, w * k, h * k), border_radius=int(r * k))

    def P(pts, col):
        pygame.draw.polygon(s, (*col, 255), [(x * k, y * k) for x, y in pts])

    def Ln(a, b, col, w=3):
        pygame.draw.line(s, (*col, 255), (a[0] * k, a[1] * k), (b[0] * k, b[1] * k), max(1, int(w * k)))

    if outfit == "hoodie":
        P([(78, 0), (178, 0), (164, 26), (128, 40), (92, 26)], darker)             # hood bunched at the neck
        P([(88, 0), (168, 0), (156, 18), (128, 28), (100, 18)], dark)
        for x0, x1 in ((112, 108), (144, 148)):                                    # drawstrings
            Ln((x0, 30), (x1, 104), acc, 4)
            R(x1 - 3, 102, 7, 12, acc, 3)
        P([(70, 148), (186, 148), (206, 222), (50, 222)], dark)                    # kangaroo pocket
        Ln((70, 148), (50, 222), darker, 3)
        Ln((186, 148), (206, 222), darker, 3)
        Ln((70, 148), (186, 148), darker, 3)
        R(0, 236, 256, 20, darker)                                                 # ribbed hem
    elif outfit == "tee":
        P([(92, 0), (164, 0), (152, 20), (128, 28), (104, 20)], darker)            # crew neck
        R(0, 246, 256, 10, dark)
        if not text:
            R(96, 92, 64, 64, acc, 14)                                             # simple print
            R(110, 106, 36, 36, _c255(shirt, 0.8), 10)
    elif outfit == "jacket":
        R(104, 0, 48, 256, acc)                                                    # shirt underneath
        P([(104, 0), (84, 0), (104, 64)], darker)                                  # collar flaps
        P([(152, 0), (172, 0), (152, 64)], darker)
        Ln((104, 0), (104, 256), darker, 4)                                        # zip edges
        Ln((152, 0), (152, 256), darker, 4)
        R(30, 150, 50, 8, darker, 3)                                               # pocket slits
        R(176, 150, 50, 8, darker, 3)
        R(0, 238, 104, 18, darker)
        R(152, 238, 104, 18, darker)
    elif outfit == "shirt":
        P([(100, 0), (128, 34), (96, 46)], light)                                  # collar
        P([(156, 0), (128, 34), (160, 46)], light)
        Ln((128, 34), (128, 256), dark, 3)
        for y in (70, 116, 162, 208):
            pygame.draw.circle(s, (*darker, 255), (128 * k, y * k), int(5 * k))
        R(160, 70, 52, 46, dark, 4)                                                # chest pocket
    elif outfit == "sweater":
        P([(88, 0), (168, 0), (156, 22), (128, 30), (100, 22)], darker)
        R(0, 226, 256, 30, dark)
        for x in range(0, 256, 10):
            Ln((x, 228), (x, 254), darker, 2)
    elif outfit == "suit":
        P([(128, 0), (100, 0), (128, 120)], (245, 245, 245))                       # shirt V
        P([(128, 0), (156, 0), (128, 120)], (245, 245, 245))
        P([(122, 10), (134, 10), (138, 96), (128, 112), (118, 96)], acc)           # tie
        P([(100, 0), (78, 0), (120, 132)], darker)                                 # lapels
        P([(156, 0), (178, 0), (136, 132)], darker)
        for y in (156, 196):
            pygame.draw.circle(s, (*darker, 255), (128 * k, y * k), int(6 * k))
    elif outfit == "uniform":
        P([(100, 0), (128, 30), (96, 42)], darker)
        P([(156, 0), (128, 30), (160, 42)], darker)
        Ln((128, 30), (128, 256), darker, 3)
        R(40, 66, 54, 44, dark, 4)
        R(162, 66, 54, 44, dark, 4)
        P([(186, 40), (200, 34), (214, 40), (212, 58), (200, 66), (188, 58)], (240, 196, 60))  # badge
    if text:
        import pygame.font as pf
        pf.init()
        fs = int(size * (0.5 if len(text) <= 2 else 0.34))
        f = pf.Font(None, fs)
        img = f.render(str(text).upper(), True, acc if outfit != "tee" else (255, 255, 255))
        s.blit(img, ((size - img.get_width()) / 2, size * 0.36))
    return np.frombuffer(pygame.image.tobytes(s, "RGBA"), np.uint8).reshape(size, size, 4).copy()


def pants_rgba(kind, pants, size=128):
    """Front of a leg: seams, a pocket line at the top, a cuff at the bottom."""
    import pygame
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    k = size / 128
    dark = _c255(pants, 0.78)
    light = _c255(pants, 1.25)
    if kind == "jeans":
        pygame.draw.arc(s, (*light, 255), pygame.Rect(-40 * k, -50 * k, 100 * k, 80 * k), 4.7, 6.3, max(1, int(3 * k)))
        pygame.draw.line(s, (*light, 255), (100 * k, 0), (100 * k, 128 * k), max(1, int(2 * k)))
    elif kind == "sweats":
        pygame.draw.rect(s, (245, 245, 245, 255), pygame.Rect(108 * k, 0, 12 * k, 128 * k))
    pygame.draw.rect(s, (*dark, 255), pygame.Rect(0, 116 * k, 128 * k, 12 * k))
    return np.frombuffer(pygame.image.tobytes(s, "RGBA"), np.uint8).reshape(size, size, 4).copy()


def pick_outfit(st):
    if st.get("outfit") in OUTFITS:
        return st["outfit"]
    if st.get("shirt_text"):
        return "tee"
    h = sum(ord(c) for c in f"{st.get('shirt')}{st.get('hair')}{st.get('hair_color')}{st.get('skin')}")
    return ("hoodie", "tee", "hoodie", "jacket", "tee", "shirt", "sweater")[h % 7]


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
    st.setdefault("sleeves", "auto")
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
        p.update(ra=0.9, rar=-0.6, head_pitch=-0.14, head_yaw=0.22, la=0.3, lar=-0.3)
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

def part(items, mesh, M, color, emis=0.0, gloss=0.25, layer=-1, temis=0.0, surf=0.35):
    """surf: 0..1 grain, 1..2 knit fabric, 2..3 hair strands."""
    items.append((mesh, M, color, emis, gloss, layer, temis, surf))


def character(items, rend, st, x, z, yaw, act="idle", t=0.0, expr="neutral", blink=False, mouth=False,
              phase=0.0, y=0.0, speed=1.0, hold=None):
    """Append one character's parts. Feet at (x, y, z), facing yaw (0 = +z, toward the default camera).
    A cast entry with "kind": "object" is a talking everyday object (tools/block_objects.py)."""
    st = normalize_style(st)
    p = pose_for(act, t, phase, speed)
    if st.get("kind") == "object":
        import block_objects
        return block_objects.draw(items, rend, st, x, z, yaw, p, t, expr, blink, mouth, phase=phase, y=y)
    sz = float(st.get("size", 1.0))
    skin, shirt, pants = hexrgb(st["skin"]), hexrgb(st["shirt"]), hexrgb(st["pants"])
    body_col = hexrgb(st.get("body")) if st.get("body") else None
    if st.get("kind") == "robot":
        skin = hexrgb(st.get("skin", "#9aa3ad"))
    outfit_sl = pick_outfit(st) if not st.get("body") else "plain"
    if st.get("sleeves") is None or st.get("sleeves") == "auto":
        st["sleeves"] = outfit_sl in ("hoodie", "jacket", "shirt", "sweater", "suit", "uniform")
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
    shoe = hexrgb(st.get("shoes", "#f3f3f1"))
    outfit = "plain" if body_col else pick_outfit(st)
    knit = outfit == "sweater"
    cloth = 1.6 if knit else 0.45
    pkind = st.get("pants_style") or ("jeans" if sum(hexrgb(st["pants"])) / 3 > 0.18 and hexrgb(st["pants"])[2] > hexrgb(st["pants"])[0] else "pants")
    player = -1 if body_col else rend.layer(f"pants:{pkind}:{st['pants']}", lambda: pants_rgba(pkind, pants))
    for side, ang in ((-1, p["ll"]), (1, p["rl"])):
        L = hip @ T(0.5 * side, 0, 0) @ RX(-ang)
        part(items, "body", L @ T(0, -0.84, 0) @ S(0.99, 1.68, 1.0), body_col or pants, gloss=0.12,
             surf=0.0 if body_col else 0.5, layer=player)
        part(items, "body", L @ T(0, -1.79, 0.02) @ S(1.0, 0.3, 1.04), shoe, gloss=0.3, surf=0.3)
        part(items, "body", L @ T(0, -1.96, 0.02) @ S(1.01, 0.08, 1.05), shade(shoe, 0.25) if sum(shoe) > 1.5 else (0.95, 0.95, 0.93),
             gloss=0.2, surf=0.0)
    # torso: a game-avatar shirt (hoodie, tee, jacket...) drawn on the front
    accent = hexrgb(st.get("accent", "#f2f2f2"))
    tlayer = -1 if body_col else rend.layer(
        f"outfit:{outfit}:{st['shirt']}:{st.get('accent', '')}:{st.get('shirt_text', '')}",
        lambda: outfit_rgba(outfit, shirt, accent, st.get("shirt_text")))
    part(items, "body", torso @ T(0, 1.0, 0) @ S(2.0, 2.0, 1.0), body_col or shirt, gloss=0.12,
         surf=0.0 if body_col else (1.85 if knit else cloth), layer=tlayer)
    if outfit == "hoodie":  # the hood bunched up behind the neck
        part(items, "rbox", torso @ T(0, 2.02, -0.3) @ S(1.5, 0.34, 0.56), shade(shirt, 0.86), gloss=0.1, surf=cloth)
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
        part(items, "body", A @ T(0, -0.95, 0) @ S(0.98, 1.9, 0.98), arm_col if st.get("sleeves") else skin,
             gloss=0.2, surf=(1.85 if outfit_sl == "sweater" else 0.45) if st.get("sleeves") and not body_col else 0.0)
        if st.get("sleeves"):
            part(items, "body", A @ T(0, -1.72, 0) @ S(1.0, 0.42, 1.0), skin, gloss=0.2, surf=0.0)
            part(items, "body", A @ T(0, -1.47, 0) @ S(1.01, 0.1, 1.01), shade(arm_col, 0.82), gloss=0.1, surf=0.0)
        elif not body_col and outfit_sl in ("tee",):  # short sleeve
            part(items, "body", A @ T(0, -0.34, 0) @ S(1.01, 0.7, 1.01), shirt, gloss=0.12, surf=0.45)
        if hold and side == 1:
            _held(items, rend, hold, A @ T(0, -2.05, 0.35))
    # head
    H = torso @ T(0, 2.0, 0) @ RY(p["head_yaw"]) @ RX(p["head_pitch"])
    hcol = skin
    is_mask = "mask" in st["extra"]
    flayer = face_layer(rend, "blank" if is_mask else expr, blink, mouth)
    part(items, "blockhead", H @ T(0, 0.6, 0) @ S(1.24, 1.18, 1.18), hcol, gloss=0.28, layer=flayer, surf=0.0)
    Hs = H @ T(0, -0.03, 0) @ S(1.0, 0.99, 1.0)
    _hair(items, Hs, st)
    _hat(items, rend, Hs, st)
    if is_mask:  # full head cover with a dark visor slit and a small red camera light
        mc = hexrgb(st.get("mask_color", "#8c9196"))
        part(items, "blockhead", H @ T(0, 0.68, -0.01) @ S(1.46, 1.4, 1.4), mc, gloss=0.35, surf=0.9)
        part(items, "box", H @ T(0, 0.72, 0.69) @ S(1.04, 0.2, 0.08), (0.05, 0.05, 0.07), gloss=0.9, surf=0.0)
        if st.get("mask_light", True):
            part(items, "sphere", H @ T(0.0, 1.08, 0.69) @ S(0.22), (1.0, 0.12, 0.06), emis=1.0, surf=0.0)
    if "sunglasses" in st["extra"]:
        for side in (-1, 1):
            part(items, "box", Hs @ T(0.3 * side, 0.73, 0.62) @ S(0.42, 0.3, 0.04), (0.05, 0.05, 0.06), gloss=0.9)
        part(items, "box", Hs @ T(0, 0.78, 0.62) @ S(0.2, 0.06, 0.04), (0.1, 0.1, 0.1))
    elif "glasses" in st["extra"]:  # thin frames around the eyes
        fc = (0.1, 0.1, 0.12)
        for side in (-1, 1):
            cx = 0.39 * side
            part(items, "box", Hs @ T(cx, 0.88, 0.62) @ S(0.4, 0.05, 0.03), fc)
            part(items, "box", Hs @ T(cx, 0.6, 0.62) @ S(0.4, 0.05, 0.03), fc)
            part(items, "box", Hs @ T(cx - 0.18, 0.74, 0.62) @ S(0.05, 0.3, 0.03), fc)
            part(items, "box", Hs @ T(cx + 0.18, 0.74, 0.62) @ S(0.05, 0.3, 0.03), fc)
        part(items, "box", Hs @ T(0, 0.82, 0.62) @ S(0.4, 0.05, 0.03), fc)
    if "beard" in st["extra"]:
        part(items, "rbox", Hs @ T(0, 0.18, 0.42) @ S(1.1, 0.55, 0.42), hexrgb(st["hair_color"]), surf=2.6)
    if "horns" in st["extra"]:
        for side in (-1, 1):
            part(items, "box", Hs @ T(0.42 * side, 1.35, 0) @ RZ(-side * 0.35) @ S(0.18, 0.45, 0.18), (0.75, 0.1, 0.1))
    if "halo" in st["extra"]:
        part(items, "cyl", Hs @ T(0, 1.65, 0) @ S(1.1, 0.06, 1.1), (1.0, 0.9, 0.4), emis=1.0)
    if "antenna" in st["extra"]:
        part(items, "box", Hs @ T(0, 1.45, 0) @ S(0.08, 0.5, 0.08), (0.6, 0.6, 0.65))
        part(items, "sphere", Hs @ T(0, 1.75, 0) @ S(0.22), (1.0, 0.3, 0.2), emis=1.0)
    if "headphones" in st["extra"]:
        part(items, "box", Hs @ T(0, 1.28, 0) @ S(1.4, 0.15, 0.3), (0.1, 0.1, 0.12))
        for side in (-1, 1):
            part(items, "rbox", Hs @ T(0.68 * side, 0.65, 0) @ S(0.22, 0.5, 0.5), (0.1, 0.1, 0.12))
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
    """Layered hair: a cap plus many tilted locks, so it reads as hair rather than a block."""
    hc = hexrgb(st["hair_color"])
    h = st.get("hair", "short")
    if h in (None, "none", "bald") or st.get("hat") in ("helmet", "hood", "astronaut") or "mask" in st["extra"]:
        return
    seed = sum(ord(c) for c in f"{h}{st['hair_color']}{st.get('shirt', '')}")
    rng = np.random.default_rng(seed)
    hl = shade(hc, 1.12)

    def lock(M, col=hc):
        items.append(("wedge", M, col, 0.0, 0.3, -1, 0.0, 2.7))

    def blob(M, col=hc, mesh="rbox"):
        items.append((mesh, M, col, 0.0, 0.3, -1, 0.0, 2.6))

    if h == "buzz":
        blob(H @ T(0, 1.13, -0.08) @ S(1.3, 0.24, 1.26))
        return
    if h == "mohawk":
        for k in range(6):
            lock(H @ T(0, 1.32, 0.45 - k * 0.19) @ RX(-0.4) @ S(0.24, 0.7 - abs(k - 2.5) * 0.08, 0.3))
        return
    if h in ("curly", "afro"):
        big = 1.0 if h == "curly" else 1.32
        blob(H @ T(0, 1.15, -0.1) @ S(1.55 * big, 0.9 * big, 1.45 * big), mesh="sphere")
        for k in range(10):
            a = k * 2 * math.pi / 10
            blob(H @ T(math.cos(a) * 0.62 * big, 1.05 + 0.15 * math.sin(k), math.sin(a) * 0.55 * big - 0.1) @ S(0.55 * big),
                 shade(hc, 0.92 + 0.16 * (k % 2)), mesh="sphere")
        return
    # rounded cap hugging the top and back of the head (its front sits behind the face)
    blob(H @ T(0, 0.98, -0.08) @ S(1.32, 0.86, 1.3), mesh="blockhead")
    blob(H @ T(0, 0.7, -0.44) @ S(1.3, 0.92, 0.46), mesh="blockhead")
    long_hair = h in ("long", "ponytail", "bun")
    sweep = 0.45 if h == "swoop" else 0.0
    # fringe: locks hanging over the forehead
    nf = 7
    for i in range(nf):
        x = -0.6 + i * 1.2 / (nf - 1)
        tilt = rng.uniform(-0.25, 0.25) + sweep
        ln = rng.uniform(0.16, 0.27) * (0.8 if long_hair else 1.0)
        lock(H @ T(x * 0.92 + sweep * 0.12, 1.24 - abs(x) * 0.12, 0.5 - abs(x) * 0.18) @ RZ(tilt) @ RX(math.pi + 0.55)
             @ T(0, ln / 2 - 0.05, 0) @ S(0.32, ln, 0.18), hl if i % 3 == 1 else hc)
    # crown: tilted locks all over the top
    nt = 10 if h == "spiky" else 8
    for i in range(nt):
        a = i * 2 * math.pi / nt + rng.uniform(-0.2, 0.2)
        r = rng.uniform(0.15, 0.5)
        x, z = math.cos(a) * r, math.sin(a) * r * 0.9 - 0.05
        up = 0.55 if h == "spiky" else 0.32
        lock(H @ T(x, 1.36, z) @ RY(-a + math.pi / 2) @ RX(-0.5 - rng.uniform(0, 0.6)) @ RZ(rng.uniform(-0.3, 0.3))
             @ T(0, up / 2, 0) @ S(0.36, up + rng.uniform(0, 0.2), 0.34), hl if i % 4 == 0 else hc)
    # side locks over the ears
    for side in (-1, 1):
        for j in range(2):
            ln = 0.42 if not long_hair else 1.5
            lock(H @ T(0.64 * side, 1.05, 0.12 - j * 0.42) @ RZ(side * 0.12) @ RY(side * math.pi / 2) @ RX(math.pi + 0.15)
                 @ T(0, ln / 2, 0) @ S(0.42, ln, 0.16))
    if h == "long":
        blob(H @ T(0, 0.3, -0.52) @ S(1.42, 1.95, 0.4))
        for k in range(5):
            lock(H @ T(-0.55 + k * 0.275, -0.62, -0.56) @ RX(math.pi) @ S(0.3, 0.4, 0.2), hl if k % 2 else hc)
    elif h == "ponytail":
        blob(H @ T(0, 0.55, -0.88) @ RX(0.35) @ S(0.44, 1.25, 0.44))
        blob(H @ T(0, 1.05, -0.72) @ S(0.3, 0.3, 0.3), (0.85, 0.2, 0.3))
    elif h == "bun":
        blob(H @ T(0, 1.52, -0.42) @ S(0.68), mesh="sphere")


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
