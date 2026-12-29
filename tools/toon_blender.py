"""Blender side of tools/toon_film.py (runs in its own Python with the free `bpy` package; never call it directly).

    <blender python> tools/toon_blender.py <job.json>

A job is {"out": dir, "quality": {...}, "shots": [...]}. For each shot this builds a set, stands the hero (and its
items) in it, frames the camera on the hero by itself, and renders:
  <id>_plate.png        the set, with the hero's shadow but without the hero
  <id>_<mood>.png       the hero alone (see-through background), one per face, plus <mood>~blink
  <id>_i0.png ...       each item that drops in, alone
  <id>.json             where things are on screen (feet, top, box), so the 2D edit can animate them
Animating cut-outs over one good picture is what makes this affordable without a graphics card: a shot costs
1-2 minutes however long it lasts. A shot whose files exist already is skipped, so a stopped run just continues.
"""
import json
import math
import random
import sys
import time
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

ROOT = Path(__file__).resolve().parent.parent
KIT = {p.stem: p for p in (ROOT / "assets" / "kaykit").glob("*/*.gltf")}
S = None
MATS = {}
WHITE, INK, CHEEK = (.95, .95, .95), (.012, .012, .02), (1, .36, .4)


def lin(c):
    """'#rrggbb' or [r,g,b] 0..1 (as seen on screen) -> linear colour."""
    if isinstance(c, str):
        c = [int(c.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c)
    return tuple(c)


def reset(q):
    global S
    bpy.ops.wm.read_factory_settings(use_empty=True)
    S = bpy.context.scene
    MATS.clear()
    w = bpy.data.worlds.new("w")
    S.world = w
    w.use_nodes = True
    r = S.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1080, 1920, int(q["pct"])
    r.engine = "CYCLES"
    r.use_persistent_data = True
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGBA"
    c = S.cycles
    c.device, c.samples, c.use_adaptive_sampling, c.adaptive_threshold = "CPU", int(q["samples"]), True, .06
    c.use_denoising, c.max_bounces, c.caustics_reflective, c.caustics_refractive = True, 5, False, False
    S.view_settings.view_transform = "Khronos PBR Neutral"
    S.view_settings.exposure = -.5


def sky(col, k):
    b = S.world.node_tree.nodes["Background"]
    b.inputs[0].default_value, b.inputs[1].default_value = (*lin(col), 1), k


def mat(col, rough=.35, glow=0.):
    key = (str(col), rough, glow)
    if key not in MATS:
        m = bpy.data.materials.new("m")
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        c = lin(col)
        b.inputs["Base Color"].default_value = (*c, 1)
        b.inputs["Roughness"].default_value = rough
        if glow:
            b.inputs["Emission Color"].default_value = (*c, 1)
            b.inputs["Emission Strength"].default_value = glow
        MATS[key] = m
    return MATS[key]


def words3d(txt, at, width, col, rot=(0, 0, 0)):
    """Raised lettering facing the camera, `width` wide (for signs); | starts a new line."""
    bpy.ops.object.text_add(location=(0, 0, 0))
    o = bpy.context.object
    o.data.body = txt.replace("|", "\n")
    o.data.font = bpy.data.fonts.load(str(ROOT / "fonts" / "Poppins-Bold.ttf"), check_existing=True)
    o.data.align_x, o.data.align_y, o.data.extrude, o.data.space_line = "CENTER", "CENTER", .03, .85
    bpy.ops.object.convert(target="MESH")
    o = bpy.context.object
    k = width / max(o.dimensions.x, 1e-3)
    o.scale, o.location = (k, k, k), at
    o.rotation_euler = [math.radians(a) for a in (90 + rot[0], rot[1], rot[2])]
    o.data.materials.clear()
    o.data.materials.append(mat(col, .4))
    return o


def prim(kind, at, size, col, rot=(0, 0, 0), rough=.35, glow=0., bevel=None):
    """A simple shape: box, rbox (soft edges), ball, cyl, cone, torus. `at` is its centre."""
    o = bpy.ops.mesh
    if kind == "ball":
        o.primitive_uv_sphere_add(segments=48, ring_count=24, radius=.5, location=at)
    elif kind in ("box", "rbox"):
        o.primitive_cube_add(size=1, location=at)
    elif kind == "cyl":
        o.primitive_cylinder_add(vertices=80, radius=.5, depth=1, location=at)
    elif kind == "cone":
        o.primitive_cone_add(vertices=64, radius1=.5, radius2=.04, depth=1, location=at)
    elif kind == "torus":
        o.primitive_torus_add(major_segments=64, minor_segments=20, major_radius=.38, minor_radius=.12, location=at)
    else:
        raise SystemExit(f"unknown shape {kind}")
    ob = bpy.context.object
    ob.scale = size
    ob.rotation_euler = [math.radians(a) for a in rot]
    ob.data.materials.append(mat(col, rough, glow))
    if bevel is None and kind in ("rbox", "cyl"):
        bevel = .16 * min(size) if kind == "rbox" else .07 * min(size)
    if bevel:
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        b = ob.modifiers.new("b", "BEVEL")
        b.width, b.segments, b.limit_method, b.harden_normals = bevel, 5, "ANGLE", True
    for f in ob.data.polygons:
        f.use_smooth = kind != "box"
    return ob


def put(name, at=(0, 0, 0), rz=0., s=1., tint=None):
    """A KayKit model standing at `at`. `tint` repaints its grey parts."""
    if name not in KIT:
        raise SystemExit(f"no model called {name} in assets/kaykit")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(KIT[name]))
    new = [o for o in bpy.data.objects if o not in before]
    e = bpy.data.objects.new(name, None)
    S.collection.objects.link(e)
    for o in new:
        if o.parent is None:
            o.parent = e
    e.location, e.rotation_euler, e.scale = at, (0, 0, math.radians(rz)), (s, s, s)
    ms = [o for o in new if o.type == "MESH"]
    if tint:
        for o in ms:
            for sl in o.material_slots:
                m = sl.material.copy()
                sl.material = m
                nt = m.node_tree
                p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
                link = p.inputs["Base Color"].links
                if not link:
                    continue
                src = link[0].from_socket
                hsv = nt.nodes.new("ShaderNodeSeparateColor")
                hsv.mode = "HSV"
                nt.links.new(src, hsv.inputs[0])
                lt = nt.nodes.new("ShaderNodeMath")
                lt.operation = "LESS_THAN"
                lt.inputs[1].default_value = .33
                nt.links.new(hsv.outputs[1], lt.inputs[0])
                mx = nt.nodes.new("ShaderNodeMix")
                mx.data_type = "RGBA"
                nt.links.new(lt.outputs[0], mx.inputs[0])
                nt.links.new(src, mx.inputs[6])
                mx.inputs[7].default_value = (*lin(tint), 1)
                nt.links.new(mx.outputs[2], p.inputs["Base Color"])
                p.inputs["Roughness"].default_value = .25
    bpy.context.view_layer.update()
    return ms


