#!/usr/bin/env python3
"""Promo reels for the course-autopost campaign (Instagram @factaday.ai only).

A reel is a JSON spec (course/<YYYY-MM-DD>/<NN>.json). Two looks, which the factory alternates:
- blocky: "hooks" (fast on-screen text over our own example videos) and "sleep" ("here's what runs while I
  sleep": the queue filling, posts scheduling themselves, the daily report) are lists of scenes; the
  panels are drawn from this repo's real queue/, log/posts.jsonl and views at render time, never made-up
  numbers; music and sound effects, no voice. Blocky explainers ("style": "blocky_explainer") are rendered by
  tools/block_story.py, then get this tool's end card.
- info: an informational reel, a smooth AI voiceover (Gemini TTS; Kokoro af_heart if Gemini can't be
  reached) over AI-generated pictures (free Cloudflare FLUX via tools/ai_image.py, then the Gemini image
  models in config course_reel as a fallback), one per beat, with
  slow camera moves, the beat's title on top and captions below, in the course cover style.
Every reel must say the course includes the entire skill files to copy and paste into Claude (check
refuses one that doesn't) and must not promise results (check refuses "guaranteed", "passive income"...).

    python tools/course_reel.py examples                       # our own videos a reel may show
    python tools/course_reel.py check course/2026-12-14/02.json
    python tools/course_reel.py stills course/2026-12-14/02.json --out <dir>
    python tools/course_reel.py make course/2026-12-14/02.json --out queue
    python tools/course_reel.py endcard queue/<explainer>.mp4  # add the course end card to an explainer
  python tools/course_reel.py factpromo queue/<fact video>.mp4  # Instagram copy: fact video + spoken promo end card

Scenes (each has "dur" in seconds; *starred* words show in yellow):
  {"type": "hook", "text": "...", "sub": "...", "bg": "<example video>", "start": 3.0}   the first scene
  {"type": "example", "label": "STORY ANIMATIONS", "text": "...", "bg": "<example video>", "start": 2.0}
  {"type": "text", "text": "...", "sub": "...", "bg": "<optional example video>"}
  {"type": "queue", "text": "Overnight, it *makes* the videos"}         real queue/ titles and count
  {"type": "schedule", "text": "Every morning, posts *schedule* themselves"}   the latest real post times
  {"type": "report", "text": "Every evening, a *report*", "lesson": "<one line from insights.md>"}
  {"type": "end"}                                     the cover headline, course name, handle, "Link in bio"

Reveal reels ("style": "reveal", look blocky): story first, reveal last. One of our real block stories plays
with its own sound (no overlay), then the turn: it blurs and the reveal says nobody made it by hand, then the
real queue/schedule panels as proof, the skill-files line and the end card. Scenes may carry "say" (a
spoken line in the smooth course voice; the scene stretches to fit it):
  {"type": "story", "bg": "<a block story from examples>", "start": 0, "dur": 18}   the first scene, 10-25 s
  {"type": "reveal", "text": "Wait. *Nobody* made this.", "sub": "...", "bg": "<the same story>", "start": 18,
   "say": "Wait. Nobody made this. AI wrote it, animated it, voiced it, and posted it while I slept."}

Info reels have "beats" instead of scenes (the end card is added automatically):
  {"say": "one or two spoken sentences", "title": "3-7 words on screen", "image": "what the AI picture shows"}
"""
import argparse
import json
import math
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import block_story as bs  # noqa: E402  (music, sound effects, loudness)

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "fonts"
W, H, FPS = 1080, 1920, 30
CAMPAIGN = "course-autopost"
SCENES = ("hook", "example", "text", "queue", "schedule", "report", "end", "story", "reveal")
# the course cover: navy #0E1220, lime #C6F432, white; Space Grotesk headings, Inter body
LIME, WHITE, NAVY, INK = (198, 244, 50), (255, 255, 255), (14, 18, 32), (8, 10, 18)
HEAD, BODY = "SpaceGrotesk-Bold.ttf", "Inter-SemiBold.ttf"
KIND_LABEL = {"blockstory": "STORY", "sim": "SIM", "course": "EXPLAINER", "story": "STORY"}
PLATFORM_NAME = {"tiktok": "TikTok", "youtube": "YouTube", "instagram": "Instagram", "instagram_course": "Instagram"}


def campaign():
    return json.loads((ROOT / "campaigns.json").read_text(encoding="utf-8"))["campaigns"][CAMPAIGN]


def tz():
    return ZoneInfo(json.loads((ROOT / "config.json").read_text(encoding="utf-8")).get("timezone", "America/New_York"))


def ffmpeg():
    return "/usr/local/bin/ffmpeg" if Path("/usr/local/bin/ffmpeg").exists() else __import__("imageio_ffmpeg").get_ffmpeg_exe()


# ----------------------------------------------------------------------------- example videos

def example_ok(side):
    """Only our own original videos: block stories, fact videos, course explainers, and sims on the campaign's allowlist
    (no real teams, brands, games, people or politics in an ad). Never third-party footage (credit, streams)."""
    if side.get("credit") or side.get("kind") == "stream":
        return False
    return high_quality(side)


def high_quality(side):
    """Only the high-quality looks may be shown (the user's call, Dec 31, 2026: "all new video generation to be the
    higher quality videos"): moving block stories (toon_motion.py, sidecar motion true) and toon3d fact films
    (the fact video itself, or its Instagram copy with fact_look toon3d). Older looks, sims and explainers are out."""
    kind = side.get("kind")
    if kind == "blockstory":
        return side.get("motion") is True
    if kind == "fact":
        return side.get("look") == "toon3d"
    if kind == "course":
        return side.get("style") == "fact" and side.get("fact_look") == "toon3d"
    return False


def list_examples():
    out = []
    for folder in ("queue", "queue_paused", "media"):
        for mp4 in sorted((ROOT / folder).rglob("*.mp4")):
            side_p = mp4.with_suffix(".json")
            if not side_p.exists():
                continue
            side = json.loads(side_p.read_text(encoding="utf-8"))
            if example_ok(side):
                out.append({"path": mp4.relative_to(ROOT).as_posix(), "kind": side.get("kind"),
                            "format": side.get("format"), "title": side.get("title"),
                            "duration": side.get("duration")})
    return out


# ----------------------------------------------------------------------------- real data for the panels

def queue_rows(n=6):
    rows = []
    for side_p in sorted((ROOT / "queue").glob("*.json"), reverse=True):
        side = json.loads(side_p.read_text(encoding="utf-8"))
        if side.get("kind") == "course":
            continue
        rows.append((KIND_LABEL.get(side.get("kind"), "VIDEO"), side.get("title") or side_p.stem))
    return len(rows), rows[:n]


