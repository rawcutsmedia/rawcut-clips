"""Simple physical sense for block stories.

Every character stands on a real surface (floor, crate top, car roof, bed), sits with its hips on a seat
(or on the floor), never hangs in the air and never sinks into furniture. People never share space:
named characters are spaced by their real footprint (arms included) and crowds are laid out on a grid
that skips furniture, walls, the named cast and, in a lava scene, the lava itself.

The set's solid parts are its boxes (every mesh is treated as the box it fills). Heights come from an
exact vertical slice through those boxes, so ramps and rotated parts work too.
"""

import math

import numpy as np

STAND = (2.0, 1.2)  # half width (arms included) and half depth (arm reach), at size 1
SIT = (2.0, 1.9)
LIE = (1.3, 3.0)
GAP = 0.25
AIR_ACTS = {"fly", "float"}
LIE_ACTS = {"lie", "sleep", "dead", "fall"}
STEP = 0.45  # how high a step a walker takes without climbing
REACH = 1.2  # how far a written height may be off and still snap to the surface below it


def fwd(yaw):
    return math.sin(yaw), math.cos(yaw)


def right(yaw):
    return math.cos(yaw), -math.sin(yaw)


def mode_of(act):
    if act in AIR_ACTS:
        return "air"
    if act == "sit":
        return "sit"
    if act in LIE_ACTS:
        return "lie"
    return "stand"


def half_of(mode):
    return {"sit": SIT, "lie": LIE}.get(mode, STAND)


class World:
    """The solid boxes of one built set."""

    def __init__(self, b):
        skip = getattr(b, "nonsolid", set())
        Ms = []
        for i, it in enumerate(b.items):
            if i in skip:
                continue
            M = it[1]
            sc = np.linalg.norm(M[:3, :3], axis=0)
            if sc.min() < 0.12 or sc.max() > 200:  # decals and the endless ground
                continue
            Ms.append(M)
        self.inv = np.linalg.inv(np.array(Ms, "f8")) if Ms else np.zeros((0, 4, 4))
        self.ground = float(getattr(b, "floor_y", 0.0))
        self.lava = getattr(b, "lava_top", None)

    # --- queries
    def slices(self, xs, zs):
        """Vertical extent [lo, hi] of every box along the vertical lines through (xs, zs)."""
        inv = self.inv
        xs, zs = np.asarray(xs, "f8"), np.asarray(zs, "f8")
        if not len(inv):
            e = np.zeros((0, len(xs)))
            return e, e, e.astype(bool)
        a = (inv[:, None, :3, 0] * xs[None, :, None] + inv[:, None, :3, 2] * zs[None, :, None] + inv[:, None, :3, 3])
        bc = np.broadcast_to(inv[:, None, :3, 1], a.shape)
        flat = np.abs(bc) < 1e-9
        with np.errstate(divide="ignore", invalid="ignore"):
            t1 = np.where(flat, -np.inf, (-0.5 - a) / np.where(flat, 1, bc))
            t2 = np.where(flat, np.inf, (0.5 - a) / np.where(flat, 1, bc))
        lo_i, hi_i = np.minimum(t1, t2), np.maximum(t1, t2)
        out = flat & (np.abs(a) > 0.5)
        lo_i = np.where(out, np.inf, lo_i)
        hi_i = np.where(out, -np.inf, hi_i)
        lo, hi = lo_i.max(axis=2), hi_i.min(axis=2)
        return lo, hi, lo <= hi

    def support(self, x, z, cap, size=1.0, yaw=0.0, lateral_only=False, need=2):
        """Height of the highest surface at or below `cap` under a footprint at (x, z)."""
        r = 0.45 * size
        rx, rz = right(yaw)
        fx, fz = fwd(yaw)
        offs = [(0, 0), (rx * r, rz * r), (-rx * r, -rz * r)]
        if not lateral_only:
            offs += [(fx * r, fz * r), (-fx * r, -fz * r)]
        xs = np.array([x + o[0] for o in offs])
        zs = np.array([z + o[1] for o in offs])
        lo, hi, ok = self.slices(xs, zs)
        tops = np.where(ok & (hi <= cap + 1e-6), hi, -np.inf)
        best = np.maximum(tops.max(axis=0) if len(tops) else np.full(len(xs), -np.inf), self.ground)
        for h in sorted(set(np.round(best, 3)), reverse=True):
            if (best >= h - 0.05).sum() >= min(need, len(xs)):
                return float(h)
        return self.ground

    def blocked(self, pts):
        if not len(self.inv) or not len(pts):
            return False
        P = np.c_[pts, np.ones(len(pts))]
        loc = np.einsum("nij,kj->nki", self.inv, P)[..., :3]
        return bool(np.all(np.abs(loc) <= 0.49, axis=2).any())

    def body_clear(self, x, y, z, size, yaw):
        """True when a standing body at (x, y, z) doesn't cut into walls or furniture."""
        rx, rz = right(yaw)
        fx, fz = fwd(yaw)
        pts = []
        for h in (0.8, 2.2, 3.6, 4.8):
            for lx in (-0.9, 0.0, 0.9):
                for lz in (-0.4, 0.4):
                    pts.append((x + (rx * lx + fx * lz) * size, y + h * size, z + (rz * lx + fz * lz) * size))
        return not self.blocked(np.array(pts))

    def sit_clear(self, x, y, z, size, yaw):
        """True when a seated body (hips at y + size, legs straight ahead) doesn't cut into anything."""
        rx, rz = right(yaw)
        fx, fz = fwd(yaw)
        h = y + 1.0 * size
        pts = []
        for lx in (-0.8, 0.0, 0.8):
            for up in (0.6, 1.5, 2.5):
                pts.append((x + rx * lx * size, h + up * size, z + rz * lx * size))
        for lx in (-0.45, 0.45):
            for fw in (1.0, 1.8):
                pts.append((x + (rx * lx + fx * fw) * size, h + 0.05 * size, z + (rz * lx + fz * fw) * size))
        return not self.blocked(np.array(pts))

    def in_lava(self, y):
        return self.lava is not None and y <= self.lava + 0.05


