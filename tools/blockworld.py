"""Blocky 3D world renderer (headless OpenGL through Mesa's software driver, no GPU needed).

Everything is drawn from a handful of meshes (box, rounded box, head, cylinder, sphere, wedge)
with flat plastic colours, a low sun with soft shadows, sky gradient, fog and a few point lights:
the toy-brick look of the blocky story videos. Characters are original blocky figures (no game
assets, logos or known characters).

Used by tools/block_story.py. Y is up; one unit is about one fifth of a character's height.
"""
import math
import os

import numpy as np

# ----------------------------------------------------------------------------- math


def perspective(fovy_deg, aspect, near, far):
    f = 1.0 / math.tan(math.radians(fovy_deg) / 2)
    m = np.zeros((4, 4), dtype="f4")
    m[0, 0] = f / aspect
    m[1, 1] = f
    m[2, 2] = (far + near) / (near - far)
    m[2, 3] = 2 * far * near / (near - far)
    m[3, 2] = -1
    return m


def ortho(l, r, b, t, n, f):
    m = np.eye(4, dtype="f4")
    m[0, 0] = 2 / (r - l)
    m[1, 1] = 2 / (t - b)
    m[2, 2] = -2 / (f - n)
    m[0, 3] = -(r + l) / (r - l)
    m[1, 3] = -(t + b) / (t - b)
    m[2, 3] = -(f + n) / (f - n)
    return m


def look_at(eye, target, up=(0, 1, 0)):
    eye, target, up = (np.asarray(v, dtype="f8") for v in (eye, target, up))
    f = target - eye
    f /= np.linalg.norm(f) + 1e-9
    s = np.cross(f, up)
    if np.linalg.norm(s) < 1e-6:
        s = np.cross(f, (0, 0, 1))
    s /= np.linalg.norm(s)
    u = np.cross(s, f)
    m = np.eye(4, dtype="f4")
    m[0, :3], m[1, :3], m[2, :3] = s, u, -f
    m[0, 3], m[1, 3], m[2, 3] = -s @ eye, -u @ eye, f @ eye
    return m


def T(x, y, z):
    m = np.eye(4, dtype="f4")
    m[:3, 3] = (x, y, z)
    return m


def S(x, y=None, z=None):
    y = x if y is None else y
    z = x if z is None else z
    return np.diag([x, y, z, 1]).astype("f4")


def RX(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0, 0], [0, c, -s, 0], [0, s, c, 0], [0, 0, 0, 1]], dtype="f4")


def RY(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s, 0], [0, 1, 0, 0], [-s, 0, c, 0], [0, 0, 0, 1]], dtype="f4")


def RZ(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0, 0], [s, c, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]], dtype="f4")


def hexrgb(c, default=(0.6, 0.6, 0.6)):
    if c is None:
        return default
    if isinstance(c, (list, tuple)):
        return tuple(float(v) for v in c[:3])
    c = str(c).lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    try:
        return tuple(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))
    except ValueError:
        return default


def shade(rgb, k):
    return tuple(max(0.0, min(1.0, v * k)) for v in rgb)


def mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


# ----------------------------------------------------------------------------- meshes

def _box_grid(n, rounding):
    """Unit box [-0.5, 0.5]^3 as a grid per face; rounding>0 rounds the edges (radius in units
    of the half size). Returns (vertices[pos3, normal3, uv2], indices)."""
    verts, idx = [], []
    faces = [((0, 0, 1), (1, 0, 0), (0, 1, 0)), ((0, 0, -1), (-1, 0, 0), (0, 1, 0)),
             ((1, 0, 0), (0, 0, -1), (0, 1, 0)), ((-1, 0, 0), (0, 0, 1), (0, 1, 0)),
             ((0, 1, 0), (1, 0, 0), (0, 0, -1)), ((0, -1, 0), (1, 0, 0), (0, 0, 1))]
    r = rounding
    for nrm, uax, vax in faces:
        nrm, uax, vax = (np.array(v, dtype="f8") for v in (nrm, uax, vax))
        base = len(verts)
        for j in range(n + 1):
            for i in range(n + 1):
                u, v = i / n, j / n
                p = nrm + uax * (2 * u - 1) + vax * (2 * v - 1)  # on the [-1,1] cube
                if r > 0:
                    inner = np.clip(p, -1 + r, 1 - r)
                    d = p - inner
                    ln = np.linalg.norm(d)
                    nn = d / ln if ln > 1e-9 else nrm
                    pos = inner + nn * r
                else:
                    pos, nn = p, nrm
                verts.append((*(pos * 0.5), *nn, u, v))
        for j in range(n):
            for i in range(n):
                a = base + j * (n + 1) + i
                idx += [a, a + 1, a + n + 2, a, a + n + 2, a + n + 1]
    return np.array(verts, dtype="f4"), np.array(idx, dtype="i4")


