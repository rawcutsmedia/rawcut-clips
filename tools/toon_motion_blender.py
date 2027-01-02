"""Blender side of tools/toon_motion.py: scenes that really move (runs in Blender's own Python; never call it directly).

    <blender python> tools/toon_motion_blender.py <job.json>

A job is {"out", "quality": {"pct", "samples"}, "fps", "step", "scenes": [...]}, with every time in seconds from the start of
its scene. For each scene this builds one world (one place, or several rooms side by side with doors between them), works
out where everybody is at every moment, and renders frame after frame with a moving camera:
  <id>/<00012>.jpg      the picture at 12 / fps seconds
  <id>/<00012>.json     where each person is on screen, for the effects drawn on top
Frames that exist are skipped, so a stopped run just continues.
"""
import json
import logging
import math
import random
import sys
import time
from pathlib import Path

logging.disable(logging.CRITICAL)
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy  # noqa: E402
import bmesh  # noqa: E402  (only there once bpy is loaded)
import toon_blender as tb  # noqa: E402
from mathutils import Vector  # noqa: E402

HZ = 60
ROOM = 8.4                      # from the middle of one room to the middle of the next
OUTSIDE = ("street", "nature", "forest", "clouds", "space")
#        arms left, right (forward, out)      lean tilt  extra
P = {"stand": ((0, 7), (0, 7), 0, 0), "cheer": ((0, 158), (0, 158), 0, 0), "cheer2": ((0, 130), (0, 130), 0, 0),
     "point": ((0, 7), (-86, 4), 0, 0), "shrug": ((-42, 48), (-42, 48), 0, 8), "scared": ((-138, 16), (-138, 16), -5, 0),
     "hips": ((26, 40), (26, 40), 0, 0), "wave": ((0, 7), (0, 146), 0, 6), "wave2": ((0, 7), (0, 172), 0, -3),
     "carry": ((-78, 3), (-78, 3), 0, 0), "think": ((0, 7), (-126, -14), 0, 9), "sad": ((8, 3), (8, 3), 12, 0),
     "push": ((-92, 2), (-92, 2), 12, 0), "flail": ((-60, 95), (40, 120), -8, 0), "flex": ((0, 100), (0, 100), -4, 0),
     "sit": ((-28, 6), (-28, 6), 0, 0), "squat": ((-90, 4), (-90, 4), 9, 0), "slide": ((-20, 150), (-20, 150), -10, 0),
     "lookup": ((0, 7), (0, 7), -7, 0), "reach": ((0, 7), (-120, 6), 4, 0), "stomp": ((30, 25), (30, 25), 6, 0)}
KEYS = ("lf", "ls", "rf", "rs", "lean", "tilt", "drop", "legs", "yaw", "nod", "look")


def smooth(x):
    x = min(1., max(0., x))
    return x * x * (3 - 2 * x)


def soften(rows, sigma, cuts=()):
    """Even out a path (a list of number tuples, HZ a second) with a bell-shaped average, never across a cut."""
    n, w = len(rows), max(1, int(sigma * HZ * 2.5))
    k = [math.exp(-.5 * (i / (sigma * HZ)) ** 2) for i in range(w + 1)]
    part, p = [], 0
    for i in range(n):
        p += i in cuts
        part.append(p)
    out = []
    for i in range(n):
        tot, acc = 0., [0.] * len(rows[0])
        for j in range(-w, w + 1):
            q = min(n - 1, max(0, i + j))
            if part[q] != part[i]:
                q = i
            m = k[abs(j)]
            tot += m
            for c, v in enumerate(rows[q]):
                acc[c] += v * m
        out.append(tuple(a / tot for a in acc))
    return out


