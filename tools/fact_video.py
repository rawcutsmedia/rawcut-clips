#!/usr/bin/env python3
"""Fact videos for the `facts` campaign (TikTok @mediarawcut), rendered entirely in the cloud.

A fact video is a JSON spec (facts/<YYYY-MM-DD>/<NN>.json; schema and writing rules in
tools/FACT_VIDEO_PROMPT.txt). Each beat is one or two spoken sentences with 1-3 shots; every shot is an AI
picture (tools/ai_image.py: Cloudflare FLUX, free daily allowance) with a slow camera move. On top: the hook
headline, big number callouts, the source chip, a progress bar and word-by-word pop captions (the same caption
style as the block stories). Narration is Kokoro with the speech-recognition retake check; music and sound
effects are generated (tools/block_story.py). Output: queue/<stamp>-<slug>.mp4 plus a .json sidecar with
campaign "facts", kind "fact", title, hook, topic, duration and sources, so posting and learning work unchanged.

    python tools/fact_video.py check  facts/2026-12-17/01.json
    python tools/fact_video.py stills facts/2026-12-17/01.json --out <dir>   # pictures + sample frames to look at
    python tools/fact_video.py regen  facts/2026-12-17/01.json b3s1 [b5s2 ...] # new picture for those shots
    python tools/fact_video.py make   facts/2026-12-17/01.json --out queue
    python tools/video_qa.py queue/<video>.mp4 --out <dir>                      # frame grid + specs + loudness

Exit codes: 0 ok, 1 spec errors, 2 no picture could be made, 3 today's free picture allowance is used up.
AI_IMAGE_MOCK=1 renders with placeholder pictures (layout tests; never queue those).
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
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import ai_image  # noqa: E402
import cartoon  # noqa: E402  (look "cartoon": animated actors and effects)
import block_story as bs  # noqa: E402  (voice retakes, music, sound effects, captions, loudness)

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "fonts"
W, H, FPS = 1080, 1920, 30
CAMPAIGN = "facts"
SR = bs.SR
ACCENTS = {"teal": (46, 196, 182), "amber": (255, 183, 3), "violet": (150, 130, 255), "coral": (255, 112, 87),
           "lime": (198, 244, 50), "sky": (86, 180, 255), "pink": (255, 110, 180)}
MOVES = ("push", "pull", "left", "right", "up", "down")
FORMATS = ("one", "list", "myth", "compare", "scale")
TITLE_FONT, BODY_FONT = "Anton-Regular.ttf", "Inter-SemiBold.ttf"
INK = (8, 10, 16)
LABEL = re.compile(r"^\s*\w+\s+(time|facts?|edition|trivia|explained|101)\s*$|\b(mind ?blown|wait for it|did you know|"
                   r"fun fact|you won'?t believe|crazy fact|watch this)\b", re.I)  # headlines that name a topic, not a claim
UI_BOTTOM = 1440       # TikTok/Reels interface starts below this line (video_qa draws it)
CAPTION_HALF = 90      # caption band = caption_y +- this (140 px words with outline and shadow)
OFF_LIMITS = re.compile(r"\b(election|elections|president|senator|congress|democrats?|republicans?|politic\w*|war|wars|"
                        r"terror\w*|shooting|murder\w*|suicide|massacre|genocide|religio\w*|bible|quran)\b", re.I)
PROMO = re.compile(r"\b(my course|this course|complete course|auto-?post(ing)? machine|autopostmachine|factaday|link in (my )?bio|"
                   r"payhip|skill files?)\b", re.I)
TEXTY = re.compile(r"\b(text|words?|letters?|caption|title|label|sign|logo|written|writing|typography|numbers?)\b", re.I)
SPOKEN = [(r"°C\b", " degrees Celsius"), (r"°F\b", " degrees Fahrenheit"), (r"°", " degrees"),
          (r"(?<=\d)\s?km/h\b", " kilometers per hour"), (r"(?<=\d)\s?mph\b", " miles per hour"),
          (r"(?<=\d)\s?km\b", " kilometers"), (r"(?<=\d)\s?kg\b", " kilograms"), (r"(?<=\d)\s?cm\b", " centimeters"),
          (r"(?<=\d)\s?mm\b", " millimeters"), (r"(?<=\d)x\b", " times"), (r"(?<=\d)%", " percent"), (r"~", "about ")]


def fv_cfg():
    try:
        c = json.loads((ROOT / "config.json").read_text()).get("fact_video", {})
    except Exception:
        c = {}
    base = {"voice": "af_heart", "speed": 0.98, "voice_mode": "whole", "sentence_pause": 0.3, "clause_pause": 0.1, "beat_gap": 0.1,
            "lead": 0.15, "tail": 0.7, "music_gain": 0.2, "lufs": -13, "retakes": True, "retake_below": 0.9,
            "caption_y": 1290,
            "image_style": ("cinematic documentary photograph, dramatic natural lighting, rich color, sharp focus, "
                            "shallow depth of field, vertical 9:16 composition, the whole subject in the middle of the "
                            "frame (between about 35% and 60% of the height), clear margin around the subject on every "
                            "side, the scene's own background (sky, wall, room, space) above it and the same scene "
                            "continuing naturally down to the bottom edge (a soft-focus surface, floor, water or sky), "
                            "never a blank band or empty panel, no text, no letters, no watermark, no logo, no frame, no border")}
    return {**base, **{k: v for k, v in c.items() if not k.startswith("_")}}


def look(spec):
    """"cartoon" (animated actors over cartoon backgrounds, the default since Dec 17, 2026) or "photo"."""
    return spec.get("look") or fv_cfg().get("look", "photo")


def caption_y():
    """Centre of the fact-video caption band; the whole band must stay above the interface line."""
    y = int(fv_cfg()["caption_y"])
    if not (700 <= y - CAPTION_HALF and y + CAPTION_HALF <= UI_BOTTOM):
        sys.exit(f"config fact_video.caption_y {y}: the caption band ({y - CAPTION_HALF}-{y + CAPTION_HALF}) "
                 f"must sit between y 700 and {UI_BOTTOM}")
    return y


def ffmpeg():
    return "/usr/local/bin/ffmpeg" if Path("/usr/local/bin/ffmpeg").exists() else __import__("imageio_ffmpeg").get_ffmpeg_exe()


def campaign():
    try:
        return json.loads((ROOT / "campaigns.json").read_text(encoding="utf-8"))["campaigns"].get(CAMPAIGN, {})
    except Exception:
        return {}


# ----------------------------------------------------------------------------- spec

def load_spec(path):
    spec = json.loads(Path(path).read_text(encoding="utf-8"))
    for bi, b in enumerate(spec.get("beats", [])):
        shots = b.get("shots") or ([{"image": b["image"]}] if b.get("image") else [])
        for si, s in enumerate(shots):
            s.setdefault("id", f"b{bi + 1}s{si + 1}")
            s.setdefault("move", MOVES[(bi * 2 + si) % len(MOVES)])
        b["shots"] = shots
    return spec


def plain(text):
    return re.sub(r"\*", "", text)


def check_spec(spec):
    errs, warns = [], []
    camp = campaign()
    beats = spec.get("beats") or []
    for k in ("title", "topic", "beats", "sources", "facts"):
        if not spec.get(k):
            errs.append(f"missing '{k}'")
    if spec.get("format", "one") not in FORMATS:
        errs.append(f"format must be one of {FORMATS}")
    if spec.get("accent", "teal") not in ACCENTS:
        errs.append(f"accent must be one of {sorted(ACCENTS)}")
    if spec.get("mood", "mystery") not in bs.MOODS:
        errs.append(f"mood must be one of {bs.MOODS}")
    if spec.get("caption_style") not in ("tease", "question"):
        errs.append("caption_style must be 'tease' or 'question'")
    if not 4 <= len(beats) <= 12:
        errs.append(f"{len(beats)} beats; use 4-12")
    words = 0
    for i, b in enumerate(beats):
        n = len(plain(b.get("say", "")).split())
        words += n
        if not 3 <= n <= 32:
            errs.append(f"beat {i + 1}: {n} words; use 3-32")
        if not 1 <= len(b.get("shots", [])) <= 3:
            errs.append(f"beat {i + 1}: needs 1-3 shots")
        for s in b.get("shots", []):
            p = s.get("image", "")
            if len(p.split()) < 6:
                errs.append(f"{s['id']}: picture prompt too short (describe subject, setting, light)")
            if TEXTY.search(p):
                warns.append(f"{s['id']}: the prompt mentions text/words/numbers; AI pictures garble text. Put text in a callout")
            if s.get("move") not in MOVES:
                errs.append(f"{s['id']}: move must be one of {MOVES}")
            acts = s.get("actors") or []
            if len(acts) > 2:
                errs.append(f"{s['id']}: at most 2 actors")
            for k, a in enumerate(acts):
                if len(str(a.get("image", "")).split()) < 4:
                    errs.append(f"{s['id']} actor {k + 1}: describe the cartoon character in 4+ words")
                if TEXTY.search(str(a.get("image", ""))):
                    warns.append(f"{s['id']} actor {k + 1}: the prompt mentions text/words/numbers; AI pictures garble text")
                if a.get("anim", "bounce") not in cartoon.ANIMS:
                    errs.append(f"{s['id']} actor {k + 1}: anim must be one of {cartoon.ANIMS}")
                if a.get("enter", "pop") not in cartoon.ENTERS:
                    errs.append(f"{s['id']} actor {k + 1}: enter must be one of {cartoon.ENTERS}")
                if not 0.25 <= float(a.get("size", 0.56)) <= 0.8:
                    errs.append(f"{s['id']} actor {k + 1}: size is a share of the frame width, 0.25-0.8")
            for f in s.get("fx") or []:
                if f not in cartoon.FX:
                    errs.append(f"{s['id']}: fx '{f}' unknown; use {cartoon.FX}")
            if i == 0 and s is b.get("shots", [None])[0] and any(x.get("enter") in ("drop", "left", "right") for x in acts):
                errs.append(f"{s['id']}: beat 1's first actor must 'pop', 'grow' or 'none' in place: frame 1 is the thumbnail and a falling or sliding actor covers the headline")
            if look(spec) == "cartoon" and not acts and not s.get("fx"):
                warns.append(f"{s['id']}: no actors and no fx, so this shot is only a picture (the slideshow look); add an actor or an effect")
        c = b.get("callout")
        if c:
            if len(str(c.get("big", ""))) > 7 or len(str(c.get("small", ""))) > 22:
                errs.append(f"beat {i + 1}: callout too long (big <= 7 chars, small <= 22)")
        if b.get("source") is not None and not (isinstance(b["source"], int) and 0 <= b["source"] < len(spec.get("sources", []))):
            errs.append(f"beat {i + 1}: source must be an index into 'sources'")
        for rx, what in ((OFF_LIMITS, "off-limits topic"), (PROMO, "the course is never mentioned on fact channels")):
            m = rx.search(b.get("say", ""))
            if m:
                errs.append(f"beat {i + 1}: '{m.group(0)}' ({what})")
    secs = words / 2.7
    lo, hi = camp.get("min_seconds", 15), min(camp.get("max_seconds", 75), 60)
    if not lo <= secs <= hi:
        errs.append(f"about {secs:.0f} s of narration ({words} words); aim for {lo}-{hi} s (~{int(lo * 2.7)}-{int(hi * 2.7)} words)")
    if beats and len(plain(beats[0].get("say", "")).split()) > 14:
        warns.append("the hook (beat 1) is over 14 words; the first line should land in about 3 seconds")
    if spec.get("headline"):
        hw = [w for w in spec["headline"].replace("*", "").split() if re.search(r"\w", w)]  # ">" etc. don't count
        if not 2 <= len(hw) <= 4:
            errs.append("headline: 2-4 words that state the surprising claim (FACT_VIDEO_PROMPT section 5)")
        if LABEL.search(spec["headline"].replace("*", "")):
            errs.append("headline: a topic label or empty teaser; state the claim itself ('1 DAY > 1 YEAR', '3 HEARTS')")
    elif beats and not beats[0].get("callout"):
        warns.append("no headline and no beat-1 callout: the hook won't read with the sound off")
    on_screen = [spec.get("headline") or ""] + [str(v) for b in beats for v in (b.get("callout") or {}).values()]
    odd = sorted({ch for t in on_screen for ch in t if not re.match(r"[A-Za-z0-9 *%°<>+\-=.,!?'&$/:#]", ch)})
    if odd:  # the title font draws some symbols wrong: "≠" came out as "=" (Dec 17), flipping the claim
        errs.append(f"headline/callout use {''.join(odd)!r}: the title font can't draw it reliably; use words or = < > + - %")
    if spec.get("headline") and beats and beats[0].get("callout"):
        errs.append("beat 1 has both the headline and a callout; they share the top band, keep one")
    for k, s in enumerate(spec.get("sources", [])):
        if not str(s.get("url", "")).startswith("https://"):
            errs.append(f"source {k}: needs an https url")
    for k, f in enumerate(spec.get("facts", [])):
        if not f.get("claim") or not f.get("sources"):
            errs.append(f"fact {k + 1}: needs 'claim' and 'sources' (indexes)")
        elif len(f["sources"]) < 2:
            warns.append(f"fact {k + 1}: only one source; two independent sources are safer")
    cap = spec.get("caption", "")
    if not cap or len(cap) > 70:
        errs.append("caption: one hook line under 70 characters")
    return errs, warns, round(secs, 1)


# ----------------------------------------------------------------------------- voice

def spoken_map(display):
    """Display tokens -> (tts text, [(first, last) tts-token index per display token])."""
    toks = display.split()
    pieces, spans = [], []
    for t in toks:
        s = bs.voice_ready(t.replace("*", ""))
        for rx, rep in SPOKEN:
            s = re.sub(rx, rep, s)
        sub = s.split() or [t.replace("*", "")]
        spans.append((len(pieces), len(pieces) + len(sub) - 1))
        pieces += sub
    return " ".join(pieces), spans


def beat_gap():
    """Silence added between beats: none when the script is read in one pass (its own pauses stay)."""
    c = fv_cfg()
    return 0.0 if c.get("voice_mode", "whole") == "whole" else float(c["beat_gap"])


def _trimmed(audio, times, toks, spans, a0=0.0, lead_cut=True, tail_cut=True):
    """Trim a beat's silence (only the ends asked for) and map its display tokens to word times (times in seconds, a0 = audio start)."""
    env = np.abs(audio)
    nz = np.where(env > max(env.max() * 0.01, 1e-4))[0]
    lead = max(0, (nz[0] if len(nz) else 0) - int(0.05 * SR)) if lead_cut else 0
    tail = min(len(audio), (nz[-1] if len(nz) else len(audio)) + int(0.08 * SR)) if tail_cut else len(audio)
    off = a0 + lead / SR
    words = []
    for tok, (a, z) in zip(toks, spans):
        s = times[min(a, len(times) - 1)][0] if times else a0
        e = times[min(z, len(times) - 1)][1] if times else a0 + len(audio) / SR
        words.append({"w": tok, "s": max(0.0, s - off), "e": max(0.0, e - off)})
    return {"audio": audio[lead:tail].astype(np.float32), "words": words}


