#!/usr/bin/env python3
"""Toon films: fact videos in the bright cartoon-3D look (look "toon3d"; approved by the user on Dec 29, 2026 with
the leftovers remake: "I really like this quality ... apply this for all future videos"). The main look for fact videos.

Real 3D scenes made with Blender (free) and the KayKit model packs (CC0, in assets/kaykit/): a character with a face
in a proper place (kitchen, bathroom, street, space...), a claim as the hook on screen from frame 1, a new shot every
1-2 seconds, word captions, stereo sound, and a 2.4 s end card instead of a long one. 15-25 seconds.

    python tools/toon_film.py setup                      # once per workspace: gets Blender (~430 MB) and tests it
    python tools/toon_film.py check  <film.json>
    python tools/toon_film.py stills <film.json> --out <dir>     # quick rough pictures of every shot: LOOK at sheet.png
    python tools/toon_film.py render <film.json>                 # the good pictures (about 1-1.5 min a shot, no GPU)
    python tools/toon_film.py make   <film.json> --out <dir>     # voice, edit, sound -> mp4 + sidecar (about 2 min)
    python tools/toon_film.py endcard <video> --out <dir>        # the Instagram copy, with the short end card
`render` takes 10-20 minutes a film: run it in the background with a log file. If it stops, run it again; it continues.
`make` runs `render` first if pictures are missing. Edit a shot in the JSON and only that shot is rendered again.

A film is JSON (facts/2026-12-29/03.json is the approved pattern):
{"title": "...", "topic": "food", "mood": "wholesome", "caption": "...", "caption_style": "question",
 "hook_text": ["STOP letting hot food", "cool on the counter"],            the claim, 2 short lines, on screen first
 "beats": [{"say": "Stop letting hot food cool on the counter.", "fact": "...",
            "shots": [{...}, {...}]}],                                      1-2 shots a line, one for a short line
 "facts": [{"claim": "...", "sources": ["https://...", "https://..."]}]}
Write numbers as words in "say" (the voice reads them best) and add "show_as": {"forty": "40", "percent": ""} to the film
or the beat for how captions show them ("" = leave the word out). A beat's second shot starts halfway, or at the word in
its "at".

A shot:
 {"set": "kitchen", "on": "top",        where: SETS below; "top" = on the counter/table/stump/podium, "floor" = on the ground
  "cam": "hero",                        hero, close, low, high (looks down into things), wide
  "hero": {"model": "pot_A_stew", "color": "#e8362c", "scale": 1, "turn": 0, "face": {"y": 0.45, "size": 1}},
  "mood": "shock",                      shock worry sad angry calm sleepy happy; or ["worry", "happy"] to change halfway
  "move": "bounce",                     bounce shake hop drop spin(whole turn in) grow still
  "fx": ["steam", "germs:3"],           steam germs:N germs:grow confetti snow sparkles rain hearts bolts dust zzz bubbles
  "badge": {"text": "40°F – 140°F", "color": "orange", "at": "forty"},   pops when that word is said; needs "fact" on the beat
  "items": [{"model": "bowl", "at": [-1, -0.8], "size": 1.1, "word": "small"}],   things that drop in on a word
  "props": [{"model": "ketchup", "at": [1.7, 0.4], "size": 0.5}]}        extra things standing around from the start
`hero`, `items` and `props` are a KayKit "model" (python tools/toon_film.py models) or "parts": simple shapes in any
units, standing on z=0, front facing -y: {"shape": "rbox|box|ball|cyl|cone|torus", "at": [x, y, z], "size": [w, d, h],
"color": "#hex", "rot": [0, 0, 0], "glow": 0}. The thing is scaled to fit by itself. "face": true puts eyes and a mouth
on the front ("y": how high, 0-1; "x": sideways, -0.5-0.5). The camera frames the hero by itself.
A person: "hero": {"kid": {"shirt": "#ff5a4d", "pants": "#3d5a98", "skin": "light|tan|brown|dark", "hair": "short|curly|long|
bun|cap|tophat|none", "hair_color": "#4a2c1d", "hoodie": true, "glasses": true, "beard": true}, "poses": ["walk", "walk2"], "loop": 6, "face": true}: our own blocky toy kid.
Poses: stand cheer point shrug walk walk2 scared hips wave wave2 carry think sit sad (one, or several to move between).
Kids can be "props" too (a crowd), each with its own "mood".
Signs: {"shape": "text", "text": "LINE STARTS|BACK THERE", "at": [x, y, z], "size": [width, 0, 0]} is raised lettering.
Sets: kitchen living bedroom bathroom street nature space studio classroom hallway forest clouds cave tower.
"set": "studio" takes "colour": blue yellow pink green purple orange. "time": "night" works in every set (moon, stars, dark
windows). "doors": ["#e2503f", "#23232f"] (1-3)
colours the hallway doors. Anything a story needs that isn't there (a lighthouse, a bus, a well) is a prop made of "parts",
standing behind the hero: {"parts": [...], "at": [2.5, 6], "size": 4}.

Block stories in this look (kids as heroes): add "kind": "blockstory", "format": "huss" or "short", "mood": "hype", and
"theme", "premise", "topic_tag". Then hook_text is the pinned headline (on screen the whole time), the lines are read by the
block-story narrator of that format, "Huss. Huss. Huss." beats play the real huss sound with the music silent, the music
otherwise stays quietly steady (a beat's "music" mark is ignored since Dec 31, 2026), "hold": 0.7 and "pause": 0.5 work on a
beat as in tools/block_story.py, a character speaks with {"line": "...", "who": "dad"} and "cast": {"dad": {"voice":
"am_michael"}} in the film (voices: BLOCK_STORY_PROMPT.txt), "short" and "part" also carry "mystery" ({"question",
"answer_beat"}: the one simple question the viewer stays for; "part" also "series" and "part"), no facts are needed, and the
sidecar is a block story's.
"""
import argparse
import hashlib
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from functools import lru_cache
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parent.parent
WORK = Path(os.environ.get("CLIPKIT_WORK", Path.home() / "rawcut-work"))
VENV = WORK / "blender"
W, H, FPS = 1080, 1920, 30
SETS = ("kitchen", "living", "bedroom", "bathroom", "street", "nature", "space", "studio", "classroom", "hallway", "forest", "clouds", "cave", "tower")
CAMS = ("hero", "close", "low", "high", "wide")
MOODS = ("shock", "worry", "sad", "angry", "calm", "sleepy", "happy")
MOVES = ("bounce", "shake", "hop", "drop", "spin", "grow", "still")
FX = ("steam", "germs", "confetti", "snow", "sparkles", "rain", "hearts", "bolts", "dust", "zzz", "bubbles")
SHAPES = ("rbox", "box", "ball", "cyl", "cone", "torus", "ring", "text")
BADGES = {"orange": (255, 90, 40), "blue": (38, 110, 255), "green": (24, 160, 88), "red": (228, 44, 52), "purple": (128, 72, 232)}
CARD = 2.4
POSES = ("stand", "cheer", "point", "shrug", "walk", "walk2", "scared", "hips", "wave", "wave2", "carry", "think", "sit", "sad")
HAIR = ("short", "curly", "long", "bun", "cap", "tophat", "none")
KIT = ROOT / "assets" / "kaykit"


def ffmpeg():
    if Path("/usr/local/bin/ffmpeg").exists():
        return "/usr/local/bin/ffmpeg"
    return shutil.which("ffmpeg") or __import__("imageio_ffmpeg").get_ffmpeg_exe()