def _cylinder(seg=20):
    verts, idx = [], []
    for k in range(seg + 1):
        a = 2 * math.pi * k / seg
        x, z = math.cos(a) * 0.5, math.sin(a) * 0.5
        verts.append((x, -0.5, z, x * 2, 0, z * 2, k / seg, 0))
        verts.append((x, 0.5, z, x * 2, 0, z * 2, k / seg, 1))
    for k in range(seg):
        a = 2 * k
        idx += [a, a + 1, a + 3, a, a + 3, a + 2]
    for y, ny in ((0.5, 1), (-0.5, -1)):
        c = len(verts)
        verts.append((0, y, 0, 0, ny, 0, 0.5, 0.5))
        for k in range(seg + 1):
            a = 2 * math.pi * k / seg
            verts.append((math.cos(a) * 0.5, y, math.sin(a) * 0.5, 0, ny, 0,
                          0.5 + math.cos(a) * 0.5, 0.5 + math.sin(a) * 0.5))
        for k in range(seg):
            idx += [c, c + 1 + k, c + 2 + k]
    return np.array(verts, dtype="f4"), np.array(idx, dtype="i4")


def _sphere(seg=16, rings=10):
    verts, idx = [], []
    for j in range(rings + 1):
        th = math.pi * j / rings
        for i in range(seg + 1):
            ph = 2 * math.pi * i / seg
            x, y, z = math.sin(th) * math.cos(ph), math.cos(th), math.sin(th) * math.sin(ph)
            verts.append((x * 0.5, y * 0.5, z * 0.5, x, y, z, i / seg, j / rings))
    for j in range(rings):
        for i in range(seg):
            a = j * (seg + 1) + i
            idx += [a, a + seg + 1, a + 1, a + 1, a + seg + 1, a + seg + 2]
    return np.array(verts, dtype="f4"), np.array(idx, dtype="i4")


def _wedge():
    """Ramp/roof piece: full height at -z, zero at +z (a triangular prism)."""
    P = [(-.5, -.5, -.5), (.5, -.5, -.5), (.5, .5, -.5), (-.5, .5, -.5), (-.5, -.5, .5), (.5, -.5, .5)]
    tris = [((0, 3, 2, 1), (0, 0, -1)), ((0, 1, 5, 4), (0, -1, 0)), ((3, 4, 5, 2), (0, .7071, .7071)),
            ((0, 4, 3, None), (-1, 0, 0)), ((1, 2, 5, None), (1, 0, 0))]
    verts, idx = [], []
    for q, n in tris:
        base = len(verts)
        pts = [p for p in q if p is not None]
        uvs = [(0, 0), (1, 0), (1, 1), (0, 1)]
        for k, p in enumerate(pts):
            verts.append((*P[p], *n, *uvs[k]))
        idx += [base, base + 1, base + 2] + ([base, base + 2, base + 3] if len(pts) == 4 else [])
    return np.array(verts, dtype="f4"), np.array(idx, dtype="i4")


MESHES = ("box", "rbox", "head", "cyl", "sphere", "wedge")

# ----------------------------------------------------------------------------- shaders

