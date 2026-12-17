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


def _toy_head(seg=28, rings=16, p=3.2):
    """Classic toy head: round from above, softly squared from the side (superellipse profile).
    UVs are a flat projection from the front, so a face decal sits on the front like a sticker."""
    verts, idx = [], []
    for j in range(rings + 1):
        t = -1 + 2 * j / rings
        y = math.copysign(abs(t) ** 1.0, t)
        r = (1 - abs(y) ** p) ** (1 / p) if abs(y) < 1 else 0.0
        for i in range(seg + 1):
            a = 2 * math.pi * i / seg
            x, z = r * math.cos(a), r * math.sin(a)
            n = np.array([x * max(r, 1e-3) ** (p - 2), math.copysign(abs(y) ** (p - 1), y), z * max(r, 1e-3) ** (p - 2)])
            n /= np.linalg.norm(n) + 1e-9
            verts.append((x * 0.5, y * 0.5, z * 0.5, *n, x * 0.5 + 0.5, y * 0.5 + 0.5))
    for j in range(rings):
        for i in range(seg):
            a = j * (seg + 1) + i
            idx += [a, a + seg + 1, a + 1, a + 1, a + seg + 1, a + seg + 2]
    return np.array(verts, dtype="f4"), np.array(idx, dtype="i4")


def _block_head(n=4.2, res=10):
    """Blocky head with softened corners (a superellipsoid |x|^n+|y|^n+|z|^n=1): flat front for the face,
    rounded edges, the classic toy-brick figure head. UVs are a flat projection from the front."""
    verts, idx = [], []
    faces = [((0, 0, 1), (1, 0, 0), (0, 1, 0)), ((0, 0, -1), (-1, 0, 0), (0, 1, 0)),
             ((1, 0, 0), (0, 0, -1), (0, 1, 0)), ((-1, 0, 0), (0, 0, 1), (0, 1, 0)),
             ((0, 1, 0), (1, 0, 0), (0, 0, -1)), ((0, -1, 0), (1, 0, 0), (0, 0, 1))]
    for nrm, uax, vax in faces:
        nrm, uax, vax = (np.array(v, dtype="f8") for v in (nrm, uax, vax))
        base = len(verts)
        for j in range(res + 1):
            for i in range(res + 1):
                u, v = i / res, j / res
                q = nrm + uax * (2 * u - 1) + vax * (2 * v - 1)
                q = np.sign(q) * np.abs(np.tan(q * math.pi / 4))  # spread points evenly
                q = q / (np.sum(np.abs(q) ** n) ** (1 / n) + 1e-9)
                g = np.sign(q) * np.abs(q) ** (n - 1)
                g = g / (np.linalg.norm(g) + 1e-9)
                verts.append((*(q * 0.5), *g, q[0] * 0.5 + 0.5, q[1] * 0.5 + 0.5))
        for j in range(res):
            for i in range(res):
                a = base + j * (res + 1) + i
                idx += [a, a + 1, a + res + 2, a, a + res + 2, a + res + 1]
    return np.array(verts, dtype="f4"), np.array(idx, dtype="i4")


MESHES = ("box", "rbox", "head", "cyl", "sphere", "wedge", "toyhead", "blockhead", "body")

# ----------------------------------------------------------------------------- shaders

VS = """
#version 330
in vec3 in_pos; in vec3 in_norm; in vec2 in_uv;
in vec4 m0; in vec4 m1; in vec4 m2; in vec4 m3; in vec4 in_color; in vec4 in_mat;
uniform mat4 u_vp; uniform mat4 u_lvp;
out vec3 v_world; out vec3 v_norm; out vec2 v_uv; out vec4 v_color; out vec4 v_mat;
out vec4 v_lpos; out float v_front; out vec3 v_obj; out vec3 v_onorm;
void main(){
  mat4 M = mat4(m0, m1, m2, m3);
  vec4 w = M * vec4(in_pos, 1.0);
  vec3 s = vec3(length(m0.xyz), length(m1.xyz), length(m2.xyz)) + 1e-6;
  v_norm = normalize(mat3(M) * (in_norm / (s * s)));
  v_world = w.xyz; v_uv = in_uv; v_color = in_color; v_mat = in_mat;
  v_front = in_norm.z;
  v_obj = in_pos * s; v_onorm = in_norm;
  v_lpos = u_lvp * w;
  gl_Position = u_vp * w;
}
"""