class Track:
    """One person (or thing) from start to end, worked out 60 times a second."""

    def __init__(self, spec, end, seed):
        self.spec, r = spec, random.Random(seed)
        n = int(end * HZ) + 3
        acts = sorted(spec.get("acts", []), key=lambda a: a["at"])
        x, y, z = (list(spec["at"]) + [0, 0, 0])[:3]
        moves, cur = [], (x, y, z)
        for i, a in enumerate(acts):
            if "to" not in a:
                continue
            to = tuple((list(a["to"]) + [0, 0, 0])[:3]) if len(a["to"]) > 2 else (*a["to"], 0.)
            now = self.where(moves, a["at"], cur)
            dist = math.dist(now, to)
            t1 = a["by"] if a.get("by") else a["at"] + dist / {"walk": 4.2, "run": 8., "sneak": 2.2}.get(a.get("do"), 6.)
            moves.append((a["at"], max(a["at"] + .05, t1), now, to, a.get("do", "walk"), a))
        self.moves, self.start = moves, cur
        self.pos, self.vals, self.extra, self.mood, self.blink, self.talk = [], [], [], [], [], []
        v = {k: 0. for k in KEYS}
        first = True
        dv = dict(v)
        phase, amp = r.uniform(0, 6), 0.
        ph = r.uniform(0, 6)
        nextb = r.uniform(.6, 2.2)
        px = self.where(moves, 0, cur)
        for k in range(n):
            t = k / HZ
            p = self.where(moves, t, cur)
            vx, vy = (p[0] - px[0]) * HZ, (p[1] - px[1]) * HZ
            sp = math.hypot(vx, vy)
            px = p
            mv = next((m for m in moves if m[0] <= t < m[1]), None)
            feet = mv is not None and mv[4] in ("walk", "run", "sneak")
            pose, since, loop, gaze = ["stand"], 0., 0., 0.
            face, mood, jump, nod, talk, grow = float(spec.get("face", 0)), spec.get("mood", "happy"), None, 0., False, 1.
            armed = False
            for a in acts:
                if a["at"] > t:
                    break
                d = a.get("do")
                if d == "jump":
                    jump = a
                elif d:
                    if d in ("walk", "run", "sneak"):
                        pose, armed = ["stand"], False
                        if a.get("arms"):
                            pose, armed = [a["arms"]], True
                    else:
                        pose = d if isinstance(d, list) else [d]
                        armed = pose != ["stand"]
                    since, loop = a["at"], float(a.get("loop", 0))
                face, mood = float(a.get("face", face)), a.get("mood", mood)
                gaze, nod = float(a.get("look", gaze)), float(a.get("nod", nod))
                if a.get("talk"):
                    talk = t < a["at"] + a["talk"]
                if a.get("grow"):
                    grow = min(1., (t - a["at"]) / .22)
                    grow = 1 + 2.9 * (grow - 1) ** 3 + 1.9 * (grow - 1) ** 2 if grow < 1 else 1.
            q = [P.get(x, P["stand"]) for x in pose]
            if len(q) > 1 and loop:         # two poses: swing between them, `loop` times a second
                w = .5 - .5 * math.cos((t - since) * loop * 2 * math.pi)
                a0, a1 = q[0], q[1]
                names = pose
                mix = lambda i, j: a0[i][j] + (a1[i][j] - a0[i][j]) * w
                g = {"lf": mix(0, 0), "ls": mix(0, 1), "rf": mix(1, 0), "rs": mix(1, 1), "lean": a0[2] + (a1[2] - a0[2]) * w, "tilt": a0[3] + (a1[3] - a0[3]) * w}
                g["drop"] = sum((.5 if nm == "squat" else 0) * (1 - w if i == 0 else w) for i, nm in enumerate(names[:2]))
                g["legs"] = 0.
            else:
                nm = pose[min(len(pose) - 1, int((t - since) / .4))]
                (a, b), (c, d), e, f = P.get(nm, P["stand"])
                g = {"lf": a, "ls": b, "rf": c, "rs": d, "lean": e, "tilt": f, "drop": .5 if nm == "squat" else 0.,
                     "legs": 1. if nm in ("sit", "slide") else 0.}
            if mv and mv[4] == "shoved":
                (a, b), (c, d), e, f = P["flail"]
                g.update(lf=a, ls=b, rf=c, rs=d, lean=e, tilt=22 * (1 if vx > 0 else -1))
            if feet and sp > .3:
                want = math.degrees(math.atan2(vx, -vy))
                cap = float(mv[5].get("turn", 58))
                g["yaw"] = max(-cap, min(cap, want)) if abs(want) < 150 or cap < 90 else want
                g["look"] = -.35 * g["yaw"]
            else:
                g["yaw"], g["look"] = face, gaze
            g["nod"] = nod
            snap = {"yaw": 13., "look": 12., "nod": 12.}
            for key in KEYS:                # springs: quick, with a little overshoot
                if first:
                    v[key] = g[key]
                    continue
                w0, zt = snap.get(key, 19.), 1. if key in snap else .62
                acc = w0 * w0 * (g[key] - v[key]) - 2 * zt * w0 * dv[key]
                dv[key] += acc / HZ
                v[key] += dv[key] / HZ
            first = False
            amp += ((min(1., sp / 4) if feet else 0.) - amp) * .2
            stride = .95 if not mv or mv[4] != "run" else 1.35
            phase += sp / stride * math.pi / HZ if feet else 0.
            hop, sq = 0., 0.
            if jump:
                per, m = float(jump.get("time", .42)), int(jump.get("times", 1))
                u = (t - jump["at"]) / per
                if 0 <= u < m:
                    hop = float(jump.get("high", .8)) * 4 * (u % 1) * (1 - u % 1)
                    sq = .10 * math.cos((u % 1) * 2 * math.pi) * -1
                elif m <= u < m + .5:
                    sq = -.10 * math.exp(-(u - m) * 9) * math.cos((u - m) * 18)
            run = 1.25 if mv and mv[4] == "run" else 1.
            x = dict(v)
            x.update(swing=34 * run * amp * math.sin(phase), bob=.10 * run * amp * abs(math.cos(phase)), hop=hop, squash=sq + .012 * math.sin(t * 2.9 + ph),
                     arms=0. if armed else amp * run, sway=1.4 * math.sin(t * 1.7 + ph), walklean=8 * run * amp, grow=max(.02, grow))
            self.pos.append(p)
            self.vals.append(x)
            self.mood.append(mood)
            self.talk.append(talk)
            if t > nextb + .13:
                nextb = t + r.uniform(1.3, 3.1)
            self.blink.append(t > nextb)
        self.pos = soften(self.pos, .045)       # nobody starts or stops dead

    @staticmethod
    def where(moves, t, start):
        p = start
        for a, b, p0, p1, kind, _ in moves:
            if t < a:
                break
            u = min(1., (t - a) / (b - a))
            u = u + .12 * math.sin(2 * math.pi * u) / (2 * math.pi) * -1 if kind != "shoved" else 1 - (1 - u) ** 3
            p = tuple(x + (y - x) * u for x, y in zip(p0, p1))
        return p