def load(path):
    film = json.loads(Path(path).read_text(encoding="utf-8"))
    for b in film.get("beats", []):     # a character's spoken "line" is captioned like the narrator's "say"
        if b.get("line") and not b.get("say"):
            b["say"] = b["line"]
    return film


def models():
    return {p.stem: p.parent.name for p in sorted(KIT.glob("*/*.gltf"))}


# ----------------------------------------------------------------------------- Blender

def blender_python():
    return VENV / "bin" / "python"


def setup(log=print):
    """Blender as a Python package in its own folder. Its wheels are built for one Python version each."""
    py = blender_python()
    if py.exists() and subprocess.run([str(py), "-c", "import bpy"], capture_output=True).returncode == 0:
        return True
    err = "no Python 3.13 or 3.11 here (Blender's package needs one of them)"
    for v, want in (("3.13", "bpy==5.3.1"), ("3.11", "bpy>=4.2,<5.2")):
        exe = shutil.which(f"python{v}")
        if not exe:
            continue
        shutil.rmtree(VENV, ignore_errors=True)
        VENV.parent.mkdir(parents=True, exist_ok=True)
        r = subprocess.run([exe, "-m", "venv", str(VENV)], capture_output=True, text=True)
        if r.returncode == 0:
            r = subprocess.run([str(py), "-m", "pip", "install", "-q", "--only-binary=:all:", want], capture_output=True, text=True)
        if r.returncode == 0:
            r = subprocess.run([str(py), "-c", "import bpy;print(bpy.app.version_string)"], capture_output=True, text=True)
        if r.returncode == 0:
            log("Blender " + r.stdout.strip().splitlines()[-1])
            return True
        err = (r.stderr or r.stdout).strip()[-400:]
    log("Blender could not be set up: " + err)
    return False


def shot_jobs(film):
    """Every shot as Blender needs it; its id is a hash of what it shows, so only changed shots render again."""
    jobs = []
    for b in film["beats"]:
        for s in b["shots"]:
            hero = dict(s["hero"])
            mood = s.get("mood", "happy")
            j = {"set": s["set"], "on": s.get("on", "top"), "cam": s.get("cam", "hero"), "colour": s.get("colour"), "fill": s.get("fill", 1),
                 "hero": hero, "moods": list(dict.fromkeys(mood if isinstance(mood, list) else [mood])),
                 "props": s.get("props", []), "items": [{k: v for k, v in i.items() if k != "word"} for i in s.get("items", [])]}
            for key in ("time", "doors"):
                if s.get(key):
                    j[key] = s[key]
            j["id"] = hashlib.sha1((json.dumps(j, sort_keys=True) + "v3").encode()).hexdigest()[:12]
            j["seed"] = int(j["id"][:6], 16)
            jobs.append(j)
    return jobs


def say(msg):
    print(msg, flush=True)


def pictures(film, rough=False, log=say):
    """Render what's missing; returns the folder."""
    out = WORK / "toon" / ("rough" if rough else "good")
    out.mkdir(parents=True, exist_ok=True)
    jobs = {j["id"]: j for j in shot_jobs(film)}
    todo = [j for i, j in jobs.items() if not (out / f"{i}.json").exists()]
    germs = any("germs" in f for b in film["beats"] for s in b["shots"] for f in s.get("fx", []))
    if germs and (out / "germ_2.png").exists():
        germs = False
    if not todo and not germs:
        return out
    if not setup(log):
        sys.exit("no Blender: run `python tools/toon_film.py setup` (twice if needed); there is no fallback look (Dec 31, 2026)")
    job = out / f"job-{os.getpid()}.json"
    job.write_text(json.dumps({"out": str(out), "germs": germs, "shots": todo,
                               "quality": {"pct": 25, "samples": 10} if rough else {"pct": 80, "samples": 28}}), encoding="utf-8")
    log(f"rendering {len(todo)} shots ({'rough' if rough else 'good'})")
    p = subprocess.Popen([str(blender_python()), str(ROOT / "tools" / "toon_blender.py"), str(job)], stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True)
    tail = []
    for line in p.stdout:
        tail = (tail + [line.rstrip()])[-25:]
        if line.startswith("  shot"):
            log(line.rstrip())
    job.unlink(missing_ok=True)
    if p.wait() != 0 or "ALLDONE" not in "\n".join(tail):
        sys.exit("Blender stopped:\n" + "\n".join(tail))
    return out


# ----------------------------------------------------------------------------- check

