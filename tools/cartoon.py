#!/usr/bin/env python3
"""Cartoon animation layer for fact videos (look "cartoon"; the user's call, Dec 17, 2026: the videos must be
animated, not a slideshow; the pictures may look cartoony).

Every shot is a cartoon background picture (gentle camera move) plus up to two "actors": cartoon stickers made
by the same free AI picture model on a flat green background, cut out here, then animated in code: an entrance
(pop, drop, slide, grow), a looping motion with squash and stretch (bounce, wobble, float, shake, pulse, spin,
walk, nod, jump, sway), a soft shadow, a little hop on each new beat, and moving effects drawn in code (steam,
sparkles, germs, smoke, rain, snow, bubbles, zzz, hearts, stars, flames, drops, confetti, alarm, lightning,
dust, notes).

Spec fields (per shot, see tools/FACT_VIDEO_PROMPT.txt):
  "actors": [{"image": "a round white smoke alarm with a worried cartoon face", "anim": "shake",
              "enter": "pop", "at": "center", "size": 0.56, "flip": false}]
  "fx": ["smoke", "alarm"]
"""
import math
from pathlib import Path

import numpy as np

W, H = 1080, 1920
STICKER_STYLE = ("cute 3D cartoon character sticker, Pixar style, soft shading, bright friendly colors, thick clean "
                 "white outline, centered, the whole body visible with a wide margin on every side, isolated on a "
                 "perfectly flat solid pure green #00FF00 background, no shadow, no ground, no scenery, no text, no letters")
BG_STYLE = ("3D animated film still, Pixar style cartoon environment, soft warm lighting, simple rounded shapes, rich "
            "color, vertical 9:16 composition, an open uncluttered middle area where a character can stand (between "
            "about 35% and 65% of the height), the same scene continuing naturally to the bottom edge, no characters, "
            "no people, no text, no letters, no watermark, no logo, no frame, no border")
ANIMS = ("bounce", "wobble", "float", "shake", "pulse", "spin", "walk", "nod", "jump", "sway", "still")
ENTERS = ("pop", "drop", "left", "right", "grow", "none")
FX = ("steam", "sparkle", "germs", "smoke", "rain", "snow", "bubbles", "zzz", "hearts", "stars", "flames", "drops",
      "confetti", "alarm", "lightning", "dust", "notes")
SPOTS = {"center": (0.5, 0.49), "left": (0.3, 0.5), "right": (0.7, 0.5), "high": (0.5, 0.4), "low": (0.5, 0.55)}
SUBJECT_TOP, SUBJECT_BOTTOM = 700, 1220   # keep actors below the headline/callout band and above the captions


def ease_out_back(x, s=1.7):
    x = min(1.0, max(0.0, x)) - 1
    return 1 + x * x * ((s + 1) * x + s)


def spot(at):
    if isinstance(at, str) and at in SPOTS:
        return SPOTS[at]
    try:
        x, y = (float(v) for v in str(at).split(","))
        return x, y
    except Exception:
        return SPOTS["center"]


# ----------------------------------------------------------------------------- cutout

def cutout(png):
    """Green-screen sticker -> tight RGBA png (cached beside the source as *_cut.png)."""
    from PIL import Image
    from scipy import ndimage
    png = Path(png)
    out = png.with_name(png.stem + "_cut.png")
    if out.exists() and out.stat().st_mtime >= png.stat().st_mtime:
        return out
    a = np.asarray(Image.open(png).convert("RGB")).astype(np.float32)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    border = np.concatenate([a[:6].reshape(-1, 3), a[-6:].reshape(-1, 3), a[:, :6].reshape(-1, 3), a[:, -6:].reshape(-1, 3)])
    key = np.median(border, axis=0)
    dist = np.sqrt(((a - key) ** 2).sum(-1))
    greenish = (g > r * 1.25 + 20) & (g > b * 1.25 + 20)
    bg = (dist < 95) | (greenish & (dist < 170))
    lab, _ = ndimage.label(bg)
    edge = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    keep = np.isin(lab, edge[edge > 0]) | (dist < 60)          # outside + enclosed holes of the exact key colour
    alpha = 1.0 - keep.astype(np.float32)
    alpha = ndimage.binary_opening(alpha > 0.5, iterations=2).astype(np.float32)
    lab2, n = ndimage.label(alpha > 0.5)                       # drop specks: keep pieces at least 2% of the biggest
    if n:
        sizes = ndimage.sum(np.ones_like(alpha), lab2, range(1, n + 1))
        alpha *= np.isin(lab2, 1 + np.where(sizes >= sizes.max() * 0.02)[0])
    alpha = ndimage.gaussian_filter(alpha, 1.1)
    spill = np.clip(g - np.maximum(r, b), 0, None) * (alpha < 0.98)      # remove the green fringe on soft edges
    a[..., 1] = g - spill
    rgba = np.dstack([a, alpha * 255]).clip(0, 255).astype(np.uint8)
    ys, xs = np.where(alpha > 0.05)
    if not len(ys):
        raise ValueError(f"{png.name}: nothing left after removing the green background")
    rgba = rgba[max(0, ys.min() - 4):ys.max() + 5, max(0, xs.min() - 4):xs.max() + 5]
    Image.fromarray(rgba, "RGBA").save(out)
    return out