def area(at, to, power, size, col):
    d = bpy.data.lights.new("a", "AREA")
    d.energy, d.size, d.color = power, size, col
    o = bpy.data.objects.new("a", d)
    S.collection.objects.link(o)
    o.location = at
    o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()


def sun(power, tilt=58, turn=-20, col=(1, .87, .66), soft=.05):
    d = bpy.data.lights.new("s", "SUN")
    d.energy, d.angle, d.color = power, soft, col
    o = bpy.data.objects.new("s", d)
    S.collection.objects.link(o)
    o.rotation_euler = (math.radians(tilt), 0, math.radians(turn))


def key_lights(p, k=1.):
    """Warm key from the left, cool fill from the right, a small warm light above: the look of every set."""
    x, y, z = p
    area((x - 3.7, y - 3.65, z + 3.8), (x, y, z + .3), 330 * k, 2, (1, .88, .74))
    area((x + 4, y - 4.1, z + 1.9), (x, y, z + .3), 150 * k, 3, (.75, .85, 1))
    area((x + .7, y + .75, z + 2.8), (x, y, z + .4), 70 * k, 1, (1, .82, .6))


# ----------------------------------------------------------------------------- sets
# A set builds its world and returns the point the hero stands on: "top" (counter, table, stump, podium) or "floor".

def window(x, y, z, w=2.2, h=2.6):
    prim("box", (x, y + .5, z), (w * 3, .1, h * 3), "#5fb8ff", rough=1, glow=1.25)
    prim("ball", (x - .5, y + .4, z - h * .75), (w * 2.2, .3, h * 1.1), "#58b847", rough=1, glow=.55)
    for a, b, c, d in ((0, h / 2, w + .3, .16), (0, -h / 2, w + .5, .2), (-w / 2, 0, .16, h), (w / 2, 0, .16, h), (0, 0, .09, h)):
        prim("rbox", (x + a, y - .05, z + b), (c, .22, d), "#f6f3ec", bevel=.03)


def wall(col, y=1.6, trim=None, win=None):
    """A back wall, with a hole's worth of window drawn in front of it."""
    prim("box", (0, y + .8, 6), (40, .1, 24), col, rough=.8) if not win else None
    if win:
        x, z, w, h = win
        for cx, cz, sx, sz in ((x - w / 2 - 10, 6, 20, 24), (x + w / 2 + 10, 6, 20, 24), (x, z + h / 2 + 8, w, 16), (x, z - h / 2 - 8, w, 16)):
            prim("box", (cx, y + .8, cz), (sx, .1, sz), col, rough=.8)
        window(x, y + .75, z, w, h)
    if trim:
        prim("rbox", (0, y + .7, .22), (40, .14, .44), trim, bevel=.03)


def set_kitchen(on, r):
    for x in (-6, -2, 2, 6):
        for y in (2, -2, -6, -10, -14, -18):
            put("floor_kitchen", (x, y, -.5))
    put("wall_window_open", (-1, 1.25, 0))
    for x in (3, -5, 7):
        put("wall", (x, 1.25, 0))
    for x in (-5, -1, 3, 7):
        put("wall", (x, 1.25, 4))
    prim("rbox", (1, 1.0, 4.02), (16, .18, .16), "#f4f1ea", bevel=.03)
    fridge = 5.3 if on == "top" else 3.     # clear of whatever stands on the counter
    for x in (-5, -3, -1, 1) + ((3, 7.6) if on == "top" else (5,)):
        put("kitchencounter_straight_A_backsplash", (x, 0, 0))
    put("fridge_A_decorated", (fridge, 0, 0), 0, 1.25)
    put("kitchencabinet", (-3.2, 1, 0))
    for n, x, y in (("jar_A_medium", -2.35, .45), ("jar_B_medium", -1.8, .55), ("jar_C_small", -1.35, .62)):
        put(n, (x, y, 1))
    prim("box", (-1, 6, 3), (28, .2, 20), "#99d5ff", rough=1, glow=1.3)
    prim("ball", (-2.5, 5.6, -1.2), (8, 1.2, 6.2), "#7bd488", rough=1, glow=.55)
    sun(3.2)
    sky("#c4e1ff", .5)
    return (.3, -.35, 1.) if on == "top" else (.2, -3.0, 0.)