def check(film):
    errs, warns, words = [], [], 0
    have, tale = models(), film.get("kind") == "blockstory"

    def thing(t, where, need_face=False):
        if t.get("kid") is not None:
            for ps in t.get("poses", [t["kid"].get("pose", "stand")]):
                if ps not in POSES:
                    errs.append(f"{where}: pose one of {', '.join(POSES)}")
            if t["kid"].get("hair", "short") not in HAIR:
                errs.append(f"{where}: hair one of {', '.join(HAIR)}")
        elif t.get("model"):
            if t["model"] not in have:
                near = [m for m in have if any(w in m for w in re.split(r"[_\d]+", t["model"].lower()) if len(w) > 2)][:6]
                errs.append(f"{where}: no model {t['model']}" + (f" (close: {', '.join(near)})" if near else ""))
        elif t.get("parts"):
            for k, p in enumerate(t["parts"]):
                if p.get("shape", "rbox") not in SHAPES or len(p.get("at", [])) != 3 or len(p.get("size", [])) != 3:
                    errs.append(f"{where} part {k + 1}: needs shape ({', '.join(SHAPES)}), at [x,y,z] and size [w,d,h]")
        else:
            errs.append(f"{where}: needs a model or parts")

    if len(film.get("hook_text", [])) not in (1, 2) or any(len(x) > 26 for x in film.get("hook_text", [])):
        errs.append("hook_text: 1-2 lines of 26 characters or fewer")
    if len(" ".join(film.get("hook_text", [])).split()) < 3:
        errs.append("hook_text: say the claim (\"STOP letting hot food / cool on the counter\"), not the subject (\"Leftovers\")")
    if tale:
        fmt = film.get("format")
        if fmt not in ("huss", "short", "part"):
            errs.append("format: huss, short or part")
        for key in ("theme", "premise", "mood", "topic_tag", "caption"):
            if not film.get(key):
                errs.append(f"{key}: missing (the caption, the log and the learning use it)")
        if re.search(r"roblox", json.dumps(film), re.I):
            errs.append("never name Roblox: these are our own blocky characters")
        if fmt in ("short", "part") and not (film.get("mystery") or {}).get("question"):
            warns.append("mystery: {\"question\", \"answer_beat\"} is missing (THE QUESTION THAT KEEPS THEM WATCHING in BLOCK_STORY_PROMPT.txt)")
        if fmt == "part" and (film.get("part") not in (1, 2) or not film.get("series")):
            errs.append("a part needs \"part\": 1 or 2 and \"series\"")
    elif not film.get("facts") or any(len(f.get("sources", [])) < 2 for f in film.get("facts", [])):
        errs.append("facts: every fact needs 2+ sources opened this run")
    looks, prev, faces = set(), None, 0
    for i, b in enumerate(film.get("beats", [])):
        say = b.get("say", "")
        n = len(say.split())
        words += n
        if not say:
            errs.append(f"beat {i + 1}: no say")
        if b.get("line") and not film.get("cast", {}).get(b.get("who"), {}).get("voice"):
            errs.append(f"beat {i + 1}: a \"line\" needs \"who\", and that name in \"cast\" with a \"voice\"")
        if n > (18 if film.get("format") in ("short", "part") else 12):
            warns.append(f"beat {i + 1}: {n} words; 12 or fewer keeps the pace")
        if re.search(r"\b(course|instructions|link in bio|skill files)\b", say, re.I):
            errs.append(f"beat {i + 1}: the film never mentions the product; the end card does")
        shots = b.get("shots", [])
        if not 1 <= len(shots) <= 2:
            errs.append(f"beat {i + 1}: 1 or 2 shots")
        if n >= (12 if film.get("format") in ("short", "part") else 9) and len(shots) == 1:
            warns.append(f"beat {i + 1}: {n} words on one shot (over 2.5 s); split it in 2 shots")
        shown = say + " " + " ".join((s.get("badge") or {}).get("text", "") for s in shots)
        if (re.search(r"\d", shown) or any(s.get("badge") for s in shots)) and not b.get("fact") and not tale:
            errs.append(f"beat {i + 1}: a number or badge with no \"fact\"")
        for k, s in enumerate(shots):
            w = f"beat {i + 1} shot {k + 1}"
            for key, ok, d in (("set", SETS, None), ("cam", CAMS, "hero"), ("move", MOVES, "bounce"), ("on", ("top", "floor"), "top")):
                if s.get(key, d) not in ok:
                    errs.append(f"{w}: {key} one of {', '.join(ok)}")
            if s.get("time", "day") not in ("day", "night"):
                errs.append(f"{w}: time is day or night")
            if i == 0 and tale and s.get("time") == "night":
                warns.append(f"{w}: the first shot is the thumbnail; daylight works better")
            mood = s.get("mood", "happy")
            for m in mood if isinstance(mood, list) else [mood]:
                if m not in MOODS:
                    errs.append(f"{w}: mood one of {', '.join(MOODS)}")
            for f in s.get("fx", []):
                if f.partition(":")[0] not in FX:
                    errs.append(f"{w}: fx one of {', '.join(FX)}")
            if s.get("badge"):
                if i == 0 or tale:
                    errs.append(f"{w}: no badge while the hook text is on screen")
                if s["badge"].get("color", "orange") not in BADGES or len(s["badge"].get("text", "")) > 18:
                    errs.append(f"{w}: badge text of 18 characters or fewer, color {', '.join(BADGES)}")
                if s["badge"].get("at") and s["badge"]["at"].lower() not in say.lower():
                    errs.append(f"{w}: badge \"at\" must be a word of the line")
            for it in s.get("items", []):
                thing(it, w + " item")
                if it.get("word") and it["word"].lower() not in say.lower():
                    errs.append(f"{w}: item \"word\" {it['word']} isn't in the line")
            for pr in s.get("props", []):
                thing(pr, w + " prop")
            thing(s.get("hero", {}), w + " hero")
            faces += bool(s.get("hero", {}).get("face"))
            look = json.dumps([s.get("set"), s.get("hero"), s.get("cam", "hero"), mood], sort_keys=True)
            if look == prev:
                errs.append(f"{w}: the same picture as the shot before it; change the camera, the hero or the place")
            prev = look
            looks.add(look)
    total = sum(len(b.get("shots", [])) for b in film.get("beats", []))
    if film.get("beats") and not faces >= total / 2:
        warns.append("give the hero a face in at least half of the shots: it's what people look at")
    if not 8 <= total <= (34 if tale else 14):
        warns.append(f"{total} shots; 9-14 is right for 15-25 seconds, up to 30 for a minute")
    if not tale and not 38 <= words <= 75:
        warns.append(f"{words} words; aim for 40-65 (15-24 s)")
    lo_hi = {"huss": (30, 75), "short": (90, 190), "part": (90, 180)}.get(film.get("format")) if tale else None
    if lo_hi and not lo_hi[0] <= words <= lo_hi[1]:
        warns.append(f"{words} words; a {film['format']} runs {lo_hi[0]}-{lo_hi[1]}")
    top = 18 if film.get("format") in ("short", "part") else 12 if tale else 11
    if film.get("beats") and len(film["beats"][0].get("say", "").split()) > top:
        warns.append(f"line 1 is the hook: {top} words or fewer")
    return errs, warns, words


# ----------------------------------------------------------------------------- voice