def voice(spec):
    """Voice the script -> ([{"audio", "words": [{w, s, e}]} per beat], voice name).
    voice_mode "whole" (default) reads the whole script in one pass, so the pitch and rhythm flow from line
    to line like a person telling it, then cuts it into beats in the pauses; "beat" voices each beat on its
    own. Either way the recogniser retakes a slurred read."""
    import story_maker as sm
    c = fv_cfg()
    narr = sm.KokoroNarrator(c["voice"], float(c["speed"]), float(c["sentence_pause"]), float(c["clause_pause"]))
    styles = {c["voice"]: narr.style}
    beats = [(b["say"].strip(), *spoken_map(b["say"].strip())) for b in spec["beats"]]

    def read(tts, speed):
        audio, times = bs.take(narr, sm, tts, speed, styles, c["voice"], c)
        if narr.rate != SR:
            audio = bs.play_faster(audio, narr.rate, 1.0)
        return audio, times

    if c.get("voice_mode", "whole") == "whole":
        full = " ".join(t for _, t, _ in beats)
        audio, times = read(full, float(c["speed"]))
        counts = [len(t.split()) for _, t, _ in beats]
        if times and len(times) == sum(counts):
            first = np.cumsum([0] + counts[:-1])
            last = first + np.array(counts) - 1
            cuts = [0.0] + [(times[last[i - 1]][1] + times[first[i]][0]) / 2 for i in range(1, len(beats))] + [len(audio) / SR]
            out = []
            for i, (disp, _, spans) in enumerate(beats):
                a0, a1 = cuts[i], cuts[i + 1]
                seg = audio[int(a0 * SR):int(a1 * SR)]
                bt = times[first[i]:last[i] + 1]
                out.append(_trimmed(seg, bt, disp.split(), spans, a0, i == 0, i == len(beats) - 1))  # keep the pauses
            return out, narr.name
        print("  (one-pass word times didn't line up; voicing beat by beat)", flush=True)
    out = []
    for disp, tts, spans in beats:
        speed = float(c["speed"]) * (0.92 if len(disp.split()) <= 5 else 1.0)  # short punchlines land slower
        audio, times = read(tts, speed)
        out.append(_trimmed(audio, times, disp.split(), spans))
    return out, narr.name