def set_living(on, r):
    prim("box", (0, -4, -.05), (40, 34, .1), "#d9a066", rough=.45)
    wall("#ffd9a8", trim="#fff6e6", win=(-2.6, 3.4, 2.3, 2.9))
    put("couch_pillows", (1.7, .9, 0), 0, 1.35)
    put("lamp_standing", (4.3, .9, 0), 0, 1.5)
    put("cactus_medium_A", (-2.5, 1.2, 0), 0, 1.25)
    for n, x, z, k in (("pictureframe_large_B", 2.1, 3.7, 1.2), ("pictureframe_medium", .2, 4.1, 1.2), ("pictureframe_small_B", 4.4, 5.0, 1.4)):
        put(n, (x, 2.3, z), 0, k)
    put("rug_rectangle_stripes_A", (0, -2.8, 0), 0, 2.2)
    sun(3.0)
    sky("#ffe9cc", .5)
    if on == "top":
        put("table_medium_long", (0, -2.6, .1), 0, 1.15)
        return (0, -2.7, 1.25)
    return (0, -3.0, .22)


def set_bedroom(on, r):
    prim("box", (0, -4, -.05), (40, 34, .1), "#c98f5a", rough=.5)
    wall("#a9c8ff", trim="#f4f7ff", win=(2.9, 3.5, 2.2, 2.7))
    put("bed_double_A", (-1.9, .2, 0), 0, 1.25)
    put("cabinet_small_decorated", (1.0, 1.4, 0), 0, 1.25)
    put("pictureframe_large_B", (-1.8, 2.3, 3.9), 0, 1.3)
    put("rug_oval_A", (0, -2.8, 0), 0, 2.2)
    sun(2.6)
    sky("#d5e4ff", .55)
    if on == "top":
        put("table_medium_long", (0, -2.6, .1), 0, 1.15)
        return (0, -2.7, 1.25)
    return (0, -3.0, .22)


def set_bathroom(on, r):
    for i in range(-9, 10):
        for j in range(-14, 2):
            prim("box", (i, j, -.05), (.97, .97, .1), "#e9f4f7" if (i + j) % 2 else "#8fd3dc", rough=.25)
    prim("box", (0, 2.35, 6), (40, .1, 24), "#f3fbfd", rough=.6)
    for i in range(-9, 10):
        for k in range(0, 4):
            prim("rbox", (i * .95, 2.25, .5 + k * .72), (.9, .12, .67), "#63c5d3", rough=.18, bevel=.03)
    prim("rbox", (0, .9, 1.0), (6.4, 2.4, .28), "#fbfbf8", rough=.2, bevel=.09)
    prim("rbox", (0, 1.0, .43), (6.0, 2.1, .9), "#f7b267", rough=.4, bevel=.05)
    for x in (-1.5, 1.5):
        prim("rbox", (x, -.07, .45), (2.7, .08, .72), "#ffc988", bevel=.03)
        prim("ball", (x, -.17, .5), (.17, .17, .17), "#fff6e6")
    prim("cyl", (-.2, 2.12, 4.4), (3.4, 3.4, .16), "#ffffff", (90, 0, 0))
    prim("cyl", (-.2, 2.02, 4.4), (3.0, 3.0, .14), "#bfe6f5", (90, 0, 0), rough=.08)
    prim("rbox", (2.5, 1.5, 1.55), (.5, .5, .8), "#ff7a8a", bevel=.1)
    prim("cyl", (-2.5, 1.5, 1.5), (.55, .55, .7), "#ffffff")
    for a, c in ((-14, "#ff5d5d"), (12, "#4aa3ff")):
        prim("rbox", (-2.5 + a * .008, 1.5, 2.0), (.09, .09, .9), c, (0, a, 0), bevel=.03)
    sun(2.2)
    sky("#e3f6ff", .6)
    return (0, .55, 1.14) if on == "top" else (0, -2.6, 0.)


def set_street(on, r):
    k = 3.2
    prim("box", (0, -12, -.12), (90, 40, .2), "#5b6470", rough=.9)
    prim("box", (0, -7.4, -.02), (90, 7.2, .1), "#c9ced6", rough=.8)
    for i in range(-3, 4):
        put("road_straight", (i * 2 * k, -1.0 * k, -.1 * k), 90, k)
    for i, b in enumerate(("building_B", "building_D", "building_A", "building_G", "building_C", "building_E", "building_H")):
        put(b, ((i - 3) * 2 * k * .98, 1.05 * k, -.1 * k), 0, k)
    for x in (-2.7, 3.2):
        put("streetlight", (x, .28 * k * .4, .02), 0, k * 1.15)
    put("bush", (1.9, .9, 0), 0, k * 1.3)
    put("firehydrant", (-1.9, .4, 0), 0, k * 1.1)
    prim("box", (0, 40, 10), (160, .1, 90), "#6cc0ff", rough=1, glow=1.0)
    for x, z, w in ((-7, 17, 7), (6, 21, 9), (1, 26, 6)):
        for dx, s in ((-.3, .7), (0, 1), (.32, .75)):
            prim("ball", (x + dx * w, 38, z), (w * .55 * s, 1, w * .34 * s), "#ffffff", rough=1, glow=.9)
    sun(4.2, 50, -28)
    sky("#bfe2ff", .75)
    if on == "top":
        prim("cyl", (0, -2.6, .35), (3.2, 3.2, .7), "#f4f1ea")
        return (0, -2.6, .7)
    return (0, -2.6, .02)


def tree(x, y, s, col="#3fae4a"):
    prim("cyl", (x, y, .55 * s), (.34 * s, .34 * s, 1.2 * s), "#a4683a")
    for z, w in ((1.45, 1.7), (2.15, 1.35), (2.75, .95)):
        prim("ball", (x, y, z * s), (w * s, w * s, w * .85 * s), col, rough=.6)