def coverage(png):
    """Share of the sticker picture the actor covers (a sanity check: ~0.08-0.7 is a usable cutout)."""
    from PIL import Image
    cut = Image.open(cutout(png))
    src = Image.open(png)
    al = np.asarray(cut)[..., 3] > 128
    return float(al.sum()) / (src.width * src.height)


# ----------------------------------------------------------------------------- actors

class Actor:
    def __init__(self, png, a, start, end, hits, seed=0, ceiling=False):
        import pygame
        img = pygame.image.load(str(cutout(png))).convert_alpha()
        if a.get("flip"):
            img = pygame.transform.flip(img, True, False)
        self.anim = a.get("anim", "bounce")
        self.enter = a.get("enter", "pop")
        size = float(a.get("size", 0.56))
        tw = W * size
        th_max = SUBJECT_BOTTOM - SUBJECT_TOP
        s = min(tw / img.get_width(), th_max / img.get_height())
        self.base = pygame.transform.smoothscale(img, (max(2, int(img.get_width() * s)), max(2, int(img.get_height() * s))))
        fx, fy = spot(a.get("at", "center"))
        self.x, self.y = fx * W, fy * H
        self.start, self.end, self.hits = start, end, [h for h in hits if start + 0.3 < h < end]
        self.ph = (seed % 97) / 97 * 6.283
        self.ceiling = ceiling  # a callout sits above: never rise into it
        if ceiling:
            self.y += 70
        self.shadow = pygame.Surface((int(self.base.get_width() * 0.7), 46), pygame.SRCALPHA)
        for k in range(12):
            pygame.draw.ellipse(self.shadow, (0, 0, 0, 9), self.shadow.get_rect().inflate(-k * 10, -k * 3))

    def pose(self, t):
        """-> (dx, dy, angle, sx, sy, grounded)"""
        lt = t - self.start
        p, ph = lt * 6.283, self.ph
        dx = dy = ang = 0.0
        sx = sy = 1.0
        a = self.anim
        if a == "bounce":
            u = (lt * 1.7 + ph) % 1.0
            h = 4 * u * (1 - u)
            dy = -70 * h
            sq = max(0.0, 1 - h * 6) if h < 0.17 else 0.0
            sx, sy = 1 + 0.1 * sq - 0.03 * h, 1 - 0.1 * sq + 0.05 * h
        elif a == "jump":
            u = (lt * 0.9 + ph) % 1.0
            h = max(0.0, math.sin(u * math.pi * 1.4)) if u < 0.71 else 0.0
            dy = -160 * h
            sx, sy = (1.12, 0.86) if 0.71 <= u < 0.8 else (0.95, 1.07) if h > 0.1 else (1.0, 1.0)
        elif a == "wobble":
            ang = 8 * math.sin(p * 0.9 + ph)
            sx, sy = 1 + 0.03 * math.sin(p * 1.8), 1 - 0.03 * math.sin(p * 1.8)
        elif a == "float":
            dy = 22 * math.sin(p * 0.45 + ph)
            ang = 4 * math.sin(p * 0.3 + ph)
        elif a == "shake":
            dx = 9 * math.sin(p * 4.1 + ph)
            ang = 4 * math.sin(p * 3.3)
            sx = sy = 1 + 0.02 * math.sin(p * 5)
        elif a == "pulse":
            k = 0.07 * max(0.0, math.sin(p * 1.6 + ph)) ** 3
            sx = sy = 1 + k
        elif a == "spin":
            ang = -(lt * 140) % 360
            dy = 10 * math.sin(p * 0.8)
        elif a == "walk":
            dur = max(0.5, self.end - self.start)
            dx = -170 + 340 * min(1.0, lt / dur)
            step = abs(math.sin(p * 1.2))
            dy = -26 * step
            ang = 5 * math.sin(p * 1.2)
        elif a == "nod":
            k = math.sin(p * 1.1 + ph)
            sx, sy = 1 - 0.035 * k, 1 + 0.05 * k
            dy = 8 * k
        elif a == "sway":
            ang = 5 * math.sin(p * 0.5 + ph)
            dx = 18 * math.sin(p * 0.5 + ph)
        # entrance
        e = 0.42
        if self.enter != "none" and lt < e:
            u = lt / e
            if self.enter == "pop":
                k = ease_out_back(u, 2.4)
                sx *= k * (1 + 0.15 * (1 - u))
                sy *= k * (1 - 0.1 * (1 - u))
            elif self.enter == "grow":
                k = ease_out_back(u, 1.2)
                sx *= k
                sy *= k
            elif self.enter == "drop":
                dy -= (1 - ease_out_back(u, 0.6)) * 900
                if u > 0.75:
                    sx *= 1.08
                    sy *= 0.9
            elif self.enter in ("left", "right"):
                dx += (1 - ease_out_back(u, 1.4)) * (-900 if self.enter == "left" else 900)
                ang += (1 - u) * (14 if self.enter == "left" else -14)
        # a little hop on every new beat inside this shot
        for h in self.hits:
            d = t - h
            if 0 <= d < 0.3:
                k = math.sin(d / 0.3 * math.pi)
                dy -= 34 * k
                sx *= 1 - 0.06 * k
                sy *= 1 + 0.08 * k
        if self.ceiling:
            dy = max(dy, -24.0)
        grounded = a not in ("float", "spin")
        return dx, dy, ang, sx, sy, grounded

    def draw(self, surf, t):
        import pygame
        if not (self.start - 1e-6 <= t < self.end + 1e-6):
            return None
        dx, dy, ang, sx, sy, grounded = self.pose(t)
        bw, bh = self.base.get_size()
        w, h = max(2, int(bw * sx)), max(2, int(bh * sy))
        img = pygame.transform.smoothscale(self.base, (w, h)) if (w, h) != (bw, bh) else self.base
        if abs(ang) > 0.2:
            img = pygame.transform.rotate(img, ang)
        foot = self.y + bh / 2
        if grounded:
            lift = max(0.0, -dy)
            sh = pygame.transform.smoothscale(self.shadow, (max(2, int(self.shadow.get_width() * (1 - min(0.5, lift / 400)))),
                                                            self.shadow.get_height()))
            sh.set_alpha(int(255 * (1 - min(0.6, lift / 300))))
            surf.blit(sh, (self.x + dx - sh.get_width() / 2, foot - sh.get_height() / 2))
        cy = foot - h / 2 + dy  # squash from the feet, not the middle
        r = img.get_rect(center=(int(self.x + dx), int(cy)))
        surf.blit(img, r)
        return r