# ----------------------------------------------------------------------------- footprints

class Body:
    def __init__(self, who, x, z, yaw, size, mode, y=0.0):
        self.who, self.x, self.z, self.yaw, self.size, self.mode, self.y = who, x, z, yaw, size, mode, y

    def extent(self, ux, uz):
        hw, hd = half_of(self.mode)
        rx, rz = right(self.yaw)
        fx, fz = fwd(self.yaw)
        return self.size * (hw * abs(ux * rx + uz * rz) + hd * abs(ux * fx + uz * fz))


def clash(a, b, slack=1.0):
    """How far apart a and b still need to move (0 when they don't touch)."""
    if a.mode == "air" or b.mode == "air":
        return 0.0
    if abs(a.y - b.y) > 4.5 * max(a.size, b.size):  # one stands on a roof above the other
        return 0.0
    dx, dz = b.x - a.x, b.z - a.z
    d = math.hypot(dx, dz)
    if d < 1e-6:
        return (STAND[0] * (a.size + b.size) + GAP) * slack
    need = (a.extent(dx / d, dz / d) + b.extent(dx / d, dz / d) + GAP) * slack
    return max(0.0, need - d)


# ----------------------------------------------------------------------------- settling one body

def settle_height(world, x, z, want, size, yaw, mode):
    """(y, note) for a body at (x, z) whose story asks for base height `want`."""
    g = world.ground
    if mode == "air":
        return want, None
    if mode == "sit":
        cap = want + 1.0 * size + 0.6
        seat = world.support(x, z, cap, size, yaw, lateral_only=True)
        if seat - g > 0.5 * size:
            return seat - 1.0 * size, None
        return seat - 0.5 * size, ("sits on the floor" if want > g + 0.5 else None)
    elevated = want > g + 0.5
    cap = want + (REACH if elevated else STEP)
    s = world.support(x, z, cap, size, yaw)
    note = None
    if elevated and s < want - 1.6:
        note = f"nothing to stand on at height {want:.1f}"
    return s, note