def set_nature(on, r):
    prim("cyl", (0, 0, -.5), (60, 60, 1), "#7ccf4f", rough=.8)
    for x, y, w, h, c in ((-9, 15, 18, 9, "#5cbb4a"), (9, 19, 22, 12, "#4aa955"), (0, 26, 30, 15, "#6fc3a0")):
        prim("ball", (x, y, -.6), (w, 8, h), c, rough=.9)
    for x, y, s in ((-3.6, 3.2, 1.25), (3.9, 4.0, 1.5), (-6.4, 6.5, 1.7), (6.9, 8, 1.8), (1.6, 9, 1.4)):
        tree(x, y, s, r.choice(("#3fae4a", "#58bd4e", "#2f9f55")))
    for i in range(26):
        a, d = r.uniform(-1, 1), r.uniform(-3.4, 5)
        x = a * (3.4 + max(0, d))
        if abs(x) < 1.5 and d < 0:
            continue
        prim("ball", (x, d, .1), (.2, .2, .2), r.choice(("#ffd93d", "#ff7ab8", "#ffffff", "#ff8c42")), rough=.6)
        prim("cyl", (x, d, .02), (.05, .05, .2), "#3f9a3f")
    prim("box", (0, 45, 14), (170, .1, 90), "#69bfff", rough=1, glow=1.0)
    for x, z, w in ((-9, 20, 9), (8, 26, 11), (0, 33, 8)):
        for dx, s in ((-.3, .7), (0, 1), (.32, .75)):
            prim("ball", (x + dx * w, 43, z), (w * .55 * s, 1, w * .34 * s), "#ffffff", rough=1, glow=.9)
    sun(4.4, 48, -30)
    sky("#cbe8ff", .7)
    if on == "top":
        prim("cyl", (0, -2.4, .4), (3.0, 3.0, .9), "#a4683a", rough=.7)
        prim("cyl", (0, -2.4, .87), (2.7, 2.7, .06), "#e8bd84", rough=.6)
        return (0, -2.4, .9)
    return (0, -2.6, 0.)


def set_space(on, r):
    prim("box", (0, 40, 6), (170, .1, 130), "#141a4a", rough=1, glow=.55)
    for i in range(130):
        s = r.choice((.12, .16, .22, .34))
        prim("ball", (r.uniform(-15, 15), 34, r.uniform(-13, 34)), (s, s, s), r.choice(("#ffffff", "#ffe9a8", "#bcd4ff")), glow=3.2)
    for x, y, z, w, c in ((-3.6, 20, 8.2, 2.6, "#ff9f5a"), (3.7, 24, 7.0, 3.6, "#8a6bff"), (-1.2, 26, 10.9, 1.2, "#58d0c8")):
        prim("ball", (x, y, z), (w, w, w), c, rough=.5, glow=.25)
    prim("torus", (3.7, 24, 7.0), (6.6, 6.6, 1.2), "#ffd27a", (62, 18, 0), rough=.5, glow=.3)
    prim("ball", (0, -1.8, -9.05), (18, 18, 18), "#b9bfd6", rough=.85)
    for i in range(16):
        a, d = r.uniform(0, 6.28), r.uniform(1.6, 4.4)
        x, y = math.cos(a) * d, -1.8 + math.sin(a) * d
        z = -9.05 + math.sqrt(max(0, 81 - x * x - (y + 1.8) ** 2))
        w = r.uniform(.35, .9)
        prim("cyl", (x, y, z), (w, w, .07), "#98a0bd", rough=.9)
    sun(2.2, 48, -34, (1, .96, .9))
    sky("#5a6bd0", .35)
    if on == "top":
        prim("cyl", (0, -2.4, .3), (3.0, 3.0, .62), "#e8ebf7", rough=.3)
        prim("torus", (0, -2.4, .5), (3.9, 3.9, .7), "#5ad1ff", glow=1.5)
        return (0, -2.4, .6)
    return (0, -2.4, -.07)


STUDIO = {"blue": ("#3d8bff", "#ffd23f"), "yellow": ("#ffc52e", "#ff6b4a"), "pink": ("#ff7fae", "#ffe066"),
          "green": ("#35c48b", "#fff3c9"), "purple": ("#8a68f0", "#ffcf4a"), "orange": ("#ff8a3d", "#fff0c4")}


def set_studio(on, r, colour="blue"):
    back, accent = STUDIO.get(colour, STUDIO["blue"])
    prim("box", (0, -4, -.05), (60, 26, .1), back, rough=.6)
    prim("box", (0, 8.6, 12), (60, .1, 40), back, rough=.7)
    c = prim("cyl", (0, 7.35, 1.2), (2.5, 2.5, 60), back, (0, 90, 0), rough=.7, bevel=0)
    c.scale = (1, 1, 1)
    for x, y, w, h in ((-4.3, 3.6, 1.7, 3.0), (4.5, 4.2, 2.1, 4.4), (-6.6, 5.4, 2.0, 5.4), (2.7, 6.0, 1.5, 6.6)):
        prim("rbox", (x, y, h / 2), (w, 1.2, h), accent if x > 0 else "#ffffff", rough=.4, bevel=.16)
    for x, y, z, w in ((-3.2, 4.6, 6.3, 1.3), (3.7, 5.2, 7.9, 1.0), (-.8, 6.4, 8.8, .8), (1.7, 4.7, 5.2, .6)):
        prim("ball", (x, y, z), (w, w, w), "#ffffff" if x > 0 else accent, rough=.25)
    sun(1.6, 50, -25)
    sky("#ffffff", .55)
    if on == "top":
        prim("cyl", (0, -2.4, .3), (3.3, 3.3, .6), "#ffffff", rough=.25)
        prim("cyl", (0, -2.4, .62), (2.9, 2.9, .06), accent, rough=.35)
        return (0, -2.4, .65)
    return (0, -2.4, 0.)