# ----------------------------------------------------------------------------- the world

def cut(o, co, no):
    """Slice away the part of a mesh on the side `no` points to (world space)."""
    if o.data.users > 1:
        o.data = o.data.copy()
    inv = o.matrix_world.inverted()
    n = (o.matrix_world.to_3x3().transposed() @ Vector(no)).normalized()
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=inv @ Vector(co), plane_no=n, clear_outer=True)
    bm.to_mesh(o.data)
    bm.free()


def clip(objs, x, side):
    """Keep only what is left (side=1) or right (side=-1) of the wall at x; things far behind the rooms may stay."""
    for o in objs:
        if o.type != "MESH":
            continue
        q = [o.matrix_world @ Vector(c) for c in o.bound_box]
        lo, hi = min(c.x for c in q), max(c.x for c in q)
        y0, y1 = min(c.y for c in q), max(c.y for c in q)
        if y0 > 5.6 or (hi <= x if side > 0 else lo >= x):
            continue
        if y1 > 9:                          # ground that also runs on behind the neighbour: keep that part
            far = o.copy()
            far.data = o.data.copy()
            bpy.context.scene.collection.objects.link(far)
            far.parent, far.matrix_world = None, o.matrix_world.copy()
            bpy.context.view_layer.update()
            cut(far, (0, 5.6, 0), (0, -1, 0))
            cut(far, (x, 0, 0), (-side, 0, 0))
        cut(o, (x, 0, 0), (side, 0, 0))
        if not o.data.polygons:
            bpy.data.objects.remove(o)