def find_place(world, body, want, others, max_r=6.0, keep_level=None, slack=1.0, lava_ok=True):
    """Nearest spot to `body` that is clear of walls, furniture and `others`, at the same level."""
    best = None
    for r in np.arange(0.0, max_r + 1e-6, 0.4):
        n = 1 if r == 0 else 24
        for k in range(n):
            ang = 2 * math.pi * k / n
            x, z = body.x + r * math.cos(ang), body.z + r * math.sin(ang)
            y, note = settle_height(world, x, z, want, body.size, body.yaw, body.mode)
            if keep_level is not None and abs(y - keep_level) > 0.35:
                continue
            if not lava_ok and body.mode != "air" and world.in_lava(y):
                continue
            if body.mode == "stand" and not world.body_clear(x, y, z, body.size, body.yaw):
                continue
            if body.mode == "sit" and not world.sit_clear(x, y, z, body.size, body.yaw):
                continue
            cand = Body(body.who, x, z, body.yaw, body.size, body.mode, y)
            if any(clash(cand, o, slack) > 0.05 for o in others):
                continue
            best = (x, z, y)
            break
        if best:
            return best
    return None


def place(world, body, want, others, notes, label):
    """Settle one named body: height first, then clear of furniture and other people."""
    y, note = settle_height(world, body.x, body.z, want, body.size, body.yaw, body.mode)
    body.y = y
    level = y if (want > world.ground + 0.5 and not note) else None
    if note and body.mode == "stand":
        # asked to stand up high where there's nothing: look nearby for a surface at that height first
        for r in np.arange(0.4, 3.61, 0.4):
            hit = None
            for k in range(24):
                ang = 2 * math.pi * k / 24
                x, z = body.x + r * math.cos(ang), body.z + r * math.sin(ang)
                yy, nn = settle_height(world, x, z, want, body.size, body.yaw, body.mode)
                if not nn and world.body_clear(x, yy, z, body.size, body.yaw):
                    hit = (x, z, yy)
                    break
            if hit:
                notes.append(f"{label}: moved {r:.1f} onto the surface it was meant to stand on")
                body.x, body.z, body.y = hit
                level, note = body.y, None
                break
    if (body.mode == "sit" and body.y < world.ground - 0.2 * body.size
            and not world.sit_clear(body.x, body.y, body.z, body.size, body.yaw)):
        # meant to sit but missed the seat: slide onto a seat within reach (sofa, chair, bench, bed)
        for r in np.arange(0.4, 1.81, 0.35):
            hit = None
            for k in range(16):
                ang = 2 * math.pi * k / 16
                x, z = body.x + r * math.cos(ang), body.z + r * math.sin(ang)
                yy, _ = settle_height(world, x, z, want, body.size, body.yaw, "sit")
                if yy > world.ground - 0.2 * body.size and world.sit_clear(x, yy, z, body.size, body.yaw) and not any(
                        clash(Body(body.who, x, z, body.yaw, body.size, "sit", yy), o) > 0.05 for o in others):
                    hit = (x, z, yy)
                    break
            if hit:
                body.x, body.z, body.y = hit
                notes.append(f"{label}: moved {r:.1f} onto the seat next to it")
                note = None
                break
    if note:
        notes.append(f"{label}: {note}; now at height {body.y:.1f}")
    bad_body = ((body.mode == "stand" and not world.body_clear(body.x, body.y, body.z, body.size, body.yaw))
                or (body.mode == "sit" and not world.sit_clear(body.x, body.y, body.z, body.size, body.yaw)))
    bad_people = any(clash(body, o) > 0.05 for o in others)
    if not (bad_body or bad_people):
        return
    for slack, lvl in ((1.0, level), (0.8, level), (0.6, level), (1.0, None)):
        got = find_place(world, body, want, others, keep_level=lvl, slack=slack)
        if got:
            d = math.hypot(got[0] - body.x, got[1] - body.z)
            why = "furniture/walls" if bad_body else "another person"
            if d < 0.05:
                notes.append(f"{label}: tight space, left standing close to {why}")
            else:
                notes.append(f"{label}: moved {d:.1f} so it doesn't overlap {why}")
            body.x, body.z, body.y = got
            return
    notes.append(f"{label}: still overlaps {'furniture' if bad_body else 'someone'} (no free space nearby)")