def voice(film):
    """Every line spoken by the fact voice, trimmed, with short breaths between: (audio, words, beats, end)."""
    import block_story as bs
    import story_maker as sm
    if film.get("kind") == "blockstory":
        bs._FORMAT["name"] = film["format"]
        story = {"title": film["title"], "format": film["format"], "cast": film.get("cast", {}), "beats": [
            {**{k: b[k] for k in ("music", "hold", "pause", "who") if k in b}, ("line" if b.get("line") else "say"): b["say"]} for b in film["beats"]]}
        voiced = bs.voice_beats(story, *bs.get_voice_engine())
        line, total = bs.build_timeline(story, voiced)
        buf = np.zeros(int((total + .3) * bs.SR), np.float32)
        for v, tl in zip(voiced, line):
            a = int(tl["voice_start"] * bs.SR)
            x = v["audio"][:len(buf) - a]
            buf[a:a + len(x)] += x
        words = [[w["w"].replace("*", ""), w["s"], w["e"], i] for i, tl in enumerate(line) for w in tl["words"]]
        return buf, words, [[tl["start"], tl["end"]] for tl in line], total + .25
    name = film.get("voice", "af_heart")
    narr = sm.KokoroNarrator(name, 1.12, .2, .05)
    buf, words, beats, t = [np.zeros(int(.12 * bs.SR), np.float32)], [], [], .12
    for i, b in enumerate(film["beats"]):
        text = b["say"].replace("*", "")
        a, times = bs.take(narr, sm, text, 1.12, None, name, {"retakes": True, "retake_below": .9})
        a = np.asarray(a, np.float32)
        if narr.rate != bs.SR:
            from math import gcd
            from scipy.signal import resample_poly
            g = gcd(narr.rate, bs.SR)
            a = resample_poly(a, bs.SR // g, narr.rate // g).astype(np.float32)
        loud = np.abs(a) > .01 * np.abs(a).max()
        i0 = max(0, int(loud.argmax()) - int(.02 * bs.SR))
        i1 = min(len(a), len(a) - int(loud[::-1].argmax()) + int(.05 * bs.SR))
        a = a[i0:i1]
        for w, (s, e) in zip(text.split(), times):
            words.append([w, max(t, t + s - i0 / bs.SR), t + e - i0 / bs.SR, i])
        beats.append([t, t + len(a) / bs.SR])
        pause = float(b.get("pause", .1 if text.endswith((",", "?")) else .22))
        buf += [a, np.zeros(int(pause * bs.SR), np.float32)]
        t += len(a) / bs.SR + pause
    return np.concatenate(buf), words, beats, t + .15


def quiet(film):
    """Word times without a voice, for the rough pictures."""
    words, beats, t = [], [], .12
    for i, b in enumerate(film["beats"]):
        a = t
        for w in b["say"].replace("*", "").split():
            d = .13 + .045 * len(w)
            words.append([w, t, t + d, i])
            t += d + .03
        beats.append([a, t])
        t += .2
    return None, words, beats, t + .15


def shot_times(film, words, beats, end):
    """When each shot is on screen: cuts land just before a line, or at the start of a word inside it."""
    out = []
    for i, b in enumerate(film["beats"]):
        a = 0. if i == 0 else beats[i][0] - .08
        z = end if i == len(beats) - 1 else beats[i + 1][0] - .08
        if len(b["shots"]) == 1:
            out.append([a, z])
            continue
        want = b["shots"][1].get("at")
        ws = [w for w in words if w[3] == i]
        cut = next((w[1] for w in ws if want and w[0].lower().strip(".,?!") == want.lower()), None)
        if cut is None:
            mid = (beats[i][0] + beats[i][1]) / 2
            cut = min((w[1] for w in ws[1:]), key=lambda x: abs(x - mid), default=mid)
        out += [[a, cut - .04], [cut - .04, z]]
    return out


# ----------------------------------------------------------------------------- drawing

def clamp(x, a=0., b=1.):
    return max(a, min(b, x))


def eo(x):
    return 1 - (1 - clamp(x)) ** 3


def back(x, k=1.9):
    x = clamp(x)
    return 1 + (k + 1) * (x - 1) ** 3 + k * (x - 1) ** 2


def mat(cx, cy, sx, sy=None, rot=0., ox=0., oy=0.):
    """Puts the source's point (ox, oy) at (cx, cy), scaled and turned."""
    sy = sx if sy is None else sy
    c, s = math.cos(rot), math.sin(rot)
    A = np.array([[c * sx, -s * sy], [s * sx, c * sy]])
    t = np.array([cx, cy]) - A @ np.array([ox, oy])
    return np.array([[A[0, 0], A[0, 1], t[0]], [A[1, 0], A[1, 1], t[1]]])


def mul(A, B):
    return (np.vstack([A, [0, 0, 1]]) @ np.vstack([B, [0, 0, 1]]))[:2]


def over(dst, src, M, al=1.):
    """Lays src (premultiplied RGBA) onto dst through the 2x3 matrix M."""
    import cv2
    h, w = src.shape[:2]
    c = np.array([[0, 0, 1], [w, 0, 1], [0, h, 1], [w, h, 1]], np.float32) @ np.float32(M).T
    x0, y0 = np.maximum(0, np.floor(c.min(0)).astype(int))
    x1, y1 = np.minimum([dst.shape[1], dst.shape[0]], np.ceil(c.max(0)).astype(int))
    if x1 <= x0 or y1 <= y0 or al <= 0:
        return
    m = np.float32(M).copy()
    m[0, 2] -= x0
    m[1, 2] -= y0
    s = cv2.warpAffine(src, m, (int(x1 - x0), int(y1 - y0)), flags=cv2.INTER_AREA if abs(m[0, 0]) < .6 else cv2.INTER_LINEAR) * al
    r = dst[y0:y1, x0:x1]
    r *= 1 - s[:, :, 3:] / 255
    r += s[:, :, :3]


def pre(im):
    a = np.array(im).astype(np.float32)
    a[:, :, :3] *= a[:, :, 3:] / 255
    return a


@lru_cache(None)
def font(name, size):
    from PIL import ImageFont
    return ImageFont.truetype(str(ROOT / "fonts" / name), size)


@lru_cache(400)
def text(s, size, col, stroke=12):
    from PIL import Image, ImageDraw
    ft = font("Poppins-Bold.ttf", size)
    b = ft.getbbox(s, stroke_width=stroke)
    p = 26
    im = Image.new("RGBA", (int(b[2] - b[0] + 2 * p), int(b[3] - b[1] + 2 * p)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if stroke:
        d.text((p - b[0], p - b[1] + 8), s, font=ft, fill=(0, 0, 0, 150), stroke_width=stroke, stroke_fill=(0, 0, 0, 150))
    d.text((p - b[0], p - b[1]), s, font=ft, fill=col, stroke_width=stroke, stroke_fill=(18, 16, 24))
    return pre(im)


@lru_cache(60)
def badge(s, bg, fg=(255, 255, 255), size=98):
    from PIL import Image, ImageDraw
    ft = font("Poppins-Bold.ttf", size)
    b = ft.getbbox(s)
    w, h = int(b[2] - b[0] + 104), size + 68
    im = Image.new("RGBA", ((w + 40) * 2, (h + 50) * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([40, 60, (20 + w) * 2, (30 + h) * 2], 88, fill=(0, 0, 0, 95))
    d.rounded_rectangle([40, 32, (20 + w) * 2, (16 + h) * 2], 88, fill=bg, outline=(255, 255, 255), width=17)
    im = im.resize((w + 40, h + 50), Image.LANCZOS)
    ImageDraw.Draw(im).text((20 + w / 2, 18 + h / 2), s, font=ft, fill=fg, anchor="mm")
    return pre(im)


@lru_cache(None)
def puff(r=110):
    y, x = np.mgrid[-r:r, -r:r] / r
    a = np.clip(1 - (x * x + y * y), 0, 1) ** 1.6 * 255
    return np.dstack([a, a, a, a]).astype(np.float32)


def stamp(f, a, cx, cy, k=1., rot=0., al=1.):
    over(f, a, mat(cx, cy, k, k, rot, a.shape[1] / 2, a.shape[0] / 2), al)


@lru_cache(None)
def shape(kind, col):
    """Small drawn things: spark, heart, bolt, drop, flake, chip, ring, z."""
    from PIL import Image, ImageDraw
    n = 160
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = n / 2
    if kind == "spark":
        pts = [(c + math.cos(a * math.pi / 4) * (c * .95 if a % 2 == 0 else c * .2), c + math.sin(a * math.pi / 4) * (c * .95 if a % 2 == 0 else c * .2)) for a in range(8)]
        d.polygon(pts, fill=col)
    elif kind == "heart":
        d.ellipse([14, 20, 86, 92], fill=col)
        d.ellipse([74, 20, 146, 92], fill=col)
        d.polygon([(21, 74), (139, 74), (80, 148)], fill=col)
    elif kind == "bolt":
        d.polygon([(92, 6), (34, 88), (74, 88), (60, 154), (128, 62), (86, 62), (110, 6)], fill=col, outline=(18, 16, 24), width=6)
    elif kind == "drop":
        d.polygon([(80, 6), (118, 84), (42, 84)], fill=col)
        d.ellipse([38, 62, 122, 146], fill=col)
    elif kind == "flake":
        for a in range(3):
            x, y = math.cos(a * math.pi / 3) * 70, math.sin(a * math.pi / 3) * 70
            d.line([c - x, c - y, c + x, c + y], fill=col, width=13)
    elif kind == "chip":
        d.rectangle([20, 46, 140, 114], fill=col)
    elif kind == "ring":
        d.ellipse([10, 10, 150, 150], fill=(255, 255, 255, 70), outline=col, width=8)
        d.ellipse([44, 36, 66, 58], fill=(255, 255, 255, 230))
    elif kind == "z":
        d.text((c, c), "Z", font=font("Poppins-Bold.ttf", 140), fill=col, anchor="mm", stroke_width=9, stroke_fill=(18, 16, 24))
    return pre(im)


class Edit:
    """Turns the pictures and the words into frames."""

    def __init__(self, film, folder, words, beats, end):
        self.film, self.dir, self.words, self.beats, self.end = film, Path(folder), words, beats, end
        self.jobs = shot_jobs(film)
        self.shots = [(b, s, i) for i, b in enumerate(film["beats"]) for s in b["shots"]]
        self.meta = [json.loads((self.dir / f"{j['id']}.json").read_text()) for j in self.jobs]
        self.times = shot_times(film, words, beats, end)
        self.chunks = self._chunks()
        self.hook_end = self.times[len(film["beats"][0]["shots"])][0] if len(film["beats"]) > 1 else end
        if film.get("kind") == "blockstory":
            self.hook_end = 1e9
        yy, xx = np.mgrid[0:H, 0:W]
        self.vig = (1 - .2 * np.clip(np.hypot((xx - 540) / 760, (yy - 960) / 1250) - .45, 0, 1) ** 1.4)[..., None].astype(np.float32)
        r = random.Random(4)
        self.rnd = [(r.uniform(-1, 1), r.uniform(-1, 1), r.randrange(6), r.uniform(.75, 1.2), r.uniform(0, 6)) for _ in range(90)]
        self._img = {}

    def img(self, name, pad=False):
        import cv2
        key = (name, pad)
        if key not in self._img:
            a = cv2.imread(str(self.dir / f"{name}.png"), cv2.IMREAD_UNCHANGED)
            if a is None:
                raise SystemExit(f"picture {name}.png is missing; run render again")
            if a.dtype != np.uint8:
                a = (a / 257).astype(np.uint8)
            size = (640, 640) if name.startswith("germ_") else (W, H)
            if a.shape[2] == 3:
                a = np.dstack([a, np.full(a.shape[:2], 255, np.uint8)])
            a = a[:, :, [2, 1, 0, 3]].astype(np.float32)
            a[:, :, :3] *= a[:, :, 3:] / 255
            if (a.shape[1], a.shape[0]) != size:
                a = np.clip(cv2.resize(a, size, interpolation=cv2.INTER_CUBIC), 0, 255)
                a[:, :, :3] = np.minimum(a[:, :, :3], a[:, :, 3:])
            if pad:
                a = cv2.copyMakeBorder(a, 200, 200, 200, 200, cv2.BORDER_REFLECT)
            if len(self._img) > 24:
                self._img.pop(next(iter(self._img)))
            self._img[key] = a
        return self._img[key]

    def _chunks(self):
        out = []
        for bi in range(0 if self.film.get("kind") == "blockstory" else 1, len(self.film["beats"])):
            show = {**self.film.get("show_as", {}), **self.film["beats"][bi].get("show_as", {})}
            ws = [[show.get(w[0].strip(".,?!").lower(), w[0].strip(".,")), *w[1:3], w[0][-1] in ",.?!"] for w in self.words if w[3] == bi]
            ws = [w for w in ws if w[0]]
            i = 0
            while i < len(ws):
                n = 2 if len(ws) - i == 4 else 3
                while n > 1 and sum(len(w[0]) + 1 for w in ws[i:i + n]) > 17:
                    n -= 1
                for j in range(min(n, len(ws) - i) - 1):
                    if ws[i + j][3]:
                        n = j + 1
                        break
                out.append(ws[i:i + n])
                i += n
        return out

    def captions(self, f, t, y):
        for k, c in enumerate(self.chunks):
            a = c[0][1] - .03
            b = min([c[-1][2] + .35] + ([self.chunks[k + 1][0][1] - .03] if k + 1 < len(self.chunks) else [])
                    + [x[0] for x in self.times if x[0] > c[-1][1] + .12])
            if not a <= t < b:
                continue
            ims = []
            for j, w in enumerate(c):
                nxt = c[j + 1][1] if j + 1 < len(c) else 1e9
                ims.append((text(w[0].upper(), 92, (255, 221, 40) if w[1] - .03 <= t < nxt - .03 else (255, 255, 255)), w))
            full = sum(i.shape[1] for i, _ in ims) - 26 * (len(ims) - 1)
            s = min(1., 800 / full)
            x, p = 515 - full * s / 2, .75 + .25 * back((t - a) / .14)
            for im, w in ims:
                pop = 1 + .1 * math.exp(-max(0, t - w[1]) * 14) * (t >= w[1] - .03)
                cx = x + im.shape[1] * s / 2
                over(f, im, mat(515 + (cx - 515) * p, y, s * p * pop, None, 0, im.shape[1] / 2, im.shape[0] / 2))
                x += (im.shape[1] - 26) * s

    def hook(self, f, t):
        z = self.hook_end
        if t >= z:
            return
        lines = self.film["hook_text"]
        k = .86 + .14 * back((t + .1) / .22) if t < .3 else 1.
        for i, s in enumerate(lines):
            a = text(s, 92, (255, 221, 40) if i == len(lines) - 1 else (255, 255, 255), 13)
            over(f, a, mat(520, 300 + 112 * i, min(1., 830 / a.shape[1]) * k, None, 0, a.shape[1] / 2, a.shape[0] / 2), 1 - clamp((t - z + .12) / .12))

    def said(self, word, beat, default):
        """When a word of this line is spoken."""
        if word:
            for w in self.words:
                if w[3] == beat and w[0].lower().strip(".,?!") == word.lower().strip(".,?!"):
                    return w[1] - .05
        return default

    def fx(self, f, C, name, t, q, box, u):
        kind, _, arg = name.partition(":")
        x0, y0, x1, y1 = box
        cx, w, h = (x0 + x1) / 2, x1 - x0, y1 - y0
        if kind == "steam":
            for i in range(9):
                p = (t * .62 + i / 9 + .3) % 1
                k = .55 + p
                over(f, puff(), mul(C, mat(cx + math.sin(i * 2.4 + p * 5 + t) * w * .12 + (i % 3 - 1) * w * .14, y0 + h * .12 - p * 420, k, k * 1.15, 0, 110, 110)),
                     .36 * math.sin(math.pi * p) ** 1.2)
        elif kind == "germs":
            grow = arg == "grow"
            n = min(40, int(3 * 2 ** (u * 4.1))) if grow else int(arg or 3)
            for i in range(n):
                gx, gy, c, s, ph = self.rnd[i]
                g = self.img(f"germ_{(i if not grow else c) % 3}")
                if grow:
                    x, y, k = 540 + gx * 470, 830 + gy * 500, .4 * s * back((u - (0 if i < 3 else math.log2((i + 1) / 3) / 4.1)) / .12)
                else:
                    a = -math.pi * (.12 + .76 * (i + .5) / n)
                    lift = eo((q - .15 - .16 * i) / .28)
                    x, y = cx + math.cos(a) * w * .46, y0 + h * .3 + math.sin(a) * h * .55 - (1 - lift) * 700
                    k = .5 * s
                    if lift <= 0:
                        continue
                wob = math.sin(t * 9 + i * 1.7)
                over(f, g, mul(C, mat(x, y + 9 * wob, k * (1 + .05 * wob), k * (1 - .05 * wob), .13 * math.sin(t * 7 + i), 320, 320)))
        elif kind == "confetti":
            cols = [(255, 88, 72), (255, 214, 51), (64, 158, 255), (72, 201, 120), (190, 96, 255)]
            for i in range(80):
                r = random.Random(i)
                v, an = r.uniform(700, 1500), r.uniform(-1.1, 1.1)
                stampx, y = cx + math.sin(an) * v * q * .9, y0 + h * .3 - math.cos(an) * v * q + 1100 * q * q
                over(f, shape("chip", cols[i % 5]), mat(stampx, y, .26 * max(.15, abs(math.cos(t * 9 + i))), .26, t * 6 + i, 80, 80), clamp(3 - q * 1.5))
        elif kind == "snow":
            v = eo(q / .5)
            f *= 1 - v * np.float32([.24, .08, -.05])
            for i in range(28):
                gx, gy, c, s, ph = self.rnd[i]
                stamp(f, shape("flake", (255, 255, 255)), 540 + gx * 520 + 30 * math.sin(t * 2 + ph), ((gy * .5 + .5 + t * .16 * s) % 1) * 1900, s * (.2 + .06 * (c % 3)), t + ph, .9 * v)
        elif kind == "rain":
            f *= np.float32([.8, .88, .98])
            for i in range(46):
                gx, gy, c, s, ph = self.rnd[i]
                stamp(f, shape("drop", (150, 205, 255)), 540 + gx * 560, ((gy * .5 + .5 + t * 1.5 * s) % 1) * 2000 - 40, .2 + .1 * s, .12, .8)
        elif kind == "bubbles":
            for i in range(22):
                gx, gy, c, s, ph = self.rnd[i]
                p = (gy * .5 + .5 + t * .3 * s) % 1
                stamp(f, shape("ring", (255, 255, 255, 220)), cx + gx * w * .75 + 26 * math.sin(t * 3 + ph), y1 - p * (h + 520), .22 + .13 * c, 0, .85 * math.sin(math.pi * p) ** .5)
        elif kind in ("sparkles", "hearts", "bolts", "zzz", "dust"):
            n = {"sparkles": 11, "hearts": 8, "bolts": 6, "zzz": 4, "dust": 10}[kind]
            for i in range(n):
                gx, gy, c, s, ph = self.rnd[i + 7]
                if kind == "sparkles":
                    a, k = 6.283 * i / n + .5, (.5 + .5 * math.sin(t * 7 + ph * 3)) ** 1.5 * .62 * s
                    stamp(f, shape("spark", ((255, 240, 150), (255, 255, 255), (255, 214, 60))[i % 3]), cx + math.cos(a) * w * .6, (y0 + y1) / 2 + math.sin(a) * h * .72, k, t * .7 + ph)
                elif kind == "hearts":
                    p = (t * .55 + i / n) % 1
                    stamp(f, shape("heart", ((255, 77, 109), (255, 128, 160))[i % 2]), cx + gx * w * .5 + 20 * math.sin(t * 4 + ph), y0 + h * .2 - p * 430, .5 * s * back(p * 6), .2 * math.sin(t * 5 + ph), clamp(2.4 - p * 2.6))
                elif kind == "bolts":
                    a = 6.283 * i / n
                    if (t * 7 + i * 1.3) % 2 < 1.25:
                        stamp(f, shape("bolt", (255, 224, 51)), cx + math.cos(a) * w * .62, (y0 + y1) / 2 + math.sin(a) * h * .78, .8 * s, .3 * math.cos(a) + .1 * math.sin(t * 40 + i))
                elif kind == "zzz":
                    p = (t * .45 + i / n) % 1
                    stamp(f, shape("z", (255, 255, 255)), cx + w * .3 + p * 190, y0 + h * .1 - p * 330, .35 + .55 * p, .18 * math.sin(p * 6), clamp(2 - p * 2.1) * min(1, p * 8))
                else:
                    p = clamp(q / .7)
                    over(f, puff(), mul(C, mat(cx + (i - n / 2 + .5) / n * w * (1 + p * .8), y1 - 16 - 30 * p, .5 + .5 * p, .4 + .4 * p, 0, 110, 110)), .5 * (1 - p))

    def frame(self, t):
        n = next((k for k, x in enumerate(self.times) if x[0] <= t < x[1]), len(self.times) - 1)
        beat, s, bi = self.shots[n]
        j, m = self.jobs[n], self.meta[n]
        a, z = self.times[n]
        q, u = t - a, (t - a) / (z - a)
        x0, y0, x1, y1 = m["hero"]
        fx, fy = (x0 + x1) / 2, y1
        lift = 0. if m.get("portrait") else min(0., 1335 - max([y1] + [i[3] for i in m["items"]])) * .9   # captions clear of the hero
        zoom = 1.02 + .06 * (u if n % 2 == 0 else 1 - u) + .07 * math.exp(-q * 11) + (.10 * math.exp(-q * 9) if n == 0 else 0)
        jolt = 16 * math.exp(-q * 9) if n == 0 else 0
        C = mat(540 + jolt * math.sin(t * 95), 1000 + lift + jolt * math.cos(t * 83), zoom, zoom, 0, 540, 1000)
        f = np.zeros((H, W, 3), np.float32)
        over(f, self.img(j["id"] + "_plate", True), mul(C, mat(-200, -200, 1)))
        behind = [e for e in s.get("fx", []) if e.partition(":")[0] in ("steam", "dust")]
        for e in behind:
            self.fx(f, C, e, t, q, m["hero"], u)
        # the hero: always breathing, then its own move
        move, sq, dy, rot, k = s.get("move", "bounce"), math.sin(t * 10.) * .012, 0., 0., 1.
        if move == "bounce":
            sq += .05 * math.exp(-q * 6) * math.cos(q * 24) + .012 * math.sin(t * 10)
        elif move == "shake":
            rot = .011 * math.sin(t * 34)
        elif move == "hop":
            p = q * 2.2
            dy, sq = -70 * abs(math.sin(p * math.pi)) * math.exp(-q * .7), sq + .06 * math.cos(p * 2 * math.pi) * math.exp(-q)
        elif move == "drop":
            p = clamp(q / .26)
            dy = -(1 - p * p) * 900
            sq += .16 * math.exp(-(q - .26) * 8) * -math.cos((q - .26) * 24) if q > .26 else .05
        elif move == "grow":
            k = .6 + .4 * back(q / .3)
        elif move == "spin":
            k, rot = .7 + .3 * back(q / .35), (1 - eo(q / .45)) * -1.1
        moods = s.get("mood", "happy")
        moods = moods if isinstance(moods, list) else [moods]
        if s["hero"].get("face"):
            mood = moods[min(len(moods) - 1, int(u * len(moods)))]
            if mood == moods[-1] and mood != "sleepy" and (t + n * .7) % 2.1 < .1:
                mood += "~blink"
        else:
            mood = "plain"
        np_ = m.get("poses", 1)
        if np_ > 1:     # "loop": 6 swaps the poses 6 times a second (walking, waving); otherwise one after the other
            loop = float(s["hero"].get("loop", 0))
            k_ = int(q * loop) % np_ if loop else min(np_ - 1, int(u * np_))
            if k_:
                mood = mood.replace("~blink", "") + f"@{k_}"
        over(f, self.img(f"{j['id']}_{mood}"), mul(C, mat(fx, fy + dy, k * (1 - sq * .8), k * (1 + sq), rot, fx, fy)))
        for i, it in enumerate(s.get("items", [])):
            t0 = self.said(it.get("word"), bi, a + .15 + .28 * i)
            p = (t - t0) / .24
            if p <= 0:
                continue
            bx = m["items"][i]
            ox, oy = (bx[0] + bx[2]) / 2, bx[3]
            over(f, puff() * np.float32([0, 0, 0, 1]), mul(C, mat(ox, oy - 8, (bx[2] - bx[0]) / 210, .26, 0, 110, 110)), .5 * clamp(p))
            over(f, self.img(f"{j['id']}_i{i}"), mul(C, mat(ox, oy - (1 - eo(p)) * 420, .7 + .3 * back(p), None, (1 - eo(p)) * .25 * (1 - 2 * (i % 2)), ox, oy)), clamp(p * 4))
        for e in s.get("fx", []):
            if e not in behind:
                self.fx(f, C, e, t, q, m["hero"], u)
        f *= self.vig
        b = s.get("badge")
        if b:
            t0 = self.said(b.get("at"), bi, a + .25)
            if t > t0:
                im = badge(b["text"], BADGES[b.get("color", "orange")])
                stamp(f, im, 515, 400, back((t - t0) / .27) * min(1., 830 / im.shape[1]) * (1 + .012 * math.sin(t * 12)), -.03 if n % 2 else .025)
        if t < self.hook_end:
            self.hook(f, t)
        self.captions(f, t, 1385)
        if n and q < .07:
            f = f * (1 - .22 * (1 - q / .07)) + 56 * (1 - q / .07)
        return np.clip(f, 0, 255).astype(np.uint8)


# ----------------------------------------------------------------------------- sound

def stereo(film, ed, voice_audio, end, path):
    """Voice in the middle, music spread wide and kept quietly steady under it, every effect placed left or right where it happens.

    The music never stops or jumps on a beat (the user's call, Dec 31, 2026: "keep it quietly consistent"): a beat's "music"
    mark is ignored, the only gap is under the real huss sound (the user's call, Dec 9, 2026), and the dip under the voice is
    small and slow (about 1 dB between lines), about 11 dB under the voice."""
    import block_story as bs
    import sfx_kit as kit
    from scipy.signal import butter, resample_poly, sosfilt
    from scipy.io import wavfile
    SR = bs.SR
    n = int(end * SR)
    v = np.pad(voice_audio, (0, max(0, n - len(voice_audio))))[:n]
    v = bs.voice_chain(v)
    energy = np.full(int((end + 3) * bs.INTEN_RES), .95, np.float32)
    for tb, b in zip(ed.beats, film["beats"]):
        if re.match(r"\s*huss\b", b["say"], re.I):
            energy[int(tb[0] * bs.INTEN_RES):int(math.ceil(tb[1] * bs.INTEN_RES))] = 0
    m = bs.music(film.get("mood", "wholesome"), end + 1, bs.seed_of(film["title"]), energy)[:n].astype(np.float32)
    m = np.pad(m, (0, n - len(m)))
    m /= np.abs(m).max() or 1
    win = int(.05 * SR)
    env = np.sqrt(np.convolve(v ** 2, np.ones(win) / win, "same"))
    env = np.convolve(env / (env.max() or 1), np.ones(int(.8 * SR)) / int(.8 * SR), "same")
    m = m * (1 - .22 * np.clip(env * 2.2, 0, 1)) * .16
    hp = sosfilt(butter(2, 260, "highpass", fs=SR, output="sos"), m).astype(np.float32)
    lag = int(.013 * SR)
    side = np.concatenate([np.zeros(lag, np.float32), hp[:-lag]]) * .55
    mixd = [v + m + side, v + m - side]
    rng = np.random.default_rng(bs.seed_of(film["title"]))

    def hit(sid, at, gain, pan=0.):
        if sid not in kit.index():
            sid = kit.pick("callout", rng)
        b = np.zeros(n + SR * 3, np.float32)
        kit.place(b, sid, at=max(0, at), sr=SR, gain=gain)
        mixd[0] = mixd[0] + b[:n] * math.cos((pan + 1) * math.pi / 4) * 1.2
        mixd[1] = mixd[1] + b[:n] * math.sin((pan + 1) * math.pi / 4) * 1.2
    hit("impact-medium-soft", .05, .55)
    for k, ((a, z), (beat, s, bi)) in enumerate(zip(ed.times, ed.shots)):
        if k:
            hit(("whoosh-fast-soft", "swish-medium", "whoosh-fast-medium", "swipe-fast-soft")[k % 4], a, .34, (-.4, .4)[k % 2])
        move = s.get("move", "bounce")
        if move in ("drop", "grow", "spin"):
            hit("impact-light-firm" if move == "drop" else "pop-large-in", a + .26, .45)
        elif move == "hop":
            hit("pop-small-in", a + .45, .35)
        for e in s.get("fx", []):
            kind, _, arg = e.partition(":")
            if kind == "germs" and arg == "grow":
                for i in range(9):
                    hit("pop-small-bubble", a + (z - a) * math.log2(1 + i) / 3.4, .34, (-.8, .7, -.2, .5, -.5, .9, 0, -.9, .3)[i])
            elif kind == "germs":
                for i in range(int(arg or 3)):
                    hit("pop-medium-bubble", a + .15 + .16 * i + .24, .45, (-.6, .6, 0)[i % 3])
            elif kind in ("sparkles", "snow", "hearts"):
                hit("shimmer-short-bright", a + .3, .36, .3)
            elif kind == "confetti":
                hit("shimmer-medium-bright", a + .12, .5)
            elif kind == "bolts":
                hit("notification-error-soft", a + .15, .35)
        if s.get("badge"):
            t0 = ed.said(s["badge"].get("at"), bi, a + .25)
            hit("pop-large-in", t0 + .08, .5)
            hit("tone-ding-mid", t0 + .1, .3)
        for i, it in enumerate(s.get("items", [])):
            hit("pop-medium-in", ed.said(it.get("word"), bi, a + .15 + .28 * i) + .12, .6, (-.6, .6, 0)[i % 3])
    for h in getattr(ed, "hits", []):       # footsteps, doors and shoves of moving scenes (tools/toon_motion.py)
        hit(*h)
    x = np.stack(mixd, 1)
    x = np.tanh(x * 1.05) / math.tanh(1.05)
    q = int(.12 * SR)
    x[-q:] *= np.linspace(1, 0, q)[:, None]
    raw = Path(path).with_suffix(".raw.wav")
    wavfile.write(raw, SR * 2, resample_poly(x, 2, 1, axis=0).astype(np.float32))
    subprocess.run([ffmpeg(), "-y", "-v", "error", "-i", str(raw), "-af", f"loudnorm=I={-12 if film.get('kind') == 'blockstory' else -14}:TP=-1.5:LRA=11,alimiter=limit=.79:attack=2:release=60:level=false", "-ar", "48000", str(path)], check=True)
    raw.unlink()


def encode(frames, wav, out):
    p = subprocess.Popen([ffmpeg(), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-i", str(wav), "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-maxrate", "9M", "-bufsize", "18M", "-pix_fmt", "yuv420p",
                          "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-shortest", "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    for f in frames:
        p.stdin.write(f.tobytes())
    p.stdin.close()
    if p.wait() != 0:
        sys.exit("ffmpeg failed")


# ----------------------------------------------------------------------------- commands

def ok_or_exit(film):
    errs, warns, words = check(film)
    if errs:
        sys.exit("film has errors:\n" + "\n".join(errs))
    return warns, words


def cmd_setup(a):
    good = setup()
    print(json.dumps({"blender": good, "python": str(blender_python()) if good else None}))
    sys.exit(0 if good else 1)


def cmd_models(a):
    by = {}
    for m, pack in models().items():
        by.setdefault(pack, []).append(m)
    for pack, ms in by.items():
        print(f"{pack}: {', '.join(ms)}\n")


def cmd_check(a):
    errs, warns, words = check(load(a.film))
    print(json.dumps({"ok": not errs, "errors": errs, "warnings": warns, "words": words}, indent=1, ensure_ascii=False))
    sys.exit(1 if errs else 0)


def cmd_stills(a):
    from PIL import Image
    film = load(a.film)
    warns, _ = ok_or_exit(film)
    folder = pictures(film, rough=not a.good)
    ed = Edit(film, folder, *quiet(film)[1:])
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    ims = []
    for i, (x, z) in enumerate(ed.times):
        im = Image.fromarray(ed.frame(x + .78 * (z - x))).resize((360, 640), Image.LANCZOS)
        im.save(out / f"s{i + 1:02d}.png")
        ims.append(im)
    cols = 6
    sheet = Image.new("RGB", (cols * 366, -(-len(ims) // cols) * 646))
    for i, im in enumerate(ims):
        sheet.paste(im, ((i % cols) * 366, (i // cols) * 646))
    sheet.save(out / "sheet.png")
    print(json.dumps({"sheet": str(out / "sheet.png"), "shots": len(ims), "warnings": warns}, indent=1, ensure_ascii=False))


def cmd_render(a):
    film = load(a.film)
    ok_or_exit(film)
    t0 = time.time()
    folder = pictures(film)
    print(json.dumps({"pictures": str(folder), "minutes": round((time.time() - t0) / 60, 1)}))


def sidecar(film, path, end, words, shots, sets, minutes):
    """What the posting and learning jobs need to know about the finished video."""
    try:
        rel = Path(path).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        rel = Path(path).name
    side = {"title": film["title"], "campaign": "facts", "kind": "fact", "format": "film", "look": "toon3d", "spec": rel,
            "topic": film.get("topic", ""), "hook": film["beats"][0]["say"].replace("*", ""), "headline": " ".join(film["hook_text"]),
            "caption_hint": film.get("caption", ""), "caption_style": film.get("caption_style", "tease"), "accent": "toon3d",
            "duration": round(end, 2), "words": words, "shots": shots, "voice": "kokoro:" + film.get("voice", "af_heart"),
            "transcript": " ".join(b["say"].replace("*", "") for b in film["beats"]),
            "facts": [f["claim"] for f in film.get("facts", [])], "sources": sorted({u for f in film.get("facts", []) for u in f["sources"]}),
            "ai_generated": True, "render_minutes": minutes}
    if film.get("kind") == "blockstory":
        side = {"title": film["title"], "campaign": "block-stories", "kind": "blockstory", "look": "toon3d", "story": rel, "hook": film["beats"][0]["say"].replace("*", ""),
                "theme": film.get("theme", ""), "mood": film.get("mood", ""), "premise": film.get("premise", ""), "duration": round(end, 2), "words": words,
                "beats": len(film["beats"]), "sets": sets, "series": film.get("series"), "part": film.get("part"),
                "part1_posted": film.get("part1_posted"), "caption_hint": film.get("caption", ""), "topic_tag": film.get("topic_tag", "#storytime"), "format": film["format"],
                "headline": " ".join(film["hook_text"]), "transcript": " ".join(b["say"].replace("*", "") for b in film["beats"]),
                "ai_generated": True, "render_minutes": minutes}
    return side


def deliver(film, tmp, side, folder):
    """Puts a finished video and its sidecar in the folder. Only whole videos ever get there: a run that is cut off leaves nothing."""
    import block_story as bs
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-{bs.slug(film['title'])}.mp4"
    part = out.with_suffix(".part")
    shutil.copy(tmp, part)
    out.with_suffix(".json").write_text(json.dumps(side, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(part, out)
    tmp.unlink()
    return out


def cmd_make(a):
    import block_story as bs
    t0 = time.time()
    film = load(a.film)
    warns, words = ok_or_exit(film)
    folder = pictures(film)
    au, ws, beats, end = voice(film)
    ed = Edit(film, folder, ws, beats, end)
    tag = bs.slug(film["title"])
    wav = WORK / "toon" / f"{tag}.wav"
    stereo(film, ed, au, end, wav)
    tmp = WORK / "toon" / f"{tag}.mp4"
    encode((ed.frame(k / FPS) for k in range(int(end * FPS))), wav, tmp)
    side = sidecar(film, a.film, end, words, len(ed.shots), sorted({x["set"] for b in film["beats"] for x in b["shots"]}), round((time.time() - t0) / 60, 1))
    out = deliver(film, tmp, side, a.out)
    print(json.dumps({"video": str(out), "duration": round(end, 1), "words": words, "warnings": warns, "minutes": side["render_minutes"]}, indent=1))


def cmd_endcard(a):
    """The Instagram copy: the film, then a 2.4 s card over its last picture (blurred). Campaign course-autopost, style fact."""
    import cv2
    from scipy.io import wavfile
    import block_story as bs
    import sfx_kit as kit
    src = Path(a.video)
    fs = load(src.with_suffix(".json"))
    if fs.get("look") != "toon3d":
        sys.exit("endcard is for toon3d films (the only fact look since Dec 31, 2026)")
    last = subprocess.run([ffmpeg(), "-v", "error", "-sseof", "-0.12", "-i", str(src), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                          capture_output=True).stdout[:W * H * 3]
    bg = np.frombuffer(last, np.uint8).reshape(H, W, 3).astype(np.float32)
    bg = cv2.GaussianBlur(bg, (0, 0), 26) * np.float32([.18, .22, .34])
    lime, white = (198, 244, 50), (255, 255, 255)

    def card(t):
        f = bg.copy()
        k = .94 + .06 * back(t / .22)
        for s, y, size, col in (("AI made this video.", 720, 88, white), ("AUTO-POST MACHINE", 850, 84, lime), ("Step-by-step instructions", 962, 58, white), ("+ the entire skill files", 1036, 58, white)):
            im = text(s, size, col, 0)
            stamp(f, im, 540, y, k * min(1., 900 / im.shape[1]))
        stamp(f, badge("Link in bio", lime, (14, 18, 32), 76), 540, 1200, back((t - .15) / .24))
        return np.clip(f, 0, 255).astype(np.uint8)
    work = WORK / "toon"
    wav, clip = work / "card.wav", work / "card.mp4"
    b = np.zeros(int(CARD * bs.SR), np.float32)
    kit.place(b, "notification-success-soft", at=.2, sr=bs.SR, gain=.5)
    wavfile.write(wav, bs.SR, np.stack([b, b], 1))
    encode((card(i / FPS) for i in range(int(CARD * FPS))), wav, clip)
    out = Path(a.out) / re.sub(r"^(\d{8}-\d{6})-", r"\1-factpromo-", src.name)
    out.parent.mkdir(parents=True, exist_ok=True)
    au = "aformat=sample_rates=48000:channel_layouts=stereo"
    r = subprocess.run([ffmpeg(), "-y", "-v", "error", "-i", str(src), "-i", str(clip), "-filter_complex",
                        f"[0:a]{au}[a0];[1:a]{au}[a1];[0:v][a0][1:v][a1]concat=n=2:v=1:a=1[v][a]", "-map", "[v]", "-map", "[a]", "-c:v", "libx264",
                        "-preset", "medium", "-crf", "18", "-maxrate", "9M", "-bufsize", "18M", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                        "-movflags", "+faststart", str(out)])
    if r.returncode != 0:
        sys.exit("ffmpeg failed")
    line = "AI made this video. Auto-Post Machine: step-by-step instructions and the entire skill files. Link in bio."
    side = {"title": fs["title"], "campaign": "course-autopost", "kind": "course", "style": "fact", "look": "fact", "format": "promo",
            "hook": fs["hook"], "headline": fs.get("headline"), "topic": fs.get("topic"), "fact_video": src.name, "fact_look": "toon3d", "spec": fs.get("spec"),
            "promo_line": line, "promo_voice": None, "duration": round(fs["duration"] + CARD, 2), "sources": fs.get("sources", []),
            "transcript": fs["transcript"], "voice": fs.get("voice"), "ai_generated": True}
    out.with_suffix(".json").write_text(json.dumps(side, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"video": str(out), "duration": side["duration"]}, indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("setup", cmd_setup), ("models", cmd_models)):
        sub.add_parser(name).set_defaults(fn=fn)
    for name, fn in (("check", cmd_check), ("render", cmd_render), ("stills", cmd_stills), ("make", cmd_make)):
        p = sub.add_parser(name)
        p.add_argument("film")
        p.set_defaults(fn=fn)
        if name == "stills":
            p.add_argument("--good", action="store_true", help="use the good pictures instead of rough ones")
        if name in ("stills", "make"):
            p.add_argument("--out", required=True)
    p = sub.add_parser("endcard")
    p.add_argument("video")
    p.add_argument("--out", default=str(ROOT / "queue"))
    p.set_defaults(fn=cmd_endcard)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