VS = """
#version 330
in vec3 in_pos; in vec3 in_norm; in vec2 in_uv;
in vec4 m0; in vec4 m1; in vec4 m2; in vec4 m3; in vec4 in_color; in vec4 in_mat;
uniform mat4 u_vp; uniform mat4 u_lvp;
out vec3 v_world; out vec3 v_norm; out vec2 v_uv; out vec4 v_color; out vec4 v_mat;
out vec4 v_lpos; out float v_front;
void main(){
  mat4 M = mat4(m0, m1, m2, m3);
  vec4 w = M * vec4(in_pos, 1.0);
  vec3 s = vec3(length(m0.xyz), length(m1.xyz), length(m2.xyz)) + 1e-6;
  v_norm = normalize(mat3(M) * (in_norm / (s * s)));
  v_world = w.xyz; v_uv = in_uv; v_color = in_color; v_mat = in_mat;
  v_front = in_norm.z;
  v_lpos = u_lvp * w;
  gl_Position = u_vp * w;
}
"""

FS = """
#version 330
in vec3 v_world; in vec3 v_norm; in vec2 v_uv; in vec4 v_color; in vec4 v_mat;
in vec4 v_lpos; in float v_front;
uniform sampler2DShadow u_shadow; uniform sampler2DArray u_tex;
uniform vec3 u_sun_dir; uniform vec3 u_sun_col; uniform vec3 u_sky_col; uniform vec3 u_gnd_col;
uniform vec3 u_eye; uniform vec3 u_fog_col; uniform vec2 u_fog; uniform float u_shadow_k;
uniform vec4 u_pl_pos[4]; uniform vec4 u_pl_col[4]; uniform int u_npl;
uniform vec2 u_res; uniform float u_vign; uniform vec3 u_grade; uniform float u_fade; uniform vec3 u_fade_col;
uniform float u_sat; uniform float u_contrast;
out vec4 f_color;
float shadow(vec3 n){
  vec3 p = v_lpos.xyz / v_lpos.w * 0.5 + 0.5;
  if (p.x < 0.0 || p.x > 1.0 || p.y < 0.0 || p.y > 1.0 || p.z > 1.0) return 1.0;
  float bias = 0.0012 + 0.002 * (1.0 - max(dot(n, -u_sun_dir), 0.0));
  float s = 0.0; float px = 1.0 / float(textureSize(u_shadow, 0).x);
  s += texture(u_shadow, vec3(p.xy + vec2(-0.7, -0.7) * px * 1.2, p.z - bias));
  s += texture(u_shadow, vec3(p.xy + vec2( 0.7, -0.7) * px * 1.2, p.z - bias));
  s += texture(u_shadow, vec3(p.xy + vec2(-0.7,  0.7) * px * 1.2, p.z - bias));
  s += texture(u_shadow, vec3(p.xy + vec2( 0.7,  0.7) * px * 1.2, p.z - bias));
  return s * 0.25;
}
void main(){
  vec3 n = normalize(v_norm);
  vec3 base = v_color.rgb;
  float emis = v_mat.x; float gloss = v_mat.y; float layer = v_mat.z;
  float temis = 0.0;
  if (layer >= 0.0 && v_front > 0.5) {
    vec4 t = texture(u_tex, vec3(v_uv.x, v_uv.y, layer));
    base = mix(base, t.rgb, t.a);
    if (v_mat.w > 0.5) temis = t.a * v_mat.w;
  }
  vec3 V = normalize(u_eye - v_world);
  float ndl = max(dot(n, -u_sun_dir), 0.0);
  float sh = mix(1.0, shadow(n), u_shadow_k);
  vec3 amb = mix(u_gnd_col, u_sky_col, n.y * 0.5 + 0.5);
  vec3 H = normalize(-u_sun_dir + V);
  float spec = pow(max(dot(n, H), 0.0), 40.0) * gloss;
  vec3 col = base * (amb + u_sun_col * ndl * sh) + u_sun_col * spec * sh;
  for (int i = 0; i < u_npl; i++) {
    vec3 L = u_pl_pos[i].xyz - v_world; float d = length(L); L /= d;
    float att = clamp(1.0 - d / u_pl_pos[i].w, 0.0, 1.0); att *= att;
    col += base * u_pl_col[i].rgb * u_pl_col[i].a * max(dot(n, L), 0.0) * att;
    col += u_pl_col[i].rgb * u_pl_col[i].a * pow(max(dot(n, normalize(L + V)), 0.0), 30.0) * gloss * att;
  }
  float rim = pow(1.0 - max(dot(n, V), 0.0), 3.0) * 0.12;
  col += rim * u_sky_col;
  col = mix(col, base * (1.0 + emis * 0.6), clamp(emis, 0.0, 1.0));
  col = mix(col, base * 1.15, temis);
  float dist = length(u_eye - v_world);
  float fog = clamp((dist - u_fog.x) / max(u_fog.y - u_fog.x, 1e-3), 0.0, 1.0);
  col = mix(col, u_fog_col, fog * (1.0 - clamp(emis, 0.0, 1.0) * 0.6));
  col *= u_grade;
  float l = dot(col, vec3(0.299, 0.587, 0.114));
  col = mix(vec3(l), col, u_sat);
  col = (col - 0.5) * u_contrast + 0.5;
  vec2 q = gl_FragCoord.xy / u_res - 0.5;
  col *= 1.0 - u_vign * dot(q * vec2(1.1, 0.8), q * vec2(1.1, 0.8)) * 2.2;
  col = mix(col, u_fade_col, u_fade);
  f_color = vec4(pow(clamp(col, 0.0, 1.0), vec3(1.0 / 1.12)), 1.0);
}
"""