def timeline_of(spec, voiced):
    c = fv_cfg()
    t, tl = float(c["lead"]), []
    for v in voiced:
        d = len(v["audio"]) / SR
        tl.append({"start": t, "end": t + d, "words": [{**w, "s": w["s"] + t, "e": w["e"] + t} for w in v["words"]]})
        t += d + beat_gap()
    total = math.ceil((t - beat_gap() + float(c["tail"])) * FPS) / FPS
    return tl, total


def est_timeline(spec):
    """Timing estimate without voicing (for stills)."""
    voiced = [{"audio": np.zeros(int(SR * max(1.0, len(plain(b["say"]).split()) / 2.7)), np.float32), "words": []}
              for b in spec["beats"]]
    return timeline_of(spec, voiced)


# ----------------------------------------------------------------------------- pictures

def pictures(spec, tool="facts"):
    """Make (or reuse) every shot's picture. -> {shot id: (path, model)}."""
    cart = look(spec) == "cartoon"
    style = spec.get("style") or (cartoon.BG_STYLE if cart else fv_cfg()["image_style"])
    out = {}
    for b in spec["beats"]:
        for s in b["shots"]:
            out[s["id"]] = ai_image.generate(s["image"], tool=tool, seed=s.get("seed"), style=style)
            for k, a in enumerate(s.get("actors") or [] if cart else []):
                out[f"{s['id']}a{k + 1}"] = ai_image.generate(a["image"], tool=tool, seed=a.get("seed"), width=768, height=768,
                                                             style=cartoon.STICKER_STYLE)
    return out