def scenery(name, r):
    """More of the outdoors to the left and right, so a travelling camera always has something passing by."""
    if name == "nature":
        for i in range(-5, 6):
            x = i * 5.2 + r.uniform(-1, 1)
            if abs(x) > 6:
                tb.tree(x, r.uniform(2.6, 5), r.uniform(1.1, 1.6), r.choice(("#3fae4a", "#58bd4e", "#2f9f55")))
        for i in range(-22, 23):
            x = i * 1.15
            tb.prim("rbox", (x, 1.9, .55), (.24, .14, 1.1), "#ffffff", rough=.5, bevel=.03)
        for z in (.38, .8):
            tb.prim("rbox", (0, 1.98, z), (51, .1, .16), "#f4f1ea", rough=.5, bevel=.02)
    elif name == "forest":
        for i in range(-6, 7):
            x = i * 4.1 + r.uniform(-1, 1)
            if abs(x) > 5:
                tb.pine(x, r.uniform(1.5, 5), r.uniform(1.2, 1.8), r.choice(("#2f9f55", "#3fae5a", "#268a56")))
    elif name == "street":
        for x in (-14.6, -8.6, 9.1, 15):
            tb.put("streetlight", (x, .36, .02), 0, 3.7)
        for x in (-11.5, -5.8, 6.4, 12):
            tb.put("bush", (x, .9, 0), 0, 4.1)


def world(sc, r):
    """Every room of the scene, side by side; the line people stand on is y = 0, z = 0. Returns the door hinges."""
    rooms = sc["rooms"]
    tb.NIGHT = sc.get("time") == "night"
    for i, name in enumerate(rooms):
        before = set(bpy.data.objects)
        kw = {"doors": sc["doors_back"]} if name == "hallway" and sc.get("doors_back") else {}
        if name == "studio" and sc.get("colour"):
            kw["colour"] = sc["colour"]
        at = tb.SETS[name]("floor", r, **kw)
        if name in ("nature", "forest", "street"):
            scenery(name, r)
        if tb.NIGHT and name in OUTSIDE[:4]:
            tb.night_sky(r, 39.4 if name == "street" else 44.4)
        new = [o for o in bpy.data.objects if o not in before]
        for o in new:
            if o.parent is None and o.name.startswith("rug"):
                o.location.z -= .17
        off = Vector((i * ROOM - at[0], -at[1], 0. if name in ("living", "bedroom") else -at[2]))
        for o in new:
            if o.parent is None and o.type != "LIGHT":
                o.location = Vector(o.location) + off
            elif o.type == "LIGHT" and o.data.type == "SUN" and i:
                bpy.data.objects.remove(o)
            elif o.type == "LIGHT" and o.parent is None:
                o.location = Vector(o.location) + off
        bpy.context.view_layer.update()
        new = [o for o in bpy.data.objects if o not in before]
        if i > 0:
            clip(new, i * ROOM - ROOM / 2, -1)
            new = [o for o in bpy.data.objects if o not in before]
        if i < len(rooms) - 1:
            clip(new, i * ROOM + ROOM / 2, 1)
    tb.NIGHT = False
    hinges = []
    for i in range(len(rooms) - 1):
        d = (sc.get("doors") or [{}] * 9)[i]
        x, wall, col = i * ROOM + ROOM / 2, d.get("wall", "#fff3df"), d.get("color", "#e2503f")
        for y0, y1, z0, z1 in ((-2.3, -1.3, 0, 24), (1.3, 5.6, 0, 24), (-1.3, 1.3, 5.1, 24)):
            tb.prim("box", (x, (y0 + y1) / 2, (z0 + z1) / 2), (.26, y1 - y0, z1 - z0), wall, rough=.8)
        for y in (-1.36, 1.36):
            tb.prim("rbox", (x, y, 2.6), (.5, .2, 5.2), "#ffffff", rough=.4, bevel=.04)
        tb.prim("rbox", (x, 0, 5.2), (.5, 2.92, .22), "#ffffff", rough=.4, bevel=.04)
        e = bpy.data.objects.new("hinge", None)
        tb.S.collection.objects.link(e)
        e.location = (x, 1.24, 0)
        for o in (tb.prim("rbox", (0, -1.22, 2.52), (.2, 2.42, 5.0), col, rough=.3, bevel=.05),
                  tb.prim("rbox", (0, -1.22, 1.35), (.28, 1.6, 1.5), col, rough=.25, bevel=.04), tb.prim("rbox", (0, -1.22, 3.6), (.28, 1.6, 1.7), col, rough=.25, bevel=.04),
                  tb.prim("ball", (-.24, -2.15, 2.3), (.26, .26, .26), "#ffe08a", rough=.12), tb.prim("ball", (.24, -2.15, 2.3), (.26, .26, .26), "#ffe08a", rough=.12)):
            o.parent = e
        hinges.append((e, d))
    return hinges