# ----------------------------------------------------------------------------- effects

class Effect:
    def __init__(self, name, start, end, seed=0, anchor=None):
        self.name, self.start, self.end = name, start, end
        self.rng = np.random.default_rng(seed + sum(map(ord, name)))
        self.anchor = anchor  # callable -> pygame.Rect of the main actor (or None)
        n = {"rain": 70, "snow": 60, "confetti": 70, "dust": 30, "germs": 9, "bubbles": 16, "sparkle": 14,
             "stars": 10, "hearts": 9, "notes": 7, "zzz": 4, "steam": 9, "smoke": 12, "flames": 14, "drops": 8}.get(name, 10)
        self.p = self.rng.random((n, 6))

    def _rect(self):
        import pygame
        r = self.anchor() if self.anchor else None
        return r or pygame.Rect(W // 2 - 260, 640, 520, 560)

    def draw(self, surf, t):
        import pygame
        if not (self.start <= t < self.end):
            return
        lt = t - self.start
        fade = min(1.0, lt / 0.25)
        r = self._rect()
        nm, P = self.name, self.p
        layer = pygame.Surface((W, H), pygame.SRCALPHA)
        if nm in ("rain", "snow", "confetti", "dust"):
            for k, (a, b, c, d, e, f) in enumerate(P):
                sp = {"rain": 1900, "snow": 160, "confetti": 380, "dust": 40}[nm] * (0.7 + 0.6 * c)
                x = (a * W + (40 * math.sin(lt * 1.3 + k) if nm != "rain" else -lt * 220)) % W
                y = (b * H + lt * sp) % (H + 60) - 30
                if nm == "dust":
                    y = (b * H - lt * sp) % H
                    x = (a * W + 30 * math.sin(lt * 0.7 + k * 1.7)) % W
                if nm == "rain":
                    pygame.draw.line(layer, (170, 200, 255, int(150 * fade)), (x, y), (x - 8, y + 34), 3)
                elif nm == "snow":
                    pygame.draw.circle(layer, (255, 255, 255, int(220 * fade)), (int(x), int(y)), int(4 + 6 * d))
                elif nm == "dust":
                    pygame.draw.circle(layer, (255, 240, 200, int(90 * fade * (0.5 + 0.5 * math.sin(lt * 2 + k)))), (int(x), int(y)), int(2 + 4 * d))
                else:
                    col = [(255, 90, 90), (255, 210, 60), (90, 200, 255), (130, 230, 120), (220, 120, 255)][k % 5]
                    s = pygame.Surface((22, 12), pygame.SRCALPHA)
                    s.fill((*col, int(240 * fade)))
                    s = pygame.transform.rotate(s, (lt * 300 * (c - 0.5) + k * 40) % 360)
                    layer.blit(s, (x, y))
        elif nm in ("steam", "smoke"):
            for k, (a, b, c, d, e, f) in enumerate(P):
                life = 2.2 + c
                u = ((lt + a * life) % life) / life
                x = r.centerx + (b - 0.5) * r.width * 0.6 + 40 * math.sin(u * 5 + k)
                y = r.top + 40 - u * (380 if nm == "steam" else 520)
                rad = int((26 if nm == "steam" else 40) + u * (70 if nm == "steam" else 120))
                al = int((1 - u) * u * 4 * (110 if nm == "steam" else 140) * fade)
                col = (255, 255, 255) if nm == "steam" else (90, 90, 100)
                pygame.draw.circle(layer, (*col, al), (int(x), int(y)), rad)
        elif nm == "flames":
            for k, (a, b, c, d, e, f) in enumerate(P):
                life = 0.7 + 0.5 * c
                u = ((lt + a * life) % life) / life
                x = r.centerx + (b - 0.5) * r.width * 0.8 + 14 * math.sin(lt * 9 + k)
                y = r.bottom - 30 - u * 240
                rad = int(38 * (1 - u) + 6)
                col = (255, int(220 - 160 * u), 40)
                pygame.draw.circle(layer, (*col, int(220 * (1 - u) * fade)), (int(x), int(y)), rad)
        elif nm in ("sparkle", "stars"):
            for k, (a, b, c, d, e, f) in enumerate(P):
                tw = max(0.0, math.sin(lt * (3 + 3 * c) + k * 1.9))
                x = r.centerx + (a - 0.5) * (r.width + 260)
                y = r.centery + (b - 0.5) * (r.height + 200)
                s = (18 if nm == "sparkle" else 26) * tw * (0.6 + 0.6 * d)
                col = (255, 250, 210) if nm == "sparkle" else (255, 214, 60)
                if s > 1:
                    pts = []
                    for j in range(8):
                        rr = s if j % 2 == 0 else s * 0.32
                        an = j * math.pi / 4 + lt * (1.5 if nm == "stars" else 0)
                        pts.append((x + rr * math.cos(an), y + rr * math.sin(an)))
                    pygame.draw.polygon(layer, (*col, int(255 * fade)), pts)
        elif nm == "germs":
            for k, (a, b, c, d, e, f) in enumerate(P):
                x = r.centerx + (a - 0.5) * (r.width + 300) + 30 * math.sin(lt * (1 + c) + k)
                y = r.centery + (b - 0.5) * (r.height + 160) + 30 * math.cos(lt * (1.3 + d) + k)
                rad = int(22 + 18 * e + 4 * math.sin(lt * 6 + k))
                col = [(120, 210, 90), (170, 110, 230), (240, 170, 60)][k % 3]
                for j in range(8):
                    an = j * math.pi / 4 + lt
                    pygame.draw.line(layer, (*col, int(230 * fade)), (x, y), (x + (rad + 10) * math.cos(an), y + (rad + 10) * math.sin(an)), 4)
                pygame.draw.circle(layer, (*col, int(240 * fade)), (int(x), int(y)), rad)
                for ex in (-0.35, 0.35):
                    pygame.draw.circle(layer, (255, 255, 255, int(255 * fade)), (int(x + ex * rad), int(y - 0.15 * rad)), max(2, rad // 4))
                    pygame.draw.circle(layer, (20, 20, 20, int(255 * fade)), (int(x + ex * rad), int(y - 0.1 * rad)), max(1, rad // 8))
        elif nm == "bubbles":
            for k, (a, b, c, d, e, f) in enumerate(P):
                life = 2.5 + c
                u = ((lt + a * life) % life) / life
                x = r.centerx + (b - 0.5) * (r.width + 200) + 20 * math.sin(u * 8 + k)
                y = r.bottom - u * (r.height + 300)
                rad = int(10 + 22 * d)
                pygame.draw.circle(layer, (200, 235, 255, int(200 * fade * (1 - u))), (int(x), int(y)), rad, 3)
                pygame.draw.circle(layer, (255, 255, 255, int(220 * fade * (1 - u))), (int(x - rad * 0.35), int(y - rad * 0.35)), max(2, rad // 4))
        elif nm in ("hearts", "notes", "zzz", "drops"):
            fnt = self._font = getattr(self, "_font", None) or pygame.font.SysFont(None, 90)
            for k, (a, b, c, d, e, f) in enumerate(P):
                life = 1.8 + c
                u = ((lt + a * life) % life) / life
                x = r.centerx + (b - 0.3) * r.width * 0.8 + 30 * math.sin(u * 6 + k)
                y = r.top + 60 - u * 300 if nm != "drops" else r.top + 80 + u * 420
                al = int(255 * fade * min(1.0, (1 - u) * 3) * min(1.0, u * 5))
                sz = 0.6 + 0.6 * d
                if nm == "hearts":
                    s = int(26 * sz)
                    pygame.draw.circle(layer, (255, 80, 120, al), (int(x - s / 2), int(y)), s // 2 + 2)
                    pygame.draw.circle(layer, (255, 80, 120, al), (int(x + s / 2), int(y)), s // 2 + 2)
                    pygame.draw.polygon(layer, (255, 80, 120, al), [(x - s, y + 4), (x + s, y + 4), (x, y + s * 1.3)])
                elif nm == "drops":
                    s = int(16 * sz)
                    pygame.draw.circle(layer, (120, 190, 255, al), (int(x), int(y)), s)
                    pygame.draw.polygon(layer, (120, 190, 255, al), [(x - s, y), (x + s, y), (x, y - s * 2.2)])
                elif nm == "zzz":
                    img = fnt.render("z", True, (255, 255, 255))
                    img = pygame.transform.rotozoom(img, 15, sz)
                    img.set_alpha(al)
                    layer.blit(img, (x, y))
                else:
                    s = int(14 * sz)
                    pygame.draw.circle(layer, (255, 255, 255, al), (int(x), int(y)), s)
                    pygame.draw.line(layer, (255, 255, 255, al), (x + s - 2, y), (x + s - 2, y - s * 3.5), 5)
                    pygame.draw.line(layer, (255, 255, 255, al), (x + s - 2, y - s * 3.5), (x + s * 2.4, y - s * 2.8), 5)
        elif nm == "alarm":
            k = (math.sin(lt * 10) + 1) / 2
            for j in range(3):
                rad = int(r.width * 0.5 + 60 + j * 70 + k * 30)
                pygame.draw.circle(layer, (255, 60, 50, int((110 - j * 30) * k * fade)), r.center, rad, 12)
            for j in range(10):
                an = j * math.pi / 5 + 0.3
                a0 = r.width * 0.5 + 40
                pygame.draw.line(layer, (255, 230, 80, int(220 * k * fade)),
                                 (r.centerx + a0 * math.cos(an), r.centery + a0 * math.sin(an)),
                                 (r.centerx + (a0 + 60) * math.cos(an), r.centery + (a0 + 60) * math.sin(an)), 8)
        elif nm == "lightning":
            u = lt % 1.6
            if u < 0.18:
                layer.fill((255, 255, 255, int(90 * (1 - u / 0.18))))
                x = W * (0.25 + 0.5 * P[int(lt / 1.6) % len(P)][0])
                pts, y = [(x, 0)], 0
                while y < 780:
                    y += 90
                    x += (self.rng.random() - 0.5) * 140
                    pts.append((x, y))
                pygame.draw.lines(layer, (255, 250, 200, 255), False, pts, 10)
        surf.blit(layer, (0, 0))


def effects_behind():
    return ("rain", "snow", "dust", "smoke", "lightning")