FS = """
#version 330
in vec3 v_world; in vec3 v_norm; in vec2 v_uv; in vec4 v_color; in vec4 v_mat;
in vec4 v_lpos; in float v_front; in vec3 v_obj; in vec3 v_onorm;
uniform sampler2DShadow u_shadow; uniform sampler2DArray u_tex;
uniform vec3 u_sun_dir; uniform vec3 u_sun_col; uniform vec3 u_sky_col; uniform vec3 u_gnd_col;
uniform vec3 u_eye; uniform vec3 u_fog_col; uniform vec2 u_fog; uniform float u_shadow_k;
uniform vec4 u_pl_pos[4]; uniform vec4 u_pl_col[4]; uniform int u_npl;
uniform vec3 u_rim_col;
out vec4 f_color;
float hash(vec3 p){ return fract(sin(dot(p, vec3(12.9898, 78.233, 37.719))) * 43758.5453); }
float vnoise(vec2 x){  // smooth value noise: soft grain instead of hard square cells
  vec2 i = floor(x), f = fract(x);
  f = f * f * (3.0 - 2.0 * f);
  float a = hash(vec3(i, 3.0)), b = hash(vec3(i + vec2(1.0, 0.0), 3.0));
  float c = hash(vec3(i + vec2(0.0, 1.0), 3.0)), d = hash(vec3(i + vec2(1.0, 1.0), 3.0));
  return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}
float shadow(vec3 n){
  vec3 p = v_lpos.xyz / v_lpos.w * 0.5 + 0.5;
  if (p.x < 0.0 || p.x > 1.0 || p.y < 0.0 || p.y > 1.0 || p.z > 1.0) return 1.0;
  float bias = 0.0012 + 0.002 * (1.0 - max(dot(n, -u_sun_dir), 0.0));
  float s = 0.0; float px = 1.0 / float(textureSize(u_shadow, 0).x);
  s += texture(u_shadow, vec3(p.xy + vec2(-0.7, -0.7) * px * 1.4, p.z - bias));
  s += texture(u_shadow, vec3(p.xy + vec2( 0.7, -0.7) * px * 1.4, p.z - bias));
  s += texture(u_shadow, vec3(p.xy + vec2(-0.7,  0.7) * px * 1.4, p.z - bias));
  s += texture(u_shadow, vec3(p.xy + vec2( 0.7,  0.7) * px * 1.4, p.z - bias));
  return s * 0.25;
}
vec2 facecoord(){  // 2D coordinates on the face of the part (object space, in world units)
  vec3 a = abs(v_onorm);
  if (a.z >= a.x && a.z >= a.y) return v_obj.xy;
  if (a.x >= a.y) return v_obj.zy;
  return v_obj.xz;
}
void main(){
  vec3 n = normalize(v_norm);
  vec3 base = v_color.rgb;
  float tex = v_color.a;
  float emis = v_mat.x; float gloss = v_mat.y; float layer = v_mat.z;
  // surface texture: 0..1 grain (concrete, plastic), 1..2 knit fabric, 2..3 hair strands
  if (tex > 0.001) {
    vec2 q = facecoord();
    float g = (vnoise(q * 22.0) * 0.6 + vnoise(q * 47.0) * 0.4) - 0.5;
    if (tex < 1.0) {
      base *= 1.0 + g * 0.16 * tex;
    } else if (tex < 2.0) {
      float k = tex - 1.0;
      float st = abs(fract(q.x * 4.2 + abs(fract(q.y * 5.0) - 0.5) * 0.9) - 0.5) * 2.0;
      float row = 0.5 + 0.5 * sin(q.y * 31.4);
      base *= 1.0 + k * (0.16 * (st - 0.5) + 0.05 * (row - 0.5) + 0.08 * g);
    } else if (tex < 3.0) {
      float k = tex - 2.0;
      float strand = sin(q.x * 38.0 + sin(q.y * 6.0) * 2.0) * 0.5 + 0.5;
      base *= 1.0 + k * (0.24 * (strand - 0.5) + 0.06 * g);
    } else {
      // tiles: small square tiles with grout lines, laid in world space so they line up across parts
      float k = tex - 3.0;
      vec3 an = abs(n);
      vec2 w = an.y > 0.5 ? v_world.xz : (an.x > 0.5 ? v_world.zy : v_world.xy);
      vec2 f = abs(fract(w * 1.45) - 0.5);
      float edge = smoothstep(0.40, 0.48, max(f.x, f.y));
      float tg = hash(floor(vec3(w * 1.45, 7.0))) - 0.5;
      base *= 1.0 - k * 0.32 * edge + 0.05 * tg;
    }
  }
  float temis = 0.0;
  if (v_mat.w < -0.5) {  // a decal (temis -1): only the texture's opaque pixels on the front side are drawn
    if (v_front <= 0.35) discard;
    if (texture(u_tex, vec3(v_uv.x, v_uv.y, layer)).a < 0.06) discard;
  }
  if (layer >= 0.0 && v_front > 0.35) {
    vec4 t = texture(u_tex, vec3(v_uv.x, v_uv.y, layer));
    base = mix(base, t.rgb, t.a);
    if (v_mat.w > 0.5) temis = t.a * v_mat.w;
  }
  vec3 V = normalize(u_eye - v_world);
  float ndl = max(dot(n, -u_sun_dir), 0.0);
  float wrap = max(dot(n, -u_sun_dir) * 0.5 + 0.5, 0.0);
  float sh = mix(1.0, shadow(n), u_shadow_k);
  vec3 amb = mix(u_gnd_col, u_sky_col, n.y * 0.5 + 0.5);
  vec3 H = normalize(-u_sun_dir + V);
  float spec = pow(max(dot(n, H), 0.0), 36.0) * gloss;
  vec3 col = base * (amb + u_sun_col * (ndl * 0.85 + wrap * 0.15) * sh) + u_sun_col * spec * sh * 0.8;
  for (int i = 0; i < u_npl; i++) {
    vec3 L = u_pl_pos[i].xyz - v_world; float d = length(L); L /= d;
    float att = clamp(1.0 - d / u_pl_pos[i].w, 0.0, 1.0); att *= att;
    col += base * u_pl_col[i].rgb * u_pl_col[i].a * max(dot(n, L), 0.0) * att;
    col += u_pl_col[i].rgb * u_pl_col[i].a * pow(max(dot(n, normalize(L + V)), 0.0), 30.0) * gloss * att;
  }
  float rim = pow(1.0 - max(dot(n, V), 0.0), 2.6);
  col += rim * u_rim_col * (0.35 + 0.65 * ndl);
  col = mix(col, base * (1.0 + emis * 0.8), clamp(emis, 0.0, 1.0));
  col = mix(col, base * 1.2, temis);
  float dist = length(u_eye - v_world);
  float fog = clamp((dist - u_fog.x) / max(u_fog.y - u_fog.x, 1e-3), 0.0, 1.0);
  col = mix(col, u_fog_col, fog * (1.0 - clamp(emis, 0.0, 1.0) * 0.6));
  // alpha carries "glow": emissive parts bloom in post
  f_color = vec4(max(col, 0.0), clamp(emis + temis * 0.6, 0.0, 1.0));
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
uniform float u_horizon;
out vec4 f_color;
float h(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233)) + u_seed) * 43758.5453); }
void main(){
  float t = clamp((v_p.y * 0.5 + 0.5 - u_horizon) / (1.0 - u_horizon), 0.0, 1.0);
  vec3 c = mix(u_bot, u_top, pow(t, 0.8));
  float glow = 0.0;
  if (u_stars > 0.0) {
    vec2 g = floor(gl_FragCoord.xy / 3.0);
    float s = h(g);
    if (s > 0.9965) { c += vec3(0.9) * u_stars * (0.5 + 0.5 * h(g + 7.0)) * t; glow = 0.6; }
  }
  f_color = vec4(c, glow);
}
"""