class Person:
    def __init__(self, spec, end, seed):
        self.spec, self.track = spec, Track(spec, end, seed)
        self.size = float(spec.get("size", 1.))
        k = {**spec["kid"], "pose": "stand"}
        self.objs = tb.build({"kid": k}, (0, 0, 0), 3.0 * self.size)
        self.rig = tb.RIG[self.objs[0]["face_on"]]
        self.z0 = self.rig["root"].location.z
        self.k = self.rig["root"].scale.x
        self.faces = {}
        for m in dict.fromkeys(self.track.mood):
            for b in (False, True):
                f = tb.face(self.objs, m, 0, .45, 1., b)
                bpy.context.view_layer.update()
                for o in f:
                    w = o.matrix_world.copy()
                    o.parent = self.rig["head"]
                    o.matrix_parent_inverse = self.rig["head"].matrix_world.inverted()
                    o.matrix_world = w
                self.faces[m, b] = f
        self.mouth = {m: next((o for o in f[::-1] if o.type == "MESH" and m in ("happy", "shock")), None) for (m, b), f in self.faces.items() if not b}
        self.held = []
        if spec.get("hold"):
            h = spec["hold"]
            self.held = tb.build(h, (0, -1.25 * self.size, float(h.get("z", 1.45)) * self.size), float(h.get("size", 1.2)))
            root = self.held[0]
            while root.parent:
                root = root.parent
            w = root.matrix_world.copy()
            root.parent = self.rig["top"]
            root.matrix_parent_inverse = self.rig["top"].matrix_world.inverted()
            root.matrix_world = w
        if spec.get("wear"):                # on top of the head, and it nods and turns with it
            h = spec["wear"]
            on = tb.build(h, (0, float(h.get("y", 0)) * self.size, float(h.get("z", 3.5)) * self.size), float(h.get("size", 2)))
            root = on[0]
            while root.parent:
                root = root.parent
            w = root.matrix_world.copy()
            root.parent = self.rig["head"]
            root.matrix_parent_inverse = self.rig["head"].matrix_world.inverted()
            root.matrix_world = w
            self.held = self.held + on
        self.all = self.objs + self.held

    def pose(self, t):
        i = min(int(t * HZ), len(self.track.pos) - 1)
        v, p, g, k = self.track.vals[i], self.track.pos[i], self.rig, self.k
        r = math.radians
        root = g["root"]
        kg = k * v["grow"]
        root.scale = (kg * (1 - v["squash"] * .6), kg * (1 - v["squash"] * .6), kg * (1 + v["squash"]))
        root.location = (p[0], p[1], p[2] + self.z0 + (v["bob"] + v["hop"] - .62 * v["legs"]) * k)
        root.rotation_euler = (0, r(v["sway"] * .3), r(v["yaw"]))
        drop = v["drop"]
        for j, s in zip(g["legs"], (1, -1)):
            j.rotation_euler.x = r(s * v["swing"] * (1 - v["legs"]) - 86 * v["legs"])
            j.scale.z = 1 - .55 * drop
            j.location.z = 1.02 - .55 * drop * 1.02
        g["top"].location.z = 1.0 - .55 * drop * 1.02
        g["top"].rotation_euler = (r(v["lean"] + v["walklean"]), r(.35 * v["tilt"]), 0)
        for j, s, a, b in zip(g["arms"], (-1, 1), ("lf", "rf"), ("ls", "rs")):
            j.rotation_euler = (r(v[a] + s * v["swing"] * 1.1 * (1 if v["arms"] else 0)), r(-s * v[b]), 0)
        g["head"].rotation_euler = (r(v["nod"] - .5 * v["lean"] - .6 * v["walklean"]), r(v["tilt"] + v["sway"]), r(v["look"]))
        now = (self.track.mood[i], self.track.blink[i] and self.track.mood[i] != "sleepy")
        for key, f in self.faces.items():
            for o in f:
                o.hide_render = key != now
        m = self.mouth.get(now[0])
        if m and not now[1]:
            if "z0" not in m:
                m["z0"] = m.scale.z
            m.scale.z = m["z0"] * ((.35 + .9 * abs(math.sin(t * 17) * math.sin(t * 6.3 + 1))) if self.track.talk[i] else 1)
        return p


