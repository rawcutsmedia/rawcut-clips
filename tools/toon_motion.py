"""Films that really move: people walk, turn, shove, jump and open doors in real 3D rooms, and the camera travels with them.

    python tools/toon_motion.py check   film.json
    python tools/toon_motion.py preview film.json --out dir     # rough moving video + sheet.png, about 3 minutes: WATCH IT
    python tools/toon_motion.py render  film.json               # the good frames, 6-8 s each, about 35 minutes for 17 s; continues if stopped
    python tools/toon_motion.py make    film.json --out dir     # in-between frames, voice, captions, music -> video + sidecar; about 10 minutes, continues if stopped

Same look, voices, captions and sidecars as tools/toon_film.py (use its `setup` and `endcard`). The film has "beats" with
only what is said ("say", or "line" + "who", "hold", "pause"; the music stays steady) and "scenes" with what happens. A scene is ONE take
without a cut, usually over 1-3 beats, so a 17-second story has 5-7 scenes, not 12 pictures.

{"kind": "blockstory", "format": "huss", "title", "theme", "premise", "mood", "topic_tag", "caption", "hook_text": [2 lines],
 "people": {"dad": {"shirt": "#ff4d43", "pants": "#33405f", "skin": "brown", "hair": "short"}, ...},
 "beats": [{"say": "In this town, everybody cuts in *line*."}, ...],
 "scenes": [{
   "from": 3,                                 the beat it starts on (or "8:whole": on a word)
   "rooms": ["living", "kitchen"],            places side by side, left to right, with a door between each two
   "doors": [{"color": "#e2503f", "open": "3+.2", "close": "3+1.5"}],
   "cast": [{"who": "gran", "at": [-3, 0], "face": 0, "mood": "angry", "size": 1,
             "acts": [{"at": "3", "do": "walk", "to": [9, 0], "by": "3:own"}, {"at": "3:own", "do": "push"}]}],
   "things": [{"name": "sign", "thing": {"parts": [...]} or {"model": "..."}, "at": [2, 1], "size": 3, "acts": [...]}],
   "cam": [{"at": 0, "look": "gran", "shot": "hero"}, {"at": "3:own", "look": ["gran", "bo"], "shot": "close"}],
   "fx": [{"fx": "confetti", "at": "9:front", "for": 1.5, "on": "ty"}],
   "time": "night", "timelapse": {"at": "8", "until": "8+2", "days": 3}}]}

When ("at", "by", "open", ...): "3" = when line 3 starts, "3:own" = when that word of line 3 is said ("3:in#2" for its second "in"), "+.4" / "-.2" after or
before it, "end" = the end of the scene, a plain number = seconds from the start of the scene.
Where: [x, y] or [x, y, height]. The first room's middle is x 0, the next room's 8.4, then 16.8; the door between them is at
4.2 and at y 0, so people go through it along y 0. y goes away from the camera (furniture starts at y 2-3), minus y comes
closer. A person is about 2.2 wide and 4 tall. One room is 8.4 wide; outdoors alone runs from about -20 to 20.
Acts: "do" walk, run, sneak (with "to", and "by" or its own speed; "arms": "push" holds a pose on the way), shoved (with "to":
pushed off balance), jump ("times", "high"), or a pose: stand cheer point shrug scared hips wave carry think sad push flail
flex sit squat slide lookup reach stomp. Two poses with "loop" swing back and forth ("do": ["squat", "flex"], "loop": 1.5).
Any act can also change "mood", "face" (degrees: 90 looks right, -90 left), "look" (turns only the head), "nod", "grow", and
"talk": seconds makes the mouth move. "to" with another "do" ("slide") moves without walking.
Moods: shock worry sad angry calm sleepy happy. "hold": {"parts" or "model", "size", "z": 1.45} puts a thing in front of someone's
chest (a sign with words: "z" .95, "arms": "carry", and "turn": 30 on the walk so it stays readable).
"wear": {"parts" or "model", "size", "z": 3.5} puts a thing on someone's head (a giant hat, a lamp); it moves with the head.
Camera: "shot" hero, close, wide, low, high (or "dist"), "look" a name, several names or [x, y, z]; it follows whoever it looks
at by itself and glides to the next key ("speed": "slow" / "fast", "cut": true jumps), "orbit" degrees a second, "side", "up".
"""
import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import toon_film as tf  # noqa: E402