def shot_plan(spec, tl, total):
    """Each shot's start/end: a beat's shots share its time; the first shot starts at 0 and the last runs to the end."""
    plan = []
    for bi, (b, t) in enumerate(zip(spec["beats"], tl)):
        a = 0.0 if bi == 0 else t["start"] - beat_gap() / 2
        z = total if bi == len(tl) - 1 else tl[bi + 1]["start"] - beat_gap() / 2
        n = len(b["shots"])
        # cut on word boundaries close to equal splits, so a cut never lands mid-word
        cuts = [a]
        for k in range(1, n):
            target = a + (z - a) * k / n
            ws = [w["s"] for w in t["words"]] or [target]
            cuts.append(min(ws, key=lambda s: abs(s - target)) - 0.04)
        cuts.append(z)
        for k, s in enumerate(b["shots"]):
            plan.append({"beat": bi, "shot": s, "start": cuts[k], "end": cuts[k + 1]})
    return plan


# ----------------------------------------------------------------------------- drawing

_fonts = {}


def font(name, size):
    import pygame
    if (name, size) not in _fonts:
        _fonts[(name, size)] = pygame.font.Font(str(FONTS / name), size)
    return _fonts[(name, size)]


def outlined(text, fname, size, color, stroke=8, ink=INK):
    import pygame
    f = font(fname, size)
    img = f.render(text, True, color)
    s = pygame.Surface((img.get_width() + 2 * stroke + 4, img.get_height() + 2 * stroke + 4), pygame.SRCALPHA)
    sh = f.render(text, True, ink)
    for a in np.linspace(0, 2 * math.pi, 20, endpoint=False):
        s.blit(sh, (stroke + 2 + round(stroke * math.cos(a)), stroke + 2 + round(stroke * math.sin(a))))
    s.blit(img, (stroke + 2, stroke + 2))
    return s