class Thing:
    def __init__(self, spec, end, seed):
        self.spec, self.track = spec, Track({**spec, "mood": ""}, end, seed)
        self.objs = self.all = tb.build(spec["thing"], (0, 0, 0), float(spec.get("size", 1.5)))
        root = self.objs[0]
        while root.parent:
            root = root.parent
        self.root, self.base, self.s0 = root, root.location.copy(), root.scale.copy()
        self.size = 1.

    def pose(self, t):
        i = min(int(t * HZ), len(self.track.pos) - 1)
        p, v = self.track.pos[i], self.track.vals[i]
        self.root.location = self.base + Vector((p[0], p[1], p[2] + v["hop"]))
        self.root.scale = self.s0 * v["grow"]
        self.root.rotation_euler.z = math.radians(v["yaw"])
        return p


SHOTS = {"hero": (14., 1.7, 9, 4), "close": (8.4, 2.8, 5, -7), "wide": (20., 2.0, 11, 5), "low": (13., 1.9, -1, 6), "high": (15., 1.5, 28, -6)}


class Camera:
    def __init__(self, keys, end, who):
        cd = bpy.data.cameras.new("c")
        self.o = bpy.data.objects.new("c", cd)
        tb.S.collection.objects.link(self.o)
        tb.S.camera = self.o
        cd.lens, cd.shift_y, cd.clip_end = 50., .035, 400
        cd.dof.use_dof = True
        self.path = []
        st = vel = last = None
        keys = sorted(keys, key=lambda k: k["at"])
        for i in range(int(end * HZ) + 3):
            t = i / HZ
            k = [k for k in keys if k["at"] <= t + 1e-6][-1]
            d, h, up, side = SHOTS[k.get("shot", "hero")]
            d, up, side = float(k.get("dist", d)), float(k.get("up", up)), float(k.get("side", side))
            look = k["look"]
            names = look if isinstance(look, list) and isinstance(look[0], str) else [look] if isinstance(look, str) else None
            if names:
                q = [who[x] for x in names]
                sz = q[0].size
                ps = [x.track.pos[min(i, len(x.track.pos) - 1)] for x in q]
                x, y = sum(p[0] for p in ps) / len(ps), sum(p[1] for p in ps) / len(ps)
                z = sum(p[2] for p in ps) / len(ps) * .8 + h * sz
                d *= .35 + .65 * sz
            else:
                x, y, z = look[0], look[1], look[2] if len(look) > 2 else h
            x, y, z = x + k.get("dx", 0), y, z + k.get("dz", 0)
            age = t - k["at"]
            d *= 1 - float(k.get("push", .035)) * min(age, 4)
            goal = [x, y, z, d, up, side + float(k.get("orbit", 2.)) * age]
            if st is None or (k.get("cut") and abs(age) < .5 / HZ):
                st, vel = list(goal), [0.] * 6
            w = {"slow": 3.4, "fast": 9.}.get(k.get("speed"), 6.)
            gv = [0.] * 6                   # keep up with someone who runs, instead of trailing behind
            if last is not None and last[0] is k:
                gv = [(a - b) * HZ * (.6 if j < 3 else 0) for j, (a, b) in enumerate(zip(goal, last[1]))]
            last = (k, goal)
            for j in range(6):
                acc = w * w * (goal[j] - st[j]) - 2 * w * (vel[j] - gv[j])
                vel[j] += acc / HZ
                st[j] += vel[j] / HZ
            self.path.append(tuple(st))
        self.path = soften(self.path, .16, {round(k["at"] * HZ) for k in keys if k.get("cut")})

    def pose(self, t):
        x, y, z, d, up, side = self.path[min(int(t * HZ), len(self.path) - 1)]
        a, b = math.radians(up), math.radians(side)
        c = Vector((x, y, z))
        self.o.location = c + Vector((math.sin(b) * math.cos(a), -math.cos(b) * math.cos(a), math.sin(a))) * d
        self.o.location.z = max(.35, self.o.location.z)
        self.o.rotation_euler = (c - self.o.location).to_track_quat("-Z", "Y").to_euler()
        f = self.o.data.dof
        f.focus_distance, f.aperture_fstop = d, 2.2 * max(.6, d / 6)
        return x, y