POST_VS = """
#version 330
in vec2 in_pos; out vec2 v_uv;
void main(){ v_uv = in_pos * 0.5 + 0.5; gl_Position = vec4(in_pos, 0.0, 1.0); }
"""
# bright/glow pass at low resolution (also a plain downsample for the depth-of-field blur)
DOWN_FS = """
#version 330
in vec2 v_uv; uniform sampler2D u_src; uniform vec2 u_px; uniform float u_bright;
out vec4 f_color;
void main(){
  vec4 a = texture(u_src, v_uv + vec2(-0.5, -0.5) * u_px);
  vec4 b = texture(u_src, v_uv + vec2( 0.5, -0.5) * u_px);
  vec4 c = texture(u_src, v_uv + vec2(-0.5,  0.5) * u_px);
  vec4 d = texture(u_src, v_uv + vec2( 0.5,  0.5) * u_px);
  vec4 m = (a + b + c + d) * 0.25;
  if (u_bright > 0.5) {
    float l = dot(m.rgb, vec3(0.299, 0.587, 0.114));
    float k = max(m.a, smoothstep(0.93, 1.0, l) * 0.25);
    f_color = vec4(m.rgb * k, 1.0);
  } else {
    f_color = m;
  }
}
"""
BLUR_FS = """
#version 330
in vec2 v_uv; uniform sampler2D u_src; uniform vec2 u_dir;
out vec4 f_color;
void main(){
  vec4 s = texture(u_src, v_uv) * 0.227;
  s += (texture(u_src, v_uv + u_dir * 1.385) + texture(u_src, v_uv - u_dir * 1.385)) * 0.316;
  s += (texture(u_src, v_uv + u_dir * 3.231) + texture(u_src, v_uv - u_dir * 3.231)) * 0.070;
  f_color = s;
}
"""
FINAL_FS = """
#version 330
in vec2 v_uv;
uniform sampler2D u_col; uniform sampler2D u_depth; uniform sampler2D u_blur; uniform sampler2D u_bloom;
uniform vec2 u_px; uniform float u_near; uniform float u_far; uniform float u_focus; uniform float u_aperture;
uniform float u_bloom_k; uniform float u_vign; uniform vec3 u_grade; uniform float u_sat; uniform float u_contrast;
uniform float u_fade; uniform vec3 u_fade_col; uniform float u_time; uniform float u_grain;
uniform vec3 u_shadow_tint; uniform vec3 u_high_tint;
out vec4 f_color;
float luma(vec3 c){ return dot(c, vec3(0.299, 0.587, 0.114)); }
float lin(float d){ float z = d * 2.0 - 1.0; return 2.0 * u_near * u_far / (u_far + u_near - z * (u_far - u_near)); }
vec3 fxaa(vec2 uv){
  vec3 nw = texture(u_col, uv + vec2(-1.0, -1.0) * u_px).rgb;
  vec3 ne = texture(u_col, uv + vec2( 1.0, -1.0) * u_px).rgb;
  vec3 sw = texture(u_col, uv + vec2(-1.0,  1.0) * u_px).rgb;
  vec3 se = texture(u_col, uv + vec2( 1.0,  1.0) * u_px).rgb;
  vec3 m = texture(u_col, uv).rgb;
  float lnw = luma(nw), lne = luma(ne), lsw = luma(sw), lse = luma(se), lm = luma(m);
  float lmin = min(lm, min(min(lnw, lne), min(lsw, lse)));
  float lmax = max(lm, max(max(lnw, lne), max(lsw, lse)));
  if (lmax - lmin < max(0.04, lmax * 0.12)) return m;
  vec2 dir = vec2(-((lnw + lne) - (lsw + lse)), ((lnw + lsw) - (lne + lse)));
  float red = max((lnw + lne + lsw + lse) * 0.03125, 1.0 / 128.0);
  float rcp = 1.0 / (min(abs(dir.x), abs(dir.y)) + red);
  dir = clamp(dir * rcp, -8.0, 8.0) * u_px;
  vec3 a = 0.5 * (texture(u_col, uv + dir * (1.0 / 3.0 - 0.5)).rgb + texture(u_col, uv + dir * (2.0 / 3.0 - 0.5)).rgb);
  vec3 b = a * 0.5 + 0.25 * (texture(u_col, uv - dir * 0.5).rgb + texture(u_col, uv + dir * 0.5).rgb);
  float lb = luma(b);
  return (lb < lmin || lb > lmax) ? a : b;
}
void main(){
  vec3 sharp = fxaa(v_uv);
  float d = lin(texture(u_depth, v_uv).r);
  float coc = clamp(abs(d - u_focus) / max(d, 0.5) * u_aperture, 0.0, 1.0);
  if (d < u_focus) coc *= 0.6;  // keep near things a little sharper
  vec3 blur = texture(u_blur, v_uv).rgb;
  vec3 c = mix(sharp, blur, smoothstep(0.06, 0.45, coc));
  c += texture(u_bloom, v_uv).rgb * u_bloom_k;
  c *= u_grade;
  float l = luma(c);
  c = mix(vec3(l), c, u_sat);
  c += u_shadow_tint * (1.0 - smoothstep(0.0, 0.45, l)) + u_high_tint * smoothstep(0.55, 1.0, l);
  c = clamp(c, 0.0, 1.0);
  c = mix(c, c * c * (3.0 - 2.0 * c), u_contrast);
  vec2 q = v_uv - 0.5;
  c *= 1.0 - u_vign * dot(q * vec2(1.1, 0.8), q * vec2(1.1, 0.8)) * 2.2;
  float n = fract(sin(dot(v_uv * 1000.0 + u_time, vec2(12.9898, 78.233))) * 43758.5453) - 0.5;
  c += n * u_grain;
  c = mix(c, u_fade_col, u_fade);
  f_color = vec4(pow(clamp(c, 0.0, 1.0), vec3(1.0 / 1.1)), 1.0);
}
"""