def wrapped(text, fname, size, color, width=900, stroke=8, hi=None):
    """Centered lines; *starred* words in the accent colour."""
    import pygame
    f = font(fname, size)
    lines, cur = [], []
    for w in text.split():
        if cur and f.size(" ".join(x.replace("*", "") for x in cur + [w]))[0] > width:
            lines.append(cur)
            cur = []
        cur.append(w)
    lines.append(cur)
    imgs = []
    for ws in lines:
        parts = [outlined(w.replace("*", ""), fname, size, hi if (hi and "*" in w) else color, stroke) for w in ws]
        gap = f.size(" ")[0] - 2 * stroke
        lw = sum(p.get_width() for p in parts) + gap * (len(parts) - 1)
        line = pygame.Surface((max(1, lw), max(p.get_height() for p in parts)), pygame.SRCALPHA)
        x = 0
        for p in parts:
            line.blit(p, (x, 0))
            x += p.get_width() + gap
        imgs.append(line)
    lh = int(f.get_linesize() * 0.92)
    s = pygame.Surface((max(i.get_width() for i in imgs), lh * (len(imgs) - 1) + imgs[-1].get_height()), pygame.SRCALPHA)
    for k, i in enumerate(imgs):
        s.blit(i, ((s.get_width() - i.get_width()) // 2, k * lh))
    return s


def ease(u):
    """Ease-in-out (slow start, slow end) for camera moves."""
    u = min(1.0, max(0.0, u))
    return 0.5 - 0.5 * math.cos(math.pi * u)


def ease_out(u):
    u = min(1.0, max(0.0, u))
    return 1 - (1 - u) ** 3


def ease_in(u):
    u = min(1.0, max(0.0, u))
    return u ** 3


def motion():
    """All motion timing in one place: config fact_video.motion overrides these."""
    base = {"in": 0.35, "overshoot": 1.04, "from_scale": 0.85, "rise": 30, "label_delay": 0.08, "out": 0.15,
            "anticipate": 0.08, "whip_frames": 4, "whip_every": 2, "whip_px": 26}
    return {**base, **{k: v for k, v in (fv_cfg().get("motion") or {}).items() if not k.startswith("_")}}


def spring(t, d=None):
    """Entrance: (scale, alpha 0-255, y offset px). Fast in, a small overshoot, settles; nothing before t=0."""
    m = motion()
    d = d or float(m["in"])
    if t <= 0:
        return 0.0, 0, 0
    u = min(1.0, t / d)
    c = 2.2  # back-out curve: rises past 1 then settles
    b = 1 + (c + 1) * (u - 1) ** 3 + c * (u - 1) ** 2
    lo, peak = float(m["from_scale"]), float(m["overshoot"])
    scale = lo + (1 - lo) * b
    scale = min(scale, peak) if u < 1 else 1.0
    return scale, int(255 * ease_out(u / 0.4)), int(float(m["rise"]) * (1 - ease_out(u)))


def exit_(t_left):
    """Exit over the last motion.out seconds: (scale, alpha). t_left = seconds until the element is gone."""
    d = float(motion()["out"])
    if t_left >= d:
        return 1.0, 255
    u = ease_in(1 - max(0.0, t_left) / d)
    return 1 - 0.08 * u, int(255 * (1 - u))


def pop(t, d=0.12):
    """Kept for older callers: entrance scale only."""
    return spring(t)[0]


def blit_c(dst, img, cy, scale=1.0, alpha=255, cx=W // 2):
    import pygame
    if scale <= 0 or alpha <= 0:
        return
    if scale != 1.0:
        img = pygame.transform.smoothscale(img, (max(1, int(img.get_width() * scale)), max(1, int(img.get_height() * scale))))
    if alpha < 255:
        img = img.copy()
        img.set_alpha(alpha)
    dst.blit(img, (int(cx - img.get_width() / 2), int(cy - img.get_height() / 2)))


class Shot:
    OVER = 1.16  # picture loaded this much larger than the frame, room for the camera to move

    def __init__(self, png, move, start, end):
        import pygame
        img = pygame.image.load(str(png)).convert()
        s = max(W * self.OVER / img.get_width(), H * self.OVER / img.get_height())
        self.big = pygame.transform.smoothscale(img, (int(img.get_width() * s) + 1, int(img.get_height() * s) + 1))
        self.move, self.start, self.end = move, start, end

    def frame(self, t):
        import pygame
        d = max(0.1, self.end - self.start)
        u = ease((t - self.start) / d)
        bw, bh = self.big.get_size()
        z = 1.0
        if self.move == "push":
            z = 1.0 + 0.12 * u
        elif self.move == "pull":
            z = 1.12 - 0.12 * u
        z += 0.05 * max(0.0, 1 - (t - self.start) / 0.22) ** 2  # a small punch-in on the cut
        ww, wh = bw / (self.OVER * z), bh / (self.OVER * z)
        cx, cy = bw / 2, bh / 2
        span_x, span_y = (bw - ww) / 2, (bh - wh) / 2
        if self.move == "left":
            cx += span_x * (0.8 - 1.6 * u)
        elif self.move == "right":
            cx -= span_x * (0.8 - 1.6 * u)
        elif self.move == "up":
            cy += span_y * (0.8 - 1.6 * u)
        elif self.move == "down":
            cy -= span_y * (0.8 - 1.6 * u)
        r = pygame.Rect(int(cx - ww / 2), int(cy - wh / 2), int(ww), int(wh)).clamp(self.big.get_rect())
        return pygame.transform.smoothscale(self.big.subsurface(r), (W, H))


def shade_layer():
    """Dark gradients at the top and bottom (headline, captions) plus a soft vignette."""
    import pygame
    s = pygame.Surface((W, H), pygame.SRCALPHA)
    for y in range(0, H, 4):
        a = max(0.0, (560 - y) / 560) ** 1.4 * 175 + max(0.0, (y - 980) / (H - 980)) ** 1.2 * 205
        s.fill((*INK, int(min(230, a))), (0, y, W, 4))
    v = pygame.Surface((W, H), pygame.SRCALPHA)
    for k in range(10):
        pygame.draw.rect(v, (0, 0, 0, 9), (-k * 14, -k * 14, W + k * 28, H + k * 28), 60, border_radius=220)
    s.blit(v, (0, 0))
    return s


class Overlay:
    def __init__(self, spec, tl, total):
        import pygame
        self.acc = ACCENTS[spec.get("accent", "teal")]
        self.tl, self.total = tl, total
        self.shade = shade_layer()
        self.head = wrapped(spec["headline"], TITLE_FONT, 136, (255, 255, 255), 940, 10, self.acc) if spec.get("headline") else None
        self.calls = {}
        for i, b in enumerate(spec["beats"]):
            c = b.get("callout")
            if c:
                big = outlined(str(c.get("big", "")), TITLE_FONT, 230, self.acc, 10) if c.get("big") else None
                small = outlined(str(c.get("small", "")).upper(), TITLE_FONT, 84, (255, 255, 255), 8) if c.get("small") else None
                self.calls[i] = (big, small)
        self.call_t = {}
        ant = float(motion()["anticipate"])
        for i in self.calls:
            c = spec["beats"][i].get("callout") or {}
            keys = {re.sub(r"[^a-z0-9]", "", str(c.get(k, "")).lower()) for k in ("big", "small")} - {""}
            ws = tl[i]["words"]
            hit = next((w["s"] for w in ws if re.sub(r"[^a-z0-9]", "", w["w"].lower()) in keys), None)
            if hit is None:
                hit = next((w["s"] for w in ws if "*" in w["w"]), tl[i]["start"] + 0.1)
            self.call_t[i] = max(tl[i]["start"] - 0.05, hit - ant)
        self.chips = {}
        for i, b in enumerate(spec["beats"]):
            if b.get("source") is not None:
                src = spec["sources"][b["source"]]
                who = src.get("publisher") or re.sub(r"^www\.", "", re.sub(r"^https://([^/]+).*", r"\1", src["url"]))
                img = font(BODY_FONT, 34).render(f"SOURCE  ·  {who.upper()}", True, (235, 238, 245))
                chip = pygame.Surface((img.get_width() + 52, img.get_height() + 22), pygame.SRCALPHA)
                pygame.draw.rect(chip, (*INK, 185), chip.get_rect(), border_radius=14)
                pygame.draw.rect(chip, self.acc, (0, 0, 8, chip.get_height()), border_top_left_radius=14, border_bottom_left_radius=14)
                chip.blit(img, (32, 11))
                self.chips[i] = chip

    def draw(self, surf, t):
        import pygame
        surf.blit(self.shade, (0, 0))
        bi = max([k for k, b in enumerate(self.tl) if b["start"] - 0.06 <= t] or [0])
        b = self.tl[bi]
        lt = t - b["start"]
        # progress bar just below the platform's top bar
        pygame.draw.rect(surf, (70, 74, 86), (60, 236, W - 200, 8), border_radius=4)
        pygame.draw.rect(surf, self.acc, (60, 236, int((W - 200) * min(1, t / self.total)), 8), border_radius=4)
        m = motion()
        if self.head and t < self.tl[0]["end"] + float(m["out"]):
            sc, al, dy = spring(t + 0.02)
            xs, xa = exit_(self.tl[0]["end"] + float(m["out"]) - t)
            blit_c(surf, self.head, 385 + dy, sc * xs, min(al, xa))
        if bi in self.calls:
            big, small = self.calls[bi]
            # top band (y ~360-690), above the picture's subject; arrives just before its word is spoken
            ct = t - self.call_t[bi]
            gone = (self.tl[bi + 1]["start"] if bi + 1 < len(self.tl) else self.total) - 0.02
            xs, xa = exit_(gone - t)
            if big:
                sc, al, dy = spring(ct)
                blit_c(surf, big, 480 + dy, sc * xs, min(al, xa))
            if small:
                sc, al, dy = spring(ct - float(m["label_delay"]) if big else ct)
                blit_c(surf, small, (645 if big else 470) + dy, sc * xs, min(al, xa))
        cl = lt - (0.35 if bi == 1 and self.head else 0.0)  # wait for the headline to fade out
        if bi in self.chips and 0 <= cl < min(3.2, b["end"] - b["start"] + 0.4):
            a = int(255 * min(1.0, max(0.0, cl / 0.2)))
            ch = self.chips[bi].copy()
            ch.set_alpha(a)
            surf.blit(ch, (60, 270))


def stage(spec, tl, total, pics):
    import pygame
    pygame.init()
    pygame.display.set_mode((1, 1))
    plan = shot_plan(spec, tl, total)
    shots = [Shot(pics[p["shot"]["id"]][0], p["shot"]["move"], p["start"], p["end"]) for p in plan]
    every = max(1, int(motion()["whip_every"]))
    for j, (sh, p) in enumerate(zip(shots, plan)):
        sh.beat = p["beat"]
        b = spec["beats"][p["beat"]]
        first_of_beat = j and plan[j - 1]["beat"] != p["beat"]
        sfx = b.get("sfx") or []
        sfx = [sfx] if isinstance(sfx, str) else sfx
        sh.flash = bool(first_of_beat and (b.get("reveal") or any(str(x).startswith("riser") for x in sfx)))
        sh.whip = bool(j and not sh.flash and j % every == 1 % every)
    cart = look(spec) == "cartoon"
    for sh, p in zip(shots, plan):
        s, sid = p["shot"], p["shot"]["id"]
        hits = [w["s"] for w in tl[p["beat"]]["words"] if "*" in w["w"]]  # hop on the emphasised words
        ceil = bool(spec["beats"][p["beat"]].get("callout"))
        sh.actors = [cartoon.Actor(pics[f"{sid}a{k + 1}"][0], a, p["start"], p["end"], hits, seed=bs.seed_of(sid) + k, ceiling=ceil)
                     for k, a in enumerate(s.get("actors") or [] if cart else [])]
        main = sh.actors[0] if sh.actors else None
        sh.last_rect = None
        anchor = (lambda sh=sh: sh.last_rect)
        sh.fx = [cartoon.Effect(f, p["start"], p["end"], seed=bs.seed_of(sid), anchor=anchor if main else None)
                 for f in (s.get("fx") or [] if cart else [])]
    return shots, Overlay(spec, tl, total)


def draw_frame(surf, t, shots, over):
    k = max([i for i, s in enumerate(shots) if s.start <= t + 1e-9] or [0])
    sh = shots[k]
    surf.blit(sh.frame(t), (0, 0))
    fx = getattr(sh, "fx", [])
    for e in fx:
        if e.name in cartoon.effects_behind():
            e.draw(surf, t)
    for a in getattr(sh, "actors", []):
        r = a.draw(surf, t)
        if r is not None and a is sh.actors[0]:
            sh.last_rect = r
    for e in fx:
        if e.name not in cartoon.effects_behind():
            e.draw(surf, t)
    whip(surf, t, shots)
    if k and getattr(shots[k], "flash", False) and t - shots[k].start < 0.06:  # a flash only on the big reveal
        surf.fill((40, 40, 40), special_flags=__import__("pygame").BLEND_RGB_ADD)
    over.draw(surf, t)
    return surf


def whip(surf, t, shots):
    """Directional motion blur across marked cuts (in the next shot's direction), instead of a hard flash."""
    import pygame
    m = motion()
    half = float(m["whip_frames"]) / FPS / 2
    for s in shots[1:]:
        if not getattr(s, "whip", False) or abs(t - s.start) > half:
            continue
        strength = 1 - abs(t - s.start) / max(half, 1e-6)
        dx, dy = {"left": (1, 0), "right": (-1, 0), "up": (0, 1), "down": (0, -1)}.get(s.move, (1, 0))
        arr = pygame.surfarray.array3d(surf).astype(np.uint16)
        acc = arr.copy()
        n = 6
        step = max(1, int(float(m["whip_px"]) * strength))
        for j in range(1, n):
            acc += np.roll(arr, (dx * step * j, dy * step * j), axis=(0, 1))
        pygame.surfarray.blit_array(surf, (acc // n).astype(np.uint8))
        return


# ----------------------------------------------------------------------------- audio

def mix(spec, voiced, tl, total, shots):
    c = fv_cfg()
    n = int(total * SR) + SR
    vo = np.zeros(n, np.float32)
    for v, b in zip(voiced, tl):
        a = int(b["start"] * SR)
        vo[a:a + len(v["audio"])] += v["audio"][:n - a]
    vo = bs.voice_chain(vo)
    res = bs.INTEN_RES
    inten = np.array([0.7 + 0.4 * (k / res / max(1, total)) ** 1.5 for k in range(int(total * res) + res)], np.float32)
    mus = bs.music(spec.get("mood", "mystery"), total + 1, bs.seed_of(spec["title"]), inten)[:n]
    mus = np.pad(mus, (0, max(0, n - len(mus))))
    win = int(0.05 * SR)
    env = np.sqrt(np.convolve(vo ** 2, np.ones(win) / win, mode="same"))
    env = np.convolve(env / (env.max() or 1), np.ones(int(0.25 * SR)) / int(0.25 * SR), mode="same")
    mus = mus * (1 - 0.7 * np.clip(env * 2.2, 0, 1)) * float(c["music_gain"])
    fx = np.zeros(n, np.float32)
    rng = np.random.default_rng(bs.seed_of(spec["title"]))
    kit = None
    try:
        import sfx_kit
        kit = sfx_kit if sfx_kit.enabled() else None
    except Exception as e:
        print(f"  (sound library unavailable, synthesized effects: {e})", flush=True)

    def put(name, at, g):
        x = bs.sfx(name, rng) * g
        a = max(0, int(at * SR))
        fx[a:a + len(x)] += x[:max(0, n - a)]

    last = {}

    def hit(moment, at, g):
        """A real sound for a moment, its sync point exactly at `at`, ducked under the narration as the kit advises."""
        sid = kit.pick(moment, rng, avoid=(last.get(moment),))
        last[moment] = sid
        duck = 10 ** (float(kit.index()[sid].get("under_voiceover_db", -4)) / 20)
        kit.place(fx, sid, at, SR, g * duck)

    if kit:
        hit("headline", 0.04, 0.9)
        for k, s in enumerate(shots[1:], 1):
            if getattr(s, "whip", False):
                hit("cut", s.start, 1.0)
            elif not getattr(s, "flash", False) and shot_beat(shots, k) != shot_beat(shots, k - 1):
                hit("cut", s.start, 0.55)
        ant = float(motion()["anticipate"])
        for i, b in enumerate(spec["beats"]):
            c = b.get("callout")
            if c:
                keys = {re.sub(r"[^a-z0-9]", "", str(c.get(k, "")).lower()) for k in ("big", "small")} - {""}
                ws = tl[i]["words"]
                w0 = next((w["s"] for w in ws if re.sub(r"[^a-z0-9]", "", w["w"].lower()) in keys), None)
                if w0 is None:
                    w0 = next((w["s"] for w in ws if "*" in w["w"]), tl[i]["start"] + 0.1)
                t0 = max(tl[i]["start"] - 0.05, w0 - ant) + 0.06  # the pop's snap meets the callout's arrival
                hit("callout", t0, 1.0)
                if c.get("big") and c.get("small"):
                    hit("label", t0 + float(motion()["label_delay"]), 0.6)
            if b.get("source") is not None and i:
                hit("chip", tl[i]["start"] + (0.35 if i == 1 and spec.get("headline") else 0.0) + 0.05, 0.5)
            for name in ([b["sfx"]] if isinstance(b.get("sfx"), str) else b.get("sfx") or []):
                if str(name).startswith("riser"):
                    hit("reveal_build", tl[i]["start"], 0.9)  # the riser ENDS on the beat
                elif name in ("ding", "payoff"):
                    hit("payoff", tl[i]["start"] + 0.05, 0.9)
                elif name in kit.index():
                    kit.place(fx, name, tl[i]["start"], SR, 0.8)
                elif name in bs.SFX:
                    put(name, tl[i]["start"], 0.5)
        out = vo + mus + fx
    else:
        for s in shots[1:]:
            put("whoosh", s.start - 0.15, 0.16)
        for i, b in enumerate(spec["beats"]):
            if b.get("callout"):
                put("pop", tl[i]["start"] + 0.1, 0.45)
            for name in ([b["sfx"]] if isinstance(b.get("sfx"), str) else b.get("sfx") or []):
                if name in bs.SFX:
                    put(name, tl[i]["start"], 0.5)
        out = vo + mus + fx * 0.6
    return (np.tanh(out * 1.1) / math.tanh(1.1)).astype(np.float32)


def shot_beat(shots, k):
    return getattr(shots[k], "beat", None)


# ----------------------------------------------------------------------------- commands

def work():
    d = Path(os.environ.get("CLIPKIT_WORK", Path.home() / "rawcut-work")) / "fact_video"
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_pics(spec):
    try:
        return pictures(spec)
    except ai_image.QuotaError as e:
        print(json.dumps({"error": "quota", "detail": str(e)}))
        sys.exit(3)
    except ai_image.ImageError as e:
        print(json.dumps({"error": "pictures", "detail": str(e)}))
        sys.exit(2)


def cmd_check(a):
    spec = load_spec(a.spec)
    errs, warns, secs = check_spec(spec)
    shots = sum(len(b["shots"]) for b in spec.get("beats", []))
    print(json.dumps({"ok": not errs, "errors": errs, "warnings": warns, "est_seconds": secs, "shots": shots,
                      "pictures_left_today": int(ai_image.remaining("facts") // ai_image.per_image())}, indent=1))
    sys.exit(1 if errs else 0)


def cmd_stills(a):
    """Every shot's picture in one labelled contact sheet, plus a composed frame per beat (estimated timing)."""
    import pygame
    spec = load_spec(a.spec)
    pics = get_pics(spec)
    tl, total = est_timeline(spec)
    shots, over = stage(spec, tl, total, pics)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    ids = [s["id"] for b in spec["beats"] for s in b["shots"]]
    cols, tw = 4, 270
    th = int(tw * 16 / 9)
    sheet = pygame.Surface((cols * tw, math.ceil(len(ids) / cols) * (th + 44)))
    sheet.fill((20, 20, 24))
    for k, sid in enumerate(ids):
        img = pygame.image.load(str(pics[sid][0]))
        s = max(tw / img.get_width(), th / img.get_height())
        img = pygame.transform.smoothscale(img, (int(img.get_width() * s), int(img.get_height() * s)))
        x, y = (k % cols) * tw, (k // cols) * (th + 44)
        sheet.blit(img, (x, y + 44), pygame.Rect((img.get_width() - tw) // 2, (img.get_height() - th) // 2, tw, th))
        sheet.blit(font(BODY_FONT, 30).render(sid, True, (255, 255, 255)), (x + 10, y + 6))
    pygame.image.save(sheet, str(out / "shots.jpg"))
    surf = pygame.Surface((W, H))
    frames = []
    for i, b in enumerate(tl):
        t = b["start"] + min(0.9, (b["end"] - b["start"]) * 0.5)
        draw_frame(surf, t, shots, over)
        p = out / f"beat{i + 1:02d}.jpg"
        pygame.image.save(pygame.transform.smoothscale(surf, (W // 2, H // 2)), str(p))
        frames.append(str(p))
    print(json.dumps({"sheet": str(out / "shots.jpg"), "frames": frames,
                      "models": sorted({m for _, m in pics.values()}),
                      "look_for": "wrong subject/species/era, extra limbs, melted faces, any text or letters, "
                                  f"the subject outside y 650-1150 (under the callouts above or the caption band (y {caption_y() - CAPTION_HALF}-{caption_y() + CAPTION_HALF}))"}, indent=1))


def cmd_regen(a):
    spec_path = Path(a.spec)
    raw = json.loads(spec_path.read_text(encoding="utf-8"))
    want, done = set(a.ids), []
    for bi, b in enumerate(raw["beats"]):
        shots = b.get("shots") or []
        for si, s in enumerate(shots):
            sid = s.get("id", f"b{bi + 1}s{si + 1}")
            if sid in want:
                s["seed"] = int(s.get("seed") or 0) + 101
                if a.prompt:
                    s["image"] = a.prompt
                done.append(sid)
    spec_path.write_text(json.dumps(raw, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    spec = load_spec(spec_path)
    pics = get_pics(spec)
    print(json.dumps({"regenerated": done, "images": {d: str(pics[d][0]) for d in done}}, indent=1))


def cmd_make(a):
    import pygame
    t0 = time.time()
    spec = load_spec(a.spec)
    errs, warns, _ = check_spec(spec)
    if errs:
        print(json.dumps({"errors": errs}, indent=1))
        sys.exit(1)
    pics = get_pics(spec)
    voiced, voice_name = voice(spec)
    tl, total = timeline_of(spec, voiced)
    shots, over = stage(spec, tl, total, pics)
    tag = bs.slug(spec["title"])
    wav, ass = work() / f"{tag}.wav", work() / f"{tag}.ass"
    bs.write_loud_wav(wav, mix(spec, voiced, tl, total, shots), float(fv_cfg()["lufs"]))
    bs.write_ass(ass, tl, total, caption_y=caption_y())
    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-fact-{tag}.mp4"
    fontsdir = FONTS.as_posix().replace(":", r"\:")
    vf = f"subtitles='{ass.as_posix().replace(':', chr(92) + ':')}':fontsdir='{fontsdir}',unsharp=5:5:0.45:5:5:0.0"
    proc = subprocess.Popen([ffmpeg(), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                             "-r", str(FPS), "-i", "-", "-i", str(wav), "-vf", vf, "-c:v", "libx264", "-preset", a.preset,
                             "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-ar", "44100",
                             "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-shortest", "-movflags", "+faststart", str(out)],
                            stdin=subprocess.PIPE)
    surf = pygame.Surface((W, H))
    nfr = int(round(total * FPS))
    last = time.time()
    for k in range(nfr):
        proc.stdin.write(pygame.image.tobytes(draw_frame(surf, k / FPS, shots, over), "RGB"))
        if time.time() - last > 30:
            last = time.time()
            print(f"  frame {k}/{nfr} ({(time.time() - t0) / 60:.1f} min)", flush=True)
    proc.stdin.close()
    if proc.wait() != 0:
        sys.exit("ffmpeg failed")
    try:
        spec_rel = Path(a.spec).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        spec_rel = str(a.spec)
    models = sorted({m for _, m in pics.values()})
    side = {"title": spec["title"], "campaign": CAMPAIGN, "kind": "fact", "format": spec.get("format", "one"),
            "topic": spec["topic"], "spec": spec_rel, "hook": plain(spec["beats"][0]["say"]),
            "headline": spec.get("headline"), "caption_hint": spec.get("caption", ""),
            "caption_style": spec.get("caption_style"), "accent": spec.get("accent", "teal"),
            "mood": spec.get("mood", "mystery"), "duration": round(total, 2),
            "words": sum(len(plain(b["say"]).split()) for b in spec["beats"]), "beats": len(spec["beats"]),
            "shots": len(shots), "sources": [s["url"] for s in spec["sources"]], "facts": spec.get("facts", []),
            "transcript": " ".join(plain(b["say"]) for b in spec["beats"]), "voice": f"kokoro:{voice_name}",
            "image_models": models, "ai_generated": True, "mock_pictures": models == ["mock"],
            "render_minutes": round((time.time() - t0) / 60, 1)}
    out.with_suffix(".json").write_text(json.dumps(side, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"video": str(out), "duration": round(total, 1), "shots": len(shots), "warnings": warns,
                      "minutes": side["render_minutes"], "models": models}, indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("check", cmd_check), ("stills", cmd_stills), ("make", cmd_make)):
        p = sub.add_parser(name)
        p.add_argument("spec")
        p.set_defaults(fn=fn)
        if name == "stills":
            p.add_argument("--out", default=str(work() / "stills"))
        if name == "make":
            p.add_argument("--out", default="queue")
            p.add_argument("--preset", default="medium")
    p = sub.add_parser("regen")
    p.add_argument("spec")
    p.add_argument("ids", nargs="+")
    p.add_argument("--prompt", help="replace the picture prompt too (only with a single id)")
    p.set_defaults(fn=cmd_regen)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
