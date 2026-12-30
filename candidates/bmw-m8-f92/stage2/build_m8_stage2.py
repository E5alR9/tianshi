"""BMW M8 Competition Coupé (F92, 2019 pre-facelift) — Stage 2 Appearance Refinement.
Modifies the existing hand-authored build.py mesh recipe (no Sub-D from-scratch rebuild).
Coordinates: +X = driver's left (LHD), -Y = forward, +Z = up, metres.
Preserves header axles, wheel centers, tyre outer diameters, and 1.362 m roof height.
No vertex-clustering grid quantization; cinema/near/far use exact <0.1 mm dedup + topology-preserving collapse decimation.
"""
import bpy
import bmesh
import json
import math
import struct
import sys
import hashlib
from pathlib import Path
from math import sin, cos, pi, sqrt, exp
from mathutils import Vector, Matrix
import numpy as np

OUT = Path(__file__).resolve().parent
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
for m in list(bpy.data.materials):
    bpy.data.materials.remove(m)

# Materials: keep original role IDs, NO role 12, NO new global materials.
# Carbon roof (role 4) and metals (roles 6, 7, 1) stay distinct in GLB PBR.
M = {
    1: ('Frozen deep bronze paint', (.21, .122, .068), .45, .28),
    2: ('Tinted windshield and windows', (.022, .036, .052), .08, .12),
    3: ('High gloss black exterior', (.012, .014, .017), .25, .22),
    4: ('Carbon roof', (.019, .023, .027), .05, .32),  # carbon: low metallic, clearcoated weave feel
    5: ('Rubber seals', (.012, .013, .016), 0.0, .62),
    6: ('Machined compound rotor', (.34, .36, .39), .85, .30),
    7: ('Diamond cut bicolour rim', (.48, .52, .56), .88, .22),
    8: ('Adaptive LED tubes', (.76, .89, 1.0), .15, .15),
    9: ('Rear red LEDs', (.55, .009, .017), .15, .22),
    10: ('Tyre', (.018, .020, .022), 0.0, .68),
    11: ('Blue six-piston caliper', (.018, .095, .45), .40, .32),
    13: ('Amber reflector', (.72, .19, .022), .18, .25),
    14: ('Black lamp housing', (.014, .018, .024), .30, .26),
    15: ('Optical glass', (.18, .26, .32), .10, .08),
    16: ('Inlet mesh', (.008, .009, .012), .15, .45),
    19: ('Diffuser and chassis', (.018, .020, .022), .18, .42),
    22: ('Merino cabin upholstery', (.075, .037, .033), .02, .60),
    25: ('Mount', (.28, .30, .33), .12, .46),
    26: ('Reverse lamp', (.55, .62, .70), .18, .24),
    27: ('Registration frame', (.022, .025, .028), .30, .35),
    28: ('Registration', (.80, .82, .84), .08, .48),
}

mats = {}
for i, (name, c, metal, rough) in M.items():
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*c, 1)
    m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (*c, 1)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    if i == 1:
        b.inputs['Coat Weight'].default_value = .25
        b.inputs['Coat Roughness'].default_value = .28
    if i == 4:
        b.inputs['Coat Weight'].default_value = .40
        b.inputs['Coat Roughness'].default_value = .18
    if i in (2, 15):
        b.inputs['Transmission Weight'].default_value = .38 if i == 2 else .55
        b.inputs['IOR'].default_value = 1.48
    if i in (8, 9):
        b.inputs['Emission Color'].default_value = (*c, 1)
        b.inputs['Emission Strength'].default_value = .25 if i == 8 else .14
    mats[i] = m