INST_FMT = "4f 4f 4f 4f 4f 4f/i"
INST_ATTRS = ("m0", "m1", "m2", "m3", "in_color", "in_mat")


class Renderer:
    """Draw a list of instances [(mesh, 4x4 matrix, rgb, emissive, gloss, tex_layer, tex_emis[, surface])]
    and finish them like a film: soft focus behind the subject, glow on lights, colour grade, grain.
    surface: 0..1 grain, 1..2 knit fabric, 2..3 hair strands (default 0.35 grain)."""

    def __init__(self, width, height, samples=1, layers=96, tex_size=512, shadow_size=1024):
        import moderngl
        self.mgl = moderngl
        self.W, self.H = width, height
        try:
            self.ctx = moderngl.create_standalone_context(backend="egl", require=330)
        except Exception:  # no EGL (Windows, macOS): the platform's default context
            self.ctx = moderngl.create_standalone_context(require=330)
        ctx = self.ctx
        self.prog = ctx.program(vertex_shader=VS, fragment_shader=FS)
        self.sprog = ctx.program(vertex_shader=SHADOW_VS, fragment_shader=SHADOW_FS)
        self.skyprog = ctx.program(vertex_shader=SKY_VS, fragment_shader=SKY_FS)
        self.downprog = ctx.program(vertex_shader=POST_VS, fragment_shader=DOWN_FS)
        self.blurprog = ctx.program(vertex_shader=POST_VS, fragment_shader=BLUR_FS)
        self.finalprog = ctx.program(vertex_shader=POST_VS, fragment_shader=FINAL_FS)
        meshes = {"box": _box_grid(1, 0), "rbox": _box_grid(3, 0.16), "head": _box_grid(5, 0.42),
                  "cyl": _cylinder(), "sphere": _sphere(), "wedge": _wedge(), "toyhead": _toy_head(),
                  "blockhead": _block_head(), "body": _box_grid(2, 0.07)}
        self.meshes = {}
        bufs = {name: (ctx.buffer(v.tobytes()), ctx.buffer(i.tobytes())) for name, (v, i) in meshes.items()}
        for name in meshes:
            vbo, ibo = bufs[name]
            inst = ctx.buffer(reserve=64 * 4 * 24, dynamic=True)
            vao = ctx.vertex_array(self.prog, [(vbo, "3f 3f 2f", "in_pos", "in_norm", "in_uv"),
                                              (inst, INST_FMT, *INST_ATTRS)], index_buffer=ibo)
            # shadows of rounded parts are drawn with the plain box: same silhouette, far cheaper
            svbo, sibo = bufs["box"] if name in ("rbox", "head", "toyhead", "blockhead", "body") else (vbo, ibo)
            svao = ctx.vertex_array(self.sprog, [(svbo, "3f 3x4 2x4", "in_pos"),
                                                (inst, "4f 4f 4f 4f 8x4/i", "m0", "m1", "m2", "m3")],
                                    index_buffer=sibo)
            self.meshes[name] = {"vbo": vbo, "ibo": ibo, "inst": inst, "vao": vao, "svao": svao, "cap": 64}
        quad = ctx.buffer(np.array([-1, -1, 3, -1, -1, 3], dtype="f4").tobytes())
        self.skyvao = ctx.vertex_array(self.skyprog, [(quad, "2f", "in_pos")])
        self.downvao = ctx.vertex_array(self.downprog, [(quad, "2f", "in_pos")])
        self.blurvao = ctx.vertex_array(self.blurprog, [(quad, "2f", "in_pos")])
        self.finalvao = ctx.vertex_array(self.finalprog, [(quad, "2f", "in_pos")])
        self.shadow_tex = ctx.depth_texture((shadow_size, shadow_size))
        self.shadow_tex.compare_func = "<="
        self.shadow_tex.repeat_x = self.shadow_tex.repeat_y = False
        self.shadow_fbo = ctx.framebuffer(depth_attachment=self.shadow_tex)
        self.tex = ctx.texture_array((tex_size, tex_size, layers), 4)
        self.tex.build_mipmaps()
        self.tex.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        self.tex_size, self.layers, self.next_layer = tex_size, layers, 0
        self.layer_names = {}
        # scene target (colour + depth as textures), then half/quarter-size blur targets
        self.scene_col = ctx.texture((width, height), 4)
        self.scene_dep = ctx.depth_texture((width, height))
        self.scene_dep.compare_func = ""
        self.scene_fbo = ctx.framebuffer(color_attachments=[self.scene_col], depth_attachment=self.scene_dep)
        hw, hh = max(2, width // 2), max(2, height // 2)
        qw, qh = max(2, width // 4), max(2, height // 4)
        self.half = [ctx.texture((hw, hh), 4) for _ in range(2)]
        self.quart = [ctx.texture((qw, qh), 4) for _ in range(2)]
        for t in self.half + self.quart + [self.scene_col]:
            t.filter = (moderngl.LINEAR, moderngl.LINEAR)
            t.repeat_x = t.repeat_y = False
        self.half_fbo = [ctx.framebuffer(color_attachments=[t]) for t in self.half]
        self.quart_fbo = [ctx.framebuffer(color_attachments=[t]) for t in self.quart]
        self.out_fbo = ctx.framebuffer(color_attachments=[ctx.renderbuffer((width, height), 4)])
        self._mip_dirty = False
        self.frame_no = 0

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

    def pack(self, items, default_surface=0.35):
        """items -> {mesh: float32 array (n, 24)}; pack static sets once and pass them to render()."""
        groups = {m: [] for m in self.meshes}
        for it in items:
            groups[it[0]].append(it)
        out = {}
        for name, lst in groups.items():
            if not lst:
                continue
            arr = np.empty((len(lst), 24), dtype="f4")
            for k, it in enumerate(lst):
                _, M, rgb, emis, gloss, layer, temis = it[:7]
                arr[k, :16] = M.T.reshape(-1)
                arr[k, 16:19] = rgb
                arr[k, 19] = it[7] if len(it) > 7 else default_surface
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

    def _quad(self, prog, vao, fbo, size, **uni):
        fbo.use()
        self.ctx.viewport = (0, 0, *size)
        for k, v in uni.items():
            prog[k].value = v
        vao.render()

    def render(self, items, cam, light, static=None):
        """items: instances; cam: dict(eye, target, fov, up, dof); light: dict from LIGHTS + extras.
        Returns raw RGB bytes, bottom row first (flip when encoding)."""
        moderngl = self.mgl
        ctx = self.ctx
        if self._mip_dirty:
            self.tex.build_mipmaps()
            self._mip_dirty = False
        eye, target = np.asarray(cam["eye"], "f8"), np.asarray(cam["target"], "f8")
        self._upload(items, static, eye.astype("f4"))
        view = look_at(eye, target, cam.get("up", (0, 1, 0)))
        near, far = 0.15, 700.0
        proj = perspective(cam.get("fov", 52), self.W / self.H, near, far)
        vp = proj @ view
        sun = np.asarray(light["sun_dir"], "f8")
        sun /= np.linalg.norm(sun)
        span = float(light.get("shadow_span", 26))
        c = target + (eye - target) * 0.25
        lview = look_at(c - sun * 120, c, (0, 1, 0) if abs(sun[1]) < 0.98 else (0, 0, 1))
        lproj = ortho(-span, span, -span, span, 1, 260)
        lvp = lproj @ lview
        # shadow pass
        self.shadow_fbo.use()
        ctx.viewport = (0, 0, *self.shadow_tex.size)
        self.shadow_fbo.clear(depth=1.0)
        ctx.enable(moderngl.DEPTH_TEST)
        ctx.disable(moderngl.CULL_FACE)
        self.sprog["u_lvp"].write(lvp.T.tobytes())
        if light.get("shadow", 1.0) > 0:
            for md in self.meshes.values():
                if md.get("n"):
                    md["svao"].render(instances=md["n"])
        # scene pass
        self.scene_fbo.use()
        ctx.viewport = (0, 0, self.W, self.H)
        self.scene_fbo.clear(0, 0, 0, 0, depth=1.0)
        sp = self.skyprog
        sp["u_top"].value = tuple(light["sky_top"])
        sp["u_bot"].value = tuple(light["sky_bot"])
        sp["u_stars"].value = float(light.get("stars", 0))
        sp["u_seed"].value = 1.0
        sp["u_horizon"].value = float(light.get("horizon", 0.3))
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
        p["u_rim_col"].value = tuple(light.get("rim", (0.25, 0.3, 0.4)))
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
        for name in ("blockhead", "toyhead", "head", "body", "rbox", "box", "cyl", "sphere", "wedge"):
            md = self.meshes[name]
            if md.get("n"):
                md["vao"].render(instances=md["n"])
        ctx.disable(moderngl.DEPTH_TEST)
        # post: half-size blur for soft focus, quarter-size glow
        hw, hh = self.half[0].size
        qw, qh = self.quart[0].size
        self.scene_col.use(location=0)
        self.downprog["u_src"].value = 0
        self._quad(self.downprog, self.downvao, self.half_fbo[0], (hw, hh), u_px=(1 / self.W, 1 / self.H), u_bright=0.0)
        self.blurprog["u_src"].value = 0
        self.half[0].use(location=0)
        self._quad(self.blurprog, self.blurvao, self.half_fbo[1], (hw, hh), u_dir=(1.6 / hw, 0.0))
        self.half[1].use(location=0)
        self._quad(self.blurprog, self.blurvao, self.half_fbo[0], (hw, hh), u_dir=(0.0, 1.6 / hh))
        self.scene_col.use(location=0)
        self._quad(self.downprog, self.downvao, self.quart_fbo[0], (qw, qh), u_px=(1 / self.W, 1 / self.H), u_bright=1.0)
        self.quart[0].use(location=0)
        self._quad(self.blurprog, self.blurvao, self.quart_fbo[1], (qw, qh), u_dir=(2.0 / qw, 0.0))
        self.quart[1].use(location=0)
        self._quad(self.blurprog, self.blurvao, self.quart_fbo[0], (qw, qh), u_dir=(0.0, 2.0 / qh))
        fp = self.finalprog
        self.scene_col.use(location=0)
        self.scene_dep.use(location=1)
        self.half[0].use(location=2)
        self.quart[0].use(location=3)
        fp["u_col"].value, fp["u_depth"].value, fp["u_blur"].value, fp["u_bloom"].value = 0, 1, 2, 3
        focus = float(np.linalg.norm(target - eye))
        self.frame_no += 1
        self._quad(fp, self.finalvao, self.out_fbo, (self.W, self.H),
                   u_px=(1 / self.W, 1 / self.H), u_near=near, u_far=far, u_focus=focus,
                   u_aperture=float(cam.get("dof", 0.5)) * float(light.get("dof", 1.0)),
                   u_bloom_k=float(light.get("bloom", 0.9)), u_vign=float(light.get("vignette", 0.35)),
                   u_grade=tuple(light.get("grade", (1, 1, 1))), u_sat=float(light.get("sat", 1.05)),
                   u_contrast=float(light.get("contrast", 0.35)), u_fade=float(light.get("fade", 0)),
                   u_fade_col=tuple(light.get("fade_col", (0, 0, 0))), u_time=float(self.frame_no % 97),
                   u_grain=float(light.get("grain", 0.025)), u_shadow_tint=tuple(light.get("shadow_tint", (-0.01, 0.0, 0.025))),
                   u_high_tint=tuple(light.get("high_tint", (0.03, 0.012, -0.02))))
        return self.out_fbo.read(components=3, alignment=1)


# ----------------------------------------------------------------------------- lighting presets
# sun_dir points from the sun toward the scene. Colours are linear-ish 0..1.

LIGHTS = {
    "day": dict(rim=(0.32, 0.32, 0.36), grade=(1.03, 1.0, 0.95), bloom=0.95, sun_dir=(-0.45, -0.66, -0.55), sun_col=(1.02, 0.96, 0.86), amb_sky=(0.56, 0.6, 0.68),
                amb_gnd=(0.38, 0.33, 0.28), sky_top=(0.45, 0.68, 0.95), sky_bot=(0.88, 0.93, 0.98),
                fog=(70, 320), sat=1.22, shadow=0.6, dof=1.3),
    "golden": dict(rim=(0.55, 0.38, 0.22), bloom=1.0, sun_dir=(-0.7, -0.38, -0.55), sun_col=(1.2, 0.92, 0.66), amb_sky=(0.5, 0.48, 0.56),
                   amb_gnd=(0.4, 0.3, 0.24), sky_top=(0.42, 0.52, 0.82), sky_bot=(1.0, 0.78, 0.55),
                   fog=(60, 300), grade=(1.05, 1.0, 0.92), sat=1.2, shadow=0.65, dof=1.3),
    "sunset": dict(rim=(0.6, 0.3, 0.25), bloom=0.9, sun_dir=(-0.8, -0.22, -0.5), sun_col=(1.3, 0.62, 0.38), amb_sky=(0.36, 0.3, 0.46),
                   amb_gnd=(0.26, 0.18, 0.18), sky_top=(0.2, 0.18, 0.42), sky_bot=(0.98, 0.48, 0.32),
                   fog=(50, 260)),
    "overcast": dict(rim=(0.2, 0.22, 0.26), sun_dir=(-0.3, -0.85, -0.45), sun_col=(0.55, 0.57, 0.62), amb_sky=(0.48, 0.5, 0.56),
                     amb_gnd=(0.26, 0.26, 0.27), sky_top=(0.42, 0.45, 0.5), sky_bot=(0.62, 0.64, 0.67),
                     fog=(40, 200), shadow=0.35, sat=0.85, vignette=0.45),
    "storm": dict(rim=(0.25, 0.3, 0.45), fill=0.35, sun_dir=(-0.3, -0.85, -0.45), sun_col=(0.38, 0.4, 0.48), amb_sky=(0.3, 0.32, 0.4),
                  amb_gnd=(0.14, 0.14, 0.16), sky_top=(0.16, 0.17, 0.22), sky_bot=(0.3, 0.32, 0.37),
                  fog=(30, 150), shadow=0.3, sat=0.75, vignette=0.6),
    "night": dict(rim=(0.25, 0.35, 0.65), bloom=1.2, fill=0.55, sun_dir=(0.35, -0.7, -0.4), sun_col=(0.3, 0.36, 0.55), amb_sky=(0.13, 0.16, 0.28),
                  amb_gnd=(0.06, 0.06, 0.09), sky_top=(0.02, 0.03, 0.09), sky_bot=(0.08, 0.1, 0.2),
                  fog=(40, 200), stars=1.0, vignette=0.5),
    "indoor": dict(rim=(0.3, 0.27, 0.24), sun_dir=(-0.35, -0.8, -0.45), sun_col=(0.92, 0.86, 0.76), amb_sky=(0.56, 0.54, 0.52),
                   amb_gnd=(0.34, 0.3, 0.27), sky_top=(0.24, 0.24, 0.26), sky_bot=(0.34, 0.33, 0.32),
                   fog=(60, 220), shadow=0.5, sat=1.15, bloom=0.9, dof=1.2),
    "indoor_dark": dict(rim=(0.3, 0.38, 0.6), bloom=1.2, fill=0.5, sun_dir=(-0.3, -0.85, -0.4), sun_col=(0.5, 0.52, 0.6), amb_sky=(0.26, 0.27, 0.32),
                        amb_gnd=(0.11, 0.11, 0.13), sky_top=(0.04, 0.04, 0.06), sky_bot=(0.07, 0.07, 0.1),
                        fog=(25, 120), fog_col=(0.04, 0.04, 0.06), vignette=0.6, shadow=0.7),
    "horror": dict(rim=(0.3, 0.38, 0.5), bloom=1.3, fill=0.6, sun_dir=(0.2, -0.85, -0.3), sun_col=(0.42, 0.45, 0.55), amb_sky=(0.2, 0.21, 0.27),
                   amb_gnd=(0.08, 0.08, 0.1), sky_top=(0.02, 0.02, 0.03), sky_bot=(0.05, 0.05, 0.07),
                   fog=(12, 70), fog_col=(0.03, 0.03, 0.04), vignette=0.75, sat=0.8),
    "alarm": dict(rim=(0.7, 0.15, 0.1), bloom=1.3, fill=0.4, sun_dir=(-0.3, -0.85, -0.4), sun_col=(0.5, 0.2, 0.18), amb_sky=(0.3, 0.12, 0.12),
                  amb_gnd=(0.12, 0.05, 0.05), sky_top=(0.1, 0.02, 0.02), sky_bot=(0.2, 0.04, 0.04),
                  fog=(25, 120), fog_col=(0.12, 0.02, 0.02), vignette=0.6),
    "magic": dict(rim=(0.55, 0.35, 0.8), bloom=1.3, sun_dir=(-0.4, -0.6, -0.5), sun_col=(0.8, 0.7, 1.1), amb_sky=(0.42, 0.36, 0.62),
                  amb_gnd=(0.2, 0.16, 0.3), sky_top=(0.18, 0.1, 0.4), sky_bot=(0.62, 0.4, 0.8),
                  fog=(50, 240), stars=0.6),
    "void": dict(rim=(0.3, 0.32, 0.4), bloom=1.2, fill=0.35, sun_dir=(0.0, -1.0, -0.15), sun_col=(0.9, 0.88, 0.85), amb_sky=(0.1, 0.1, 0.12),
                 amb_gnd=(0.03, 0.03, 0.04), sky_top=(0.0, 0.0, 0.0), sky_bot=(0.02, 0.02, 0.03),
                 fog=(18, 60), fog_col=(0.0, 0.0, 0.0), vignette=0.8),
    "white": dict(rim=(0.2, 0.2, 0.22), sun_dir=(-0.3, -0.8, -0.5), sun_col=(0.7, 0.7, 0.7), amb_sky=(0.85, 0.86, 0.9),
                  amb_gnd=(0.6, 0.6, 0.62), sky_top=(0.95, 0.96, 0.98), sky_bot=(1.0, 1.0, 1.0),
                  fog=(30, 140), fog_col=(1, 1, 1), vignette=0.15, shadow=0.4),
    "underwater": dict(rim=(0.1, 0.4, 0.5), fill=0.3, sun_dir=(-0.2, -0.9, -0.3), sun_col=(0.35, 0.65, 0.75), amb_sky=(0.15, 0.35, 0.45),
                       amb_gnd=(0.05, 0.12, 0.18), sky_top=(0.05, 0.3, 0.45), sky_bot=(0.02, 0.12, 0.22),
                       fog=(8, 70), fog_col=(0.03, 0.2, 0.3), vignette=0.55),
    "space": dict(rim=(0.3, 0.35, 0.55), bloom=1.2, sun_dir=(-0.8, -0.35, -0.4), sun_col=(1.2, 1.15, 1.1), amb_sky=(0.08, 0.08, 0.12),
                  amb_gnd=(0.04, 0.04, 0.05), sky_top=(0.0, 0.0, 0.02), sky_bot=(0.02, 0.02, 0.06),
                  fog=(200, 700), stars=1.3, vignette=0.4, horizon=0.0),
}


def lighting(name, **over):
    base = dict(LIGHTS.get(name, LIGHTS["day"]))
    base.update(over)
    return base