def path_heights(world, x0, z0, x1, z1, y0, size, yaw, n=None):
    """Heights along a walk: steps up small ledges, drops off edges, never floats."""
    dist = math.hypot(x1 - x0, z1 - z0)
    n = n or max(8, min(64, int(dist / 0.5) + 2))
    ys, y = [], y0
    for i in range(n):
        u = i / (n - 1)
        x, z = x0 + (x1 - x0) * u, z0 + (z1 - z0) * u
        y = world.support(x, z, y + STEP, size, yaw)
        ys.append(round(y, 3))
    return ys


# ----------------------------------------------------------------------------- crowds

def place_crowd(world, cx, cz, cy, cyaw, styles, avoid, rng, act="idle"):
    """Lay out len(styles) people around (cx, cz) facing cyaw. Returns [(x, z, y, yaw)], skipped count."""
    nn = len(styles)
    if not nn:
        return [], 0
    mode = mode_of(act)
    hw, hd = half_of(mode)
    sx, sz = 2 * hw + GAP + 0.25, 2 * hd + GAP + 0.35
    fx, fz = fwd(cyaw)
    rx, rz = right(cyaw)
    cols = max(3, int(math.ceil(math.sqrt(nn * 1.6))))
    rows = int(math.ceil(nn / cols))
    cands = []
    for r in range(rows + 4):
        for c in range(-3, cols + 3):
            off = c - (cols - 1) / 2
            stagger = 0.5 if r % 2 else 0.0
            score = r + 0.55 * max(0.0, abs(off) - (cols - 1) / 2) + 0.01 * abs(off)
            cands.append((score, r, off + stagger))
    cands.sort()
    placed, out = [], []
    elevated = cy > world.ground + 0.5
    for _, r, off in cands:
        if len(out) >= nn:
            break
        st = styles[len(out)]
        size = float(st.get("size", 1.0))
        jx, jz = rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2)
        x = cx + rx * off * sx * size - fx * r * sz * size + jx
        z = cz + rz * off * sx * size - fz * r * sz * size + jz
        yaw = cyaw + rng.uniform(-0.2, 0.2)
        got = None
        # try the grid point, then small nudges (to fit between chairs, tables, trees)
        for r in (0.0, 0.4, 0.8, 1.2):
            for k in range(1 if r == 0 else 8):
                ang = 2 * math.pi * k / 8
                xx, zz = x + r * math.cos(ang), z + r * math.sin(ang)
                y, note = settle_height(world, xx, zz, cy, size, yaw, mode)
                if note and mode != "sit":
                    continue
                if elevated and abs(y - cy) > 1.2 and mode == "stand":
                    continue
                if world.in_lava(y) and mode != "air":
                    continue
                if mode == "stand" and not world.body_clear(xx, y, zz, size, yaw):
                    continue
                if mode == "sit" and not world.sit_clear(xx, y, zz, size, yaw):
                    continue
                body = Body("crowd", xx, zz, yaw, size, mode, y)
                if any(clash(body, o, 1.0) > 0.05 for o in avoid) or any(clash(body, o) > 0.05 for o in placed):
                    continue
                got = (xx, zz, y, body)
                break
            if got:
                break
        if not got:
            continue
        xx, zz, y, body = got
        placed.append(body)
        out.append((xx, zz, y, yaw))
    return out, nn - len(out)


def path_problems(world, x0, z0, x1, z1, ys, size, people):
    """What a straight walk passes through: 'furniture/walls' and/or names of people in the way."""
    d = math.hypot(x1 - x0, z1 - z0)
    if d < 1.5:
        return []
    yaw = math.atan2(x1 - x0, z1 - z0)
    out = []
    n = int(d / 0.8)
    for k in range(1, n):
        u = k / n
        if u * d < 0.8 or (1 - u) * d < 0.8:
            continue
        x, z = x0 + (x1 - x0) * u, z0 + (z1 - z0) * u
        fi = u * (len(ys) - 1)
        y = ys[min(int(round(fi)), len(ys) - 1)]
        if "furniture/walls" not in out and not world.body_clear(x, y, z, size * 0.8, yaw):
            out.append("furniture/walls")
        me = Body("walker", x, z, yaw, size * 0.7, "stand", y)
        for o in people:
            if o.who not in out and clash(me, o, 0.6) > 0.05:
                out.append(o.who)
    return out