def scene(sc, job):
    out = Path(job["out"]) / sc["id"]
    out.mkdir(parents=True, exist_ok=True)
    fps, n = job["fps"], int(math.ceil(sc["end"] * job["fps"])) + job.get("step", 1)
    todo = [i for i in range(0, n, job.get("step", 1)) if not (out / f"{i:05d}.json").exists()]
    if not todo and (not job.get("dense") or (out / "dense.json").exists()):
        return
    t0 = time.time()
    tb.reset(job["quality"])
    tb.RIG.clear()
    S = tb.S
    c = S.cycles
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 3, 2, 2
    c.denoising_quality, c.denoising_prefilter, c.use_adaptive_sampling = "BALANCED", "ACCURATE", False
    S.render.image_settings.file_format, S.render.image_settings.color_mode, S.render.image_settings.quality = "JPEG", "RGB", 96
    r = random.Random(sc["seed"])
    hinges = world(sc, r)
    suns = [o for o in bpy.data.objects if o.type == "LIGHT" and o.data.type == "SUN"]
    before = set(bpy.data.objects)
    out_k = .55 if sc["rooms"][0] in OUTSIDE else 1.
    tb.key_lights((0, 0, 0), out_k, True)
    lamps = [(o, o.location.copy()) for o in bpy.data.objects if o not in before]
    who = {}
    for i, p in enumerate(sc["cast"]):
        who[p["who"]] = Person(p, sc["end"] + .2, sc["seed"] + i)
    for i, p in enumerate(sc.get("things", [])):
        who[p["name"]] = Thing(p, sc["end"] + .2, sc["seed"] + 50 + i)
    cam = Camera(sc["cam"], sc["end"] + .2, who)
    world_bg = S.world.node_tree.nodes["Background"].inputs[1]
    day = (suns[0].rotation_euler.copy(), suns[0].data.energy, tuple(suns[0].data.color), world_bg.default_value) if suns else None
    print(f"  scene {sc['id']} built in {time.time() - t0:.0f}s, {len(todo)} frames", flush=True)

    def place(t):
        for w in who.values():
            w.pose(t)
        for e, d in hinges:
            a = 0.
            if d.get("open") is not None:
                a = smooth((t - d["open"]) / .3) * float(d.get("swing", 105))
                a -= 7 * math.exp(-max(0, t - d["open"] - .3) * 7) * math.sin(max(0, t - d["open"] - .3) * 22) if t > d["open"] + .3 else 0
            if d.get("close") is not None:
                a *= 1 - smooth((t - d["close"]) / .25)
            e.rotation_euler.z = math.radians(a)
        x, y = cam.pose(t)
        for o, p in lamps:
            o.location = p + Vector((x, y, 0))
        lapse = sc.get("timelapse")
        if lapse and suns and lapse["at"] <= t <= lapse["until"]:      # days racing past: the sun swings over, shadows sweep
            u = (t - lapse["at"]) / (lapse["until"] - lapse["at"]) * lapse.get("days", 2)
            suns[0].rotation_euler = (day[0].x, 0, day[0].z + 1.1 * math.sin(u * 2 * math.pi))
            k = .12 + .88 * (.5 + .5 * math.cos(u * 2 * math.pi))
            suns[0].data.energy, world_bg.default_value = day[1] * k, day[3] * (.4 + .6 * k)
            suns[0].data.color = [a * (1 - .5 * (1 - k)) if j < 2 else a for j, a in enumerate(day[2])]
        elif lapse and suns:
            suns[0].rotation_euler, suns[0].data.energy, suns[0].data.color, world_bg.default_value = day
        bpy.context.view_layer.update()

    def spots(t):
        """Where heads, hands and feet are on screen."""
        place(t)
        pts = []
        for w in who.values():
            for o in ([w.rig["head"], *w.rig["arms"], *w.rig["legs"]] if isinstance(w, Person) else [w.root]):
                low = o.matrix_world @ Vector((0, 0, .9 if o is getattr(w, "rig", {}).get("head") else -.9))
                pts += [tb.px(low)]
        pts += [tb.px((x, 5, z)) for x in range(-24, 25, 3) for z in (1, 4)]
        return pts

    if job.get("dense"):
        # between two frames blending is fine up to about 95 pixels; faster than that, the frame in the middle is drawn too
        fast = []
        a = spots(0)
        for i in range(job["step"], n, job["step"]):
            b = spots(i / fps)
            d = [math.dist(p, q) for p, q in zip(a, b) if -80 < min(p[0], q[0]) and max(p[0], q[0]) < 1160]
            fast.append((max(d, default=0), i - job["step"] // 2))
            a = b
        pick = [i for d, i in sorted(fast, reverse=True) if d > job["dense"]][:int(len(fast) * .5)]
        (out / "dense.json").write_text(json.dumps(sorted(pick)))
        todo = sorted(todo + [i for i in pick if not (out / f"{i:05d}.json").exists()])
        print(f"  scene {sc['id']} {len(pick)} extra frames where it moves fast", flush=True)
    for i in todo:
        place(i / fps)
        S.render.filepath = str(out / f"{i:05d}.jpg")
        bpy.ops.render.render(write_still=True)
        boxes = {k: [round(a) for a in tb.box2d(w.objs[:12])] for k, w in who.items()}
        (out / f"{i:05d}.json").write_text(json.dumps(boxes))
        if i % 30 == 0:
            print(f"  scene {sc['id']} frame {i}/{n} {time.time() - t0:.0f}s", flush=True)
    print(f"  scene {sc['id']} done {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    J = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    for s in J["scenes"]:
        scene(s, J)
    print("ALLDONE", flush=True)