SHADOW_VS = """
#version 330
in vec3 in_pos; in vec4 m0; in vec4 m1; in vec4 m2; in vec4 m3;
uniform mat4 u_lvp;
void main(){ gl_Position = u_lvp * mat4(m0, m1, m2, m3) * vec4(in_pos, 1.0); }
"""
SHADOW_FS = "#version 330\nvoid main(){}\n"

SKY_VS = """
#version 330
in vec2 in_pos; out vec2 v_p;
void main(){ v_p = in_pos; gl_Position = vec4(in_pos, 0.9999, 1.0); }
"""
SKY_FS = """
#version 330
in vec2 v_p; uniform vec3 u_top; uniform vec3 u_bot; uniform float u_stars; uniform float u_seed;
uniform vec2 u_res; uniform float u_vign; uniform vec3 u_grade; uniform float u_fade; uniform vec3 u_fade_col;
uniform float u_horizon;
out vec4 f_color;
float h(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233)) + u_seed) * 43758.5453); }
void main(){
  float t = clamp((v_p.y * 0.5 + 0.5 - u_horizon) / (1.0 - u_horizon), 0.0, 1.0);
  vec3 c = mix(u_bot, u_top, pow(t, 0.8));
  if (u_stars > 0.0) {
    vec2 g = floor(gl_FragCoord.xy / 3.0);
    float s = h(g);
    if (s > 0.9965) c += vec3(0.9) * u_stars * (0.5 + 0.5 * h(g + 7.0)) * t;
  }
  c *= u_grade;
  vec2 q = gl_FragCoord.xy / u_res - 0.5;
  c *= 1.0 - u_vign * dot(q * vec2(1.1, 0.8), q * vec2(1.1, 0.8)) * 2.2;
  c = mix(c, u_fade_col, u_fade);
  f_color = vec4(pow(clamp(c, 0.0, 1.0), vec3(1.0 / 1.12)), 1.0);
}
"""

INST_FMT = "4f 4f 4f 4f 4f 4f/i"
INST_ATTRS = ("m0", "m1", "m2", "m3", "in_color", "in_mat")