SETS = {"kitchen": set_kitchen, "living": set_living, "bedroom": set_bedroom, "bathroom": set_bathroom,
        "street": set_street, "nature": set_nature, "space": set_space, "studio": set_studio}


# ----------------------------------------------------------------------------- things and faces

def bounds(objs):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    p = [o.matrix_world @ Vector(c) for o in objs for c in o.evaluated_get(dg).bound_box]
    return Vector([min(v[i] for v in p) for i in range(3)]), Vector([max(v[i] for v in p) for i in range(3)])


# arms: (forward swing, out to the side) for left and right; legs: forward swing; lean of the body and head
POSES = {"stand": ((0, 7), (0, 7), 0, 0, 0), "cheer": ((0, 158), (0, 158), 0, 0, 0), "point": ((0, 7), (-86, 4), 0, 0, 0),
         "shrug": ((-42, 48), (-42, 48), 0, 0, 8), "walk": ((34, 8), (-34, 8), 26, 0, 0), "walk2": ((-34, 8), (34, 8), -26, 0, 0),
         "scared": ((-138, 16), (-138, 16), 0, -5, 0), "hips": ((26, 40), (26, 40), 0, 0, 0), "wave": ((0, 7), (0, 146), 0, 0, 6),
         "wave2": ((0, 7), (0, 166), 0, 0, 6), "carry": ((-78, 3), (-78, 3), 0, 0, 0), "think": ((0, 7), (-126, -14), 0, 0, 9),
         "sit": ((-28, 6), (-28, 6), "sit", 0, 0), "sad": ((8, 3), (8, 3), 0, 9, 0)}
SKINS = {"light": "#ffcfa3", "tan": "#eab07c", "brown": "#b9764a", "dark": "#7d4b2f"}


def kid(k):
    """Our own blocky toy person: a big soft head, a chunky body, simple hands. {"shirt", "pants", "skin", "hair",
    "hair_color", "shoes", "pose"}. Returns (objects, head) so the face goes on the head."""
    skin = SKINS.get(k.get("skin", "tan"), k.get("skin", "#eab07c"))
    shirt, pants, shoes = k.get("shirt", "#ff5a4d"), k.get("pants", "#3d5a98"), k.get("shoes", "#ffffff")
    hc = k.get("hair_color", "#4a2c1d")
    (lf, ls), (rf, rs), leg, lean, tilt = POSES[k.get("pose", "stand")]
    out = []

    def limb(pivot, fwd, side, pieces):
        e = bpy.data.objects.new("joint", None)
        S.collection.objects.link(e)
        e.location, e.rotation_euler = pivot, (math.radians(fwd), math.radians(side), 0)
        for kind, at, size, col in pieces:
            o = prim(kind, at, size, col, rough=.32, bevel=.24 * min(size) if kind == "rbox" else None)
            o.parent = e
            out.append(o)
        return e
    sit = leg == "sit"
    drop = .62 if sit else 0.
    joints = []
    for sx, sw in ((-1, 1), (1, -1)):
        joints.append(limb((sx * .31, 0, 1.02 - drop), -86 if sit else sw * leg, 0,
                           [("rbox", (0, 0, -.42), (.56, .58, .92), pants), ("rbox", (0, -.07, -.9), (.6, .78, .27), shoes)]))
    top = limb((0, 0, 1.0 - drop), lean, 0, [("rbox", (0, 0, .62), (1.24, .68, 1.3), shirt)])
    joints.append(top)
    if k.get("badge"):
        o = prim("rbox", (0, -.35, .78), (.42, .06, .42), k["badge"], bevel=.05)
        o.parent = top
        out.append(o)
    for sx, f, sd in ((-1, lf, ls), (1, rf, rs)):
        a = limb((sx * .82, 0, 1.14), f, -sx * sd, [("rbox", (0, 0, -.27), (.42, .5, .72), shirt), ("rbox", (0, 0, -.76), (.38, .44, .44), skin)])
        a.parent = top
        joints.append(a)
    h = limb((0, 0, 1.28), 0, tilt, [("rbox", (0, 0, .66), (1.42, 1.2, 1.24), skin)])
    h.parent = top
    head = out[-1]
    hair = {"short": [("rbox", (0, .06, 1.24), (1.54, 1.3, .42), 0), ("rbox", (0, .42, .86), (1.54, .56, .9), 0), ("rbox", (-.3, -.58, 1.2), (.86, .26, .32), 14), ("rbox", (.42, -.56, 1.24), (.6, .24, .26), -10)],
            "curly": [("ball", (x, y, z), (.62, .62, .6), 0) for x, y, z in ((-.58, -.34, 1.2), (-.2, -.5, 1.32), (.22, -.5, 1.32), (.58, -.34, 1.2), (-.66, .1, 1.1), (.66, .1, 1.1), (-.34, 0, 1.46), (.34, 0, 1.46), (0, .4, 1.36), (-.56, .46, .92), (.56, .46, .92), (0, .56, .9))],
            "long": [("rbox", (0, .06, 1.24), (1.58, 1.34, .4), 0), ("rbox", (0, .5, .42), (1.62, .44, 1.7), 0), ("rbox", (-.74, .1, .56), (.24, .9, 1.4), 0), ("rbox", (.74, .1, .56), (.24, .9, 1.4), 0), ("rbox", (-.22, -.58, 1.22), (1.06, .22, .3), 8)],
            "bun": [("rbox", (0, .06, 1.22), (1.54, 1.3, .38), 0), ("rbox", (0, .46, .9), (1.54, .5, .8), 0), ("ball", (0, .2, 1.62), (.66, .66, .62), 0)],
            "tophat": [("cyl", (0, .02, 1.3), (1.95, 1.95, .12), 0), ("cyl", (0, .02, 1.78), (1.3, 1.3, .95), 0)],
            "cap": [("rbox", (0, .04, 1.26), (1.54, 1.3, .44), 0), ("rbox", (0, -.82, 1.12), (1.2, .62, .12), 0)], "none": []}[k.get("hair", "short")]
    for kind, at, size, turn in hair:
        o = prim(kind, at, size, hc, (0, turn, 0), rough=.45, bevel=.2 * min(size) if kind == "rbox" else None)
        o.parent = h
        out.append(o)
    e = bpy.data.objects.new("thing", None)
    S.collection.objects.link(e)
    for j in joints:
        if j.parent is None:
            j.parent = e
    e.rotation_euler = (0, 0, math.radians(float(k.get("turn", 0))))
    bpy.context.view_layer.update()
    return out, head