ROOT, WORK, W, H, FPS = tf.ROOT, tf.WORK, tf.W, tf.H, tf.FPS
FRAMES = 30             # every second one is rendered (every one where things move fast); RIFE draws the ones between
DENSE = 95              # pixels a head or hand may travel between two rendered frames before the middle one is rendered too
SHUTTER = .5            # motion blur: the part of each frame's time the "shutter" is open, like a film camera
ROUGH = 6
MOVES = ("walk", "run", "sneak", "shoved", "jump")
POSES = ("stand", "cheer", "cheer2", "point", "shrug", "scared", "hips", "wave", "wave2", "carry", "think", "sad", "push", "flail", "flex", "sit",
         "squat", "slide", "lookup", "reach", "stomp")
CAMS = ("hero", "close", "wide", "low", "high")
TIMES = ("at", "by", "open", "close", "until")
STAMP = "m3"


def when(ref, words, beats, start, end):
    """A time in the film's own seconds."""
    if isinstance(ref, (int, float)) and not isinstance(ref, bool):
        return start + ref
    m = re.fullmatch(r"\s*(end|\d+)(?::((?:[^+\-]|-(?=[A-Za-z]))+?))?\s*([+-]\s*\d*\.?\d+)?\s*", str(ref))
    if not m:
        raise ValueError(f"can't read the time {ref!r}")
    off = float(m[3].replace(" ", "")) if m[3] else 0.
    if m[1] == "end":
        return end + off
    b = int(m[1]) - 1
    if not 0 <= b < len(beats):
        raise ValueError(f"there is no line {b + 1}")
    if not m[2]:
        return (0. if b == 0 else beats[b][0] - .08) + off
    said, _, nth = m[2].lower().strip().partition("#")
    hits = [w for w in words if w[3] == b and w[0].lower().strip(".,?!'\"") == said]
    if len(hits) > 1 and not nth:
        raise ValueError(f"line {b + 1} says {said!r} {len(hits)} times: write {b + 1}:{said}#1 or #2")
    w = hits[int(nth or 1) - 1] if 0 < int(nth or 1) <= len(hits) else None
    if w is None:
        raise ValueError(f"line {b + 1} never says {m[2]!r}")
    return w[1] - .04 + off


def scene_times(film, words, beats, end):
    a = [when(s["from"] if isinstance(s["from"], str) else str(s["from"]), words, beats, 0, end) for s in film["scenes"]]
    a[0] = 0.
    return [[x, y] for x, y in zip(a, a[1:] + [end])]


def jobs(film, words, beats, end):
    """Every scene with its times in seconds from its own start, ready for Blender."""
    out = []
    for s, (a, z) in zip(film["scenes"], scene_times(film, words, beats, end)):
        def fix(o):
            if isinstance(o, dict):
                return {k: round(when(v, words, beats, a, z) - a, 3) if k in TIMES and not isinstance(v, list) and not (k == "at" and isinstance(v, bool)) else fix(v)
                        for k, v in o.items()}
            return [fix(x) for x in o] if isinstance(o, list) else o
        j = fix({k: v for k, v in s.items() if k not in ("from", "fx", "sounds")})
        for p in j.get("cast", []):
            p["kid"] = film["people"][p["who"].split("#")[0]]
        j.setdefault("cast", [])
        j["end"] = round(z - a, 3)
        j["id"] = hashlib.sha1((json.dumps(j, sort_keys=True) + STAMP).encode()).hexdigest()[:12]
        j["seed"] = int(j["id"][:6], 16)
        out.append(j)
    return out


def walked(p, end):
    """Roughly where someone is, ten times a second, and which moves they make: for the checks only."""
    moves, cur = [], (list(p["at"]) + [0, 0])[:3]

    def at(t):
        q = cur
        for a, b, p0, p1 in moves:
            if t < a:
                break
            u = min(1., (t - a) / max(.05, b - a))
            q = [x + (y - x) * u for x, y in zip(p0, p1)]
        return q
    out = []
    for c in sorted(p.get("acts", []), key=lambda c: c["at"]):
        if "to" in c:
            a, to = at(c["at"]), (list(c["to"]) + [0, 0])[:3]
            d, sp = math.dist(a, to), {"walk": 4.2, "run": 8., "sneak": 2.2}.get(c.get("do"), 6.)
            b = c["by"] if c.get("by") else c["at"] + d / sp
            moves.append((c["at"], b, a, to))
            out.append((c.get("do"), d / max(.05, b - c["at"]), d, b - c["at"]))
    return [at(i / 10) for i in range(int(end * 10) + 1)], out