class Renderer:
    """Draw a list of instances [(mesh, 4x4 matrix, rgb, emissive, gloss, tex_layer, tex_emis)]."""

    def __init__(self, width, height, samples=1, layers=96, tex_size=512, shadow_size=1024):
        import moderngl
        self.W, self.H = width, height
        self.ctx = moderngl.create_standalone_context(backend="egl", require=330)
        ctx = self.ctx
        self.prog = ctx.program(vertex_shader=VS, fragment_shader=FS)
        self.sprog = ctx.program(vertex_shader=SHADOW_VS, fragment_shader=SHADOW_FS)
        self.skyprog = ctx.program(vertex_shader=SKY_VS, fragment_shader=SKY_FS)
        meshes = {"box": _box_grid(1, 0), "rbox": _box_grid(3, 0.16), "head": _box_grid(5, 0.42),
                  "cyl": _cylinder(), "sphere": _sphere(), "wedge": _wedge()}
        self.meshes = {}
        bufs = {name: (ctx.buffer(v.tobytes()), ctx.buffer(i.tobytes())) for name, (v, i) in meshes.items()}
        for name in meshes:
            vbo, ibo = bufs[name]
            inst = ctx.buffer(reserve=64 * 4 * 24, dynamic=True)
            vao = ctx.vertex_array(self.prog, [(vbo, "3f 3f 2f", "in_pos", "in_norm", "in_uv"),
                                              (inst, INST_FMT, *INST_ATTRS)], index_buffer=ibo)
            # shadows of rounded boxes are drawn with the plain box: same silhouette, far cheaper
            svbo, sibo = bufs["box"] if name in ("rbox", "head") else (vbo, ibo)
            svao = ctx.vertex_array(self.sprog, [(svbo, "3f 3x4 2x4", "in_pos"),
                                                (inst, "4f 4f 4f 4f 8x4/i", "m0", "m1", "m2", "m3")],
                                    index_buffer=sibo)
            self.meshes[name] = {"vbo": vbo, "ibo": ibo, "inst": inst, "vao": vao, "svao": svao, "cap": 64}
        quad = np.array([-1, -1, 3, -1, -1, 3], dtype="f4")
        self.skyvao = ctx.vertex_array(self.skyprog, [(ctx.buffer(quad.tobytes()), "2f", "in_pos")])
        self.shadow_tex = ctx.depth_texture((shadow_size, shadow_size))
        self.shadow_tex.compare_func = "<="
        self.shadow_tex.repeat_x = self.shadow_tex.repeat_y = False
        self.shadow_fbo = ctx.framebuffer(depth_attachment=self.shadow_tex)
        self.tex = ctx.texture_array((tex_size, tex_size, layers), 4)
        self.tex.build_mipmaps()
        import moderngl as mgl
        self.tex.filter = (mgl.LINEAR_MIPMAP_LINEAR, mgl.LINEAR)
        self.tex_size, self.layers, self.next_layer = tex_size, layers, 0
        self.layer_names = {}
        if samples > 1:
            self.ms_fbo = ctx.framebuffer(color_attachments=[ctx.renderbuffer((width, height), 4, samples=samples)],
                                          depth_attachment=ctx.depth_renderbuffer((width, height), samples=samples))
        else:
            self.ms_fbo = None
        self.out_fbo = ctx.framebuffer(color_attachments=[ctx.renderbuffer((width, height), 4)],
                                       depth_attachment=ctx.depth_renderbuffer((width, height)))
        self._mip_dirty = False

    # -- textures (faces, signs, screens) are RGBA layers of one texture array
    def layer(self, name, make_rgba):
        """Layer index for `name`, creating it from make_rgba() -> HxWx4 uint8 the first time."""
        if name in self.layer_names:
            return self.layer_names[name]
        if self.next_layer >= self.layers:
            return -1
        img = make_rgba()
        s = self.tex_size
        if img.shape[0] != s or img.shape[1] != s:
            import pygame
            surf = pygame.image.frombuffer(np.ascontiguousarray(img).tobytes(), (img.shape[1], img.shape[0]), "RGBA")
            surf = pygame.transform.smoothscale(surf, (s, s))
            img = np.frombuffer(pygame.image.tobytes(surf, "RGBA"), dtype=np.uint8).reshape(s, s, 4)
        idx = self.next_layer
        self.tex.write(np.ascontiguousarray(img[::-1]).tobytes(), viewport=(0, 0, idx, s, s, 1))
        self.next_layer += 1
        self.layer_names[name] = idx
        self._mip_dirty = True
        return idx

    def pack(self, items):
        """items -> {mesh: float32 array (n, 24)}; pack static sets once and pass them to render()."""
        groups = {m: [] for m in self.meshes}
        for it in items:
            groups[it[0]].append(it)
        out = {}
        for name, lst in groups.items():
            if not lst:
                continue
            arr = np.empty((len(lst), 24), dtype="f4")
            for k, (_, M, rgb, emis, gloss, layer, temis) in enumerate(lst):
                arr[k, :16] = M.T.reshape(-1)
                arr[k, 16:19] = rgb
                arr[k, 19] = 1.0
                arr[k, 20:24] = (emis, gloss, layer, temis)
            out[name] = arr
        return out

    def _upload(self, items, static=None, eye=None):
        packed = self.pack(items)
        for name, md in self.meshes.items():
            parts = [p[name] for p in (static or []) if name in p]
            if name in packed:
                parts.append(packed[name])
            n = sum(len(p) for p in parts)
            md["n"] = n
            if not n:
                continue
            arr = parts[0] if len(parts) == 1 else np.concatenate(parts)
            if eye is not None and n > 1:  # front to back: the software rasteriser skips hidden pixels early
                d = np.sum((arr[:, 12:15] - eye) ** 2, axis=1)
                arr = arr[np.argsort(d)]
            data = arr.tobytes()
            if n > md["cap"]:
                md["cap"] = max(n, md["cap"] * 2)
                md["inst"].orphan(md["cap"] * 96)
            md["inst"].write(data)

    def render(self, items, cam, light, static=None):
        """items: instances; cam: dict(eye, target, fov, up); light: dict from LIGHTS + extras.
        Returns raw RGB bytes, bottom row first (flip when encoding)."""
        import moderngl
        ctx = self.ctx
        if self._mip_dirty:
            self.tex.build_mipmaps()
            self._mip_dirty = False
        eye, target = np.asarray(cam["eye"], "f8"), np.asarray(cam["target"], "f8")
        self._upload(items, static, eye.astype("f4"))
        view = look_at(eye, target, cam.get("up", (0, 1, 0)))
        proj = perspective(cam.get("fov", 52), self.W / self.H, 0.15, 700)
        vp = proj @ view
        sun = np.asarray(light["sun_dir"], "f8")
        sun /= np.linalg.norm(sun)
        # shadow camera centred on what we look at, sized to the shot
        span = float(light.get("shadow_span", 26))
        c = target + (eye - target) * 0.25
        lview = look_at(c - sun * 120, c, (0, 1, 0) if abs(sun[1]) < 0.98 else (0, 0, 1))
        lproj = ortho(-span, span, -span, span, 1, 260)
        lvp = lproj @ lview
        # shadow pass
        self.shadow_fbo.use()
        self.shadow_fbo.clear(depth=1.0)
        ctx.enable(moderngl.DEPTH_TEST)
        ctx.disable(moderngl.CULL_FACE)
        self.sprog["u_lvp"].write(lvp.T.tobytes())
        if light.get("shadow", 1.0) > 0:
            for md in self.meshes.values():
                if md.get("n"):
                    md["svao"].render(instances=md["n"])
        fbo = self.ms_fbo or self.out_fbo
        fbo.use()
        fbo.clear(0, 0, 0, 1, depth=1.0)
        common = {"u_res": (self.W, self.H), "u_vign": light.get("vignette", 0.35),
                  "u_grade": tuple(light.get("grade", (1, 1, 1))), "u_fade": float(light.get("fade", 0)),
                  "u_fade_col": tuple(light.get("fade_col", (0, 0, 0)))}
        sp = self.skyprog
        sp["u_top"].value = tuple(light["sky_top"])
        sp["u_bot"].value = tuple(light["sky_bot"])
        sp["u_stars"].value = float(light.get("stars", 0))
        sp["u_seed"].value = 1.0
        sp["u_horizon"].value = float(light.get("horizon", 0.3))
        for k, v in common.items():
            sp[k].value = v
        ctx.disable(moderngl.DEPTH_TEST)
        self.skyvao.render()
        ctx.enable(moderngl.DEPTH_TEST)
        p = self.prog
        p["u_vp"].write(vp.T.tobytes())
        p["u_lvp"].write(lvp.T.tobytes())
        p["u_sun_dir"].value = tuple(sun)
        p["u_sun_col"].value = tuple(light["sun_col"])
        p["u_sky_col"].value = tuple(light["amb_sky"])
        p["u_gnd_col"].value = tuple(light["amb_gnd"])
        p["u_eye"].value = tuple(eye)
        p["u_fog_col"].value = tuple(light.get("fog_col", light["sky_bot"]))
        p["u_fog"].value = tuple(light.get("fog", (60, 260)))
        p["u_shadow_k"].value = float(light.get("shadow", 0.85))
        p["u_sat"].value = float(light.get("sat", 1.08))
        p["u_contrast"].value = float(light.get("contrast", 1.04))
        for k, v in common.items():
            p[k].value = v
        pls = list(light.get("points", []))[:4]
        pos = np.zeros((4, 4), "f4")
        col = np.zeros((4, 4), "f4")
        for i, pl in enumerate(pls):
            pos[i] = (*pl["pos"], pl.get("radius", 14))
            col[i] = (*pl["col"], pl.get("power", 1.0))
        p["u_npl"].value = len(pls)
        p["u_pl_pos"].write(pos.tobytes())
        p["u_pl_col"].write(col.tobytes())
        self.shadow_tex.use(location=0)
        self.tex.use(location=1)
        p["u_shadow"].value = 0
        p["u_tex"].value = 1
        for name in ("head", "rbox", "box", "cyl", "sphere", "wedge"):
            md = self.meshes[name]
            if md.get("n"):
                md["vao"].render(instances=md["n"])
        if self.ms_fbo:
            ctx.copy_framebuffer(self.out_fbo, self.ms_fbo)
        return self.out_fbo.read(components=3, alignment=1)