def build(thing, at, width):
    """A model by name, a kid, or a thing made of parts, scaled to `width` and standing on `at`."""
    if thing.get("kid"):
        objs, head = kid({**thing["kid"], "turn": thing.get("turn", 0)})
        objs[0]["face_on"] = head.name
    elif thing.get("model"):
        objs = put(thing["model"], (0, 0, 0), float(thing.get("turn", 0)), 1., thing.get("color"))
    else:
        objs = [words3d(p["text"], p["at"], p["size"][0], p.get("color", "#ffffff"), p.get("rot", (0, 0, 0))) if p.get("shape") == "text" else
                prim(p.get("shape", "rbox"), p["at"], p["size"], p.get("color", "#ff6b4a"), p.get("rot", (0, 0, 0)),
                     float(p.get("rough", .3)), float(p.get("glow", 0))) for p in thing["parts"]]
        e = bpy.data.objects.new("thing", None)
        S.collection.objects.link(e)
        e.rotation_euler = (0, 0, math.radians(float(thing.get("turn", 0))))
        for o in objs:
            o.parent = e
    lo, hi = bounds(objs)
    root = objs[0]
    while root.parent:
        root = root.parent
    if thing.get("kid"):        # every pose the same size
        k = width * float(thing.get("scale", 1)) / 2.95
    else:
        k = width * float(thing.get("scale", 1)) / max(hi.x - lo.x, .72 * (hi.z - lo.z), .5 * (hi.y - lo.y), 1e-3)
    root.scale = [s * k for s in root.scale]
    lo, hi = bounds(objs)
    if thing.get("kid"):
        root.location = Vector((at[0], at[1], at[2] - lo.z + root.location.z))
    else:
        root.location = Vector(root.location) + Vector((at[0] - (lo.x + hi.x) / 2, at[1] - (lo.y + hi.y) / 2, at[2] - lo.z))
    bpy.context.view_layer.update()
    return objs


def front(objs, x, z, default):
    """Where the thing's front surface is at (x, z): faces sit on it, not in the air."""
    dg = bpy.context.evaluated_depsgraph_get()
    best = None
    for o in objs:
        ev = o.evaluated_get(dg)
        inv = o.matrix_world.inverted()
        a, d = inv @ Vector((x, -60, z)), inv.to_3x3() @ Vector((0, 1, 0))
        ok, hit, *_ = ev.ray_cast(a, d.normalized())
        if ok:
            y = (o.matrix_world @ hit).y
            best = y if best is None else min(best, y)
    return default if best is None else best