def choreography(js):
    """What usually goes wrong: too fast to follow, people walking through each other, a camera that swings too hard."""
    warns = []
    for n, j in enumerate(js):
        w, ways = f"scene {n + 1}", {}
        seen = {x for k in j["cam"] for x in ([k["look"]] if isinstance(k["look"], str) else k["look"]) if isinstance(x, str)}
        for p in j["cast"]:
            ways[p["who"]], ms = walked(p, j["end"])
            for d, sp, dist, sec in ms:
                top = {"walk": 6.5, "run": 9., "sneak": 3.5}.get(d, 9.)
                if sp > top and p["who"] in seen and dist > .6:
                    warns.append(f"{w}: {p['who']} goes {dist:.1f} in {sec:.2f} s ({sp:.0f} a second, {top:.0f} is the most that still reads as a {d or 'move'}); shorten the way or give it more time")
        names = list(ways)
        size = {p["who"]: float(p.get("size", 1)) for p in j["cast"]}
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                k = (size[a] + size[b]) / 2
                hit = [t / 10 for t, (p, q) in enumerate(zip(ways[a], ways[b])) if abs(p[0] - q[0]) < .95 * k and abs(p[1] - q[1]) < .5 * k and abs(p[2] - q[2]) < 2]
                if len(hit) > 2:
                    warns.append(f"{w}: {a} and {b} stand in the same spot around {hit[0]:.1f} s; pass at least 0.8 in front of or behind each other")
        rooms = len(j["rooms"])
        for a in names:
            for p, q in zip(ways[a], ways[a][1:]):
                for i in range(rooms - 1):
                    x = 4.2 + 8.4 * i
                    if min(p[0], q[0]) < x < max(p[0], q[0]) and abs((p[1] + q[1]) / 2) > .55:
                        warns.append(f"{w}: {a} walks through the wall at x {x:.1f}; go through the door, at y 0")
        for i, d in enumerate(j.get("doors", [])):
            x = 4.2 + 8.4 * i
            t = min((k / 10 for a in names for k, (p, q) in enumerate(zip(ways[a], ways[a][1:])) if min(p[0], q[0]) - .9 < x < max(p[0], q[0]) + .9), default=None)
            if t is not None and (d.get("open") is None or d["open"] > t - .05):
                warns.append(f"{w}: someone reaches the door at {t:.1f} s before it is open")
        ks = sorted(j["cam"], key=lambda k: k["at"])
        for a, b in zip(ks, ks[1:]):
            if b["at"] - a["at"] < .45 and not b.get("cut"):
                warns.append(f"{w}: two camera keys {b['at'] - a['at']:.2f} s apart; leave at least 0.5 s")
    return list(dict.fromkeys(warns))