class Builder:
    def __init__(self):
        self.v = []
        self.f = []
        self.mid = []
        self.smooth = []

    def add(self, v, f, mat, smooth=True, expected=None):
        off = len(self.v)
        self.v.extend(v)
        for face in f:
            face = list(face)
            if expected is not None:
                a, b, c = (Vector(v[i]) for i in face[:3])
                n = (b - a).cross(c - a)
                mid = sum((Vector(v[i]) for i in face), Vector((0, 0, 0))) / len(face)
                want = Vector(expected(mid) if callable(expected) else expected)
                if n.dot(want) < 0:
                    face.reverse()
            self.f.append(tuple(i + off for i in face))
            self.mid.append(mat)
            self.smooth.append(smooth)

    def grid(self, fn, nu, nv, mat, expected, smooth=True):
        v = [fn(i / nu, j / nv) for i in range(nu + 1) for j in range(nv + 1)]
        f = [
            (i * (nv + 1) + j, (i + 1) * (nv + 1) + j, (i + 1) * (nv + 1) + j + 1, i * (nv + 1) + j + 1)
            for i in range(nu) for j in range(nv)
        ]
        self.add(v, f, mat, smooth, expected)

    def tube(self, pts, rad, mat, segments=8, closed=False):
        if len(pts) < 2:
            return
        pts = [Vector(p) for p in pts]
        v = []
        for i, p in enumerate(pts):
            prev = pts[i - 1] if i or closed else p
            nxt = pts[(i + 1) % len(pts)] if i < len(pts) - 1 or closed else p
            t = (nxt - prev).normalized()
            up = Vector((0, 0, 1)) if abs(t.z) < .92 else Vector((0, 1, 0))
            x = t.cross(up).normalized()
            y = t.cross(x).normalized()
            r = rad(i / max(1, len(pts) - 1)) if callable(rad) else rad
            for j in range(segments):
                q = 2 * pi * j / segments
                v.append(tuple(p + r * (x * cos(q) + y * sin(q))))
        f = []
        for i in range(len(pts) if closed else len(pts) - 1):
            j = (i + 1) % len(pts)
            for k in range(segments):
                f.append((i * segments + k, i * segments + (k + 1) % segments, j * segments + (k + 1) % segments, j * segments + k))
        a, b, c = map(Vector, [v[i] for i in f[0][:3]])
        if (b - a).cross(c - a).dot(a - pts[0]) < 0:
            f = [face[::-1] for face in f]
        if not closed:
            f.extend([tuple(reversed(range(segments))), tuple(range((len(pts) - 1) * segments, len(pts) * segments))])
        self.add(v, f, mat, True)

    def ellipse(self, center, radii, mat, nu=24, nv=12):
        x, y, z = center
        rx, ry, rz = radii
        self.grid(
            lambda u, v: (x + rx * cos(2 * pi * u) * sin(pi * v), y + ry * sin(2 * pi * u) * sin(pi * v), z + rz * cos(pi * v)),
            nu, nv, mat,
            lambda p: ((p.x - x) / (rx * rx), (p.y - y) / (ry * ry), (p.z - z) / (rz * rz)),
        )

    def prism(self, poly, axis, depth, mat, smooth=False):
        vv = [tuple(Vector(p) + Vector(axis) * depth * k) for k in [0, 1] for p in poly]
        n = len(poly)
        f = [tuple(range(n)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
        center = sum((Vector(p) for p in vv), Vector((0, 0, 0))) / len(vv)
        self.add(vv, f, mat, smooth, lambda p: p - center)

    def mirror_x(self):
        """Mirror all geometry across X=0 and reverse face winding so outward normals are preserved."""
        self.v = [(-x, y, z) for (x, y, z) in self.v]
        self.f = [tuple(reversed(face)) for face in self.f]

    def obj(self, name, parent=None):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        me.update()
        for i in M:
            me.materials.append(mats[i])
        ids = list(M)
        for p, m, s in zip(me.polygons, self.mid, self.smooth):
            p.material_index = ids.index(m)
            p.use_smooth = s
        o = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(o)
        o.parent = parent
        return o


def interp(y, ps):
    if y <= ps[0][0]:
        return ps[0][1]
    if y >= ps[-1][0]:
        return ps[-1][1]
    i = next(i for i in range(len(ps) - 1) if ps[i][0] <= y <= ps[i + 1][0])
    x0, v0 = ps[i]
    x1, v1 = ps[i + 1]
    d = (v1 - v0) / (x1 - x0)
    m0 = (v1 - ps[i - 1][1]) / (x1 - ps[i - 1][0]) if i else d
    m1 = (ps[i + 2][1] - v0) / (ps[i + 2][0] - x0) if i + 2 < len(ps) else d
    if d == 0:
        m0 = m1 = 0
    else:
        m0 = max(0, min(3, m0 / d)) * d
        m1 = max(0, min(3, m1 / d)) * d
    t = (y - x0) / (x1 - x0)
    return (2 * t**3 - 3 * t * t + 1) * v0 + (t**3 - 2 * t * t + t) * (x1 - x0) * m0 + (-2 * t**3 + 3 * t * t) * v1 + (t**3 - t * t) * (x1 - x0) * m1


def smoothstep(a, b, x):
    q = max(0.0, min(1.0, (x - a) / (b - a)))
    return q * q * (3 - 2 * q)


# Official 2019 BMW M8 F92 dimensions (exact preservation of wheelbase, overhangs, axle centers, height)
FRONT, REAR = -2.4335, 2.4335
YF = FRONT + 0.950
YR = YF + 2.827
RF, RR = 0.254 + 0.275 * 0.35, 0.254 + 0.285 * 0.35  # 0.35025, 0.35375

# Restored 18 mm front arch crown: front rz 0.461 -> 0.443, rear rz 0.442 (NOT raised!)
ARCH_RY_F, ARCH_RZ_F = 0.466, 0.443
ARCH_RY_R, ARCH_RZ_R = 0.458, 0.442

# Blueprint-aligned body planform (W), shoulder (S), centerline hood/deck (C)
W = [
    (FRONT, 0.780), (-2.24, 0.875), (-1.92, 0.930), (YF, 0.9535),
    (-1.04, 0.942), (-0.65, 0.928), (0.00, 0.928), (0.65, 0.938),
    (YR, 0.9535), (1.84, 0.930), (2.19, 0.880), (REAR, 0.790),
]
# Shoulder line aligned to 2019 F92 blueprint: lower nose, muscular fender crown, rising beltline, sculpted rear deck
S = [
    (FRONT, 0.610), (-2.28, 0.700), (-1.95, 0.805), (YF, 0.905),
    (-1.05, 0.942), (-0.65, 0.955), (0.00, 0.968), (0.55, 0.990),
    (1.00, 1.028), (YR, 1.032), (1.80, 1.022), (2.18, 0.985), (REAR, 0.945),
]
# Centerline hood & trunk deck aligned to 2019 F92 blueprint
C = [
    (FRONT, 0.635), (-2.28, 0.735), (-1.95, 0.835), (YF, 0.935),
    (-1.05, 0.972), (-0.65, 0.995), (0.50, 0.995), (1.45, 1.045),
    (1.85, 1.038), (2.18, 1.015), (2.31, 1.022), (REAR, 0.965),
]


def w(y):
    return interp(y, W)


def shoulder(y):
    return interp(y, S)


def core(y):
    return interp(y, C)


def topline(y, x):
    u = min(1.0, abs(x) / max(0.05, w(y)))
    return core(y) + (shoulder(y) - core(y)) * (u**1.85) + 0.018 * sin(pi * u)**2


def warp(y, x, t=1.0):
    a = min(1.0, abs(x) / max(0.05, w(y)))
    # Shark-nose front taper & sculpted rear bumper curve (more raked at lower fascia)
    front_c = (0.245 * a**2.6 + 0.055 * (1.0 - t)**2 + 0.025 * (t - 0.55)**2) * (1.0 - smoothstep(FRONT, FRONT + 0.68, y))
    rear_c = (0.215 * a**2.6 + 0.068 * (1.0 - t)**2 + 0.022 * (t - 0.52)**2) * smoothstep(REAR - 0.68, REAR, y)
    return y + front_c - rear_c


def lower_sill(y):
    """Lower body edge: raked front splitter, flat rocker, tucked rear diffuser."""
    if y < -1.95:
        return 0.155 + 0.042 * smoothstep(-1.95, FRONT, y)
    if y > 1.85:
        return 0.160 + 0.105 * smoothstep(1.85, REAR, y)
    return 0.155


def arch(y):
    z = lower_sill(y)
    for yc, r, ry, rz in [(YF, RF, ARCH_RY_F, ARCH_RZ_F), (YR, RR, ARCH_RY_R, ARCH_RZ_R)]:
        d = (y - yc) / ry
        if abs(d) < 1.0:
            z = max(z, r + rz * sqrt(max(0.0, 1.0 - d * d)))
    return min(shoulder(y) - 0.016, z)


def side(y, t, sg):
    a_z = arch(y)
    s_z = shoulder(y)
    z = a_z + (s_z - a_z) * t
    # Sculpted M8 body side: inward lower rocker tuck, crisp lower hockey-stick crease,
    # muscular rear haunch flare over rear wheel, slight inward tumblehome near shoulder
    x = w(y) - 0.085 * (1.0 - t)**1.75 - 0.009 * t**6 + 0.018 * sin(pi * t)**2
    # Door hollow between axles
    x -= 0.046 * exp(-((y + 0.06) / 0.76)**4) * exp(-((t - 0.42) / 0.27)**2)
    # Crisp upper character line
    x += 0.014 * exp(-((t - 0.78) / 0.065)**2) * exp(-((y - 0.08) / 1.55)**4)
    # Rear haunch muscle bulge
    x += 0.016 * exp(-((y - YR) / 0.52)**2) * exp(-((t - 0.65) / 0.28)**2)
    return sg * x, warp(y, x, t), z


def endw(y, t):
    return abs(side(y, t, 1)[0])


root = bpy.data.objects.new('BMW M8 Competition F92 stage2', None)
bpy.context.collection.objects.link(root)
root['unofficial_original_replica'] = True
root['OEM_length_m'] = 4.867
root['OEM_width_m'] = 1.907
root['OEM_height_m'] = 1.362
root['OEM_wheelbase_m'] = 2.827


def addobj(B, name, group=0, parent=root, origin=None):
    o = B.obj(name, parent)
    o['gameGroup'] = group
    if origin is not None:
        o.data.transform(Matrix.Translation(-Vector(origin)))
    return o


def empty(name, parent, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(o)
    o.parent = parent
    o.location = loc
    return o


# ------------------------------------------------------------------ 1. BODY SHELL
B = Builder()
for sg in [-1, 1]:
    ys = sorted(set(
        np.linspace(FRONT, REAR, 145).tolist()
        + [yc + d for yc in (YF, YR) for d in np.linspace(-0.460, 0.460, 36)]
    ))
    n = 18
    vs = [side(y, j / n, sg) for y in ys for j in range(n + 1)]
    ff = [(i * (n + 1) + j, (i + 1) * (n + 1) + j, (i + 1) * (n + 1) + j + 1, i * (n + 1) + j + 1) for i in range(len(ys) - 1) for j in range(n)]
    B.add(vs, ff, 1, True, (sg, 0, 0))

    # Long sculpted bonnet with M8 power ridges
    def hood(u, v):
        y = FRONT + 1.7935 * u
        x = w(y) * v
        ridge = 0.022 * exp(-((abs(x) - 0.34) / 0.14)**2) * sin(pi * u)**1.8
        center_v = 0.010 * exp(-((abs(x) - 0.11) / 0.09)**2) * smoothstep(0.0, 0.35, u) * (1.0 - smoothstep(0.65, 1.0, u))
        return sg * x, warp(y, x, 1.0), topline(y, x) + ridge + center_v

    B.grid(hood, 56, 26, 1, (0, 0, 1))
    B.grid(lambda u, v: tuple((1 - v) * a + v * b for a, b in zip(hood(u, 1), side(FRONT + 1.7935 * u, 1, sg))), 48, 4, 1, (sg, 0, 1))

    # Belt / quarter shoulder beside greenhouse
    def belt(u, v):
        y = -0.64 + 2.40 * u
        cab = interp(y, [(-0.64, 0.745), (-0.30, 0.725), (0.30, 0.730), (1.00, 0.700), (1.45, 0.640), (1.76, 0.590)])
        x = cab + (w(y) - cab) * v
        return sg * x, warp(y, x, 1.0), topline(y, x)

    B.grid(belt, 64, 12, 1, (0, 0, 1))
    B.grid(lambda u, v: tuple((1 - v) * a + v * b for a, b in zip(belt(u, 1), side(-0.64 + 2.40 * u, 1, sg))), 56, 4, 1, (sg, 0, 1))

    # Rear deck with subtle integrated ducktail kick
    def deck(u, v):
        y = 1.76 + (REAR - 1.76) * u
        x = w(y) * v
        kick = 0.018 * exp(-((u - 0.82) / 0.16)**2) * (1.0 - 0.35 * v**2)
        return sg * x, warp(y, x, 1.0), topline(y, x) + kick

    B.grid(deck, 30, 22, 1, (0, 0, 1))
    B.grid(lambda u, v: tuple((1 - v) * a + v * b for a, b in zip(deck(u, 1), side(1.76 + (REAR - 1.76) * u, 1, sg))), 30, 4, 1, (sg, 0, 1))

    # Wheel arch lips (restored -18mm front, OEM rear) + dark role-3 wheelhouse liner
    for yc, r, ry, rz, inside in [(YF, RF, ARCH_RY_F, ARCH_RZ_F, 0.45), (YR, RR, ARCH_RY_R, ARCH_RZ_R, 0.54)]:
        pts = []
        for theta in np.linspace(0, pi, 64):
            y = yc + ry * cos(theta)
            z = r + rz * sin(theta)
            x = abs(side(y, 0, sg)[0])
            pts.append((sg * (x + 0.002), y, z))
        B.tube(pts, 0.0065, 1, 7)
        B.grid(lambda u, v, yc=yc, r=r, ry=ry, rz=rz: (sg * (abs(side(y := yc + ry * cos(pi * u), 0, sg)[0]) - 0.056 * v), y, r + rz * sin(pi * u) + 0.014 * v), 52, 4, 3, (0, 0, -1))
        B.grid(lambda u, v, yc=yc, inside=inside: (sg * inside, y := yc + (2 * u - 1) * 0.48, 0.155 + (min(0.84, topline(y, inside) - 0.042) - 0.155) * v), 24, 16, 3, (sg, 0, 0))

    # Door cutlines
    for yy, zz0, zz1 in [(-0.92, 0.24, 0.94), (0.84, 0.25, 0.99)]:
        pts = []
        for z in np.linspace(zz0, zz1, 28):
            y = yy + 0.042 * (z - 0.6)
            a = arch(y)
            z = max(a + 0.010, min(z, shoulder(y) - 0.006))
            x, wy, z = side(y, (z - a) / max(0.05, shoulder(y) - a), sg)
            pts.append((x + sg * 0.0016, wy, z))
        B.tube(pts, 0.0018, 3, 5)

    # Gloss black lower rocker sill blade
    pts = []
    for y in np.linspace(-0.96, 0.85, 38):
        z = 0.195
        a = arch(y)
        x, wy, zz = side(y, (z - a) / max(0.05, shoulder(y) - a), sg)
        pts.append((x + sg * 0.005, wy, zz))
    B.tube(pts, 0.008, 3, 6)

    # Door handle
    y = 0.50
    z = 0.845
    a = arch(y)
    x, wy, z = side(y, (z - a) / max(0.05, shoulder(y) - a), sg)
    B.prism([(x + sg * 0.002, wy - 0.088, z - 0.014), (x + sg * 0.002, wy + 0.088, z - 0.014), (x + sg * 0.002, wy + 0.088, z + 0.014), (x + sg * 0.002, wy - 0.088, z + 0.014)], (sg, 0, 0), 0.014, 1, True)

    # Front fender M8 side gill / air breather
    gy, gz = -0.96, 0.64
    def ventpoint(u, v):
        y = gy - 0.068 + 0.135 * u - 0.048 * v
        z = gz - 0.095 + 0.190 * v
        a = arch(y)
        t = max(0.01, min(0.99, (z - a) / max(0.05, shoulder(y) - a)))
        x, wy, zz = side(y, t, sg)
        return x + sg * (0.005 - 0.012 * sin(pi * u) * sin(pi * v)), wy, zz
    B.grid(ventpoint, 12, 10, 16, (sg, 0, 0))
    B.tube([ventpoint(u, 0) for u in np.linspace(0, 1, 8)] + [ventpoint(1, v) for v in np.linspace(0, 1, 10)] + [ventpoint(u, 1) for u in np.linspace(1, 0, 8)] + [ventpoint(0, v) for v in np.linspace(1, 0, 10)], 0.006, 3, 6, True)

    # Hood shutline
    pts = []
    for u in np.linspace(0.03, 0.99, 32):
        xx, yy, zz = hood(u, 0.78)
        pts.append((xx, yy, zz + 0.0016))
    B.tube(pts, 0.0016, 3, 5)

addobj(B, 'Sculpted fenders / long bonnet / doors / rear haunches')

# ------------------------------------------------------------------ 2. GREENHOUSE, CARBON ROOF & M WINGLET MIRRORS
Cab = Builder()
# Blueprint-aligned roofline: peak 1.362 at y=+0.20, sleek fastback slope to y=1.76
def roofZ(y):
    return interp(y, [
        (-0.64, 0.995), (-0.42, 1.135), (-0.18, 1.292), (0.15, 1.362),
        (0.50, 1.354), (0.85, 1.310), (1.15, 1.222), (1.45, 1.130), (1.76, 1.045),
    ])


def beltZ(y):
    return interp(y, [
        (-0.64, 0.955), (-0.20, 0.960), (0.35, 0.985), (0.85, 1.015),
        (1.20, 1.032), (1.50, 1.038), (1.76, 1.040),
    ])


def upperX(y):
    return interp(y, [
        (-0.64, 0.735), (-0.30, 0.650), (0.15, 0.605), (0.60, 0.595),
        (1.05, 0.565), (1.45, 0.525), (1.76, 0.495),
    ])


def lowerX(y):
    return interp(y, [
        (-0.64, 0.750), (-0.20, 0.742), (0.35, 0.745), (0.95, 0.715),
        (1.40, 0.655), (1.76, 0.600),
    ])


def crown(y, s):
    # Subtle BMW M8 double-bubble carbon roof contour (never exceeding 1.362)
    is_roof = smoothstep(-0.18, 0.05, y) * (1.0 - smoothstep(0.78, 1.00, y))
    bubble = -0.008 * exp(-(s / 0.24)**2) * is_roof
    camber = -0.018 * (s * s) * (0.4 + 0.6 * is_roof)
    return min(1.362, roofZ(y) + camber + bubble)


# Front windshield (role 2), carbon double-bubble roof (role 4), rear fastback glass (role 2)
for a, b, mat, nu in [(-0.64, -0.15, 2, 24), (-0.15, 0.92, 4, 34), (0.92, 1.76, 2, 28)]:
    Cab.grid(lambda u, v, a=a, b=b: (upperX(y := a + (b - a) * u) * (s := 2 * v - 1), y, crown(y, s)), nu, 26, mat, (0, 0, 1))

for sg in [-1, 1]:
    def cabin(y, t):
        x = lowerX(y) + (upperX(y) - lowerX(y)) * t + 0.014 * sin(pi * t)
        z = beltZ(y) + (crown(y, sg) - beltZ(y)) * t
        return sg * x, y, z

    # Side window glass (frameless coupe glass with Hofmeister kink)
    Cab.grid(lambda u, v: cabin(-0.56 + 1.66 * u, v), 36, 12, 2, (sg, 0, 0))
    # Painted C-pillar / sail panel smoothly blending roof into rear fender
    Cab.grid(lambda u, v: cabin(1.10 + 0.66 * u, v), 20, 12, 1, (sg, 0, 0))
    # A-pillar, roof cant rail, Hofmeister kink & gloss-black window surround trim
    Cab.tube([cabin(y, 1.0) for y in np.linspace(-0.64, 1.76, 48)], 0.012, 3, 7)
    Cab.tube([cabin(y, 0.0) for y in np.linspace(-0.58, 1.12, 32)], 0.008, 3, 6)
    Cab.tube([cabin(1.10, 1.0), cabin(1.13, 0.62), cabin(1.08, 0.22), cabin(1.00, 0.02)], 0.008, 3, 6)
    # Slim frameless B-pillar divider behind front door glass
    Cab.tube([cabin(0.32, t) for t in np.linspace(0.02, 0.98, 12)], 0.006, 3, 6)

    # BMW M8 sculpted double-bridge aerodynamic winglet mirrors (width ~2.135m)
    Cab.tube([(sg * 0.745, -0.44, 0.975), (sg * 0.875, -0.48, 0.995)], 0.016, 3, 8)
    Cab.tube([(sg * 0.755, -0.40, 1.015), (sg * 0.885, -0.46, 1.032)], 0.011, 3, 7)  # upper M winglet bridge
    # Aerodynamic M8 Competition mirror cap (swept-back tapered housing, role 3) + rear-facing glass (role 15)
    def mirror_shell(u, v):
        ang = 2 * pi * u
        phi = pi * v
        dx = 0.105 * cos(ang) * sin(phi)
        dy = 0.058 * sin(ang) * sin(phi) - 0.022 * (dx / 0.105)
        dz = 0.044 * (0.80 + 0.20 * max(0.0, -cos(ang))) * cos(phi)
        return (sg * (0.945 + dx), -0.475 + dy, 1.016 + dz)
    Cab.grid(mirror_shell, 20, 10, 3, lambda p: (p.x - sg * 0.945, p.y + 0.475, p.z - 1.016))
    Cab.ellipse((sg * 0.948, -0.422, 1.016), (0.084, 0.009, 0.032), 15, 18, 8)

addobj(Cab, 'Carbon double-bubble roof / fastback glass / black mirrors')

# ------------------------------------------------------------------ 3. INTERIOR (LEFT-HAND DRIVE: MIRRORED TO +X)
# Ensure clear separation (>= 20 mm) from all glass surfaces (role 2) to prevent z-fighting.
I = Builder()
# Dashboard pad (recessed cleanly behind windshield y=-0.64; front edge at y=-0.56)
I.prism([(-0.62, -0.56, 0.855), (0.62, -0.56, 0.855), (0.60, -0.34, 0.795), (-0.60, -0.34, 0.795)], (0, 0, -1), 0.145, 3)
# Steering column hub & M sport wheel (authored at -0.370, then mirrored cleanly to +0.370)
I.ellipse((-0.370, -0.338, 0.867), (0.140, 0.064, 0.090), 3, 22, 12)
I.tube([(-0.370 + 0.135 * cos(t), -0.280 + 0.028 * sin(t), 0.854 + 0.131 * sin(t)) for t in np.linspace(0, 2 * pi, 40, endpoint=False)], 0.014, 3, 8, True)
# Central iDrive display (authored at -0.09..+0.19, mirrored with interior to -0.19..+0.09)
I.prism([(-0.09, -0.435, 0.855), (0.19, -0.435, 0.855), (0.19, -0.433, 0.975), (-0.09, -0.433, 0.975)], (0, 1, 0), 0.012, 15)
# M Sport seats (front & rear 2+2)
for x in [-0.35, 0.35]:
    I.ellipse((x, 0.116, 0.565), (0.205, 0.280, 0.088), 22, 20, 10)
    I.ellipse((x, 0.310, 0.805), (0.198, 0.108, 0.260), 22, 20, 10)
    I.ellipse((x, 0.320, 1.045), (0.115, 0.076, 0.080), 22, 18, 10)
    for sx in [-1, 1]:
        I.ellipse((x + 0.152 * sx, 0.260, 0.730), (0.064, 0.108, 0.190), 22, 16, 10)
    I.ellipse((x, 1.00, 0.570), (0.200, 0.195, 0.082), 22, 18, 10)
    I.ellipse((x, 1.13, 0.765), (0.200, 0.070, 0.180), 22, 18, 10)
# Center console & shifter
I.ellipse((0, -0.004, 0.632), (0.118, 0.410, 0.075), 3, 20, 10)
I.tube([(0, -0.08, 0.694), (0, -0.08, 0.771)], 0.020, 3, 8)
# Mirror entire interior to LHD (+X = driver's left) and flip winding so outward normals are correct!
I.mirror_x()
addobj(I, 'Sports seats / dashboard / display / console')

# ------------------------------------------------------------------ 4. FRONT FASCIA, M8 KIDNEYS, LASERLIGHTS & SPLITTER
F = Builder()


def ft(x, z):
    lo = lower_sill(FRONT)
    return max(0.0, min(1.0, (z - lo) / max(0.05, topline(FRONT, x) - lo)))


def fbase(x, z):
    return warp(FRONT, x, ft(x, z))


def lightLo(x):
    a = max(0.0, min(1.0, (abs(x) - 0.400) / 0.420))
    return 0.555 + 0.075 * a - 0.010 * sin(pi * a)


def lightHi(x):
    a = max(0.0, min(1.0, (abs(x) - 0.400) / 0.420))
    return 0.635 + 0.048 * a


def ftype(x, z):
    u = abs(x)
    # Broad hexagonal M8 Competition kidneys
    if 0.032 < u < 0.382 and 0.470 < z < 0.630 and ((u - 0.207) / 0.175)**6 + ((z - 0.550) / 0.080)**5 < 1.0:
        return 16
    # Slim swept BMW Laserlight housings (tucked cleanly inside front fender corner)
    if 0.398 < u < 0.745 and lightLo(u) < z < lightHi(u):
        return 14
    # Wide central lower radiator intake
    if u < 0.435 and 0.220 < z < 0.405 and (u / 0.435)**6 + ((z - 0.312) / 0.092)**6 < 1.0:
        return 16
    # Aggressive angular outer M8 side air curtains
    if 0.485 < u < 0.810 and ((u - 0.648) / 0.162)**8 + ((z - (0.338 - 0.038 * (u - 0.648) / 0.162)) / 0.118)**8 < 1.0:
        return 16
    return 1


def fpos(u, v, recess=True):
    lo = lower_sill(FRONT)
    x = (2 * u - 1) * endw(FRONT, v)
    z = lo + (topline(FRONT, x) - lo) * v
    mat = ftype(x, z)
    return x, fbase(x, z) + (0.036 if recess and mat == 16 else 0.022 if recess and mat == 14 else 0.0), z


nf, mf = 112, 48
vs = [fpos(i / nf, j / mf) for i in range(nf + 1) for j in range(mf + 1)]
by = {}
for i in range(nf):
    for j in range(mf):
        face = (i * (mf + 1) + j, (i + 1) * (mf + 1) + j, (i + 1) * (mf + 1) + j + 1, i * (mf + 1) + j + 1)
        mid = sum((Vector(vs[k]) for k in face), Vector((0, 0, 0))) * 0.25
        by.setdefault(ftype(mid.x, mid.z), []).append(face)
for mat, faces in by.items():
    F.add(vs, faces, mat, True, (0, -1, 0))

# Front splitter lip (gloss black)
F.tube([(x, fbase(x, lower_sill(FRONT)) - 0.012, lower_sill(FRONT) - 0.008) for x in np.linspace(-0.78, 0.78, 48)], 0.011, 3, 7)

for sg in [-1, 1]:
    F.grid(lambda u, v: tuple((1 - v) * a + v * b for a, b in zip(fpos(0 if sg < 0 else 1, u), side(FRONT, u, sg))), 36, 4, 1, (sg, -1, 0))

    def pface(x, z, off=0.0):
        return sg * x, fbase(sg * x, z) + off, z

    # Hexagonal M8 double-bar black kidney surround
    grill = [(0.030, 0.622), (0.315, 0.630), (0.388, 0.578), (0.358, 0.478), (0.068, 0.468), (0.030, 0.525)]
    F.tube([pface(x, z, -0.004) for x, z in grill], 0.011, 3, 8, True)
    for x0 in np.linspace(0.068, 0.345, 7):
        low = 0.482 + 0.018 * (x0 / 0.36)**4
        hi = 0.618 - 0.025 * (x0 / 0.38)**5
        for off in [-0.0035, 0.0035]:
            F.tube([pface(x0 + off, z, 0.016) for z in np.linspace(low, hi, 10)], 0.003, 3, 5)

    # Central intake horizontal slats + outer air curtain splitter bar
    for z in [0.255, 0.295, 0.335, 0.375]:
        F.tube([pface(x, z, 0.018) for x in np.linspace(0.015, 0.415, 22)], 0.0038, 3, 5)
    F.tube([pface(x, 0.335 - 0.020 * (x - 0.50) / 0.30, 0.012) for x in np.linspace(0.49, 0.80, 14)], 0.006, 3, 6)

    # Slim BMW Laserlight optical glass cover + angular double-U DRL LEDs
    def lamp(u, v):
        x = 0.402 + 0.338 * u
        z = lightLo(x) + (lightHi(x) - lightLo(x)) * v
        return pface(x, z, -0.001)
    F.grid(lamp, 32, 10, 15, (0, -1, 0))
    for xa, xb in [(0.420, 0.555), (0.572, 0.718)]:
        pts = [
            pface(xa, lightLo(xa) + 0.046, 0.008),
            pface(xa + 0.020, lightLo(xa) + 0.009, 0.008),
            pface(xb - 0.015, lightLo(xb) + 0.012, 0.008),
            pface(xb, lightLo(xb) + 0.048, 0.008),
        ]
        F.tube(pts, 0.0045, 8, 6)
    # Amber side marker (tucked on bumper corner)
    F.tube([pface(0.72 + 0.024 * u, 0.475 + 0.004 * u, -0.001) for u in np.linspace(0, 1, 8)], 0.0045, 13, 5)

addobj(F, 'Rounded front apron / dual black kidneys / narrow adaptive LEDs')

# ------------------------------------------------------------------ 5. REAR FASCIA, L-SHAPED LED TAILLAMPS & QUAD EXHAUSTS
T = Builder()


def rt(x, z):
    lo = lower_sill(REAR)
    return max(0.0, min(1.0, (z - lo) / max(0.05, topline(REAR, x) - lo)))


def rbase(x, z):
    return warp(REAR, x, rt(x, z))


def rtype(x, z):
    u = abs(x)
    # Slim wrap-around M8 L-shaped tail light housings (tucked cleanly to rear corner)
    if 0.34 < u < 0.79 and 0.765 < z < 0.848:
        return 14
    # Lower M8 Competition gloss-black diffuser apron
    if z < 0.415 and u < 0.78:
        return 19
    # Outer vertical rear bumper air vents
    if 0.70 < u < 0.77 and 0.47 < z < 0.66:
        return 16
    return 1


def rpos(u, v):
    lo = lower_sill(REAR)
    x = (2 * u - 1) * endw(REAR, v)
    z = lo + (topline(REAR, x) - lo) * v
    mat = rtype(x, z)
    # Recessed trapezoidal rear plate pocket + recessed diffuser & side vents
    recess = 0.0
    if abs(x) < 0.32 and 0.49 < z < 0.66:
        recess = -0.018 * smoothstep(0.32, 0.27, abs(x)) * smoothstep(0.49, 0.52, z) * smoothstep(0.66, 0.63, z)
    if mat == 14:
        recess -= 0.016
    elif mat == 16:
        recess -= 0.020
    elif mat == 19:
        recess -= 0.014
    return x, rbase(x, z) + recess, z


nr, mr = 104, 44
vs = [rpos(i / nr, j / mr) for i in range(nr + 1) for j in range(mr + 1)]
by = {}
for i in range(nr):
    for j in range(mr):
        face = (i * (mr + 1) + j, (i + 1) * (mr + 1) + j, (i + 1) * (mr + 1) + j + 1, i * (mr + 1) + j + 1)
        mid = sum((Vector(vs[k]) for k in face), Vector((0, 0, 0))) * 0.25
        by.setdefault(rtype(mid.x, mid.z), []).append(face)
for mat, faces in by.items():
    T.add(vs, faces, mat, True, (0, 1, 0))

for sg in [-1, 1]:
    T.grid(lambda u, v: tuple((1 - v) * a + v * b for a, b in zip(rpos(0 if sg < 0 else 1, u), side(REAR, u, sg))), 36, 4, 1, (sg, 1, 0))

    # 3D L-shaped BMW M8 red LED taillight blades
    T.tube([(sg * x, rbase(sg * x, 0.805) + 0.002, 0.805 + 0.006 * (x - 0.36)) for x in np.linspace(0.36, 0.78, 28)], 0.0075, 9, 6)
    T.tube([(sg * x, rbase(sg * x, 0.785) + 0.001, 0.785) for x in np.linspace(0.42, 0.76, 24)], 0.005, 9, 6)
    T.tube([(sg * x, rbase(sg * x, 0.830) + 0.001, 0.830) for x in np.linspace(0.37, 0.56, 14)], 0.0045, 26, 5)  # reverse lamp

    # Side wraparound tail lamp
    def wrap(u, v):
        y = 2.08 + (REAR - 2.08) * u
        z = 0.790 + 0.014 * u + 0.044 * v
        a = arch(y)
        t = max(0.05, min(0.98, (z - a) / max(0.05, shoulder(y) - a)))
        x, wy, zz = side(y, t, sg)
        return x + sg * 0.003, wy + 0.001, zz
    T.grid(wrap, 18, 5, 14, (sg, 0, 0))
    T.tube([wrap(u, 0.50) for u in np.linspace(0.02, 0.99, 22)], 0.0055, 9, 6)

    # Quad M8 100mm black-chrome exhaust tips
    for x0 in [0.47, 0.62]:
        x = sg * x0
        z = 0.315
        yy = rbase(x, z) + 0.012
        T.grid(lambda u, v, x=x, z=z, yy=yy: (x + (0.044 + 0.006 * v) * cos(2 * pi * u), yy - 0.010 * v, z + (0.044 + 0.006 * v) * sin(2 * pi * u)), 28, 3, 3, (0, 1, 0))
        T.grid(lambda u, v, x=x, z=z, yy=yy: (x + 0.044 * cos(2 * pi * u), yy - 0.110 * v, z + 0.044 * sin(2 * pi * u)), 28, 5, 16, lambda p, x=x, z=z: (x - p.x, 0, z - p.z))
        T.grid(lambda u, v, x=x, z=z, yy=yy: (x + 0.044 * v * cos(2 * pi * u), yy - 0.110, z + 0.044 * v * sin(2 * pi * u)), 28, 3, 16, (0, 1, 0))

    # Diffuser strakes
    for xx in [0.14, 0.32, 0.78]:
        x = sg * xx
        poly = [(x, 2.08, 0.235), (x, rbase(x, 0.27) - 0.025, 0.250), (x, rbase(x, 0.36) - 0.022, 0.365), (x, 2.15, 0.295)]
        T.prism(poly, (sg, 0, 0), 0.014, 19, False)

# Gloss-black M Carbon trunk lip spoiler following curved ducktail
T.tube([(x, warp(y := REAR - 0.068, x, 1.0) - 0.008, topline(y, x) + 0.022) for x in np.linspace(-0.78, 0.78, 56)], 0.010, 3, 8)
# Rear plate surround frame (role 27)
T.prism([(-0.272, rbase(0, 0.51) - 0.010, 0.505), (0.272, rbase(0, 0.51) - 0.010, 0.505), (0.272, rbase(0, 0.64) - 0.010, 0.640), (-0.272, rbase(0, 0.64) - 0.010, 0.640)], (0, 1, 0), 0.009, 27)
addobj(T, 'Rear fascia / dark L taillamps / quad black-chrome exhausts')

# ------------------------------------------------------------------ 6. REGISTRATION PLATES (BOTH FRONT & REAR: 8 VERTS / 4 TRIS)
P = Builder()
# Rear plate (+Y facing)
yy_r = rbase(0, 0.57) + 0.003
P.add([(-0.258, yy_r, 0.515), (0.258, yy_r, 0.515), (0.258, yy_r, 0.629), (-0.258, yy_r, 0.629)], [(0, 1, 2, 3)], 28, False, (0, 1, 0))
# Front plate (-Y facing, seated cleanly on lower bumper crossbar below kidneys)
yy_f = fbase(0, 0.32) - 0.007
P.add([(-0.258, yy_f, 0.258), (-0.258, yy_f, 0.372), (0.258, yy_f, 0.372), (0.258, yy_f, 0.258)], [(0, 1, 2, 3)], 28, False, (0, -1, 0))
o_plate = addobj(P, 'Registration')
uv = o_plate.data.uv_layers.new(name='UVMap')
for poly in o_plate.data.polygons:
    is_front = poly.center.y < 0
    for li in poly.loop_indices:
        x, y, z = o_plate.data.vertices[o_plate.data.loops[li].vertex_index].co
        if is_front:
            uv.data[li].uv = ((x + 0.258) / 0.516, (z - 0.258) / 0.114)
        else:
            uv.data[li].uv = (1.0 - (x + 0.258) / 0.516, (z - 0.515) / 0.114)

# ------------------------------------------------------------------ 7. UNDERTRAY
U = Builder()
U.grid(
    lambda u, v: (
        (2 * v - 1) * interp(y := FRONT + 0.10 + (REAR - FRONT - 0.20) * u,
                             [(FRONT, 0.60), (YF - 0.57, 0.59), (YF - 0.42, 0.41), (YF + 0.42, 0.41),
                              (YF + 0.57, 0.59), (YR - 0.51, 0.53), (YR + 0.51, 0.53), (REAR, 0.58)]),
        y,
        lower_sill(y) + 0.008 + 0.008 * sin(pi * u),
    ),
    60, 16, 19, (0, 0, -1),
)
addobj(U, 'Undertray with steered-wheel cutouts')

# ------------------------------------------------------------------ 8. WHEELS, ROTORS & U-SHAPED BLUE CALIPERS
wheeldata = []
for i, (sg, y, r, ww, track, dr) in enumerate([
    (-1, YF, RF, 0.275, 1.627, 0.395),
    (1, YF, RF, 0.275, 1.627, 0.395),
    (-1, YR, RR, 0.285, 1.632, 0.380),
    (1, YR, RR, 0.285, 1.632, 0.380),
]):
    tag = ['FL', 'FR', 'RL', 'RR'][i]
    cx = sg * track / 2.0
    zc = r
    centre = (cx, y, zc)
    rimR = 0.254
    hub = empty('Hub suspension ' + tag, root, centre)
    knuckle = empty('Steer knuckle ' + tag, hub)
    spin = empty('Spin ' + tag, knuckle)
    wheeldata.append(dict(
        group=i + 1, caliperGroup=i + 5, center=list(centre), radius=r, width=ww,
        rotorDiameter=dr, steerable=i < 2, steerRadians=0.52 if i < 2 else 0.0,
        hub=hub.name, knuckle=knuckle.name, spin=spin.name,
    ))

    def ring(Bobj, prof, mat, n=64):
        v = [(cx + sg * x, y + rad * cos(2 * pi * j / n), zc + rad * sin(2 * pi * j / n)) for j in range(n) for x, rad in prof]
        m = len(prof)
        f = [(j * m + k, ((j + 1) % n) * m + k, ((j + 1) % n) * m + (k + 1) % m, j * m + (k + 1) % m) for j in range(n) for k in range(m)]
        Bobj.add(v, f, mat, True, lambda p: (0, p.y - y, p.z - zc) if abs(p.x - cx) < ww * 0.43 else (sg * math.copysign(1, p.x - cx), 0, 0))

    # Tyre (exact outer radius r and width ww preserved)
    A = Builder()
    prof = [
        (-ww * 0.49, rimR - 0.003), (-ww * 0.50, r * 0.82), (-ww * 0.50, r * 0.93),
        (-ww * 0.45, r * 0.978), (-ww * 0.30, r), (-ww * 0.18, r), (-ww * 0.155, r - 0.005),
        (-ww * 0.095, r - 0.005), (-ww * 0.075, r), (ww * 0.075, r), (ww * 0.095, r - 0.005),
        (ww * 0.155, r - 0.005), (ww * 0.18, r), (ww * 0.30, r), (ww * 0.45, r * 0.978),
        (ww * 0.50, r * 0.93), (ww * 0.50, r * 0.82), (ww * 0.49, rimR - 0.003),
    ]
    ring(A, prof, 10, n=72)
    addobj(A, 'Tyre ' + tag, i + 1, spin, centre)

    # Forged bicolour 5-pair Y-spoke M8 rim (role 3 dark inner + role 7 diamond-cut outer)
    Rim = Builder()
    ring(Rim, [(-ww * 0.44, rimR - 0.014), (-ww * 0.44, rimR + 0.003), (ww * 0.44, rimR + 0.003), (ww * 0.48, rimR - 0.004), (ww * 0.45, rimR - 0.016), (-ww * 0.41, rimR - 0.018)], 3, n=64)
    ring(Rim, [(ww * 0.437, rimR - 0.012), (ww * 0.485, rimR - 0.004), (ww * 0.482, rimR + 0.001), (ww * 0.439, rimR - 0.001)], 7, n=64)
    for k in range(5):
        a = 2 * pi * k / 5
        for s in [-1, 1]:
            def pt(rad, off, x):
                return cx + sg * x, y + rad * cos(a + off), zc + rad * sin(a + off)
            dark = [pt(0.059, s * 0.055 - 0.14, ww * 0.46), pt(0.125, s * 0.12 - 0.10, ww * 0.42), pt(rimR - 0.014, s * 0.24 - 0.045, ww * 0.447), pt(rimR - 0.014, s * 0.24 + 0.065, ww * 0.447), pt(0.13, s * 0.13 + 0.11, ww * 0.42), pt(0.059, s * 0.055 + 0.12, ww * 0.46)]
            Rim.prism(dark, (-sg, 0, 0), 0.032, 3, True)
            bright = [pt(0.073, s * 0.087 - 0.050, ww * 0.464), pt(0.142, s * 0.145 - 0.044, ww * 0.432), pt(rimR - 0.019, s * 0.24 - 0.020, ww * 0.451), pt(rimR - 0.019, s * 0.24 + 0.029, ww * 0.451), pt(0.141, s * 0.145 + 0.028, ww * 0.432), pt(0.073, s * 0.087 + 0.050, ww * 0.464)]
            Rim.prism(bright, (-sg, 0, 0), 0.007, 7, True)
    Rim.ellipse((cx + sg * ww * 0.465, y, zc), (0.022, 0.068, 0.068), 3, 20, 10)
    Rim.ellipse((cx + sg * ww * 0.504, y, zc), (0.008, 0.028, 0.028), 7, 18, 8)
    for j in range(5):
        a = 2 * pi * j / 5
        Rim.ellipse((cx + sg * ww * 0.505, y + 0.049 * cos(a), zc + 0.049 * sin(a)), (0.008, 0.008, 0.008), 6, 10, 6)
    addobj(Rim, 'Bicolour star-spoke rim ' + tag, i + 1, spin, centre)

    # Compound ventilated brake rotor (395 mm front / 380 mm rear)
    Rotor = Builder()
    disk = dr * 0.5
    ring(Rotor, [(ww * 0.07, 0.073), (ww * 0.07, disk), (ww * 0.19, disk), (ww * 0.19, 0.073)], 6, n=64)
    addobj(Rotor, 'Compound ventilated rotor ' + tag, i + 1, spin, centre)

    # Rebuilt U-shaped straddling blue caliper (role 11, group 5-8) clearing rotor and rim spokes/barrel!
    C = Builder()
    is_front = i < 2
    a0 = pi * 0.72 if is_front else pi * 0.31
    half_ang = 0.34 if is_front else 0.25
    # Axial coordinates u (outward positive from wheel center)
    if is_front:
        u_in_lo, u_in_hi = -0.002, 0.0160
        u_out_lo, u_out_hi = 0.0565, 0.0770
        r_in, r_slot, r_out = 0.152, disk + 0.0035, disk + 0.0185  # 201..216 mm, clears 236 mm barrel
    else:
        u_in_lo, u_in_hi = 0.000, 0.0165
        u_out_lo, u_out_hi = 0.0585, 0.0810
        r_in, r_slot, r_out = 0.148, disk + 0.0035, disk + 0.0180  # 193.5..208 mm

    # Closed U-section polygon in (u, r) plane: inner pad -> slot -> outer pad -> outer bridge
    u_poly = [
        (u_in_lo, r_in), (u_in_hi, r_in), (u_in_hi, r_slot),
        (u_out_lo, r_slot), (u_out_lo, r_in), (u_out_hi, r_in),
        (u_out_hi, r_out - 0.006), (u_out_hi - 0.006, r_out),
        (u_in_lo + 0.006, r_out), (u_in_lo, r_out - 0.006),
    ]
    n_arc = 14
    m_sec = len(u_poly)
    angs = np.linspace(a0 - half_ang, a0 + half_ang, n_arc)
    verts_c = []
    for ang in angs:
        for uu, rr in u_poly:
            verts_c.append((cx + sg * uu, y + rr * cos(ang), zc + rr * sin(ang)))
    faces_c = []
    for j in range(n_arc - 1):
        for k in range(m_sec):
            k2 = (k + 1) % m_sec
            faces_c.append((j * m_sec + k, (j + 1) * m_sec + k, (j + 1) * m_sec + k2, j * m_sec + k2))
    # End caps (triangulated fan from simple ear decomposition on U-shape: 3 quads per cap)
    # 0:(in_lo,r_in),1:(in_hi,r_in),2:(in_hi,r_slot),3:(out_lo,r_slot),4:(out_lo,r_in),5:(out_hi,r_in),6:(out_hi,r_out-6),7:(out_hi-6,r_out),8:(in_lo+6,r_out),9:(in_lo,r_out-6)
    cap_quads = [(0, 1, 2, 9), (9, 2, 8, 8), (2, 3, 7, 8), (3, 6, 7, 7), (3, 4, 5, 6)]
    for end_idx, rev in [(0, True), (n_arc - 1, False)]:
        off_c = end_idx * m_sec
        for q in cap_quads:
            pts_q = []
            for idx_q in q:
                if idx_q not in pts_q:
                    pts_q.append(idx_q)
            if len(pts_q) >= 3:
                face_q = tuple(off_c + idx_q for idx_q in (reversed(pts_q) if rev else pts_q))
                faces_c.append(face_q)
    center_c = Vector((cx + sg * 0.5 * (u_in_lo + u_out_hi), y + 0.5 * (r_in + r_out) * cos(a0), zc + 0.5 * (r_in + r_out) * sin(a0)))
    C.add(verts_c, faces_c, 11, False, lambda p: p - center_c)
    addobj(C, 'Nonspinning caliper ' + tag, i + 5, knuckle, centre)

# ------------------------------------------------------------------ 9. SAVE .BLEND & GLB
bpy.context.view_layer.update()
bpy.ops.object.select_all(action='DESELECT')


def walk(o):
    yield o
    for c in o.children:
        yield from walk(c)


for o in walk(root):
    o.select_set(True)
bpy.context.view_layer.objects.active = root

for scene in bpy.data.scenes:
    scene.render.filepath = '//render.png'
for screen in bpy.data.screens:
    for area in screen.areas:
        for sp in area.spaces:
            if sp.type == 'FILE_BROWSER' and sp.params:
                sp.params.directory = b'//'
                sp.params.filename = ''

blend_path = OUT / 'BMW-M8-F92-stage2.blend'
glb_path = OUT / 'BMW-M8-F92-stage2.glb'
bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
bpy.ops.export_scene.gltf(
    filepath=str(glb_path),
    use_selection=True,
    export_extras=True,
    export_format='GLB',
    export_yup=True,
    export_apply=True,
    export_animations=False,
    export_materials='EXPORT',
)


# ------------------------------------------------------------------ 10. EXTRACT & EXPORT CINEMA / NEAR / FAR (NO VERTEX-CLUSTERING QUANTIZATION!)
def read_attr(items, attr, width, dtype=np.float32):
    d = np.empty(len(items) * width, dtype=dtype)
    items.foreach_get(attr, d)
    return d.reshape(-1, width)


def extract_scene_arrays(ratio=1.0):
    """Extract triangles from all mesh objects. If ratio < 1.0, apply topology-preserving COLLAPSE Decimate
    to non-plate objects (no grid clustering quantization!)."""
    data = []
    parts_meta = []
    mat_ids = list(M)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    for o in walk(root):
        if o.type != 'MESH':
            continue
        g = int(o['gameGroup'])
        mod = None
        if ratio < 0.999 and o.name != 'Registration':
            # Protect calipers a bit more than large body panels so U-shape stays crisp
            eff_ratio = max(ratio, 0.35) if g >= 5 else ratio
            mod = o.modifiers.new(name='_Stage2Decimate', type='DECIMATE')
            mod.decimate_type = 'COLLAPSE'
            mod.ratio = eff_ratio
            mod.use_collapse_triangulate = True
        depsgraph.update()
        o_eval = o.evaluated_get(depsgraph)
        me = o_eval.to_mesh()
        me.calc_loop_triangles()
        pos = read_attr(me.vertices, 'co', 3)
        mat = np.array(o.matrix_world)
        pos = pos @ mat[:3, :3].T + mat[:3, 3]
        if ratio < 0.999 and o.name.startswith('Tyre '):
            w_info = wheeldata[g - 1]
            yc_w, zc_w, r_nom = w_info['center'][1], w_info['center'][2], w_info['radius']
            dy_w = pos[:, 1] - yc_w
            dz_w = pos[:, 2] - zc_w
            rr_w = np.hypot(dy_w, dz_w)
            over = rr_w > r_nom
            if over.any():
                scale_w = r_nom / rr_w[over]
                pos[over, 1] = yc_w + dy_w[over] * scale_w
                pos[over, 2] = zc_w + dz_w[over] * scale_w
        corners = read_attr(me.loops, 'vertex_index', 1, np.int32).ravel()
        loops = read_attr(me.loop_triangles, 'loops', 3, np.int32).ravel()
        pos = pos[corners[loops]]
        normal = read_attr(me.corner_normals, 'vector', 3)[loops] @ mat[:3, :3].T
        nlen = np.linalg.norm(normal, axis=1, keepdims=True)
        normal = np.divide(normal, np.maximum(1e-6, nlen))
        mi = np.repeat(np.take(mat_ids, read_attr(me.loop_triangles, 'material_index', 1, np.int32).ravel()), 3)
        if o.name == 'Registration':
            uv_data = read_attr(me.uv_layers['UVMap'].data, 'uv', 2)[loops]
            normal[:, 0] = uv_data[:, 0] * 2.0 - 1.0
            normal[:, 1] = np.where(pos[:, 1] < 0, -1.0, 1.0)
            normal[:, 2] = 1.0 - uv_data[:, 1] * 2.0
            mi[:] = 28
        tri_count = len(pos) // 3
        parts_meta.append(dict(
            name=o.name, group=g, parent=o.parent.name if o.parent else None,
            triangles=int(tri_count), roles=sorted(set(int(x) for x in mi)),
            bounds=[np.round(pos.min(0), 4).tolist(), np.round(pos.max(0), 4).tolist()] if len(pos) else None,
        ))
        data.append(np.column_stack((pos, normal, mi, np.full(len(pos), g))))
        o_eval.to_mesh_clear()
        if mod is not None:
            o.modifiers.remove(mod)
    a = np.vstack(data)
    # Exact deduplication only at packed int16 storage precision (0.1 mm = 0.0001 m; half-step 0.05 mm < 0.1 mm)
    keys = np.rint(a * [10000, 10000, 10000, 127, 127, 127, 1, 1]).astype('<i4')
    _, first, inv = np.unique(keys, axis=0, return_index=True, return_inverse=True)
    v = a[first]
    faces = inv.reshape(-1, 3)

    # Clean zero-area quantized triangles and fix inverted winding
    p_int = np.rint(v[:, :3] * 10000).astype(np.int64)
    q = p_int[faces]
    cross = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    keep = np.any(cross != 0, axis=1)
    faces = faces[keep]
    # Compact unused vertices after degenerate removal
    used, mapped = np.unique(faces, return_inverse=True)
    v = v[used]
    faces = mapped.reshape(-1, 3)

    # Ensure no zero-length normals on non-plate vertices
    nonplate = v[:, 6] != 28
    nl = np.linalg.norm(v[nonplate, 3:6], axis=1)
    bad_n = nl < 1e-3
    if bad_n.any():
        idx_bad = np.flatnonzero(nonplate)[bad_n]
        v[idx_bad, 3:6] = np.array([0.0, 0.0, 1.0])

    # Orient faces to match vertex normals (except role 28 plate UV-encoded normals)
    p_int = np.rint(v[:, :3] * 10000).astype(np.int64)
    q = p_int[faces]
    cross = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    unit = cross / np.maximum(1.0, np.linalg.norm(cross, axis=1))[:, None]
    dots = (v[faces, 3:6] * unit[:, None, :]).sum(axis=2)
    bad = (dots.max(axis=1) < -0.2) & (v[faces[:, 0], 6] != 28)
    faces = faces.copy()
    faces[bad] = faces[bad][:, [0, 2, 1]]
    return v, faces, parts_meta


ax = [-YF, YR, (RF + RR) / 2.0]  # [1.4835, 1.3435, 0.352] EXACT header preserved!


def write_bin(path, v, faces, force32=False):
    pos = np.rint(v[:, :3] * 10000)
    assert np.isfinite(v).all() and np.max(np.abs(pos)) <= 32767
    wide = force32 or (len(v) > 65535)
    buf = np.zeros((len(v), 12), dtype=np.uint8)
    buf[:, :6] = np.ascontiguousarray(pos, dtype='<i2').view('u1')
    buf[:, 6:9] = np.rint(np.clip(v[:, 3:6], -1.0, 1.0) * 127).astype('i1').view('u1')
    buf[:, 9:11] = np.rint(v[:, 6:8]).astype(np.uint8)
    idx_bytes = faces.astype('<u4' if wide else '<u2').tobytes()
    out = struct.pack('<IIfff', len(v), faces.size, *ax) + buf.tobytes() + idx_bytes
    Path(path).write_bytes(out)
    return dict(
        path=str(path), vertices=int(len(v)), triangles=int(len(faces)),
        indexBits=32 if wide else 16, bytes=len(out),
        sha256=hashlib.sha256(out).hexdigest(),
    )


# Cinema (100% geometry, exact <0.1 mm dedup, 32-bit indices)
vc, fc, parts_cinema = extract_scene_arrays(ratio=1.0)
info_cinema = write_bin(OUT / 'cinema-m8-stage2.bin', vc, fc, force32=True)

# Near: if cinema <= 65535, use 100% geometry directly in uint16! Otherwise topology-preserving Collapse Decimate.
if len(vc) <= 65535:
    vn, fn, parts_near, near_ratio = vc, fc, parts_cinema, 1.0
else:
    near_ratio = min(0.95, 58000.0 / len(vc))
    vn, fn, parts_near = extract_scene_arrays(ratio=near_ratio)
    while len(vn) > 65535:
        near_ratio *= 0.85
        vn, fn, parts_near = extract_scene_arrays(ratio=near_ratio)
info_near = write_bin(OUT / 'near-m8-stage2.bin', vn, fn, force32=False)

# Far: topology-preserving Collapse Decimate targeting ~15k-22k vertices (well under 65,535 uint16, NO grid quantization!)
far_ratio = min(0.32, 18000.0 / max(1, len(vc)))
vf, ff, parts_far = extract_scene_arrays(ratio=far_ratio)
while len(vf) > 65535:
    far_ratio *= 0.75
    vf, ff, parts_far = extract_scene_arrays(ratio=far_ratio)
info_far = write_bin(OUT / 'far-m8-stage2.bin', vf, ff, force32=False)

# Glass (role 2) vs Interior/enclosure (Sports seats / dashboard / display / console) minimum distance check
glass_pts = vc[vc[:, 6] == 2, :3]
interior_obj = bpy.data.objects['Sports seats / dashboard / display / console']
me_i = interior_obj.data
mat_i = np.array(interior_obj.matrix_world)
int_pts = read_attr(me_i.vertices, 'co', 3) @ mat_i[:3, :3].T + mat_i[:3, 3]
# Compute exact pairwise min Euclidean distance (chunked so memory stays tiny)
min_d2 = 1e9
min_pair = None
for k in range(0, len(glass_pts), 256):
    g_chunk = glass_pts[k:k + 256]
    diff = g_chunk[:, None, :] - int_pts[None, :, :]
    d2 = (diff * diff).sum(axis=2)
    idx_min = int(np.argmin(d2))
    val = float(d2.ravel()[idx_min])
    if val < min_d2:
        min_d2 = val
        gi = k + idx_min // len(int_pts)
        ii = idx_min % len(int_pts)
        min_pair = (glass_pts[gi].tolist(), int_pts[ii].tolist())
min_glass_interior_mm = round(sqrt(min_d2) * 1000.0, 2)

# Save parts list & build summary
export_meta = dict(
    blend=dict(path=str(blend_path), sha256=hashlib.sha256(blend_path.read_bytes()).hexdigest(), bytes=blend_path.stat().st_size),
    glb=dict(path=str(glb_path), sha256=hashlib.sha256(glb_path.read_bytes()).hexdigest(), bytes=glb_path.stat().st_size),
    lods=dict(cinema=info_cinema, near=info_near, far=info_far),
    exportSettings=dict(
        vertexClusteringQuantization=False,
        dedupThresholdMm=0.05,
        cinemaRatio=1.0,
        nearRatio=round(near_ratio, 4),
        farRatio=round(far_ratio, 4),
        decimateMethod='Blender COLLAPSE modifier (topology-preserving, Registration plate protected)',
        axlesHeader=[round(x, 6) for x in ax],
        frontArchRzRestoredM=ARCH_RZ_F,
        rearArchRzM=ARCH_RZ_R,
    ),
    glassInteriorMinDistanceMm=min_glass_interior_mm,
    glassInteriorClosestPair=min_pair,
    wheels=wheeldata,
    parts=parts_cinema,
)
(OUT / 'stage2-export.json').write_text(json.dumps(export_meta, ensure_ascii=False, indent=2))
(OUT / 'parts.json').write_text(json.dumps(parts_cinema, ensure_ascii=False, indent=2))
print('STAGE2_BUILD_OK', json.dumps({
    'cinema': (info_cinema['vertices'], info_cinema['triangles']),
    'near': (info_near['vertices'], info_near['triangles'], near_ratio),
    'far': (info_far['vertices'], info_far['triangles'], far_ratio),
    'glassInteriorMinMm': min_glass_interior_mm,
}))