# ----------------------------------------------------------------------------- lighting presets
# sun_dir points from the sun toward the scene. Colours are linear-ish 0..1.

LIGHTS = {
    "day": dict(sun_dir=(-0.45, -0.62, -0.55), sun_col=(1.05, 0.98, 0.9), amb_sky=(0.46, 0.55, 0.7),
                amb_gnd=(0.3, 0.27, 0.24), sky_top=(0.32, 0.55, 0.92), sky_bot=(0.75, 0.86, 0.97),
                fog=(70, 320)),
    "golden": dict(sun_dir=(-0.7, -0.33, -0.55), sun_col=(1.25, 0.88, 0.6), amb_sky=(0.42, 0.42, 0.55),
                   amb_gnd=(0.32, 0.24, 0.2), sky_top=(0.36, 0.42, 0.72), sky_bot=(1.0, 0.7, 0.45),
                   fog=(60, 300), grade=(1.03, 0.98, 0.93)),
    "sunset": dict(sun_dir=(-0.8, -0.22, -0.5), sun_col=(1.3, 0.62, 0.38), amb_sky=(0.36, 0.3, 0.46),
                   amb_gnd=(0.26, 0.18, 0.18), sky_top=(0.2, 0.18, 0.42), sky_bot=(0.98, 0.48, 0.32),
                   fog=(50, 260)),
    "overcast": dict(sun_dir=(-0.3, -0.85, -0.45), sun_col=(0.55, 0.57, 0.62), amb_sky=(0.48, 0.5, 0.56),
                     amb_gnd=(0.26, 0.26, 0.27), sky_top=(0.42, 0.45, 0.5), sky_bot=(0.62, 0.64, 0.67),
                     fog=(40, 200), shadow=0.35, sat=0.85, vignette=0.45),
    "storm": dict(fill=0.35, sun_dir=(-0.3, -0.85, -0.45), sun_col=(0.38, 0.4, 0.48), amb_sky=(0.3, 0.32, 0.4),
                  amb_gnd=(0.14, 0.14, 0.16), sky_top=(0.16, 0.17, 0.22), sky_bot=(0.3, 0.32, 0.37),
                  fog=(30, 150), shadow=0.3, sat=0.75, vignette=0.6),
    "night": dict(fill=0.55, sun_dir=(0.35, -0.7, -0.4), sun_col=(0.3, 0.36, 0.55), amb_sky=(0.13, 0.16, 0.28),
                  amb_gnd=(0.06, 0.06, 0.09), sky_top=(0.02, 0.03, 0.09), sky_bot=(0.08, 0.1, 0.2),
                  fog=(40, 200), stars=1.0, vignette=0.5),
    "indoor": dict(sun_dir=(-0.35, -0.8, -0.45), sun_col=(0.85, 0.78, 0.66), amb_sky=(0.45, 0.43, 0.42),
                   amb_gnd=(0.27, 0.24, 0.22), sky_top=(0.2, 0.2, 0.22), sky_bot=(0.3, 0.29, 0.28),
                   fog=(60, 220), shadow=0.6),
    "indoor_dark": dict(fill=0.5, sun_dir=(-0.3, -0.85, -0.4), sun_col=(0.5, 0.52, 0.6), amb_sky=(0.26, 0.27, 0.32),
                        amb_gnd=(0.11, 0.11, 0.13), sky_top=(0.04, 0.04, 0.06), sky_bot=(0.07, 0.07, 0.1),
                        fog=(25, 120), fog_col=(0.04, 0.04, 0.06), vignette=0.6, shadow=0.7),
    "horror": dict(fill=0.6, sun_dir=(0.2, -0.85, -0.3), sun_col=(0.42, 0.45, 0.55), amb_sky=(0.2, 0.21, 0.27),
                   amb_gnd=(0.08, 0.08, 0.1), sky_top=(0.02, 0.02, 0.03), sky_bot=(0.05, 0.05, 0.07),
                   fog=(12, 70), fog_col=(0.03, 0.03, 0.04), vignette=0.75, sat=0.8),
    "alarm": dict(fill=0.4, sun_dir=(-0.3, -0.85, -0.4), sun_col=(0.5, 0.2, 0.18), amb_sky=(0.3, 0.12, 0.12),
                  amb_gnd=(0.12, 0.05, 0.05), sky_top=(0.1, 0.02, 0.02), sky_bot=(0.2, 0.04, 0.04),
                  fog=(25, 120), fog_col=(0.12, 0.02, 0.02), vignette=0.6),
    "magic": dict(sun_dir=(-0.4, -0.6, -0.5), sun_col=(0.8, 0.7, 1.1), amb_sky=(0.42, 0.36, 0.62),
                  amb_gnd=(0.2, 0.16, 0.3), sky_top=(0.18, 0.1, 0.4), sky_bot=(0.62, 0.4, 0.8),
                  fog=(50, 240), stars=0.6),
    "void": dict(fill=0.35, sun_dir=(0.0, -1.0, -0.15), sun_col=(0.9, 0.88, 0.85), amb_sky=(0.1, 0.1, 0.12),
                 amb_gnd=(0.03, 0.03, 0.04), sky_top=(0.0, 0.0, 0.0), sky_bot=(0.02, 0.02, 0.03),
                 fog=(18, 60), fog_col=(0.0, 0.0, 0.0), vignette=0.8),
    "white": dict(sun_dir=(-0.3, -0.8, -0.5), sun_col=(0.7, 0.7, 0.7), amb_sky=(0.85, 0.86, 0.9),
                  amb_gnd=(0.6, 0.6, 0.62), sky_top=(0.95, 0.96, 0.98), sky_bot=(1.0, 1.0, 1.0),
                  fog=(30, 140), fog_col=(1, 1, 1), vignette=0.15, shadow=0.4),
    "underwater": dict(fill=0.3, sun_dir=(-0.2, -0.9, -0.3), sun_col=(0.35, 0.65, 0.75), amb_sky=(0.15, 0.35, 0.45),
                       amb_gnd=(0.05, 0.12, 0.18), sky_top=(0.05, 0.3, 0.45), sky_bot=(0.02, 0.12, 0.22),
                       fog=(8, 70), fog_col=(0.03, 0.2, 0.3), vignette=0.55),
    "space": dict(sun_dir=(-0.8, -0.35, -0.4), sun_col=(1.2, 1.15, 1.1), amb_sky=(0.08, 0.08, 0.12),
                  amb_gnd=(0.04, 0.04, 0.05), sky_top=(0.0, 0.0, 0.02), sky_bot=(0.02, 0.02, 0.06),
                  fog=(200, 700), stars=1.3, vignette=0.4, horizon=0.0),
}


def lighting(name, **over):
    base = dict(LIGHTS.get(name, LIGHTS["day"]))
    base.update(over)
    return base