def check(film):
    base = {**film, "beats": [{**b, "shots": [{"set": "street", "on": "floor", "hero": {"parts": [{"shape": "ball", "at": [0, 0, 0], "size": [1, 1, 1]}]}}]} for b in film.get("beats", [])]}
    errs, warns, words = tf.check(base)
    warns = [w for w in warns if "shots" not in w and "same" not in w and "two shots" not in w and "2 shots" not in w]
    errs = [e for e in errs if "same" not in e]
    people, scenes = film.get("people", {}), film.get("scenes", [])
    if not scenes:
        errs.append("scenes: missing")
        return errs, warns, words
    _, ws, beats, end = tf.quiet(film)
    try:
        times = scene_times(film, ws, beats, end)
    except ValueError as e:
        return errs + [str(e)], warns, words
    for i, (s, (a, z)) in enumerate(zip(scenes, times)):
        w = f"scene {i + 1}"
        if z - a < .5:
            errs.append(f"{w}: only {z - a:.1f} s long, or out of order")
        for r in s.get("rooms", []):
            if r not in tf.SETS:
                errs.append(f"{w}: no place called {r}")
        if not s.get("rooms"):
            errs.append(f"{w}: rooms is missing")
        if len(s.get("rooms", [])) > 1 and sum(r in ("street", "nature", "forest", "clouds", "space") for r in s["rooms"]) > 1:
            errs.append(f"{w}: only one of the rooms can be outdoors")
        names = [p.get("who") for p in s.get("cast", [])] + [t.get("name") for t in s.get("things", [])]
        if len(set(names)) != len(names):
            errs.append(f"{w}: two people or things share a name (use \"mia#2\" for a second one)")
        moving = False
        for p in s.get("cast", []):
            if p.get("who", "").split("#")[0] not in people:
                errs.append(f"{w}: {p.get('who')} isn't in people")
            if p.get("mood", "happy") not in tf.MOODS:
                errs.append(f"{w}: {p.get('who')} mood one of {', '.join(tf.MOODS)}")
        for p in s.get("cast", []) + s.get("things", []):
            for c in p.get("acts", []):
                d = c.get("do")
                for x in d if isinstance(d, list) else [d] if d else []:
                    if x not in MOVES + POSES:
                        errs.append(f"{w}: can't do {x!r}; {', '.join(MOVES + POSES)}")
                if d in ("walk", "run", "sneak", "shoved") and "to" not in c:
                    errs.append(f"{w}: {d} needs \"to\"")
                if c.get("mood") and c["mood"] not in tf.MOODS:
                    errs.append(f"{w}: mood {c['mood']}")
                moving |= "to" in c or bool(c.get("loop")) or d == "jump"
        if not moving:
            warns.append(f"{w}: nobody walks, jumps or moves; it will feel like a slide")
        if not s.get("cam"):
            errs.append(f"{w}: cam is missing")
        for c in s.get("cam", []):
            look = c.get("look")
            for x in [look] if isinstance(look, str) else look if isinstance(look, list) and look and isinstance(look[0], str) else []:
                if x not in names:
                    errs.append(f"{w}: the camera looks at {x}, who isn't there")
            if look is None:
                errs.append(f"{w}: a camera key needs \"look\"")
            if c.get("shot", "hero") not in CAMS:
                errs.append(f"{w}: shot one of {', '.join(CAMS)}")
        if s.get("cam") and s["cam"][0].get("at") not in (0, 0.):
            errs.append(f"{w}: the first camera key is at 0")
        for f in s.get("fx", []):
            if f.get("on") not in names:
                errs.append(f"{w}: fx on {f.get('on')}, who isn't there")
    try:
        jobs(film, ws, beats, end)
    except (ValueError, KeyError) as e:
        errs.append(str(e))
    if len(scenes) > max(8, round(end / 2.2)):
        warns.append(f"{len(scenes)} scenes in {end:.0f} s: join some with a door or a camera move")
    return errs, warns, words


def voiced(film):
    """The voice once, kept on disk, so the frames and the final edit always share the same timing."""
    key = hashlib.sha1(json.dumps([film.get("kind"), film.get("format"), film.get("voice"), film.get("cast"), film["title"],
                                   [{k: b.get(k) for k in ("say", "line", "who", "music", "hold", "pause")} for b in film["beats"]]], sort_keys=True).encode()).hexdigest()[:12]
    p = WORK / "toon" / f"voice-{key}.npz"
    if not p.exists():
        au, ws, beats, end = tf.voice(film)
        p.parent.mkdir(parents=True, exist_ok=True)
        np.savez(p, au=au, meta=json.dumps([ws, beats, end]))
    d = np.load(p)
    return (d["au"], *json.loads(str(d["meta"])))