def post_log():
    p = ROOT / "log" / "posts.jsonl"
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()] if p.exists() else []


def schedule_rows(n=5):
    """The most recent day with posts on it: local time, platform, title (real ledger rows)."""
    z = tz()
    rows = [r for r in post_log() if r.get("status") in ("scheduled", "sent") and r.get("due_at")
            and r.get("campaign") != CAMPAIGN]
    if not rows:
        return None, []
    now = datetime.now(z)
    when = lambda r: datetime.fromisoformat(r["due_at"]).astimezone(z)  # noqa: E731
    days = sorted({when(r).date() for r in rows if when(r).date() <= now.date()}) or sorted({when(r).date() for r in rows})
    day = days[-1]
    picked = sorted((r for r in rows if when(r).date() == day), key=when)[:n]
    return day, [(when(r).strftime("%I:%M %p").lstrip("0"), PLATFORM_NAME.get(r["platform"], r["platform"]),
                  r.get("title") or "") for r in picked]


def report_numbers(days=7):
    z = tz()
    since = datetime.now(z) - timedelta(days=days)
    sent = [r for r in post_log() if r.get("status") == "sent" and r.get("due_at")
            and datetime.fromisoformat(r["due_at"]) >= since and r.get("campaign") != CAMPAIGN]
    views = sum(int(r.get("views") or (r.get("metrics") or {}).get("views") or 0) for r in sent)
    return len(sent), views


# ----------------------------------------------------------------------------- drawing

_fonts = {}


def font(name, size):
    import pygame
    key = (name, size)
    if key not in _fonts:
        _fonts[key] = pygame.font.Font(str(FONTS / name), size)
    return _fonts[key]


def text_block(text, fname, size, width=940, color=WHITE, hi=LIME, stroke=7, align="center"):
    """Wrapped text with a dark outline; *starred* words in the highlight colour. Returns an alpha Surface."""
    import pygame
    f = font(fname, size)
    lines, cur = [], []
    for para in str(text).split("\n"):
        for w in para.split():
            trial = " ".join(x.replace("*", "") for x in cur + [w])
            if cur and f.size(trial)[0] > width:
                lines.append(cur)
                cur = []
            cur.append(w)
        lines.append(cur)
        cur = []
    lh = int(f.get_linesize() * 0.98)
    surf = pygame.Surface((width + 2 * stroke + 20, lh * len(lines) + 2 * stroke + 10), pygame.SRCALPHA)
    offs = [(round(stroke * math.cos(a)), round(stroke * math.sin(a))) for a in np.linspace(0, 2 * math.pi, 16, endpoint=False)]
    for li, words in enumerate(lines):
        parts = [(w.replace("*", ""), hi if w.startswith("*") or w.rstrip(".,!?:").endswith("*") else color) for w in words]
        lw = f.size(" ".join(p for p, _ in parts))[0]
        x = (surf.get_width() - lw) // 2 if align == "center" else stroke + 10
        y = stroke + 5 + li * lh
        for word, col in parts:
            img = f.render(word, True, col)
            if stroke:
                sh = f.render(word, True, INK)
                for dx, dy in offs:
                    surf.blit(sh, (x + dx, y + dy))
            surf.blit(img, (x, y))
            x += img.get_width() + f.size(" ")[0]
    return surf