def curve(x, y, z, w, h, t, col=INK):
    cu = bpy.data.curves.new("c", "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = "3D", t, 6, True
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(2)
    for p, (a, b) in zip(sp.bezier_points, ((-w, 0), (0, -h), (w, 0))):
        p.co = (x + a, y, z + b)
        p.handle_left_type = p.handle_right_type = "AUTO"
    o = bpy.data.objects.new("c", cu)
    S.collection.objects.link(o)
    cu.materials.append(mat(col, .2))
    return o


def face(objs, mood, fx, fy, fs, blink=False):
    if "face_on" in objs[0]:
        objs, fy, fs = [bpy.data.objects[objs[0]["face_on"]]], .42, fs * 1.32
    lo, hi = bounds(objs)
    w, h = hi.x - lo.x, hi.z - lo.z
    k = min(.42 * w, 1.1 * h) * fs
    cx, cz = (lo.x + hi.x) / 2 + fx * w, lo.z + fy * h + .12 * k
    y0 = lo.y
    out = []

    def surf(x, z):
        return front(objs, x, z, y0)

    def ell(x, z, dy, r, col, rough=.3, glow=0.):
        out.append(prim("ball", (x, surf(x, z) + dy * k, z), [2 * a * k for a in r], col, rough=rough, glow=glow))
    big = 1.16 if mood == "shock" else 1.
    for s in (-1, 1):
        ex = cx + s * .24 * k
        if blink or mood == "sleepy":
            out.append(curve(ex, surf(ex, cz) - .04 * k, cz, .12 * k, .05 * k, .022 * k))
        else:
            ey = surf(ex, cz)
            out.append(prim("ball", (ex, ey, cz), [2 * k * a * big for a in (.155, .07, .18)], WHITE, rough=.12))
            pr = .85 if mood == "shock" else 1.
            out.append(prim("ball", (ex + .012 * k, ey - .058 * k * big, cz - .015 * k), [2 * k * a * pr for a in (.088, .034, .1)], INK, rough=.08))
            out.append(prim("ball", (ex + .045 * k, ey - .09 * k * big, cz + .035 * k), [2 * k * a for a in (.028, .012, .028)], WHITE, rough=.1, glow=.6))
        ell(cx + s * .45 * k, cz - .2 * k, 0., (.075, .028, .045), CHEEK, .5)
        tilt = {"shock": 14, "worry": 16, "sad": 18, "angry": -20}.get(mood)
        if tilt and not blink:
            bz = cz + (.3 if mood == "shock" else .27) * k
            out.append(prim("rbox", (ex, surf(ex, bz) - .05 * k, bz), (.19 * k, .05 * k, .045 * k), INK, (0, s * tilt, 0), bevel=.014 * k))
    mz = cz - .25 * k
    my = surf(cx, mz)
    if mood == "shock":
        ell(cx, mz - .02 * k, -.01, (.075, .03, .1), INK, .1)
    elif mood in ("worry", "sad", "angry"):
        out.append(curve(cx, my - .03 * k, mz - .06 * k, .11 * k, -.07 * k, .022 * k))
    elif mood in ("calm", "sleepy"):
        out.append(curve(cx, my - .03 * k, mz + .02 * k, .11 * k, .06 * k, .022 * k))
    else:
        ell(cx, mz, -.005, (.13, .03, .1), INK, .2)
        out.append(prim("ball", (cx, my - .035 * k, mz - .05 * k), [2 * k * a for a in (.07, .012, .04)], "#f27a7c", rough=.4))
    return out


CAMS = {"hero": (9, 4, 1.), "close": (7, -6, .80), "low": (-1, 5, 1.), "high": (30, -4, 1.06), "wide": (11, 5, 1.55)}


def frame_camera(lo, hi, cam, fill):
    """Point the camera so the hero fills the frame: about 85% of the width, never over 42% of the height, its
    middle a little below the centre, clear of the hook on top and the captions underneath."""
    up, side, k = CAMS[cam]
    lens, tv = 50., 18 / 50.
    th = tv * 1080 / 1920
    c = (lo + hi) / 2
    w, h, depth = hi.x - lo.x, hi.z - lo.z, hi.y - lo.y
    a, b = math.radians(up), math.radians(side)
    seen_h = h * math.cos(a) + depth * abs(math.sin(a))
    d = max(w / (2 * th * .86 * fill), seen_h / (2 * tv * .42 * fill)) * k + depth / 2
    dv = Vector((math.sin(b) * math.cos(a), -math.cos(b) * math.cos(a), math.sin(a)))
    cd = bpy.data.cameras.new("c")
    o = bpy.data.objects.new("c", cd)
    S.collection.objects.link(o)
    S.camera = o
    o.location = c + dv * d
    if o.location.z < .35:
        o.location.z = .35
    o.rotation_euler = (c - o.location).to_track_quat("-Z", "Y").to_euler()
    cd.lens, cd.shift_y, cd.clip_end = lens, .035, 400
    cd.dof.use_dof, cd.dof.focus_distance, cd.dof.aperture_fstop = True, d - depth / 2, 1.5 * max(.6, d / 6)
    bpy.context.view_layer.update()


def px(p):
    v = world_to_camera_view(S, S.camera, Vector(p))
    return [v.x * 1080, (1 - v.y) * 1920]


def box2d(objs):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    q = [px(o.matrix_world @ Vector(c)) for o in objs for c in o.evaluated_get(dg).bound_box]
    return [min(a[0] for a in q), min(a[1] for a in q), max(a[0] for a in q), max(a[1] for a in q)]


def render(path, cut=None, unseen=(), gone=()):
    """cut=None: the whole picture, minus `unseen` (they still cast shadows) and `gone` (not there at all).
    cut=set: only those objects on a see-through background, lit by everything else."""
    for o in S.objects:
        if o.type in ("MESH", "CURVE"):
            away = o in gone
            o.visible_camera = not away and (o in cut if cut is not None else o not in unseen)
            o.visible_shadow = o.visible_diffuse = o.visible_glossy = not away
    r = S.render
    r.film_transparent = r.use_border = cut is not None
    r.use_crop_to_border = False
    if cut is not None:
        x0, y0, x1, y1 = box2d(list(cut))
        r.border_min_x, r.border_max_x = max(0, x0 / 1080 - .03), min(1, x1 / 1080 + .03)
        r.border_min_y, r.border_max_y = max(0, 1 - y1 / 1920 - .02), min(1, 1 - y0 / 1920 + .02)
    r.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def shot(s, out, q):
    done = out / f"{s['id']}.json"
    if done.exists():
        return
    t0 = time.time()
    reset(q)
    r = random.Random(s.get("seed", 1))
    kw = {"colour": s["colour"]} if s["set"] == "studio" and s.get("colour") else {}
    at = SETS[s["set"]](s.get("on", "top"), r, **kw)
    key_lights(at, .55 if s["set"] in ("street", "nature") else .8 if s["set"] == "space" else 1.)
    size = 2.45 if s.get("on", "top") == "top" else 3.0
    poses = s["hero"].get("poses") if s["hero"].get("kid") else None
    bodies = [build({**s["hero"], "kid": {**s["hero"]["kid"], "pose": p}}, at, size) for p in poses] if poses else [build(s["hero"], at, size)]
    hero = bodies[0]
    for p in s.get("props", []):
        x, y = p.get("at", [1.6, .4])
        objs = build(p, (at[0] + x, at[1] + y, at[2]), float(p.get("size", 1.)))
        if p.get("mood"):
            pf = p["face"] if isinstance(p.get("face"), dict) else {}
            face(objs, p["mood"], float(pf.get("x", 0)), float(pf.get("y", .45)), float(pf.get("size", 1)))
    items = []
    for it in s.get("items", []):
        x, y = it.get("at", [0, -.6])
        objs = build(it, (at[0] + x, at[1] + y, at[2]), float(it.get("size", 1.1)))
        for other in [hero] + items:        # things that would sink into each other are moved apart, sideways
            (a0, a1), (b0, b1) = bounds(objs), bounds(other)
            if min(a1.x, b1.x) > max(a0.x, b0.x) and min(a1.y, b1.y) > max(a0.y, b0.y):
                root = objs[0]
                while root.parent:
                    root = root.parent
                root.location.x += (b1.x - a0.x + .06) if x >= (b0.x + b1.x) / 2 - at[0] else -(a1.x - b0.x + .06)
        items.append(objs)
    lo, hi = bounds([o for b in bodies + items for o in b])
    portrait = bool(s["hero"].get("kid")) and s.get("cam") == "close"
    if portrait:        # a person up close: head and shoulders, not the whole body made bigger
        h0, h1 = bounds([bpy.data.objects[hero[0]["face_on"]]])
        lo, hi = Vector((h0.x - .1, h0.y, h0.z - (h1.z - h0.z) * .55)), Vector((h1.x + .1, h1.y, h1.z + (h1.z - h0.z) * .12))
    frame_camera(lo, hi, s.get("cam", "hero"), float(s.get("fill", 1)))
    f = s["hero"].get("face")
    looks = {}      # picture name -> (body, face)
    for n, body in enumerate(bodies):
        tail = f"@{n}" if n else ""
        if not f:
            looks["plain" + tail] = (body, [])
            continue
        g = f if isinstance(f, dict) else {}
        for m in s["moods"]:
            for bl in (False, True) if m == s["moods"][-1] and m != "sleepy" and not n else (False,):
                looks[m + tail + ("~blink" if bl else "")] = (body, face(body, m, float(g.get("x", 0)), float(g.get("y", .45)), float(g.get("size", 1)), bl))
    alli = {o for i in items for o in i}
    everyone = {o for b, v in looks.values() for o in list(b) + list(v)}
    body, first = next(iter(looks.values()))
    seen = set(body) | set(first)
    meta = {"hero": box2d(hero), "items": [box2d(i) for i in items], "poses": len(bodies), "portrait": portrait}
    render(out / f"{s['id']}_plate.png", unseen=seen, gone=(everyone - seen) | alli)
    for name, (body, fc) in looks.items():
        now = set(body) | set(fc)
        render(out / f"{s['id']}_{name}.png", cut=now, gone=(everyone - now) | alli)
    for i, objs in enumerate(items):
        render(out / f"{s['id']}_i{i}.png", cut=set(objs), gone=(alli - set(objs)) | (everyone - seen))
    meta["seconds"] = round(time.time() - t0, 1)
    done.write_text(json.dumps(meta))
    print(f"  shot {s['id']} {meta['seconds']}s", flush=True)


GERMS = ("#7ddb5a", "#c06bf0", "#ff9a3d")


def germs(out, q):
    for n, col in enumerate(GERMS):
        p = out / f"germ_{n}.png"
        if p.exists():
            continue
        reset(q)
        S.render.resolution_x = S.render.resolution_y = 640
        S.render.resolution_percentage = 100
        o = [prim("ball", (0, 0, 0), (2, 1.9, 1.9), col, rough=.3)]
        for i in range(26):
            y = 1 - 2 * (i + .5) / 26
            ring, a = math.sqrt(1 - y * y), i * 2.39996
            v = Vector((ring * math.cos(a), y, ring * math.sin(a)))
            if v.y < -.62:
                continue
            e = [math.degrees(x) for x in v.to_track_quat("Z", "Y").to_euler()]
            o += [prim("cone", v * 1.08, (.26, .26, .34), col, e), prim("ball", v * 1.27, (.2, .2, .2), col)]
        for s in (-1, 1):
            o += [prim("ball", (s * .34, -.84, .2), (.54, .32, .6), WHITE, rough=.12), prim("ball", (s * .3, -.985, .17), (.26, .12, .3), INK, rough=.08),
                  prim("ball", (s * .3 + .05, -1.045, .24), (.08, .04, .08), WHITE, glow=.6), prim("rbox", (s * .34, -1., .5), (.42, .09, .09), INK, (0, -s * 22, 0), bevel=.03)]
        o.append(prim("ball", (0, -.88, -.3), (.6, .2, .3), INK, rough=.2))
        o += [prim("rbox", (s, -.97, -.21), (.1, .04, .1), WHITE, bevel=.02) for s in (-.12, .12)]
        area((-3, -4, 4), (0, 0, 0), 260, 2, (1, .95, .88))
        area((4, -2, 1), (0, 0, 0), 110, 2, (.7, .85, 1))
        area((0, 3, 3), (0, 0, 0), 160, 2, (1, 1, 1))
        cd = bpy.data.cameras.new("c")
        c = bpy.data.objects.new("c", cd)
        S.collection.objects.link(c)
        S.camera = c
        c.location, cd.lens = (0, -7, .2), 62
        c.rotation_euler = (Vector((0, 0, 0)) - c.location).to_track_quat("-Z", "Y").to_euler()
        S.render.film_transparent, S.render.use_border = True, False
        S.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    job = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    out_dir = Path(job["out"])
    out_dir.mkdir(parents=True, exist_ok=True)
    if job.get("germs"):
        germs(out_dir, job["quality"])
    for sh in job["shots"]:
        shot(sh, out_dir, job["quality"])
    print("ALLDONE", flush=True)