def frames(js, rough=False, log=tf.say):
    out = WORK / "toon" / ("move-rough" if rough else "move")
    out.mkdir(parents=True, exist_ok=True)
    fps = ROUGH if rough else FRAMES
    step = 1 if rough else 2
    left = sum(not (out / j["id"] / f"{i:05d}.json").exists() for j in js for i in range(0, int(math.ceil(j["end"] * fps)) + 1 + step - 1, step))
    if not left and (rough or all((out / j["id"] / "dense.json").exists() for j in js)):
        return out
    if not tf.setup(log):
        sys.exit("no Blender: run `python tools/toon_film.py setup` (twice if needed); there is no fallback look (Dec 31, 2026)")
    job = out / f"job-{os.getpid()}.json"
    job.write_text(json.dumps({"out": str(out), "fps": fps, "step": step, "dense": 0 if rough else DENSE, "scenes": js, "quality": {"pct": 30, "samples": 3} if rough else {"pct": 67, "samples": 4}}), encoding="utf-8")
    log(f"rendering {left} frames ({'rough' if rough else 'good'})")
    p = subprocess.Popen([str(tf.blender_python()), str(ROOT / "tools" / "toon_motion_blender.py"), str(job)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    tail = []
    for line in p.stdout:
        if line.strip() and not line.startswith(("Fra:", "Saved", "Time:")):
            tail = (tail + [line.rstrip()])[-25:]
        if line.startswith("  scene"):
            log(line.rstrip())
    job.unlink(missing_ok=True)
    if p.wait() != 0 or "ALLDONE" not in "\n".join(tail):
        sys.exit("Blender stopped:\n" + "\n".join(tail))
    return out


class Rife:
    """Draws the picture halfway between two others (RIFE 4.25, assets/models; data only, runs on the processor)."""
    W, H = 768, 1344

    def __init__(self):
        import onnxruntime as ort
        self.s = ort.InferenceSession(str(ROOT / "assets" / "models" / "rife-4.25.onnx"), providers=["CPUExecutionProvider"])
        x, y = np.meshgrid(np.linspace(-1, 1, self.W, dtype=np.float32), np.linspace(-1, 1, self.H, dtype=np.float32))
        self.g = np.stack([x, y])[None]

    def __call__(self, a, b):
        h, w = a.shape[:2]
        p = [np.pad(x, ((0, self.H - h), (0, self.W - w), (0, 0)), mode="edge").transpose(2, 0, 1)[None].astype(np.float32) / 255 for x in (a, b)]
        o = self.s.run(None, {"a": p[0], "b": p[1], "t": np.float32([.5]), "g": self.g})[0][0]
        return np.clip(o.transpose(1, 2, 0)[:h, :w] * 255 + .5, 0, 255).astype(np.uint8)


def flow_of(a, b):
    """How far every point moves from picture a to picture b."""
    import cv2
    g = [cv2.cvtColor(cv2.resize(p, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY) for p in (a, b)]
    f = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM).calc(g[0], g[1], None)
    return cv2.resize(f, (a.shape[1], a.shape[0])) * 2


def shutter(p, f):
    """Motion blur along the flow `f`: things smear in the direction they move, also over what is behind them."""
    import cv2
    f = f * SHUTTER / 2
    m = np.hypot(f[..., 0], f[..., 1])
    if np.percentile(m, 99.5) < 1.2:
        return p
    h, w = m.shape
    T = 20                                      # the strongest movement in each tile and its neighbours
    th, tw = -(-h // T), -(-w // T)
    pm = np.pad(m, ((0, th * T - h), (0, tw * T - w)))
    pf = np.pad(f, ((0, th * T - h), (0, tw * T - w), (0, 0)))
    b = pm.reshape(th, T, tw, T).transpose(0, 2, 1, 3).reshape(th, tw, -1)
    k = b.argmax(2)
    bf = pf.reshape(th, T, tw, T, 2).transpose(0, 2, 1, 3, 4).reshape(th, tw, -1, 2)
    top = np.take_along_axis(bf, k[..., None, None], 2)[:, :, 0]
    tm = b.max(2)
    best, bm = top.copy(), tm.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            sm = np.roll(np.pad(tm, 1), (dy, dx), (0, 1))[1:-1, 1:-1]
            sf = np.roll(np.pad(top, ((1, 1), (1, 1), (0, 0))), (dy, dx), (0, 1))[1:-1, 1:-1]
            up = sm > bm
            bm[up], best[up] = sm[up], sf[up]
    d = cv2.resize(best.astype(np.float32), (tw * T, th * T), interpolation=cv2.INTER_LINEAR)[:h, :w]
    dm = np.hypot(d[..., 0], d[..., 1]) + 1e-3
    gy, gx = np.mgrid[0:h, 0:w].astype(np.float32)
    acc, tot = p.astype(np.float32) * .6, np.full((h, w), .6, np.float32)
    n = 5
    for i in range(-n, n + 1):
        if not i:
            continue
        u = (i - (.5 if i > 0 else -.5)) / n
        x, y = gx + d[..., 0] * u, gy + d[..., 1] * u
        sm = cv2.remap(m.astype(np.float32), x, y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        reach = dm * abs(u)
        wt = np.clip(np.maximum(sm, m) - reach + 1, 0, 1).astype(np.float32)
        acc += cv2.remap(p, x, y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32) * wt[..., None]
        tot += wt
    return np.clip(acc / tot[..., None], 0, 255).astype(np.uint8)


class Moving(tf.Edit):
    """Lays captions, headline and effects over the moving pictures."""

    def __init__(self, film, js, folder, words, beats, end, fps):
        flat = {**film, "beats": [{**b, "shots": []} for b in film["beats"]]}
        self.film, self.dir, self.words, self.beats, self.end = flat, Path(folder), words, beats, end
        self.js, self.fps = js, fps
        self.times = scene_times(film, words, beats, end)
        self.shots = [(None, {"move": "none", "fx": []}, 0) for _ in js]
        self.chunks = self._chunks()
        self.hook_end = 1e9 if film.get("kind") == "blockstory" else (beats[1][0] - .08 if len(beats) > 1 else end)
        yy, xx = np.mgrid[0:H, 0:W]
        self.vig = (1 - .2 * np.clip(np.hypot((xx - 540) / 760, (yy - 960) / 1250) - .45, 0, 1) ** 1.4)[..., None].astype(np.float32)
        import random
        r = random.Random(4)
        self.rnd = [(r.uniform(-1, 1), r.uniform(-1, 1), r.randrange(6), r.uniform(.75, 1.2), r.uniform(0, 6)) for _ in range(90)]
        self._img, self._pic, self._mid, self._rife = {}, {}, None, None
        self.fxs = [[{**f, "a": when(f.get("at", 0), words, beats, a, z), "z": when(f.get("at", 0), words, beats, a, z) + float(f.get("for", 9))} for f in s.get("fx", [])]
                    for s, (a, z) in zip(film["scenes"], self.times)]
        self.hits = self._hits()

    def _hits(self):
        out = []
        for s, j, (a, z) in zip(self.film["scenes"], self.js, self.times):
            for d in j.get("doors", []):
                if d.get("open") is not None:
                    out += [("mechanical-lock-light", a + d["open"], .5), ("whoosh-medium-soft", a + d["open"] + .1, .3), ("impact-light-firm", a + d["open"] + .34, .4)]
                if d.get("close") is not None:
                    out.append(("impact-medium-firm", a + d["close"] + .24, .45))
            seen = [k["look"] for k in j["cam"] if isinstance(k["look"], str)] + [x for k in j["cam"] if isinstance(k["look"], list) and isinstance(k["look"][0], str) for x in k["look"]]
            for p in j["cast"]:
                pos = p["at"][:2]
                for c in sorted(p.get("acts", []), key=lambda c: c["at"]):
                    t0, d = a + c["at"], c.get("do")
                    if d in ("walk", "run") and p["who"] in seen:
                        dist = math.dist(pos, c["to"][:2])
                        dur = (c["by"] - c["at"]) if c.get("by") else dist / (4.2 if d == "walk" else 8.)
                        k = max(1, int(dist / (.95 if d == "walk" else 1.35)))
                        out += [("click-tap-medium", t0 + dur * (i + .5) / k, .16, (-.15, .15)[i % 2]) for i in range(min(k, 16)) if t0 + dur * (i + .5) / k < z]
                    elif d == "shoved":
                        out += [("impact-light-hard", t0, .5), ("swish-medium", t0 + .03, .35)]
                    elif d == "jump":
                        out += [("move-bounce", t0 + i * float(c.get("time", .42)), .28) for i in range(min(3, int(c.get("times", 1))))]
                    if "to" in c:
                        pos = c["to"][:2]
            for f in s.get("fx", []):
                sid = {"confetti": "celebration-popper", "sparkles": "shimmer-short-bright", "hearts": "shimmer-short-bright", "snow": "shimmer-medium-soft"}.get(f["fx"].partition(":")[0])
                if sid:
                    out.append((sid, when(f.get("at", 0), self.words, self.beats, a, z), .4))
            for x in s.get("sounds", []):
                out.append((x["id"], when(x["at"], self.words, self.beats, a, z), float(x.get("gain", .5)), float(x.get("pan", 0))))
        return out

    def pic(self, n, i):
        import cv2
        last = int(math.ceil(self.js[n]["end"] * self.fps))
        i = max(0, min(last + (last % 2 if self.fps == FPS else 0), i))
        if (n, i) not in self._pic:
            p = self.dir / self.js[n]["id"] / f"{i:05d}"
            a = cv2.imread(str(p) + ".jpg")
            if a is None:
                raise SystemExit(f"frame {p} is missing; run render again")
            while len(self._pic) > 6:
                self._pic.pop(next(iter(self._pic)))
            self._pic[n, i] = (a[:, :, ::-1].copy(), json.loads(p.with_suffix(".json").read_text()))
        return self._pic[n, i]

    def between(self, n, x):
        """The picture at frame number x, also between two real ones: both are pushed along the movement and mixed."""
        import cv2
        i = int(x)
        u = x - i
        if u < .12 or u > .88:
            return self.pic(n, round(x))
        (a, ba), (b, bb) = self.pic(n, i), self.pic(n, i + 1)
        if self._mid is None or self._mid[0] != (n, i):
            small = [cv2.cvtColor(cv2.resize(p, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY) for p in (a, b)]
            dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
            hh, ww = a.shape[:2]
            fl = [cv2.resize(dis.calc(p, q, None), (ww, hh)) * 2 for p, q in (small, small[::-1])]
            self._mid = ((n, i), fl)
        f0, f1 = self._mid[1]
        hh, ww = a.shape[:2]
        gy, gx = np.mgrid[0:hh, 0:ww].astype(np.float32)
        A = cv2.remap(a, gx + f1[..., 0] * u, gy + f1[..., 1] * u, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        B = cv2.remap(b, gx + f0[..., 0] * (1 - u), gy + f0[..., 1] * (1 - u), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        out = cv2.addWeighted(A, 1 - u, B, u, 0)
        return out, {k: [p + (q - p) * u for p, q in zip(v, bb.get(k, v))] for k, v in ba.items()}

    def full(self, n, i):
        """Picture i of 30 a second: a rendered one, or the one RIFE draws between its neighbours (kept on disk)."""
        import cv2
        last = int(math.ceil(self.js[n]["end"] * self.fps))
        i = max(0, min(last + last % 2, i))
        d = self.dir / self.js[n]["id"]
        if (n, i) in self._pic or (d / f"{i:05d}.json").exists():
            return self.pic(n, i)
        (a, ba), (b, bb) = self.pic(n, i - 1), self.pic(n, i + 1)
        f = d / f"m{i:05d}.jpg"
        p = cv2.imread(str(f)) if f.exists() else None
        if p is not None:
            p = p[:, :, ::-1].copy()
        else:
            self._rife = self._rife or Rife()
            p = self._rife(a, b)
            cv2.imwrite(str(d / "part.jpg"), p[:, :, ::-1], [cv2.IMWRITE_JPEG_QUALITY, 96])
            os.replace(d / "part.jpg", f)
        self._pic[n, i] = (p, {k: [(x + y) / 2 for x, y in zip(v, bb.get(k, v))] for k, v in ba.items()})
        return self._pic[n, i]

    def frame(self, t):
        import cv2
        n = next((k for k, x in enumerate(self.times) if x[0] <= t < x[1]), len(self.times) - 1)
        a, z = self.times[n]
        if self.fps == FPS:
            i = round(t * FPS) - math.ceil(a * FPS - 1e-6)
            p, box = self.full(n, i)
            end = i + 1 >= (z - a) * FPS
            q = self.full(n, i - 1 if end else i + 1)[0]
            p = shutter(p, flow_of(p, q))
        else:
            p, box = self.between(n, (t - a) * self.fps)
        f = cv2.resize(p, (W, H), interpolation=cv2.INTER_LANCZOS4).astype(np.float32)
        f += .35 * (f - cv2.GaussianBlur(f, (0, 0), 1.6))          # gives back the crispness lost in enlarging
        C = tf.mat(0, 0, 1)
        for e in self.fxs[n]:
            if e["a"] <= t < min(z, e["z"]):
                b = box[e["on"]]
                self.fx(f, C, e["fx"], t, t - e["a"], b, tf.clamp((t - e["a"]) / max(.1, min(z, e["z"]) - e["a"])))
        f = np.clip(f, 0, 255) * self.vig
        for s in self.film["scenes"][n].get("badges", []):
            t0 = when(s["at"], self.words, self.beats, a, z)
            if t0 < t < t0 + float(s.get("for", 9)):
                im = tf.badge(s["text"], tf.BADGES[s.get("color", "orange")])
                tf.stamp(f, im, 515, 400, tf.back((t - t0) / .27) * min(1., 830 / im.shape[1]), .02)
        if t < self.hook_end:
            self.hook(f, t)
        self.captions(f, t, 1385)
        return np.clip(f, 0, 255).astype(np.uint8)


def ok_or_exit(film):
    errs, warns, words = check(film)
    if errs:
        sys.exit("film has errors:\n" + "\n".join(errs))
    return warns, words


def cmd_check(a):
    film = tf.load(a.film)
    errs, warns, words = check(film)
    if not errs:                    # the real voice (about a minute the first time), so the times are the real ones
        _, ws, beats, end = voiced(film)
        warns += choreography(jobs(film, ws, beats, end))
    print(json.dumps({"ok": not errs, "errors": errs, "warnings": warns, "words": words}, indent=1, ensure_ascii=False))
    sys.exit(1 if errs else 0)


def cmd_preview(a):
    from PIL import Image
    film = tf.load(a.film)
    warns, _ = ok_or_exit(film)
    au, ws, beats, end = voiced(film)
    js = jobs(film, ws, beats, end)
    warns += choreography(js)
    ed = Moving(film, js, frames(js, True), ws, beats, end, ROUGH)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    from scipy.io import wavfile
    import block_story as bs
    wavfile.write(out / "v.wav", bs.SR, au.astype(np.float32))
    p = subprocess.Popen([tf.ffmpeg(), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "12", "-i", "-", "-i", str(out / "v.wav"),
                          "-vf", "scale=540:-2", "-c:v", "libx264", "-crf", "24", "-pix_fmt", "yuv420p", "-c:a", "aac", str(out / "preview.mp4")], stdin=subprocess.PIPE)
    ims = []
    for k in range(int(end * 12)):
        f = ed.frame(k / 12)
        p.stdin.write(f.tobytes())
        if k % 6 == 3:
            ims.append(Image.fromarray(f).resize((216, 384), Image.LANCZOS))
    p.stdin.close()
    p.wait()
    (out / "v.wav").unlink()
    cols = 9
    sheet = Image.new("RGB", (cols * 220, -(-len(ims) // cols) * 388))
    for i, im in enumerate(ims):
        sheet.paste(im, ((i % cols) * 220, (i // cols) * 388))
    sheet.save(out / "sheet.png")
    print(json.dumps({"video": str(out / "preview.mp4"), "sheet": str(out / "sheet.png"), "seconds": round(end, 1),
                      "frames_to_render": sum(int(math.ceil(j["end"] * FRAMES / 2)) + 1 for j in js), "warnings": warns}, indent=1, ensure_ascii=False))


def cmd_render(a):
    film = tf.load(a.film)
    ok_or_exit(film)
    t0 = time.time()
    _, ws, beats, end = voiced(film)
    folder = frames(jobs(film, ws, beats, end))
    print(json.dumps({"pictures": str(folder), "minutes": round((time.time() - t0) / 60, 1)}))


def cmd_make(a):
    import block_story as bs
    t0 = time.time()
    film = tf.load(a.film)
    warns, words = ok_or_exit(film)
    au, ws, beats, end = voiced(film)
    js = jobs(film, ws, beats, end)
    ed = Moving(film, js, frames(js), ws, beats, end, FRAMES)
    tag = bs.slug(film["title"])
    wav = WORK / "toon" / f"{tag}.wav"
    tf.stereo(film, ed, au, end, wav)
    tmp = WORK / "toon" / f"{tag}.mp4"
    tf.encode((ed.frame(k / FPS) for k in range(int(end * FPS))), wav, tmp)
    side = tf.sidecar(film, a.film, end, words, len(js), sorted({r for s in film["scenes"] for r in s["rooms"]}), round((time.time() - t0) / 60, 1))
    side["motion"] = True
    out = tf.deliver(film, tmp, side, a.out)
    print(json.dumps({"video": str(out), "duration": round(end, 1), "words": words, "warnings": warns, "minutes": side["render_minutes"]}, indent=1))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    for name, fn in (("check", cmd_check), ("preview", cmd_preview), ("render", cmd_render), ("make", cmd_make)):
        q = s.add_parser(name)
        q.add_argument("film")
        if name in ("preview", "make"):
            q.add_argument("--out", required=True)
        q.set_defaults(fn=fn)
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