def blit_center(dst, img, cy, scale=1.0, alpha=255):
    import pygame
    if scale != 1.0:
        img = pygame.transform.smoothscale(img, (max(1, int(img.get_width() * scale)), max(1, int(img.get_height() * scale))))
    if alpha < 255:
        img = img.copy()
        img.set_alpha(alpha)
    dst.blit(img, ((W - img.get_width()) // 2, int(cy - img.get_height() / 2)))


def pop(t, d=0.14):
    """Scale for a pop-in: 0.82 -> 1.04 -> 1.0."""
    if t >= d * 1.6:
        return 1.0
    if t < d:
        return 0.82 + 0.22 * (t / d)
    return 1.04 - 0.04 * ((t - d) / (0.6 * d))


def check_mark(dst, x, y, s, col=LIME):
    import pygame
    pygame.draw.lines(dst, col, False, [(x, y + s * 0.55), (x + s * 0.38, y + s * 0.9), (x + s, y + s * 0.1)], max(4, int(s / 6)))


def panel_bg():
    import pygame
    bg = pygame.Surface((W, H))
    top, bot = np.array(NAVY, float), np.array((24, 30, 52), float)
    for y in range(0, H, 8):
        bg.fill(tuple(int(c) for c in top + (bot - top) * y / H), (0, y, W, 8))
    return bg


def card(dst, x, y, w, h, col=(255, 255, 255, 18), border=(255, 255, 255, 40)):
    import pygame
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.rect(s, col, (0, 0, w, h), border_radius=28)
    pygame.draw.rect(s, border, (0, 0, w, h), 3, border_radius=28)
    dst.blit(s, (x, y))


def chip(text, bg=LIME, fg=NAVY, size=54):
    import pygame
    img = font(HEAD, size).render(text, True, fg)
    s = pygame.Surface((img.get_width() + 56, img.get_height() + 22), pygame.SRCALPHA)
    pygame.draw.rect(s, bg, s.get_rect(), border_radius=s.get_height() // 2)
    s.blit(img, (28, 11))
    return s


def clip_text(s, fname, size, width):
    f = font(fname, size)
    if f.size(s)[0] <= width:
        return s
    while s and f.size(s + "...")[0] > width:
        s = s[:-1]
    return s.rstrip() + "..."


class Video:
    """Frames of an example video, scaled to fill 1080x1920, read in order from ffmpeg."""

    def __init__(self, path, start, dur):
        vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS}"
        self.p = subprocess.Popen([ffmpeg(), "-v", "error", "-ss", f"{start:.2f}", "-t", f"{dur + 0.5:.2f}", "-i", str(ROOT / path),
                                   "-vf", vf, "-an", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        self.last = None

    def frame(self):
        import pygame
        buf = self.p.stdout.read(W * H * 3)
        if len(buf) == W * H * 3:
            self.last = pygame.image.frombuffer(buf, (W, H), "RGB").copy()
        return self.last

    def close(self):
        self.p.kill()


# ----------------------------------------------------------------------------- scenes

class Scene:
    def __init__(self, sc, stamp):
        import pygame
        self.sc, self.kind, self.dur = sc, sc["type"], float(sc.get("dur", 2.5))
        self.video = Video(sc["bg"], float(sc.get("start", 0)), self.dur) if sc.get("bg") else None
        self.dim = pygame.Surface((W, H), pygame.SRCALPHA)
        self.dim.fill((0, 0, 0, {"hook": 140, "text": 160, "example": 40, "reveal": 175}.get(self.kind, 0)))
        self.bg = None if self.video else panel_bg()
        self.stamp = stamp
        size = 118 if self.kind in ("hook", "reveal") else 96
        self.voice = None  # spoken line (audio at bs.SR), set by build()
        self.main = text_block(sc["text"], HEAD, size) if sc.get("text") else None
        self.sub = text_block(sc["sub"], BODY, 56, stroke=5) if sc.get("sub") else None
        self.label = chip(sc["label"]) if sc.get("label") else None
        self.cues = []  # (seconds into the scene, sound effect)
        getattr(self, "setup_" + self.kind, lambda: None)()

    # each setup_ prepares the real data; draw_ paints one frame at scene time t
    def setup_queue(self):
        self.count, self.rows = queue_rows()
        self.row_t = [0.55 + 0.32 * i for i in range(len(self.rows))]
        self.cues = [(t, "pop") for t in self.row_t]

    def setup_schedule(self):
        self.day, self.rows = schedule_rows()
        self.row_t = [0.55 + 0.38 * i for i in range(len(self.rows))]
        self.cues = [(t + 0.2, "ding") for t in self.row_t]

    def setup_reveal(self):
        self.cues = [(0.0, "pop")]

    def setup_report(self):
        self.posts, self.views = report_numbers()
        self.cues = [(0.5, "pop"), (1.1, "pop"), (1.8, "ding")]

    def draw(self, surf, t):
        import pygame
        if self.video:
            fr = self.video.frame()
            if fr and self.kind in ("hook", "text", "reveal"):  # blur it so the example's own captions don't fight the text
                fr = pygame.transform.smoothscale(pygame.transform.smoothscale(fr, (W // 36, H // 64)), (W, H))
            if fr:
                surf.blit(fr, (0, 0))
            surf.blit(self.dim, (0, 0))
        else:
            surf.blit(self.bg, (0, 0))
        getattr(self, "draw_" + self.kind)(surf, t)

    def heading(self, surf, t, cy=380):
        if self.main:
            blit_center(surf, self.main, cy, pop(t))

    def footer(self, surf, text):
        img = font(BODY, 34).render(text, True, (200, 205, 225))
        surf.blit(img, ((W - img.get_width()) // 2, 1500))

    def draw_hook(self, surf, t):
        blit_center(surf, self.main, 820, pop(t))
        if self.sub and t > 0.45:
            blit_center(surf, self.sub, 820 + self.main.get_height() / 2 + 90, pop(t - 0.45))

    def draw_text(self, surf, t):
        self.draw_hook(surf, t)

    def draw_story(self, surf, t):
        pass  # the story plays as it is: its own headline, captions and sound

    def draw_reveal(self, surf, t):
        self.draw_hook(surf, t)

    def draw_example(self, surf, t):
        # below the example's own pinned headline (top) and pop captions (y ~1110)
        if self.label:
            x = int(-self.label.get_width() + min(1, t / 0.18) * (self.label.get_width() + (W - self.label.get_width()) / 2))
            surf.blit(self.label, (x, 1290))
        if self.main:
            blit_center(surf, self.main, 1480, pop(t))

    def draw_queue(self, surf, t):
        self.heading(surf, t)
        card(surf, 70, 560, W - 140, 860)
        shown = sum(1 for rt in self.row_t if t >= rt)
        n = font(HEAD, 84).render(f"{self.count} videos ready", True, LIME)
        surf.blit(n, ((W - n.get_width()) // 2, 590))
        for i, (kind, title) in enumerate(self.rows[:shown]):
            y = 730 + i * 110
            c = chip(kind, bg=(40, 48, 74), fg=LIME, size=34)
            surf.blit(c, (110, y))
            txt = font(BODY, 38).render(clip_text(title, BODY, 38, 650), True, WHITE)
            surf.blit(txt, (110 + c.get_width() + 24, y + 6))
        self.footer(surf, self.stamp)

    def draw_schedule(self, surf, t):
        self.heading(surf, t)
        card(surf, 70, 560, W - 140, 860)
        day = self.day.strftime("%a %b %d").replace(" 0", " ") if self.day else ""
        d = font(HEAD, 72).render(f"Posts for {day}", True, LIME)
        surf.blit(d, ((W - d.get_width()) // 2, 595))
        for i, (hhmm, plat, title) in enumerate(self.rows):
            if t < self.row_t[i]:
                break
            y = 740 + i * 128
            surf.blit(font(HEAD, 56).render(hhmm, True, WHITE), (110, y))
            surf.blit(font(HEAD, 40).render(plat, True, LIME), (380, y + 4))
            surf.blit(font(BODY, 30).render(clip_text(title, BODY, 30, 480), True, (215, 220, 235)),
                      (380, y + 58))
            if t > self.row_t[i] + 0.2:
                check_mark(surf, 900, y + 8, 64)
        self.footer(surf, self.stamp)

    def draw_report(self, surf, t):
        self.heading(surf, t)
        card(surf, 70, 560, W - 140, 860)
        k = min(1.0, max(0.0, (t - 0.5) / 0.9))
        big = font(HEAD, 150)
        small = font(BODY, 40)
        for i, (val, lab) in enumerate(((self.posts, "posts went out, last 7 days"), (self.views, "views, last 7 days"))):
            if t < 0.5 + 0.6 * i:
                continue
            v = big.render(f"{round(val * min(1.0, k * (1.4 - 0.4 * i))):,}", True, LIME)
            y = 610 + i * 290
            surf.blit(v, ((W - v.get_width()) // 2, y))
            lb = small.render(lab, True, WHITE)
            surf.blit(lb, ((W - lb.get_width()) // 2, y + 190))
        if self.sc.get("lesson") and t > 1.8:
            blit_center(surf, text_block("Lesson: " + self.sc["lesson"], BODY, 44, width=860, stroke=0), 1270,
                        pop(t - 1.8))
        self.footer(surf, self.stamp)

    def setup_end(self):
        # matches the course cover; no price, code or offer on screen (queued reels would go stale)
        self.lines = [(text_block("AI makes your videos.\nAI posts them.\n*Every day.*", HEAD, 82, stroke=0), 0.0, 50),
                      (text_block("AUTO-POST MACHINE", HEAD, 84, color=LIME, stroke=0), 0.35, 14),
                      (text_block("The Complete Instructions", BODY, 58, stroke=0), 0.5, 60),
                      (chip("@factaday.ai", size=48), 0.75, 50),
                      (text_block("Step-by-step instructions. Link in bio.", BODY, 42, color=(205, 210, 225), stroke=0), 0.9, 0)]
        self.cues = [(0.35, "pop"), (0.75, "ding")]

    def draw_end(self, surf, t):
        y = 470
        for img, at, gap in self.lines:
            if t > at:
                blit_center(surf, img, y + img.get_height() / 2, pop(t - at))
            y += img.get_height() + gap

    def close(self):
        if self.video:
            self.video.close()


# ----------------------------------------------------------------------------- spec

def load_spec(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


BANNED = re.compile(r"guarantee|passive income|get rich|go(es)? viral|make money|\$\d+ ?(a|per) (day|month)|"
                    r"only \d+ left|ends tonight|spots? left|testimonial", re.I)
SKILL_FILES = re.compile(r"skill files?", re.I)
# the user's call, Dec 25, 2026: people have a stigma against "course"; reels say "instructions" instead
COURSE_WORD = re.compile(r"(?<!\bof )\bcourses?\b", re.I)
# Keep the recipe in the course (the user's call, Dec 16, 2026): reels show WHAT the machine does, never HOW
# it's built, so a viewer can't rebuild it from the video. Tool and service names, file names, settings.
RECIPE = re.compile(r"\b(buffer|github|git|claude ?code|gemini|kokoro|cron|python|json|jsonl|api|apis|api keys?|repo|repository|"
                    r"workspace|scheduled tasks?|routines?|trigger|prompt|prompts|ledger|sidecar|webhook|"
                    r"[\w-]+\.(md|py|json|jsonl|txt|yaml)|queue/|insights|config)\b", re.I)


def spoken_and_shown(spec):
    """Every line a reel says or shows, for the honesty and skill-files checks."""
    parts = [spec.get("title", "")]
    for x in (spec.get("scenes") or []) + (spec.get("beats") or []):
        parts += [str(x.get(k, "")) for k in ("text", "sub", "label", "say", "line", "title", "lesson")]
        badge = x.get("badge")
        parts += [str(badge.get("text", "")) if isinstance(badge, dict) else str(badge or "")]
        parts += [str(l.get("text", "")) if isinstance(l, dict) else str(l) for l in (x.get("labels") or [])]
    return " ".join(p.replace("*", "") for p in parts if p)


def check_spec(spec):
    """Errors and warnings for a course reel spec: hooks/sleep/info here, explainers' text too."""
    errs, warns = [], []
    words = spoken_and_shown(spec)
    if BANNED.search(words):
        errs.append(f"promise or invented-urgency wording: {BANNED.search(words).group(0)!r} (see Auto-Post Machine promo rules)")
    leaks = sorted({m.group(0) for m in RECIPE.finditer(words)})
    if leaks:
        errs.append(f"gives away how it's built: {', '.join(leaks)}. Show what it does, never the tools, files, "
                    f"services or settings behind it (Auto-Post Machine promo: keep the recipe in the course)")
    if COURSE_WORD.search(words):
        errs.append('says "course": say "instructions" instead (the user\'s call, Dec 25, 2026)')
    if not SKILL_FILES.search(words):
        errs.append('never says the instructions include the entire skill files (copy and paste into Claude); every reel must')
    if spec.get("style") in ("explainer", "blocky_explainer"):  # text-only checks (explainer.py episodes too)
        return errs, warns, 0.0
    if spec.get("style") == "info":
        return check_info(spec, errs, warns)
    scenes = spec.get("scenes") or []
    allowed = {e["path"] for e in list_examples()}
    if not spec.get("title"):
        errs.append("missing title")
    if spec.get("style") not in ("hooks", "sleep", "reveal"):
        errs.append('style must be "hooks", "sleep" or "reveal" (since Dec 31, 2026 only these, over our high-quality videos)')
    if spec.get("style") == "reveal":
        kinds = {e["path"]: e.get("kind") for e in list_examples()}
        types = [s.get("type") for s in scenes]
        if not scenes or types[0] != "story":
            errs.append("a reveal reel starts with a story scene (one of our block stories, playing as it is)")
        elif kinds.get(scenes[0].get("bg")) not in ("blockstory", "fact"):
            errs.append("the story scene must be one of our block stories or fact videos (run: examples)")
        elif not 10 <= float(scenes[0].get("dur", 0)) <= 25:
            errs.append("the story scene should run 10-25 s: long enough to hook, cut before it ends")
        if "reveal" not in types:
            errs.append("no reveal scene (the turn: nobody made this by hand)")
        if not ({"queue", "schedule"} & set(types)):
            errs.append("show the proof: a queue or schedule panel after the reveal")
        if types.count("story") > 1:
            errs.append("one story per reveal reel")
    elif not scenes or scenes[0].get("type") != "hook":
        errs.append("the first scene must be a hook")
    for i, sc in enumerate(scenes):
        if sc.get("type") not in SCENES:
            errs.append(f"scene {i + 1}: unknown type {sc.get('type')} (use {', '.join(SCENES)})")
        if sc.get("bg") and sc["bg"] not in allowed:
            errs.append(f"scene {i + 1}: {sc['bg']} is not one of our own allowed example videos (run: examples)")
        if sc.get("type") == "example" and not sc.get("bg"):
            errs.append(f"scene {i + 1}: an example scene needs a bg video")
        if len(str(sc.get("text", "")).split()) > 12:
            warns.append(f"scene {i + 1}: {len(str(sc['text']).split())} words on screen; keep it to 12 or fewer")
    if scenes and scenes[0].get("type") == "hook" and float(scenes[0].get("dur", 2.5)) > 3.2:
        warns.append("the hook scene runs over 3.2 s; cut to the examples sooner")
    total = sum(float(s.get("dur", 2.5)) for s in scenes)
    lo, hi = (22, 50) if spec.get("style") == "reveal" else (12, 45)
    if not lo <= total <= hi:
        warns.append(f"total {total:.1f} s; aim for {lo}-{hi - 10} s (spoken lines can stretch a scene a little)")
    if not any(s.get("type") == "end" for s in scenes):
        warns.append("no end scene (course name and handle)")
    return errs, warns, total


# ----------------------------------------------------------------------------- info reels (AI voice + AI graphics)

GEMINI_IMG = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
BEAT_GAP, LEAD, END_DUR = 0.22, 0.12, 2.6


def info_cfg():
    return json.loads((ROOT / "config.json").read_text(encoding="utf-8")).get("course_reel", {})


def check_info(spec, errs, warns):
    beats = spec.get("beats") or []
    if not spec.get("title"):
        errs.append("missing title")
    if not 5 <= len(beats) <= 10:
        warns.append(f"{len(beats)} beats; aim for 6-9")
    n = 0
    for i, b in enumerate(beats):
        if not b.get("say"):
            errs.append(f"beat {i + 1}: no say")
        if not b.get("image"):
            errs.append(f"beat {i + 1}: no image prompt")
        k = len(str(b.get("say", "")).split())
        n += k
        if k > 24:
            warns.append(f"beat {i + 1}: {k} words; keep a beat under 24")
        if len(str(b.get("title", "")).split()) > 7:
            warns.append(f"beat {i + 1}: on-screen title over 7 words")
    if not 70 <= n <= 150:
        warns.append(f"{n} words; aim for 80-140 (30-50 s)")
    return errs, warns, n / 2.6 + BEAT_GAP * len(beats) + END_DUR


def find_inline(node):
    """The first base64 image payload anywhere in a Gemini response."""
    if isinstance(node, dict):
        inl = node.get("inlineData") or node.get("inline_data")
        if isinstance(inl, dict) and inl.get("data") and str(inl.get("mimeType") or inl.get("mime_type") or "image").startswith("image"):
            return inl["data"]
        node = list(node.values())
    if isinstance(node, list):
        for v in node:
            f = find_inline(v)
            if f:
                return f
    return None


def gemini_image(prompt, cfg):
    """One 9:16 picture. First the free Cloudflare FLUX models (tools/ai_image.py, the shared free daily
    allowance), then the Gemini image models in config course_reel.image_models (paid on the Gemini API; the
    cloud proxy adds the key). Cached by prompt, so a re-render costs nothing. Returns (png path, model)."""
    import base64
    import hashlib
    import urllib.error
    import urllib.request
    errors = []
    if cfg.get("cloudflare_first", True):
        import ai_image
        try:
            return ai_image.generate(prompt, tool="course", style=cfg.get("image_style", ""))
        except ai_image.ImageError as e:  # includes QuotaError: fall through to Gemini, then the blocky reel
            errors.append(f"cloudflare: {e}")
    full = f"{prompt.rstrip(' .')}. {cfg.get('image_style', '')}".strip()
    cache = work_dir() / "img"
    cache.mkdir(exist_ok=True)
    key = hashlib.sha1(full.encode()).hexdigest()[:16]
    hit = sorted(cache.glob(key + "__*.png"))
    if hit:
        return hit[0], hit[0].stem.split("__", 1)[1]
    headers = {"Content-Type": "application/json"}
    if os.environ.get("GEMINI_API_KEY"):
        headers["x-goog-api-key"] = os.environ["GEMINI_API_KEY"]
    body = {"contents": [{"parts": [{"text": full}]}],
            "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "9:16"}}}
    for model in cfg.get("image_models", []):
        req = urllib.request.Request(GEMINI_IMG.format(model=model), data=json.dumps(body).encode(), headers=headers,
                                     method="POST")
        try:
            with urllib.request.urlopen(req, timeout=150) as r:
                data = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            errors.append(f"{model}: HTTP {e.code} {e.read().decode('utf-8', 'replace')[:200]}")
            continue
        except Exception as e:
            errors.append(f"{model}: {e}")
            continue
        b64 = find_inline(data)
        if b64:
            out = cache / f"{key}__{model}.png"
            out.write_bytes(base64.b64decode(b64))
            return out, model
        errors.append(f"{model}: no image in the response")
    raise RuntimeError("no AI image (" + " | ".join(errors) + ")")


def to_sr(x, sr):
    x = np.asarray(x, np.float32)
    if x.ndim > 1:
        x = x.mean(axis=1)
    if sr != bs.SR:
        x = np.interp(np.arange(int(len(x) * bs.SR / sr)) * sr / bs.SR, np.arange(len(x)), x).astype(np.float32)
    nz = np.where(np.abs(x) > max(np.abs(x).max() * 0.01, 1e-4))[0]
    return x[max(0, nz[0] - int(0.04 * bs.SR)):nz[-1] + int(0.08 * bs.SR)] if len(nz) else x


def info_voice(beats, cfg):
    """Voice every beat with Gemini's smooth TTS voice (one voice and style for all lines, natural pace);
    if Gemini can't be reached, Kokoro's most natural voice. Returns ([audio @ SR per beat], engine)."""
    import hashlib
    import soundfile as sf
    sys.path.insert(0, str(ROOT / "scripts"))
    voice, style = cfg.get("tts_voice", "Algieba"), cfg.get("tts_style")
    try:
        from voiceover import synthesize
        out = []
        for b in beats:
            text = bs.spoken_text(b["say"])
            wav = work_dir() / f"vo_{hashlib.sha1((voice + str(style) + text).encode()).hexdigest()[:16]}.wav"
            if not wav.exists():
                synthesize(text, str(wav), voice=voice, style=style, model=cfg.get("tts_model"))
            x, sr = sf.read(str(wav), dtype="float32")
            out.append(to_sr(x, sr))
        return out, f"gemini:{voice}"
    except Exception as e:
        print(f"  Gemini voice unavailable ({str(e)[:160]}); using Kokoro {cfg.get('fallback_voice', 'af_heart')}", flush=True)
    import story_maker as sm
    narr = sm.KokoroNarrator(cfg.get("fallback_voice", "af_heart"), float(cfg.get("fallback_speed", 1.0)))
    return [to_sr(narr.say(bs.spoken_text(b["say"])), narr.rate) for b in beats], f"kokoro:{narr.name}"


def caption_chunks(text, length):
    """Words of a beat in groups of up to 3 (breaking at punctuation), timed across its spoken length."""
    words = text.split()
    wt = np.array([len(w.strip("*.,!?:;")) + 2 for w in words], float)
    starts = np.concatenate([[0], np.cumsum(wt)[:-1]]) / wt.sum() * length
    chunks, cur = [], []
    for k, w in enumerate(words):
        cur.append(k)
        if len(cur) == 3 or w[-1] in ".,!?:;" or k == len(words) - 1:
            chunks.append((" ".join(words[j] for j in cur), float(starts[cur[0]])))
            cur = []
    return chunks


class InfoBeat:
    def __init__(self, beat, png, start, dur, voiced, idx):
        import pygame
        img = pygame.image.load(str(png))
        s = max(W * 1.12 / img.get_width(), H * 1.12 / img.get_height())
        self.big = pygame.transform.smoothscale(img, (int(img.get_width() * s), int(img.get_height() * s)))
        self.start, self.dur, self.idx = start, dur, idx
        self.title = text_block(beat["title"], HEAD, 80, stroke=5) if beat.get("title") else None
        self.chunks = [(text_block(c, HEAD, 92, stroke=6), t) for c, t in caption_chunks(beat["say"], voiced)]
        self.drift = (-1, 1)[idx % 2] * 0.035

    def picture(self, t):
        import pygame
        u = min(1.0, max(0.0, t / self.dur))
        u = u * u * (3 - 2 * u)
        z = 1.0 + 0.11 * (u if self.idx % 2 == 0 else 1 - u)  # alternate slow push-in and pull-out
        bw, bh = self.big.get_size()
        ww, wh = bw / (z * 1.12), bh / (z * 1.12)  # z = 1 shows the whole cover crop, more zooms in
        cx = bw / 2 + self.drift * bw * (u - 0.5)
        r = pygame.Rect(int(cx - ww / 2), int((bh - wh) / 2), int(ww), int(wh)).clamp(self.big.get_rect())
        return pygame.transform.smoothscale(self.big.subsurface(r), (W, H))

    def overlay(self, surf, t, shade):
        surf.blit(shade, (0, 0))
        if self.title:
            blit_center(surf, self.title, 300, pop(t))
        cur = [c for c in self.chunks if c[1] <= t]
        if cur and t < self.dur - BEAT_GAP * 0.5:
            img, at = cur[-1]
            blit_center(surf, img, 1330, pop(t - at, 0.09))


def shade_layer():
    """Navy gradients at the top and bottom so the title and captions read on any picture."""
    import pygame
    s = pygame.Surface((W, H), pygame.SRCALPHA)
    for y in range(0, H, 4):
        a = max(0.0, (520 - y) / 520) * 170 + max(0.0, (y - 1050) / (H - 1050)) * 215
        s.fill((*NAVY, int(min(225, a))), (0, y, W, 4))
    return s


def make_info(spec, out, preset, stills_dir=None):
    """Render an info reel (or, with stills_dir, one picture per beat without voicing it)."""
    import pygame
    pygame.init()
    cfg = info_cfg()
    beats = spec["beats"]
    pics = [gemini_image(b["image"], cfg) for b in beats]
    if stills_dir:
        voiced = [np.zeros(int(bs.SR * len(b["say"].split()) / 2.6), np.float32) for b in beats]
        engine = "none"
    else:
        voiced, engine = info_voice(beats, cfg)
    starts, t = [], LEAD
    for v in voiced:
        starts.append(t)
        t += len(v) / bs.SR + BEAT_GAP
    body = t
    total = round((body + END_DUR) * FPS) / FPS
    ib = [InfoBeat(b, p, s, len(v) / bs.SR + BEAT_GAP + (LEAD if i == 0 else 0), len(v) / bs.SR, i)
          for i, (b, (p, _), s, v) in enumerate(zip(beats, pics, starts, voiced))]
    ib[0].start = 0.0
    end = Scene({"type": "end", "dur": END_DUR}, stamp_text())
    shade = shade_layer()
    surf = pygame.Surface((W, H))

    def frame_at(tt):
        if tt >= body:
            end.draw(surf, tt - body)
            return surf
        i = max(k for k, b in enumerate(ib) if b.start <= tt + 1e-9)
        b, lt = ib[i], tt - ib[i].start
        surf.blit(b.picture(lt), (0, 0))
        if i and lt < 0.3:  # crossfade from the previous picture
            prev = ib[i - 1].picture(ib[i - 1].dur)
            prev.set_alpha(int(255 * (1 - lt / 0.3)))
            surf.blit(prev, (0, 0))
        b.overlay(surf, lt - (LEAD if i == 0 else 0), shade)
        return surf

    if stills_dir:
        Path(stills_dir).mkdir(parents=True, exist_ok=True)
        paths = []
        for k, b in enumerate(ib):
            p = Path(stills_dir) / f"b{k + 1:02d}.png"
            pygame.image.save(pygame.transform.smoothscale(frame_at(b.start + b.dur * 0.6), (W // 3, H // 3)), str(p))
            paths.append(str(p))
        p = Path(stills_dir) / f"b{len(ib) + 1:02d}_end.png"
        pygame.image.save(pygame.transform.smoothscale(frame_at(body + 2.0), (W // 3, H // 3)), str(p))
        return {"stills": paths + [str(p)], "image_models": sorted({m for _, m in pics})}
    # voice, a quiet music bed that comes up for the end card, a soft whoosh on each new picture
    n = int(total * bs.SR) + bs.SR
    voice = np.zeros(n, np.float32)
    for s, v in zip(starts, voiced):
        a = int(s * bs.SR)
        voice[a:a + len(v)] += v[:n - a]
    inten = np.full(int(total * bs.INTEN_RES) + bs.INTEN_RES, float(cfg.get("music_gain", 0.16)), np.float32)
    inten[int(body * bs.INTEN_RES):] = 0.6
    mus = bs.music(spec.get("mood", "wholesome"), total, bs.seed_of(spec["title"]), inten)[:n]
    fx = np.zeros(n, np.float32)
    rng = np.random.default_rng(bs.seed_of(spec["title"]))
    for at, name, g in [(s, "whoosh", 0.18) for s in starts[1:]] + [(body + 0.35, "pop", 0.4), (body + 0.75, "ding", 0.4)]:
        x = bs.sfx(name, rng) * g
        a = int(at * bs.SR)
        fx[a:a + len(x)] += x[:max(0, n - a)]
    mix = voice / (np.abs(voice).max() or 1) * 0.8
    mix[:len(mus)] += mus
    encode_raw((frame_at(k / FPS) for k in range(int(total * FPS))), mix + fx, out, preset, spec["title"])
    return {"duration": total, "voice": engine, "image_models": sorted({m for _, m in pics})}


def stamp_text():
    return "Real numbers from our own account, " + datetime.now(tz()).strftime("%b %d").replace(" 0", " ")


def build(spec, voice=True):
    """Scenes for a hooks/sleep/reveal spec. Scenes with "say" get the smooth course voice (Gemini, else
    Kokoro af_heart) and stretch to fit it; spec["_voice_engine"] records which voice spoke."""
    import pygame
    pygame.init()
    stamp = stamp_text()
    said = [sc for sc in spec["scenes"] if sc.get("say")]
    audio = []
    if said and voice:
        audio, spec["_voice_engine"] = info_voice([{"say": sc["say"]} for sc in said], info_cfg())
        for sc, a in zip(said, audio):
            sc["dur"] = max(float(sc.get("dur", 2.5)), len(a) / bs.SR + 0.45)
    scenes = [Scene(sc, stamp) for sc in spec["scenes"]]
    it = iter(audio)
    for s in scenes:
        if s.sc.get("say") and audio:
            s.voice = next(it)
    return scenes


def clip_audio(path, start, dur):
    """The sound of one of our videos (mono, bs.SR), start..start+dur."""
    r = subprocess.run([ffmpeg(), "-v", "error", "-ss", f"{start:.2f}", "-t", f"{dur:.2f}", "-i", str(ROOT / path),
                        "-vn", "-ac", "1", "-ar", str(bs.SR), "-f", "f32le", "-"], stdout=subprocess.PIPE)
    return np.frombuffer(r.stdout, np.float32).copy()


def mix_audio(spec, scenes, total, seed):
    n = int(total * bs.SR) + bs.SR
    inten = np.ones(int(total * bs.INTEN_RES) + bs.INTEN_RES, np.float32)
    t0 = 0.0
    for s in scenes:  # the music stays out of a story's way and under a spoken line
        a, b = int(t0 * bs.INTEN_RES), int((t0 + s.dur) * bs.INTEN_RES) + 1
        if s.kind == "story":
            inten[a:b] = 0.0
        elif s.voice is not None:
            inten[a:b] = 0.3
        t0 += s.dur
    mus = bs.music(spec.get("mood", "hype"), total, seed, inten)[:n] * 0.9
    fx = np.zeros(n, np.float32)
    story, said = np.zeros(n, np.float32), np.zeros(n, np.float32)
    t0 = 0.0
    for s in scenes:  # a story's own sound, and spoken lines
        a = int(t0 * bs.SR)
        for dst, x in ([(story, clip_audio(s.sc["bg"], float(s.sc.get("start", 0)), s.dur))] if s.kind == "story" else []) + \
                      ([(said, s.voice)] if s.voice is not None else []):
            e = min(len(x), n - a)
            if e > 0:
                dst[a:a + e] += x[:e]
        t0 += s.dur
    rng = np.random.default_rng(seed)
    t0 = 0.0
    for i, s in enumerate(scenes):
        for at, name in ([(0.0, "whoosh")] if i else []) + s.cues:
            x = bs.sfx(name, rng) * 0.55
            a = int((t0 + at) * bs.SR)
            e = min(len(x), n - a)
            if e > 0:
                fx[a:a + e] += x[:e]
        t0 += s.dur
    out = np.zeros(n, np.float32)
    out[:len(mus)] += mus
    def rms(x):
        x = x[np.abs(x) > 1e-4]
        return float(np.sqrt(np.mean(x ** 2))) if len(x) else 0.0
    target = max(rms(mus) * 2.2, 0.08)  # a story and spoken lines sit at the same level, well over the music
    for x in (story, said):
        if rms(x) > 0:
            out += x * (target / rms(x))
    return out + fx


def frames(scenes):
    import pygame
    surf = pygame.Surface((W, H))
    t0 = 0.0
    for s in scenes:
        for k in range(int(round(s.dur * FPS))):
            t = k / FPS
            s.draw(surf, t)
            yield t0 + t, s, t, surf
        t0 += s.dur
        s.close()


def cmd_examples(a):
    print(json.dumps(list_examples(), indent=1))


def cmd_check(a):
    errs, warns, total = check_spec(load_spec(a.spec))
    print(json.dumps({"ok": not errs, "errors": errs, "warnings": warns, "duration": round(total, 1)}, indent=1))
    sys.exit(1 if errs else 0)


def cmd_stills(a):
    import pygame
    spec = load_spec(a.spec)
    errs, warns, _ = check_spec(spec)
    if errs:
        sys.exit("spec has errors:\n" + "\n".join(errs))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if spec.get("style") == "info":  # makes the AI pictures (cached for the render), no voice
        print(json.dumps({**make_info(spec, None, None, stills_dir=out), "warnings": warns}, indent=1))
        return
    paths, scenes = [], build(spec, voice=False)
    for i, s in enumerate(scenes):
        want = min(s.dur - 0.05, max(0.5, s.dur * 0.8))
        for tg, sc, t, surf in frames([s]):
            if t + 1e-6 >= want:
                p = out / f"s{i + 1:02d}_{s.kind}.png"
                pygame.image.save(pygame.transform.smoothscale(surf, (W // 3, H // 3)), str(p))
                paths.append(str(p))
                s.close()
                break
    print(json.dumps({"stills": paths, "warnings": warns}, indent=1))


def work_dir():
    d = Path(os.environ.get("CLIPKIT_WORK", Path.home() / "rawcut-work")) / "course_reel"
    d.mkdir(parents=True, exist_ok=True)
    return d


def encode_raw(surfaces, audio, out, preset, title, lufs=-12.0):
    """Write frames (pygame Surfaces) and a mono mix at SR to an mp4."""
    import pygame
    wav = work_dir() / f"{bs.slug(title)}.wav"
    bs.write_loud_wav(wav, audio, lufs)
    proc = subprocess.Popen([ffmpeg(), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                             "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", preset, "-crf", "21", "-pix_fmt", "yuv420p",
                             "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-shortest",
                             "-movflags", "+faststart", str(out)],
                            stdin=subprocess.PIPE)
    for surf in surfaces:
        proc.stdin.write(pygame.image.tobytes(surf, "RGB"))
    proc.stdin.close()
    if proc.wait() != 0:
        sys.exit("ffmpeg failed")


def encode(spec, scenes, out, preset):
    """Render the scenes with their music and sound effects to an mp4; returns the duration."""
    total = sum(round(s.dur * FPS) for s in scenes) / FPS
    encode_raw((surf for _, _, _, surf in frames(scenes)), mix_audio(spec, scenes, total, bs.seed_of(spec["title"])), out,
               preset, spec["title"])
    return total


def cmd_endcard(a):
    """Append the course end card (cover style) to a rendered video, e.g. a block_story explainer, in place."""
    video = Path(a.video)
    spec = {"title": video.stem + " end card", "mood": "hype", "scenes": [{"type": "end", "dur": a.dur}]}
    card_mp4 = work_dir() / f"{bs.slug(spec['title'])}.mp4"
    encode(spec, build(spec), card_mp4, "veryfast")
    joined = work_dir() / f"{video.stem}-joined.mp4"
    fc = ("[0:a]aformat=sample_rates=44100:channel_layouts=mono[a0];[1:a]aformat=sample_rates=44100:channel_layouts=mono[a1];"
          "[0:v][a0][1:v][a1]concat=n=2:v=1:a=1[v][a]")
    r = subprocess.run([ffmpeg(), "-y", "-v", "error", "-i", str(video), "-i", str(card_mp4), "-filter_complex", fc,
                        "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-movflags", "+faststart", str(joined)])
    if r.returncode != 0:
        sys.exit("ffmpeg concat failed")
    os.replace(joined, video)
    side_p = video.with_suffix(".json")
    if side_p.exists():
        side = json.loads(side_p.read_text(encoding="utf-8"))
        side.update({"duration": round(float(side.get("duration", 0)) + a.dur, 2), "endcard": True})
        if "style" not in side and side.get("format") == "explainer":  # a block_story blocky explainer
            side.update({"style": "blocky_explainer", "look": "blocky", "format": "promo"})
        side_p.write_text(json.dumps(side, indent=1), encoding="utf-8")
    print(json.dumps({"video": str(video), "added_seconds": a.dur}, indent=1))


FACT_PROMO_LINES = (
    "AI made and posted this video. My step-by-step instructions show you how, skill files included. Link in bio.",
    "No one filmed or edited this. AI did. The instructions include the entire skill files. Link in bio.",
    "This video was made and posted by AI. Get the full instructions, with the entire skill files. Link in bio.",
    "AI found these facts, made this video and posted it. The skill files are in my instructions. Link in bio.",
)


def cmd_factpromo(a):
    """Instagram copy of a fact video: the video, then the course end card with one spoken promo line. Writes a new
    course-autopost reel (style "fact") next to the original; the original stays the TikTok copy, untouched."""
    import hashlib
    import shutil
    src = Path(a.video)
    fside = json.loads(src.with_suffix(".json").read_text(encoding="utf-8"))
    if fside.get("kind") != "fact":
        sys.exit("factpromo takes a rendered fact video (sidecar kind 'fact')")
    line = a.say or FACT_PROMO_LINES[int(hashlib.sha1(src.stem.encode()).hexdigest(), 16) % len(FACT_PROMO_LINES)]
    spec = {"title": src.stem + " promo card", "mood": "calm", "scenes": [{"type": "end", "dur": END_DUR, "say": line}]}
    scenes = build(spec)
    card = work_dir() / f"{bs.slug(spec['title'])}.mp4"
    card_dur = encode(spec, scenes, card, "veryfast")
    stem = src.stem.replace('-fact-', '-factpromo-', 1) if '-fact-' in src.stem else re.sub(r"^(\d{8}-\d{6})-", r"\1-factpromo-", src.stem)
    out = Path(a.out) / f"{stem}.mp4"
    if out == src:
        out = Path(a.out) / f"{src.stem}-promo.mp4"
    tmp = work_dir() / f"{out.stem}-joined.mp4"
    fc = ("[0:a]aformat=sample_rates=44100:channel_layouts=mono[a0];[1:a]aformat=sample_rates=44100:channel_layouts=mono[a1];"
          "[0:v][a0][1:v][a1]concat=n=2:v=1:a=1[v][a]")
    r = subprocess.run([ffmpeg(), "-y", "-v", "error", "-i", str(src), "-i", str(card), "-filter_complex", fc,
                        "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-movflags", "+faststart", str(tmp)])
    if r.returncode != 0:
        sys.exit("ffmpeg concat failed")
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(tmp), out)
    dur = round(float(fside.get("duration", 0)) + card_dur, 2)
    side = {"title": fside["title"], "campaign": "course-autopost", "kind": "course", "style": "fact", "look": "fact",
            "format": "promo", "hook": fside.get("hook"), "topic": fside.get("topic"), "fact_video": src.name,
            "fact_look": "film3d" if fside.get("look") == "film3d" else "photo", "spec": fside.get("spec"),
            "promo_line": line, "duration": dur, "sources": fside.get("sources", []),
            "transcript": (fside.get("transcript", "") + " " + line).strip(),
            "voice": fside.get("voice"), "promo_voice": spec.get("_voice_engine"), "ai_generated": True}
    out.with_suffix(".json").write_text(json.dumps(side, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"video": str(out), "duration": dur, "promo_line": line, "promo_voice": side["promo_voice"]}, indent=1))


def cmd_make(a):
    t_start = time.time()
    spec = load_spec(a.spec)
    errs, warns, total = check_spec(spec)
    if errs:
        sys.exit("spec has errors:\n" + "\n".join(errs))
    if spec.get("style") in ("explainer", "blocky_explainer", "howitruns"):
        sys.exit("blocky explainers render with tools/block_story.py (then course_reel.py endcard); howitruns with tools/explainer.py")
    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-{bs.slug(spec['title'])}.mp4"
    try:
        spec_rel = Path(a.spec).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        spec_rel = str(a.spec)
    side = {"title": spec["title"], "campaign": CAMPAIGN, "kind": "course", "style": spec["style"], "format": "promo",
            "look": {"info": "info", "reveal": "story"}.get(spec["style"], "blocky"), "spec": spec_rel, "theme": spec.get("theme", ""),
            "caption_hint": spec.get("caption", ""), "ai_generated": True}
    if spec["style"] == "info":
        made = make_info(spec, out, a.preset)
        total = made["duration"]
        side.update({"hook": bs.spoken_text(spec["beats"][0]["say"]), "voice": made["voice"],
                     "image_models": made["image_models"],
                     "transcript": " ".join(bs.spoken_text(b["say"]) for b in spec["beats"])})
    else:
        scenes = build(spec)
        total = encode(spec, scenes, out, a.preset)
        on_screen = [s.get("text") or s.get("label") or "" for s in spec["scenes"]] + [s.get("sub", "") for s in spec["scenes"]]
        first = spec["scenes"][0]
        story_title = next((e["title"] for e in list_examples() if e["path"] == first.get("bg")), "") if first["type"] == "story" else ""
        if spec.get("_voice_engine"):
            side["voice"] = spec["_voice_engine"]
        on_screen += [s.get("say", "") for s in spec["scenes"]]
        side.update({"hook": story_title or re.sub(r"\*", "", first.get("text", "")), "scenes": [s["type"] for s in spec["scenes"]],
                     "examples": [s["bg"] for s in spec["scenes"] if s.get("bg")],
                     "transcript": re.sub(r"\*", "", " / ".join(x for x in on_screen if x)), "data_stamp": scenes[0].stamp})
    side.update({"duration": round(total, 2), "render_minutes": round((time.time() - t_start) / 60, 1)})
    out.with_suffix(".json").write_text(json.dumps(side, indent=1), encoding="utf-8")
    print(json.dumps({"video": str(out), "duration": round(total, 1), "warnings": warns,
                      "minutes": side["render_minutes"]}, indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("examples").set_defaults(fn=cmd_examples)
    c = sub.add_parser("check")
    c.add_argument("spec")
    c.set_defaults(fn=cmd_check)
    s = sub.add_parser("stills")
    s.add_argument("spec")
    s.add_argument("--out", required=True)
    s.set_defaults(fn=cmd_stills)
    m = sub.add_parser("make")
    m.add_argument("spec")
    m.add_argument("--out", default=str(ROOT / "queue"))
    m.add_argument("--preset", default="veryfast")
    m.set_defaults(fn=cmd_make)
    e = sub.add_parser("endcard", help="append the course end card to a rendered explainer, in place")
    e.add_argument("video")
    e.add_argument("--dur", type=float, default=2.6)
    e.set_defaults(fn=cmd_endcard)
    f = sub.add_parser("factpromo", help="Instagram copy of a fact video with the course end card and a spoken promo line")
    f.add_argument("video")
    f.add_argument("--out", default=str(ROOT / "queue"))
    f.add_argument("--say", help="the promo line (default: one of FACT_PROMO_LINES, picked by the file name)")
    f.set_defaults(fn=cmd_factpromo)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
