"""BMW M4 G82 v9 aesthetic-refined parametric builder (stock 2020 M4 Competition RWD 8AT + original widebody).
Preserves exact OEM arch(y) lines (0 mm arch raise).
Units metres; +X driver left, -Y forward, +Z up.
Usage: nice -n 19 blender -b -t 2 --python build_m4_v4.py -- stock|widebody [--out DIR] [--bin-out DIR]
"""
import bpy, math, sys, json, struct, hashlib
from pathlib import Path
from mathutils import Vector, Matrix
import numpy as np
from math import sin, cos, pi, sqrt, exp

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['stock']
variant = argv[0]
assert variant in ('stock', 'widebody')
WIDE = variant == 'widebody'

def arg_val(flag, default):
    if flag in argv:
        return Path(argv[argv.index(flag) + 1]).resolve()
    return default

HERE = Path(__file__).resolve().parent
V9 = HERE.parent
OUT = arg_val('--out', Path('/workspace/tianshi/private-handoff/bmw-m4-g82/v9') / variant)
BIN_OUT = arg_val('--bin-out', V9 / variant)
OUT.mkdir(parents=True, exist_ok=True)
BIN_OUT.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(HERE))
from mesh_format import collapse, encode

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
for m in list(bpy.data.materials):
    bpy.data.materials.remove(m)

# Existing global material roles only (no new global materials).
# role 12 is fixed orange-red metallic paint/clearcoat: used ONLY on fixed widebody calipers (group 5-8).
M = {
    1: ('Original widebody red' if WIDE else 'Deep metallic green', (.24, .028, .04) if WIDE else (.025, .16, .079), .42, .30),
    2: ('Tinted glass', (.030, .050, .071), .12, .16),
    3: ('High-gloss black trim', (.013, .016, .019), .25, .27),
    4: ('Carbon fiber (roof, aero, bucket shell)', (.032, .036, .042), .34, .24),
    5: ('Matte black leather / rubber / liner', (.010, .011, .013), 0.0, .72),
    6: ('Bright machined metal / chrome', (.64, .68, .72), .94, .16),
    7: ('Dark gunmetal wheel / trim', (.20, .22, .25) if WIDE else (.16, .18, .21), .88, .26),
    8: ('Shadowline LED', (.74, .86, .96), .15, .18),
    9: ('Tail LED', (.53, .010, .019), .12, .23),
    10: ('Tire', (.016, .018, .020), 0, .69),
    11: ('Brake caliper', (.015, .08, .38), .38, .36),
    12: ('Orange-red caliper', (.93, .092, .039), .40, .19),
    13: ('Amber lens', (.78, .22, .035), .12, .27),
    14: ('Lamp housing', (.016, .021, .026), .28, .33),
    15: ('Optical projector', (.20, .28, .36), .58, .18),
    16: ('Inlet mesh', (.007, .009, .012), .10, .46),
    19: ('Black diffuser', (.019, .023, .026), .25, .42),
    22: ('Cabin leather', (.055, .039, .032), .04, .57),
    25: ('Mount', (.29, .32, .34), .15, .47),
    26: ('Reverse lamp', (.61, .67, .72), .20, .26),
    27: ('Plate frame', (.024, .026, .028), .25, .39),
    28: ('Registration', (.79, .81, .83), .08, .47),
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
    if i in (1, 4, 12):
        b.inputs['Coat Weight'].default_value = .54 if i == 12 else (.52 if i == 4 else .23)
        b.inputs['Coat Roughness'].default_value = .19 if i == 12 else (.22 if i == 4 else .32)
    if i == 2:
        b.inputs['Transmission Weight'].default_value = .39
        b.inputs['IOR'].default_value = 1.47
    if i in (8, 9, 13, 26):
        b.inputs['Emission Color'].default_value = (*c, 1)
        b.inputs['Emission Strength'].default_value = .20 if i == 8 else .12
    mats[i] = m


class Builder:
    def __init__(self):
        self.v = []; self.f = []; self.mid = []; self.smooth = []

    def add(self, v, f, mat, smooth=True, expected=None):
        off = len(self.v); self.v.extend(v)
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
        f = [(i * (nv + 1) + j, (i + 1) * (nv + 1) + j, (i + 1) * (nv + 1) + j + 1, i * (nv + 1) + j + 1)
             for i in range(nu) for j in range(nv)]
        self.add(v, f, mat, smooth, expected)

    def tube(self, pts, rad, mat, segments=8, closed=False):
        if len(pts) < 2:
            return
        pts = [Vector(p) for p in pts]; v = []
        for i, p in enumerate(pts):
            prev = pts[i - 1] if i or closed else p
            nxt = pts[(i + 1) % len(pts)] if i < len(pts) - 1 or closed else p
            t = (nxt - prev).normalized()
            up = Vector((0, 0, 1)) if abs(t.z) < .92 else Vector((0, 1, 0))
            x = t.cross(up).normalized(); y = t.cross(x).normalized()
            r = rad(i / max(1, len(pts) - 1)) if callable(rad) else rad
            for j in range(segments):
                q = 2 * pi * j / segments
                v.append(tuple(p + r * (x * cos(q) + y * sin(q))))
        f = []
        for i in range(len(pts) if closed else len(pts) - 1):
            j = (i + 1) % len(pts)
            for k in range(segments):
                kk = (k + 1) % segments
                f.append((i * segments + k, j * segments + k, j * segments + kk, i * segments + kk))
        self.add(v, f, mat, True)

    def ellipse(self, center, radii, mat, nu=28, nv=14):
        cx, cy, cz = center; rx, ry, rz = radii
        self.grid(lambda u, v: (cx + rx * sin(pi * v) * cos(2 * pi * u),
                                cy + ry * sin(pi * v) * sin(2 * pi * u),
                                cz + rz * cos(pi * v)),
                  nu, nv, mat, lambda p: (p.x - cx, p.y - cy, p.z - cz))

    def prism(self, poly, direction, depth, mat, smooth=False):
        d = Vector(direction).normalized() * depth
        n = len(poly)
        v = [tuple(Vector(p)) for p in poly] + [tuple(Vector(p) + d) for p in poly]
        f = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
        for i in range(n):
            j = (i + 1) % n
            f.append((i, j, n + j, n + i))
        self.add(v, f, mat, smooth)

    def obj(self, name, parent=None):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        for i in M:
            me.materials.append(mats[i])
        ids = list(M)
        for p, m, s in zip(me.polygons, self.mid, self.smooth):
            p.material_index = ids.index(m)
            p.use_smooth = s
        me.validate(); me.update()
        o = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(o)
        o.parent = parent
        return o


def interp(y, ps):
    if y <= ps[0][0]: return ps[0][1]
    if y >= ps[-1][0]: return ps[-1][1]
    i = next(i for i in range(len(ps) - 1) if ps[i][0] <= y <= ps[i + 1][0])
    x0, v0 = ps[i]; x1, v1 = ps[i + 1]
    d = (v1 - v0) / (x1 - x0)
    m0 = (v1 - ps[i - 1][1]) / (x1 - ps[i - 1][0]) if i else d
    m1 = (ps[i + 2][1] - v0) / (ps[i + 2][0] - x0) if i + 2 < len(ps) else d
    if d == 0: m0 = m1 = 0
    else: m0 = max(0, min(3, m0 / d)) * d; m1 = max(0, min(3, m1 / d)) * d
    t = (y - x0) / (x1 - x0)
    return (2 * t**3 - 3 * t * t + 1) * v0 + (t**3 - 2 * t * t + t) * (x1 - x0) * m0 + (-2 * t**3 + 3 * t * t) * v1 + (t**3 - t * t) * (x1 - x0) * m1

def smoothstep(a, b, x):
    q = max(0, min(1, (x - a) / (b - a)))
    return q * q * (3 - 2 * q)

# 2020 BMW M4 Competition Coupé RWD (8AT) OEM reference (4794 x 1887 x 1393 mm, WB 2857 mm, DIN 1725 kg)
FRONT, REAR = -2.397, 2.397
YF = FRONT + .860
YR = YF + 2.857
TF, TR = (1.772, 1.790) if WIDE else (1.617, 1.605)
WF, WR = (.305, .325) if WIDE else (.275, .285)
RIMF, RIMR = (.254, .254) if WIDE else (.2413, .254)
RF, RR = (RIMF + WF * .30, RIMR + WR * .30) if WIDE else (RIMF + WF * .35, RIMR + WR * .30)
# Strict OEM arch lines preserved (0 mm arch raise!)
FENDER_FRONT = .474 if WIDE else .454
FENDER_REAR = .477 if WIDE else .452
CROWN_FRONT = .478 if WIDE else .459
CROWN_REAR = .478 if WIDE else .450

# v9: OEM blueprint-calibrated width (1887 mm excl. mirrors), hood, beltline & rear deck heights (arch(y) untouched)
W = [(FRONT, .795), (-2.26, .868), (-1.94, .904), (YF, .934), (-1.15, .920), (-.75, .886),
     (-.08, .884), (.56, .894), (.86, .913), (YR, .934), (1.83, .922), (2.16, .882), (REAR, .785)]
S = [(FRONT, .748), (-2.23, .795), (-1.91, .850), (YF, .916), (-1.12, .946), (-.82, .964),
     (-.30, .925), (.20, .942), (.70, .975), (YR, 1.045), (1.84, 1.048), (2.15, 1.018), (REAR, .985)]
C = [(FRONT, .750), (-2.23, .792), (-1.92, .846), (YF, .895), (-1.10, .945), (-.82, .968),
     (.84, 1.005), (1.32, 1.048), (1.84, 1.048), (2.20, 1.018), (REAR, .988)]

def stockw(y): return interp(y, W)
def flare(y):
    if not WIDE: return 0
    return (.100 * exp(-((y - YF) / .52)**4) + .119 * exp(-((y - YR) / .55)**4)
            + .051 * exp(-((y - FRONT) / .37)**4) + .059 * exp(-((y - REAR) / .40)**4))
def w(y): return stockw(y) + flare(y)
def shoulder(y): return interp(y, S) + (.010 * exp(-((y - YR) / .53)**2) if WIDE else 0)
def core(y): return interp(y, C)
def topline(y, x):
    u = min(1, abs(x) / w(y))
    return core(y) + (shoulder(y) - core(y)) * u**2 + .017 * sin(pi * u)**2

# v4: softer 3D wrap-around bumper corner curvature (eliminates sharp vertical box corners)
def warp(y, x, t=1):
    a = min(1, abs(x) / max(.01, w(y)))
    front_wrap = (.215 * a**2.8 + .055 * 4 * (t - .46)**2) * (1 - smoothstep(FRONT, FRONT + .62, y))
    rear_wrap = (.205 * a**2.8 + .042 * 4 * (t - .54)**2) * smoothstep(REAR - .60, REAR, y)
    return y + front_wrap - rear_wrap

def arch(y):
    z = .145 if WIDE else .155
    for yc, r, ry, rz in [(YF, RF, FENDER_FRONT, CROWN_FRONT), (YR, RR, FENDER_REAR, CROWN_REAR)]:
        d = (y - yc) / ry
        if abs(d) < 1:
            z = max(z, r + rz * sqrt(max(0, 1 - d * d)))
    return min(shoulder(y) - .014, z)

def side(y, t, sg):
    z = arch(y) + (shoulder(y) - arch(y)) * t
    # Softened corner roll-in at front/rear ends + crisp G82 door undercut & upper shoulder crease
    end_roll = .028 * ((1 - smoothstep(FRONT, FRONT + .32, y))**2 + smoothstep(REAR - .32, REAR, y)**2)
    x = w(y) - .071 * (1 - t)**1.65 - .006 * t**7 + .016 * sin(pi * t)**2 - end_roll * (1 - sin(pi * t) * .5)
    x -= .040 * exp(-((y + .10) / .80)**4) * exp(-((t - .38) / .28)**2)
    x += .020 * exp(-((t - .78) / .052)**2) * exp(-((y - .02) / 1.25)**4)
    return sg * x, warp(y, x, t), z
def endw(y, t): return abs(_side_v3(y, t, 1)[0] if "_side_v3" in globals() else side(y, t, 1)[0])


# --- v4: continuous rear fender-to-bumper surface, entirely behind the rear wheel arches ---
from functools import lru_cache
_side_v3 = side
_REAR_YS = 2.00
_REAR_AE = .66
assert _REAR_YS > YR + FENDER_REAR

def _rear_original(a, t):
    x = a * endw(REAR, t)
    z = .155 + (topline(REAR, x) - .155) * t
    return np.array((x, warp(REAR, x, t), z), dtype=float)

@lru_cache(maxsize=4096)
def _rear_curve(t):
    eps = 1e-4
    p0 = np.array(_side_v3(_REAR_YS, t, 1), dtype=float)
    p1 = _rear_original(_REAR_AE, t)
    d0 = np.array(_side_v3(_REAR_YS + eps, t, 1)) - np.array(_side_v3(_REAR_YS - eps, t, 1))
    d1 = _rear_original(_REAR_AE - eps, t) - _rear_original(_REAR_AE + eps, t)
    A = np.array([[d0[0], -d1[0]], [d0[1], -d1[1]]])
    l0, l1 = np.linalg.solve(A, (p1 - p0)[:2])
    cc = p0 + d0 * l0
    cc[2] = (p0[2] + p1[2]) * .5
    # Rational quadratic: one smooth corner, tangent to both original panels.
    wt = 1.75
    u = np.linspace(0., 1., 181)[:, None]
    aa, bb, ccw = (1-u)**2, 2*(1-u)*u*wt, u*u
    pts = (aa*p0 + bb*cc + ccw*p1) / (aa + bb + ccw)
    pts[:, 2] = p0[2] + (p1[2]-p0[2])*(u[:, 0]**2*(3-2*u[:, 0]))
    seam_x = endw(REAR, t)
    xs = pts[:, 0]
    seam_u = float(np.interp(seam_x, xs[::-1], u[::-1, 0]))
    return u[:, 0], pts, pts[::-1, 0].copy(), seam_u

def side(y, t, sg):
    if y <= _REAR_YS:
        return _side_v3(y, t, sg)
    tt = round(float(max(0, min(1, t))), 5)
    us, pts, _, seam_u = _rear_curve(tt)
    f = max(0., min(1., (y-_REAR_YS)/(REAR-_REAR_YS)))
    u = f*seam_u
    x = float(np.interp(u, us, pts[:, 0]))
    yy = float(np.interp(u, us, pts[:, 1]))
    # Preserve the original vertical profile of the rear fender.
    return sg*x, yy, _side_v3(y, t, sg)[2]

def rear_curve_y(x, t):
    tt = round(float(max(0, min(1, t))), 5)
    us, pts, revx, seam_u = _rear_curve(tt)
    return float(np.interp(abs(x), revx, pts[::-1, 1]))



# --- v4 air-curtain: cut a clean opening and insert a closed, recessed solid duct ---
def ac_outline(K=48):
    # Coordinates: side-panel longitudinal parameter and absolute height.
    out = []
    cy = FRONT + .145
    cz = .405 if WIDE else .400
    for k in range(K):
        a = 2*pi*k/K
        ca, sa = cos(a), sin(a)
        px = math.copysign(abs(ca)**(2/3.5), ca)
        pz = math.copysign(abs(sa)**(2/3.5), sa)
        dz = (.135 if WIDE else .137)*pz
        half = .047 - .009*pz
        out.append((cy + half*px + .27*dz, cz + dz))
    return out

def ac_surface(y, z, sg, depth=0.):
    t = (z-arch(y))/(shoulder(y)-arch(y))
    x, yy, zz = side(y, t, sg)
    # Recess toward the inside of the front bumper, diagonally inward.
    return (x-sg*depth*.78, yy+depth*.62, zz)

def clip_half(poly, a, b, inside=True):
    if not poly:
        return []
    def dist(p):
        d = (b[0]-a[0])*(p[1]-a[1]) - (b[1]-a[1])*(p[0]-a[0])
        return d if inside else -d
    out = []
    prev = poly[-1]; dp = dist(prev)
    for cur in poly:
        dc = dist(cur)
        ip, ic = dp >= -1e-12, dc >= -1e-12
        if ip != ic:
            f = dp/(dp-dc)
            out.append(prev+(cur-prev)*f)
        if ic:
            out.append(cur)
        prev, dp = cur, dc
    clean_poly = []
    for p in out:
        if not clean_poly or np.linalg.norm(p[:2]-clean_poly[-1][:2]) > 1e-10:
            clean_poly.append(p)
    if len(clean_poly)>1 and np.linalg.norm(clean_poly[0][:2]-clean_poly[-1][:2]) <= 1e-10:
        clean_poly.pop()
    return clean_poly

def cut_air_curtain(ys, n, vs, fs):
    outline = ac_outline()
    ymin, ymax = min(p[0] for p in outline), max(p[0] for p in outline)
    zmin, zmax = min(p[1] for p in outline), max(p[1] for p in outline)
    V = list(vs); Fout = []
    for face_ in fs:
        row = face_[0]//(n+1)
        y0, y1 = ys[row], ys[row+1]
        points = [vs[k] for k in face_]
        if y1 < ymin or y0 > ymax or max(p[2] for p in points)<zmin or min(p[2] for p in points)>zmax:
            Fout.append(face_)
            continue
        poly = []
        for k in face_:
            yy = ys[k//(n+1)]
            poly.append(np.array([yy, vs[k][2], *vs[k]], dtype=float))
        remaining = poly
        pieces = []
        for k in range(len(outline)):
            a, b = outline[k], outline[(k+1)%len(outline)]
            outside = clip_half(remaining, a, b, inside=False)
            if len(outside)>=3:
                pieces.append(outside)
            remaining = clip_half(remaining, a, b, inside=True)
            if len(remaining)<3:
                break
        for piece in pieces:
            start = len(V)
            V.extend(tuple(float(c) for c in p[2:]) for p in piece)
            for k in range(1,len(piece)-1):
                tri=(start,start+k,start+k+1)
                p0,p1,p2=(Vector(V[q]) for q in tri)
                if (p1-p0).cross(p2-p0).length > 1e-12:
                    Fout.append(tri)
    return V,Fout

def add_air_curtain(sg):
    D = Builder()
    outline = ac_outline()
    K = len(outline)
    cy = sum(p[0] for p in outline)/K
    cz = sum(p[1] for p in outline)/K

    def ring_point(k, scale, depth, sweep=0.):
        y,z=outline[k]
        # Keep the outer ring identical to the cut boundary.
        y=cy+(y-cy)*scale+sweep
        z=cz+(z-cz)*scale
        return ac_surface(y,z,sg,depth)

    profiles = [
        (1.00, -.0004, 0., 1),
        (.96,  -.0004, 0., 1),
        (.89,   .0040, .001, 3),
        (.80,   .0190, .005, 3),
        (.70,   .0390, .012, 16),
        (.66,   .0430, .014, 16),
    ]
    rings=[[ring_point(k,s,d,sw) for k in range(K)] for s,d,sw,_ in profiles]
    center=Vector(ac_surface(cy,cz,sg,.043))
    outward=Vector((sg*.78,-.62,0)).normalized()
    for j in range(len(rings)-1):
        # Existing metals and dark trims separate the bevel, near wall and deep recess.
        groups={}
        for k in range(K):
            angle=2*pi*(k+.5)/K
            front_facing=cos(angle)
            upper=sin(angle)
            if j==0: mat=1
            elif j==1: mat=7 if front_facing<.25 else 4
            elif j==2: mat=6 if front_facing<-.15 else (7 if upper>.45 else 3)
            elif j==3: mat=7 if front_facing<-.35 else (4 if front_facing<.35 else 3)
            else: mat=3 if front_facing<-.15 else 16
            groups.setdefault(mat,[]).append((k,(k+1)%K,K+(k+1)%K,K+k))
        if j==0:
            expected=tuple(outward)
        else:
            expected=lambda p: tuple(outward*.55 + (center-p).normalized()*.8)
        for mat,ff in groups.items():
            D.add(rings[j]+rings[j+1],ff,mat,True,expected)

    # v6: open-through aerodynamic duct leading directly into the front wheelhouse (no blocking back wall).
    # Tunnel sweeps backward from the recessed throat (y ~ -2.25) to the wheelhouse exit port (y ~ -1.975),
    # staying cleanly inboard of the fender lip and forward of the steered tire envelope.
    exit_y = (YF - FENDER_FRONT) + .022
    exit_x_base = abs(side(YF - FENDER_FRONT, .32, 1)[0]) - .095
    tunnel_steps = [
        (0.00, .66, .0430, .014, 3),
        (0.30, .62, .0520, .095, 3),
        (0.65, .58, .0620, .185, 16),
        (1.00, .54, .0700, .268, 16),
    ]
    def tunnel_pt(k, frac, scale, depth, sweep):
        y0, z0 = outline[k]
        if frac == 0.0:
            return ring_point(k, scale, depth, sweep)
        p_start = Vector(ring_point(k, .66, .0430, .014))
        # Target open slot at the front wall of the wheelhouse
        zt = cz + (z0 - cz) * scale * .82
        xt = sg * (exit_x_base + (y0 - cy) * .35)
        yt = exit_y + (y0 - cy) * .28
        p_end = Vector((xt, yt, zt))
        # Smooth S-curve duct centerline
        f = frac * frac * (3 - 2 * frac)
        p = p_start.lerp(p_end, f)
        p.x -= sg * .018 * sin(pi * frac)
        return tuple(p)

    t_rings = [[tunnel_pt(k, fr, sc, dp, sw) for k in range(K)] for fr, sc, dp, sw, _ in tunnel_steps]
    for j in range(len(t_rings) - 1):
        vv = t_rings[j] + t_rings[j + 1]
        ff = [(k, (k + 1) % K, K + (k + 1) % K, K + k) for k in range(K)]
        mat_t = tunnel_steps[j + 1][4]
        # Inward-facing duct walls (visible from outside looking into the tunnel)
        def wall_norm(p, r0=t_rings[j], r1=t_rings[j+1]):
            c0 = sum((Vector(q) for q in r0), Vector((0,0,0))) / K
            c1 = sum((Vector(q) for q in r1), Vector((0,0,0))) / K
            cm = (c0 + c1) * .5
            return tuple((cm - p).normalized())
        D.add(vv, ff, mat_t, True, wall_norm)

    # Outer shell of the duct (solid wall thickness so the open tunnel is watertight from inside the wheelhouse too)
    outer_t = []
    for fr, sc, dp, sw, _ in tunnel_steps:
        if fr == 0.0:
            outer_t.append(rings[0])
        else:
            ring_out = []
            for k in range(K):
                pi_ = Vector(tunnel_pt(k, fr, sc, dp, sw))
                c_ = sum((Vector(tunnel_pt(m, fr, sc, dp, sw)) for m in range(0, K, 4)), Vector((0,0,0))) / (K // 4)
                d_ = (pi_ - c_).normalized()
                ring_out.append(tuple(pi_ + d_ * .009))
            outer_t.append(ring_out)
    for j in range(len(outer_t) - 1):
        vv = outer_t[j] + outer_t[j + 1]
        ff = [(k, (k + 1) % K, K + (k + 1) % K, K + k) for k in range(K)]
        def out_norm(p, r0=outer_t[j], r1=outer_t[j+1]):
            c0 = sum((Vector(q) for q in r0), Vector((0,0,0))) / K
            c1 = sum((Vector(q) for q in r1), Vector((0,0,0))) / K
            cm = (c0 + c1) * .5
            return tuple((p - cm).normalized())
        D.add(vv, ff, 3, False, out_norm)
    # Exit rim lip + molded flange collar sealing the air-curtain exit into the front wheelhouse plastic liner (leaves center OPEN!)
    vv = t_rings[-1] + outer_t[-1]
    ff = [(k, (k + 1) % K, K + (k + 1) % K, K + k) for k in range(K)]
    D.add(vv, ff, 3, False, (0, 1, 0))
    # Wide molded collar flange around the wheelhouse exit port joining cleanly to the wheelhouse front bulkhead
    flange_out = []
    c_exit = sum((Vector(q) for q in outer_t[-1]), Vector((0, 0, 0))) / K
    for k in range(K):
        p_o = Vector(outer_t[-1][k])
        d_ = (p_o - c_exit)
        d_.y = 0.0
        d_ = d_.normalized() if d_.length > 1e-6 else Vector((sg, 0, 0))
        flange_out.append((p_o.x + d_.x * .028, p_o.y - .003, p_o.z + d_.z * .028))
    D.add(outer_t[-1] + flange_out, ff, 5, False, (0, 1, 0))
    # Molded front wheelhouse bulkhead liner connecting the fender arch front edge inward to the inner wheelhouse wall,
    # framing the open air-curtain exit cleanly with zero floating gap.
    inner_x = .49 if WIDE else .43
    y_arch_f = YF - FENDER_FRONT
    # Upper wheelhouse front bulkhead above the duct exit (z = 0.56..0.76)
    D.grid(lambda u, v: (
        sg * (inner_x + (abs(side(y_arch_f, .45 + .35 * v, sg)[0]) - .042 - inner_x) * u),
        y_arch_f + .018 + .025 * (1 - u),
        .555 + .210 * v
    ), 10, 6, 5, (0, 1, 0), False)
    # Inboard wheelhouse front bulkhead beside the duct exit (x = inner_x..exit_inboard, z = 0.19..0.56)
    exit_in_x = min(abs(q[0]) for q in flange_out)
    D.grid(lambda u, v: (
        sg * (inner_x + max(.04, exit_in_x - inner_x + .012) * u),
        y_arch_f + .018 + .020 * (1 - u),
        .190 + .370 * v
    ), 8, 8, 5, (0, 1, 0), False)
    # Lower wheelhouse front bulkhead below the duct exit (z = 0.16..0.28)
    exit_lo_z = min(q[2] for q in flange_out)
    D.grid(lambda u, v: (
        sg * (inner_x + (abs(side(y_arch_f, .10, sg)[0]) - .045 - inner_x) * u),
        y_arch_f + .016 + .018 * (1 - u),
        .165 + max(.04, exit_lo_z - .160) * v
    ), 10, 4, 5, (0, 1, 0), False)

    # Closed, angled guide vane with a raised longitudinal ridge and contrasting faces.
    # Each section tapers toward both ends and remains behind the outer bumper surface.
    sections=[]
    half_len=.102 if WIDE else .105
    for i,q in enumerate(np.linspace(-1.,1.,12)):
        z=cz+half_len*float(q)
        y=cy+.27*(z-cz)
        taper=.62+.38*sin(pi*(i+.5)/12)
        section=[
            (y-.014*taper,.025),  # rear-facing edge
            (y-.004*taper,.008),  # bright ridge
            (y+.013*taper,.022),  # front-facing angled edge
            (y+.019*taper,.041),
            (y-.010*taper,.041),
        ]
        sections.append([ac_surface(yy,float(z),sg,dd) for yy,dd in section])
    # Light silver ridge face, satin metal opposite face, dark recessed side walls.
    face_mats=[6,7,3,16,4]
    groups={}
    for j in range(len(sections)-1):
        for k in range(5):
            kk=(k+1)%5
            groups.setdefault(face_mats[k],[]).append((j*5+k,j*5+kk,(j+1)*5+kk,(j+1)*5+k))
    last=(len(sections)-1)*5
    vv=[p for sec in sections for p in sec]
    for mat,ff in groups.items():
        def vane_dir(p):
            q=max(-1.,min(1.,(p.z-cz)/half_len))
            c=Vector(ac_surface(cy+.27*half_len*q+.002,cz+half_len*q,sg,.030))
            return tuple(p-c)
        D.add(vv,ff,mat,False,vane_dir)
    D.add(vv,[(4,3,2,1,0)],3,False,(0,0,-1))
    D.add(vv,[tuple(range(last,last+5))],3,False,(0,0,1))
    addobj(D,'Front recessed air-curtain duct '+('FR' if sg<0 else 'FL'))


root = bpy.data.objects.new('Original G82 M4 Competition ' + variant, None)
bpy.context.collection.objects.link(root)
root['original_project_replica'] = True
root['variant'] = variant
root['OEM_reference_year'] = 2020
root['OEM_reference_model'] = 'BMW M4 Competition Coupe'
root['OEM_reference_drive'] = 'RWD'
root['OEM_reference_transmission'] = '8-speed M Steptronic (2 pedals)'
root['OEM_reference_length'] = 4.794
root['OEM_reference_height'] = 1.393
root['OEM_reference_width'] = 1.887
root['wheelbase'] = 2.857
root['coordinate_system'] = '+X driver left, -Y forward, +Z up'

def addobj(B, name, group=0, parent=root, origin=None):
    o = B.obj(name, parent)
    o['gameGroup'] = group
    if origin is not None:
        o.data.transform(Matrix.Translation(-Vector(origin)))
    return o

def empty(name, parent, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(o)
    o.parent = parent; o.location = loc
    return o

# --- 1. Body shell, sculpted bonnet, shoulder crease, smooth rolled arch lip ---
B = Builder(); Kit = Builder()
SIDE_RANGES = []
for sg in [-1, 1]:
    ys = sorted(set(np.linspace(FRONT, REAR, 220).tolist()
                    + [yc + d for yc, ry in ((YF, FENDER_FRONT), (YR, FENDER_REAR))
                       for d in np.linspace(-ry, ry, 54)]))
    n = 26
    vs = [side(y, j / n, sg) for y in ys for j in range(n + 1)]
    fs = [(i * (n + 1) + j, (i + 1) * (n + 1) + j, (i + 1) * (n + 1) + j + 1, i * (n + 1) + j + 1)
          for i in range(len(ys) - 1) for j in range(n)]
    vs, fs = cut_air_curtain(ys, n, vs, fs)
    side_start = len(B.v)
    B.add(vs, fs, 1, True, (sg, 0, 0))
    SIDE_RANGES.append((sg, side_start, len(B.v)))

    def hood(u, v):
        # v9: hood ends at blueprint A-pillar base y = -0.820 (span 1.577 m from FRONT=-2.397)
        # Sculpted twin G82 powerdome creases fanning from kidney tops (x=0.20) to A-pillars (x=0.38)
        y = FRONT + 1.577 * u; x = w(y) * v
        env = sin(pi * u)**1.5
        ridge = .034 * exp(-((abs(x) - (.22 + .16 * u)) / .075)**2) * env
        trough = -.020 * exp(-((abs(x) - (.11 + .08 * u)) / .055)**2) * sin(pi * min(1, u * 1.08))**1.6
        fender_hum = .018 * exp(-((abs(x) - (.56 + .06 * u)) / .16)**2) * env
        return sg * x, warp(y, x, 1), topline(y, x) + ridge + trough + fender_hum

    B.grid(hood, 87, 44, 1, (0, 0, 1))
    B.grid(lambda u, v: tuple((1 - v) * a + v * b for a, b in zip(hood(u, 1), side(FRONT + 1.577 * u, 1, sg))), 76, 6, 1, (sg, 0, 1))

    def belt(u, v):
        y = -.820 + 2.660 * u
        inner = interp(y, [(-.82, .722), (-.35, .688), (.48, .686), (1.15, .658), (1.84, .615)])
        x = inner + (w(y) - inner) * v
        return sg * x, warp(y, x, 1), topline(y, x)

    B.grid(belt, 96, 18, 1, (0, 0, 1))
    B.grid(lambda u, v: tuple((1 - v) * a + v * b for a, b in zip(belt(u, 1), side(-.820 + 2.660 * u, 1, sg))), 88, 6, 1, (sg, 0, 1))

    def deck(u, v):
        y = 1.840 + (REAR - 1.840) * u; x = w(y) * v
        return sg * x, warp(y, x, 1), topline(y, x)

    B.grid(deck, 40, 39, 1, (0, 0, 1))
    B.grid(lambda u, v: tuple((1 - v) * a + v * b for a, b in zip(deck(u, 1), side(1.840 + (REAR - 1.840) * u, 1, sg))), 40, 6, 1, (sg, 0, 1))

    # Exact OEM arch lip + wheelhouse liner
    for yc, r, ry, rz, inside in [(YF, RF, FENDER_FRONT, CROWN_FRONT, .49 if WIDE else .43),
                                   (YR, RR, FENDER_REAR, CROWN_REAR, .56 if WIDE else .54)]:
        pts = []
        for th in np.linspace(0, pi, 85):
            y = yc + ry * cos(th); z = r + rz * sin(th); x = abs(side(y, 0, sg)[0])
            pts.append((sg * (x + .0015), y, z))
        B.tube(pts, .0055, 1, 8)
        B.grid(lambda u, v: (sg * (abs(side(y := yc + ry * cos(pi * u), 0, sg)[0]) - .054 * v),
                             y, r + rz * sin(pi * u) + .018 * v), 40, 3, 3, (0, 0, -1))
        B.grid(lambda u, v: (sg * inside, y := yc + (2 * u - 1) * .51,
                             .152 + (min(.88, topline(y, inside) - .046) - .152) * v), 20, 10, 3, (sg, 0, 0))
        if WIDE:
            def over(u, v):
                y = yc + ry * cos(pi * u) + .018 * cos(pi * u) * v
                z = r + rz * sin(pi * u) + (.012 + .063 * sin(pi * u)**.6) * v
                a = arch(y); t = max(0, min(1, (z - a) / (shoulder(y) - a)))
                x, wy, zz = side(y, t, sg)
                return x + sg * (.009 + .009 * sin(pi * v) * sin(pi * u)), wy, zz
            Kit.grid(over, 90, 12, 1, (sg, 0, 0))
            Kit.tube([over(u, 1) for u in np.linspace(.035, .965, 78)], .0030, 3, 6)
            for u in np.linspace(.12, .88, 7):
                x, y, z = over(u, .85)
                Kit.ellipse((x + sg * .002, y, z), (.003, .0044, .0044), 6, 10, 7)

    # Door shutlines
    for yy, zz0, zz1 in [(-.965, .29, .915), (.75, .29, .945)]:
        pts = []
        for z in np.linspace(zz0, zz1, 40):
            y = yy + .048 * (z - .61); a = arch(y)
            zz = max(a + .015, min(z, shoulder(y) - .006))
            x, wy, zz = side(y, (zz - a) / (shoulder(y) - a), sg)
            pts.append((x + sg * .002, wy, zz))
        B.tube(pts, .0022, 3, 6)

    # M black sill band
    pts = []
    for y in np.linspace(YF + .53, YR - .53, 104):
        a = arch(y); z = .200 if not WIDE else .177
        if a + .008 < z < shoulder(y):
            x, wy, z = side(y, (z - a) / (shoulder(y) - a), sg)
            pts.append((x + sg * (.006 if not WIDE else .028), wy, z))
    B.tube(pts, .012 if not WIDE else .017, 3, 8)
    if WIDE:
        Kit.grid(lambda u, v: (sg * (abs(side(y := YF + .55 + (YR - YF - 1.1) * u, .025, sg)[0]) + .034 * v),
                               y, .145 + .013 * v), 75, 7, 4, (0, 0, 1))

    # Door handle & side fender breather
    y = .50; z = .785; a = arch(y); x, wy, z = side(y, (z - a) / (shoulder(y) - a), sg)
    B.tube([(x + sg * .002, wy - .071, z), (x + sg * .011, wy - .038, z + .007),
            (x + sg * .011, wy + .038, z + .007), (x + sg * .002, wy + .067, z)], .007, 1, 8)
    gy = -1.008; gz = .681
    def vent(u, v):
        y = gy - .074 + .14 * u - .028 * v; z = gz - .042 + .096 * v
        a = arch(y); t = max(.01, min(.99, (z - a) / (shoulder(y) - a)))
        x, wy, zz = side(y, t, sg)
        return x + sg * .005, wy, zz
    B.grid(vent, 22, 13, 16, (sg, 0, 0))
    for u in [.20, .48, .76]:
        B.tube([vent(u, v) for v in np.linspace(.12, .86, 18)], .0032, 3, 7)

    # Bonnet shutlines
    B.tube([(xx, yy, zz + .0018) for u in np.linspace(.05, .965, 90) for xx, yy, zz in [hood(u, .77)]], .0019, 3, 6)

addobj(B, 'G82 panel shell / creased bonnet / door / flared haunch')
if WIDE:
    addobj(Kit, 'Original widebody panel kit / fasteners / carbon sill')

# --- 2. Sleek Coupé Greenhouse, True Hofmeister Kink, Double-Bubble Carbon Roof, Shark-Fin, M Twin-Stalk Mirrors ---
Cab = Builder()
def topZ(y):
    # v9: blueprint-calibrated G82 fastback roofline (A-base -0.82, A-top -0.14, apex +0.30 at 1.393 m, C-end +1.84)
    return interp(y, [(-.82, .968), (-.62, 1.088), (-.38, 1.258), (-.14, 1.352), (.10, 1.385),
                      (.30, 1.393), (.58, 1.384), (.86, 1.345), (1.14, 1.280), (1.42, 1.180),
                      (1.64, 1.102), (1.84, 1.045)])
def upperX(y):
    return interp(y, [(-.82, .722), (-.48, .635), (-.14, .572), (.24, .564), (.58, .562),
                      (.90, .576), (1.22, .596), (1.54, .608), (1.84, .615)])
def lowerX(y):
    return interp(y, [(-.82, .722), (-.35, .688), (.48, .686), (1.15, .658), (1.84, .615)])
def beltZ(y): return topline(y, lowerX(y))
def roofZ(y, s):
    return topZ(y) - .034 * s * s * sin(pi * (y + .82) / 2.66) - .009 * exp(-(s / .32)**2) * exp(-((y - .34) / .44)**4)

# Windshield (-0.82..-0.14), carbon roof (-0.14..0.80), fastback rear glass (0.80..1.84)
for a, b, mat in [(-.82, -.14, 2), (-.14, .80, 4), (.80, 1.84, 2)]:
    Cab.grid(lambda u, v: (upperX(y := a + (b - a) * u) * (s := 2 * v - 1), y, roofZ(y, s)), 60, 45, mat, (0, 0, 1))

# Shark-fin roof antenna (positioned at y=0.62..0.76, compact height matching blueprint)
Cab.prism([(0, .62, roofZ(.62, 0) - .002), (0, .76, roofZ(.76, 0) - .002),
           (0, .745, roofZ(.745, 0) + .026), (0, .68, roofZ(.68, 0) + .014)], (1, 0, 0), .015, 3)
Cab.prism([(0, .62, roofZ(.62, 0) - .002), (0, .76, roofZ(.76, 0) - .002),
           (0, .745, roofZ(.745, 0) + .026), (0, .68, roofZ(.68, 0) + .014)], (-1, 0, 0), .015, 3)

# Hofmeister kink rear window boundary curve y_kink(t)
def y_kink(t):
    # Classic BMW forward-hooking Hofmeister kink calibrated to G82 side blueprint (y ~ 1.18..1.28)
    return 1.200 + .095 * t - .075 * exp(-((t - .18) / .17)**2)

for sg in [-1, 1]:
    def cabin(y, t):
        return sg * (lowerX(y) + (upperX(y) - lowerX(y)) * t + .009 * sin(pi * t)), y, beltZ(y) + (roofZ(y, sg) - beltZ(y)) * t

    # A-pillar (painted), front door glass, B-pillar (gloss black)
    for a, b, mat in [(-.82, -.66, 1), (-.66, .305, 2), (.305, .360, 3)]:
        Cab.grid(lambda u, v: cabin(a + (b - a) * u, v), 42, 22, mat, (sg, 0, 0))
    # Rear quarter glass bounded by Hofmeister kink curve y_kink(v)
    Cab.grid(lambda u, v: cabin(.360 + (y_kink(v) - .360) * u, v), 42, 24, 2, (sg, 0, 0))
    # Sculpted painted C-pillar starting cleanly from y_kink(v) to rear deck 1.84
    Cab.grid(lambda u, v: cabin(y_kink(v) + (1.84 - y_kink(v)) * u, v), 42, 24, 1, (sg, 0, 0))

    # Shadowline gloss-black window surround wrapping cleanly around Hofmeister kink
    Cab.tube([cabin(y, .035) for y in np.linspace(-.65, y_kink(.035), 90)], .006, 3, 8)
    Cab.tube([cabin(y, .965) for y in np.linspace(-.65, y_kink(.965), 90)], .006, 3, 8)
    Cab.tube([cabin(y_kink(t), t) for t in np.linspace(.035, .965, 32)], .0065, 3, 8)

    # Carbon roof twin longitudinal fins
    Cab.tube([(sg * .225, y, roofZ(y, sg * .225 / upperX(y)) + .003) for y in np.linspace(-.06, .74, 55)], .0034, 4, 6)

    # Authentic M Twin-Stalk Aerodynamic Wing Mirror (shifted forward to y ~ -0.60 matching blueprint)
    Cab.tube([(sg * .702, -.586, .952), (sg * .792, -.598, .965), (sg * .852, -.605, .982)], .015, 3, 8)
    Cab.tube([(sg * .710, -.594, .996), (sg * .778, -.610, 1.032), (sg * .848, -.618, 1.046)], .013, 4 if WIDE else 3, 8)
    def mcap(u, v):
        th = 2 * pi * v
        span_x = .795 + .185 * u
        horn_z = .028 * exp(-((u - .16) / .18)**2)
        rx_y = .052 * (1 - .38 * (u - .45)**2) * (1 - .35 * max(0, .25 - u))
        rx_z = .044 * sin(pi * (0.12 + 0.82 * u)) + .008
        cy = -.610 + .022 * u**2
        cz = 1.015 + horn_z - .010 * u
        return sg * span_x, cy + rx_y * cos(th), cz + rx_z * sin(th)
    Cab.grid(mcap, 28, 18, 4 if WIDE else 3, lambda p: (p.x - sg * .88, p.y + .61, p.z - 1.015))
    Cab.tube([(sg * (.845 + .115 * t), -.656 + .018 * t, 1.016 - .008 * t) for t in np.linspace(0, 1, 14)], .0036, 8, 6)
    Cab.ellipse((sg * .905, -.560, 1.012), (.072, .010, .036), 15, 24, 10)

addobj(Cab, 'Carbon roof / Hofmeister kink glazing / M twin-stalk mirrors')

# --- 3. LHD Interior: Full Dark Cabin Trim (0 Body Paint Visible), M Carbon Bucket Seats, Curved Display, M Wheel & Square M Steptronic Shifter ---
I = Builder()

# 3A. Full Interior Cabin Liner (eliminates ALL exposed body paint on doors, sills, A/B/C pillars, roof & floor)
# Floor carpet + front footwell firewall + rear trunk bulkhead
I.grid(lambda u, v: ((2 * u - 1) * .72, -.82 + 2.50 * v, .218), 6, 8, 19, (0, 0, 1), False)
I.grid(lambda u, v: ((2 * u - 1) * .70, -.80, .218 + .66 * v), 5, 4, 19, (0, 1, 0), False)
I.grid(lambda u, v: ((2 * u - 1) * .66, 1.66, .218 + .80 * v), 5, 4, 19, (0, -1, 0), False)
# Roof anthracite headliner (offset 14 mm below carbon roof)
I.grid(lambda u, v: (upperX(y := -.14 + .94 * u) * (s_ := (2 * v - 1) * .97), y, roofZ(y, s_) - .015), 10, 8, 5, (0, 0, -1), True)

for sg in [-1, 1]:
    def door_inner(u, v):
        y = -.82 + 2.52 * u
        z0 = .215
        z1 = beltZ(y) + .004
        z = z0 + (z1 - z0) * v
        inset = .030 + .018 * sin(pi * v)
        x = lowerX(y) - inset
        return (sg * x, y, z)
    I.grid(door_inner, 18, 7, 5, (-sg, 0, 0), True)
    I.grid(lambda u, v: (
        sg * (lowerX(y := -.80 + 2.48 * u) - .032 + .046 * v),
        y,
        beltZ(y) - .002 + .006 * v
    ), 16, 2, 3, (0, 0, 1), False)
    # Sculpted inner door armrest + carbon fiber door trim inlay + metallic door handle + speaker grille
    I.prism([(sg * (lowerX(-.36) - .085), -.36, .635), (sg * (lowerX(-.36) - .030), -.36, .635),
             (sg * (lowerX(.52) - .030), .52, .650), (sg * (lowerX(.52) - .085), .52, .650)], (0, 0, 1), .048, 5)
    I.prism([(sg * (lowerX(-.42) - .052), -.42, .745), (sg * (lowerX(-.42) - .032), -.42, .745),
             (sg * (lowerX(.55) - .032), .55, .765), (sg * (lowerX(.55) - .052), .55, .765)], (0, 0, 1), .028, 4)
    I.prism([(sg * (lowerX(-.18) - .062), -.18, .752), (sg * (lowerX(-.18) - .046), -.18, .752),
             (sg * (lowerX(-.06) - .046), -.06, .756), (sg * (lowerX(-.06) - .062), -.06, .756)], (0, 0, 1), .018, 6)
    # Inner door sill trim + metallic M4 scuff plate
    I.prism([(sg * .61, -.54, .218), (sg * .69, -.54, .218), (sg * .69, .68, .218), (sg * .61, .68, .218)], (0, 0, 1), .035, 3)
    I.prism([(sg * .63, -.26, .254), (sg * .67, -.26, .254), (sg * .67, .32, .254), (sg * .63, .32, .254)], (0, 0, 1), .004, 6)

    # Inner A-pillar, B-pillar & C-pillar dark anthracite trim (hides painted outer A/C pillars!)
    def cabin_in(y, t):
        cx_, cy_, cz_ = cabin(y, t)
        return (cx_ - sg * .018, cy_, cz_ - .008)
    for y0, y1 in [(-.82, -.640), (.300, .365)]:
        I.grid(lambda u, v, a=y0, b=y1: cabin_in(a + (b - a) * u, v), 5, 7, 5, (-sg, 0, 0), True)
    I.grid(lambda u, v: cabin_in(y_kink(v) + (1.80 - y_kink(v)) * u, v), 6, 7, 5, (-sg, 0, 0), True)
    I.tube([cabin_in(-.82 + .68 * u, .97) for u in np.linspace(0, 1, 14)], .014, 5, 6)

# 3B. Dashboard + Carbon Trim + BMW Curved Display
I.prism([(-.67, -.60, .855), (.67, -.60, .855), (.66, -.34, .798), (-.66, -.34, .798)], (0, 0, -1), .125, 3)
I.prism([(-.63, -.365, .795), (.63, -.365, .795), (.63, -.335, .826), (-.63, -.335, .826)], (0, 1, 0), .016, 4)
for vx in [-.11, .04]:
    I.prism([(vx - .055, -.350, .748), (vx + .055, -.350, .748), (vx + .055, -.345, .785), (vx - .055, -.345, .785)], (0, 1, 0), .012, 6)

def curved_disp(u, v, y_off=0.0):
    x = -.16 + .69 * u
    y = -.435 + .032 * (u - .35)**2 + .022 * u + y_off
    z = .842 + .128 * v
    return (x, y, z)
I.grid(lambda u, v: curved_disp(u, v, -.014), 24, 5, 3, (0, -1, 0), False)
I.grid(lambda u, v: curved_disp(u, v, .000), 24, 5, 3, (0, 1, 0), False)
for v_e, nz in [(0.0, -1), (1.0, 1)]:
    I.grid(lambda u, w: curved_disp(u, v_e, -.014 + .014 * w), 24, 2, 3, (0, 0, nz), False)
for u_e, nx in [(0.0, -1), (1.0, 1)]:
    I.grid(lambda v, w: curved_disp(u_e, v, -.014 + .014 * w), 5, 2, 3, (nx, 0, 0), False)
I.grid(lambda u, v: curved_disp(.015 + .97 * u, .06 + .88 * v, .002), 22, 5, 15, (0, 1, 0), False)
I.tube([curved_disp(.66 + .09 * cos(a), .48 + .28 * sin(a), .0045) for a in np.linspace(.2, pi - .2, 14)], .0026, 8, 5)
I.tube([curved_disp(.85 + .09 * cos(a), .48 + .28 * sin(a), .0045) for a in np.linspace(.2, pi - .2, 14)], .0026, 8, 5)
I.tube([curved_disp(.08 + .42 * t, .55, .0045) for t in np.linspace(0, 1, 8)], .0022, 6, 5)
I.tube([curved_disp(.08 + .32 * t, .35, .0045) for t in np.linspace(0, 1, 6)], .0022, 6, 5)
for u_s in [.24, .74]:
    p0 = curved_disp(u_s, .02, -.012)
    I.tube([(p0[0], p0[1], p0[2]), (p0[0], p0[1] - .03, .815)], .012, 3, 6)

# 3C. M Steering Wheel on +X driver side (+0.35 m) with red 12-o'clock stripe, red M1/M2 buttons & carbon paddles
sx, sy, sz = .35, -.268, .852
I.tube([(sx, -.425, .842), (sx, sy - .015, sz)], .026, 3, 10)
def sw_pt(ang, rad=.138, dy=0.0):
    return (sx + rad * cos(ang), sy + .027 * sin(ang) + dy, sz + rad * .97 * sin(ang))
I.tube([sw_pt(a) for a in np.linspace(0, 2 * pi, 44, endpoint=False)], .0145, 5, 8, True)
I.tube([sw_pt(a, .138, .001) for a in np.linspace(pi * .47, pi * .53, 8)], .0152, 12, 8)
I.ellipse((sx, sy + .004, sz), (.050, .024, .050), 3, 16, 8)
I.tube([sw_pt(a, .048, .016) for a in np.linspace(0, 2 * pi, 22, endpoint=False)], .0024, 6, 6, True)
I.ellipse((sx, sy + .026, sz), (.014, .004, .014), 11, 10, 5)
for sgn in [-1, 1]:
    I.prism([(sx + sgn * .042, sy - .004, sz - .017), (sx + sgn * .128, sy - .004, sz - .015),
             (sx + sgn * .128, sy + .004, sz + .018), (sx + sgn * .042, sy + .004, sz + .020)], (0, 1, 0), .012, 4)
    I.prism([(sx + sgn * .062, sy + .008, sz - .008), (sx + sgn * .108, sy + .008, sz - .008),
             (sx + sgn * .108, sy + .012, sz + .010), (sx + sgn * .062, sy + .012, sz + .010)], (0, 1, 0), .005, 6)
    bx_m = sx + sgn * .086
    I.prism([(bx_m - .013, sy + .006, sz + .018), (bx_m + .013, sy + .006, sz + .018),
             (bx_m + .011, sy + .012, sz + .040), (bx_m - .011, sy + .012, sz + .040)], (0, 1, 0), .011, 12)
for sgn in [-1, 1]:
    I.tube([(sx + sgn * .018, sy + .002, sz - .042), (sx + sgn * .026, sy - .018, sz - .128)], .0095, 4, 6)
I.tube([(sx - .026, sy - .016, sz - .125), (sx + .026, sy - .016, sz - .125)], .006, 6, 6)
for sgn in [-1, 1]:
    px = sx + sgn * .092
    I.prism([(px - .015, sy - .036, sz - .018), (px + .015, sy - .036, sz - .018),
             (px + .018, sy - .026, sz + .064), (px - .018, sy - .026, sz + .064)], (0, 1, 0), .008, 4)
    I.prism([(px - .007, sy - .027, sz + .040), (px + .007, sy - .027, sz + .040),
             (px + .008, sy - .025, sz + .056), (px - .008, sy - .025, sz + .056)], (0, 1, 0), .003, 12)

# 3D. 8-Speed M Steptronic 2-pedal layout (+ dead pedal; NO clutch pedal!)
I.prism([(.432, -.525, .295), (.478, -.525, .295), (.478, -.495, .390), (.432, -.495, .390)], (0, 1, 0), .012, 3)
I.prism([(.308, -.515, .312), (.388, -.515, .312), (.388, -.492, .362), (.308, -.492, .362)], (0, 1, 0), .012, 6)
I.prism([(.236, -.525, .288), (.274, -.525, .288), (.274, -.495, .382), (.236, -.495, .382)], (0, 1, 0), .012, 6)

# 3E. M Carbon Bucket Seats: unmistakable glossy carbon outer shell & central carbon thigh pad (role 4) + matte black cushions (role 5)
for x in [-.355, .355]:
    # Black leather lower seat cushion (role 5, replacing brown role 22)
    I.ellipse((x, .105, .548), (.195, .270, .072), 5, 20, 10)
    # Iconic central carbon fiber thigh bolster / crotch pad (role 4) + bright silver base trim ring (role 6)
    I.ellipse((x, -.045, .592), (.054, .088, .046), 4, 16, 10)
    I.tube([(x + .052 * cos(th), -.045 + .085 * sin(th), .568) for th in np.linspace(0, 2 * pi, 20, endpoint=False)], .0035, 6, 5, True)
    for k in [-1, 1]:
        # High thigh bolster: matte black leather inner (role 5) + exposed carbon fiber outer wing (role 4)
        I.ellipse((x + .172 * k, .075, .605), (.050, .222, .075), 5, 16, 8)
        I.ellipse((x + .202 * k, .082, .595), (.030, .215, .072), 4, 16, 8)
    # Exposed M Carbon fiber structural backrest shell (role 4) — clean sculpted monocoque shell
    I.ellipse((x, .358, .832), (.214, .078, .292), 4, 22, 12)
    # Matte black leather backrest center cushion (role 5)
    I.ellipse((x, .306, .820), (.154, .066, .258), 5, 20, 10)
    # High lateral torso & shoulder bolsters: matte black inner (role 5) + exposed glossy carbon outer shell (role 4)
    for k in [-1, 1]:
        I.ellipse((x + .172 * k, .265, .790), (.060, .116, .222), 5, 18, 10)
        I.ellipse((x + .208 * k, .298, .805), (.038, .108, .240), 4, 18, 10)
    # Integrated racing headrest: matte black front (role 5) + exposed carbon rear shell (role 4)
    I.ellipse((x, .328, 1.078), (.115, .066, .092), 5, 18, 8)
    I.ellipse((x, .360, 1.080), (.114, .048, .092), 4, 16, 8)
    for k in [-1, 1]:
        I.prism([(x + k * .068 - .022, .285, .962), (x + k * .068 + .022, .285, .962),
                 (x + k * .068 + .025, .295, 1.010), (x + k * .068 - .025, .295, 1.010)], (0, 1, 0), .055, 3)
        I.tube([(x + k * .068 - .024, .283, .960), (x + k * .068 + .024, .283, .960),
                (x + k * .068 + .027, .293, 1.012), (x + k * .068 - .027, .293, 1.012)], .004, 6, 6, True)
    # Headrest M4 metallic emblem badge + tricolor M micro-accent
    I.prism([(x - .026, .270, 1.045), (x + .026, .270, 1.045),
             (x + .026, .270, 1.063), (x - .026, .270, 1.063)], (0, -1, 0), .006, 6)
    # Rear sport seats in matching black (role 5)
    I.ellipse((x, .99, .585), (.205, .21, .084), 5, 16, 8)
    I.ellipse((x, 1.10, .785), (.214, .072, .185), 5, 16, 8)

# 3F. Center Console (carbon inlay) + OEM G82 Square-Headed M Steptronic Gear Selector (P button + side unlock button, NO round knob!)
I.ellipse((0, -.04, .642), (.116, .374, .079), 3, 20, 8)
I.prism([(-.082, -.29, .712), (.082, -.29, .712), (.082, .16, .712), (-.082, .16, .712)], (0, 0, 1), .010, 4)
# v9: OEM G82 M Steptronic selector scaled down to factory proportions.
# Real G82 selector: short lever, grip approx. 45 mm wide x 60 mm long, top about 55-60 mm above the console surface.
# Console top surface z ~= .717. Lever top z ~= .776 (about 59 mm above console).
# Metallic shift gate frame & short leather boot around shifter base
I.prism([(-.030, -.124, .719), (.030, -.124, .719), (.030, -.050, .719), (-.030, -.050, .719)], (0, 0, 1), .004, 6)
I.prism([(-.022, -.116, .722), (.022, -.116, .722), (.022, -.058, .722), (-.022, -.058, .722)], (0, 0, 1), .012, 5)
# Short metallic-collared shaft
I.prism([(-.008, -.094, .732), (.008, -.094, .732), (.008, -.078, .732), (-.008, -.078, .732)], (0, -.2, 1), .016, 6)
# v9: Rounded OEM G82 M Steptronic grip (chamfered/rounded superellipse cross-section, ~40x54x28 mm, leaning forward)
def _shifter_pt(u, v):
    th = 2 * pi * u
    ct, st = cos(th), sin(th)
    # Rounded rectangle cross-section (superellipse n=3.2)
    sx = math.copysign(abs(ct)**(2 / 3.2), ct)
    sy = math.copysign(abs(st)**(2 / 3.2), st)
    # Vertical bevel profile (chamfered bottom & top edges)
    prof = [
        (0.00, .744, .78), (0.14, .747, .96), (0.35, .753, 1.00),
        (0.68, .763, 1.00), (0.88, .769, .95), (1.00, .772, .80),
    ]
    z = interp(v, [(p[0], p[1]) for p in prof])
    sc = interp(v, [(p[0], p[2]) for p in prof])
    lean_y = -0.0034 * v
    rx = (.0205 - .0010 * (1 - sy) * .5) * sc
    ry = .0270 * sc
    return (rx * sx, -.089 + lean_y + ry * sy, z)
I.grid(_shifter_pt, 20, 6, 5, lambda p: (p.x, p.y + .089, (p.z - .758) * .4), True)
# Rounded gloss black top faceplate (role 3)
def _shifter_top(u, v):
    th = 2 * pi * u
    ct, st = cos(th), sin(th)
    sx = math.copysign(abs(ct)**(2 / 3.4), ct)
    sy = math.copysign(abs(st)**(2 / 3.4), st)
    r = v
    return (.0165 * r * sx, -.092 + .0235 * r * sy, .7745 - .0022 * v**3)
I.grid(_shifter_top, 20, 3, 3, (0, 0, 1), True)
# Left & right satin silver side cheek strips (role 6)
for sgn in [-1, 1]:
    I.prism([(sgn * .0188, -.105, .749), (sgn * .0188, -.073, .749),
             (sgn * .0188, -.075, .768), (sgn * .0188, -.107, .768)], (sgn, 0, 0), .0022, 6)
# Square "P" button on top front (role 6)
I.prism([(.002, -.114, .775), (.013, -.114, .775), (.013, -.102, .775), (.002, -.102, .775)], (0, 0, 1), .003, 6)
# Drivelogic rocker on top rear (role 6)
I.prism([(-.012, -.082, .775), (-.002, -.082, .775), (-.002, -.072, .775), (-.012, -.072, .775)], (0, 0, 1), .0025, 6)
# Side unlock button on +X driver-facing flank (dark bezel + bright trigger)
I.prism([(.0215, -.108, .750), (.0215, -.088, .750), (.0215, -.090, .766), (.0215, -.110, .766)], (1, 0, 0), .002, 3)
I.prism([(.0235, -.105, .752), (.0235, -.091, .752), (.0235, -.093, .764), (.0235, -.107, .764)], (1, 0, 0), .003, 6)
# Red M Start/Stop button on center console (role 12) + iDrive rotary controller (role 6)
I.ellipse((.048, -.155, .726), (.011, .011, .005), 12, 12, 6)
I.ellipse((-.032, .015, .726), (.026, .026, .008), 6, 16, 6)
# v9: close the painted body visible behind the dashboard ends (driver view: left-rear of the dash).
# Dark trim panel (role 3) bridging dashboard side -> door card / A-pillar base, both sides, plus
# a dark scuttle panel behind the dashboard front edge under the windshield base.
for sg in [-1, 1]:
    I.grid(lambda u, v: (
        sg * (.60 + (lowerX(y := -.82 + .46 * u) - .026 - .60) * v),
        y,
        .735 + (beltZ(y) + .012 - .735) * v
    ), 8, 4, 3, (-sg, 0, 0), False)
    I.grid(lambda u, v: (
        sg * (.585 + .135 * u),
        -.81 + .14 * u,
        .62 + (beltZ(-.81 + .14 * u) + .014 - .62) * v
    ), 4, 5, 3, (0, 1, 0), False)
I.grid(lambda u, v: ((2 * u - 1) * .71, -.82 + .22 * v, .840 + .120 * v), 8, 3, 3, (0, 1, 0), False)
addobj(I, 'M Carbon bucket seats / Dark cabin liner / Curved Display / M wheel M1-M2 / Square M Steptronic')

# --- 4. Front Fascia: Beveled Kidney Grille, Layered Dual-L Laser Headlamps, Air-Curtain Recesses, BMW Roundel ---
F = Builder()
def ft(x, z): return max(0, min(1, (z - .155) / (topline(FRONT, x) - .155)))
def fbase(x, z): return warp(FRONT, x, ft(x, z))
# v9: OEM G82 upright hexagonal double kidney (narrower lower taper), slim notched headlights & lower trapezoidal side intakes
def kidneyL(z): return interp(z, [(.214, .052), (.30, .044), (.52, .036), (.68, .036), (.737, .048)])
def kidneyR(z): return interp(z, [(.214, .210), (.28, .258), (.44, .322), (.58, .330), (.68, .302), (.737, .255)])
def lightLo(x):
    a = max(0, min(1, (abs(x) - .39) / .44))
    return .622 + .050 * a - .016 * exp(-((a - .42) / .14)**2)
def lightHi(x):
    a = max(0, min(1, (abs(x) - .39) / .44))
    return .686 + .048 * a
def ftype(x, z):
    u = abs(x)
    if .214 < z < .737 and kidneyL(z) < u < kidneyR(z): return 16
    if .390 < u < .830 and lightLo(u) < z < lightHi(u): return 14
    c = .615 if not WIDE else .665; rx = .168 if not WIDE else .194
    if ((u - c) / rx)**4 + ((z - (.308 - .026 * (u - c) / rx)) / .105)**4 < 1 and z > .196: return 16
    if z < .187: return 3
    return 1
def fpos(u, v):
    x = (2 * u - 1) * endw(FRONT, v); z = .155 + (topline(FRONT, x) - .155) * v; mat = ftype(x, z)
    depth = .034 if mat == 16 else .024 if mat == 14 else 0.0
    return x, fbase(x, z) + depth, z

n = 186; m = 82
vs = [fpos(i / n, j / m) for i in range(n + 1) for j in range(m + 1)]
by = {}
for i in range(n):
    for j in range(m):
        f = (i * (m + 1) + j, (i + 1) * (m + 1) + j, (i + 1) * (m + 1) + j + 1, i * (m + 1) + j + 1)
        mid = sum((Vector(vs[k]) for k in f), Vector((0, 0, 0))) * .25
        by.setdefault(ftype(mid.x, mid.z), []).append(f)
for mat, fs in by.items():
    F.add(vs, fs, mat, True, (0, -1, 0))

for sg in [-1, 1]:
    # Smooth multi-step corner transition between front fascia and side fender
    F.grid(lambda u, v: tuple((1 - v) * a + v * b for a, b in zip(fpos(0 if sg < 0 else 1, u), side(FRONT, u, sg))), 62, 8, 1, (sg, -1, 0))
    def face(x, z, off=0): return sg * x, fbase(sg * x, z) + off, z

    # Beveled 3D frameless kidney grille surround (outer rim -> angled inward chamfer)
    ring_pts = ([face(kidneyL(z), z, 0) for z in np.linspace(.225, .726, 44)]
                + [face(x, .732, 0) for x in np.linspace(kidneyL(.732), kidneyR(.732), 16)]
                + [face(kidneyR(z), z, 0) for z in np.linspace(.726, .222, 46)]
                + [face(x, .218, 0) for x in np.linspace(kidneyR(.218), kidneyL(.218), 16)])
    cx_k, cz_k = .205, .475
    def k_bevel(u, v):
        idx = int(u * (len(ring_pts) - 1))
        x, y, z = ring_pts[idx]
        # Angled chamfer sweeping inward (+0.028 m deep) toward kidney center
        ix = x - sg * .014 * v * math.copysign(1, abs(x) - cx_k)
        iz = z - .014 * v * math.copysign(1, z - cz_k)
        return ix, y - .004 + .030 * v, iz
    F.grid(k_bevel, len(ring_pts) - 1, 4, 3, (0, -1, 0))
    # 8 pairs of forward-angled beveled horizontal kidney slats
    for k in range(8):
        z = .245 + .062 * k
        if z > .720: continue
        xs = np.linspace(kidneyL(z) + .018, kidneyR(z) - .016, 36)
        for dz in [-.005, .005]:
            F.grid(lambda u, v: (sg * (x := xs[int(u * (len(xs) - 1))]),
                                 fbase(sg * x, z + dz) + .004 + .022 * v,
                                 z + dz + .0035 * (1 - v)), len(xs) - 1, 2, 3, (0, -1, 1))

    # Layered Shadowline Laser Headlamps: deep dark bucket, inner baffle, dual L-DRLs, ringed projectors, amber marker, clear lens
    def lamp(u, v, off=.020):
        x = .402 + .420 * u; z = lightLo(x) + (lightHi(x) - lightLo(x)) * v
        return face(x, z, off)
    F.grid(lambda u, v: lamp(u, v, .022), 54, 14, 14, (0, -1, 0))
    # Stepped dark internal projector housing shelf
    F.grid(lambda u, v: lamp(u, .18 + .56 * v, .016), 36, 6, 3, (0, -1, 0))
    # Dual sharp angular L-shaped Laserlight DRL signatures
    for a, hook in [(.04, .34), (.50, .38)]:
        pts = [lamp(a, .78, .006), lamp(a + .02, .18, .005), lamp(a + .09, .12, .005),
               lamp(a + hook * .82, .12, .005), lamp(a + hook, .58, .006)]
        F.tube(pts, .0046, 8, 8)
    # Layered optical projector modules (metallic shroud ring + optical lens core)
    for a in [.19, .67]:
        x = .402 + .420 * a; z = (lightLo(x) + lightHi(x)) * .52
        F.ellipse(face(x, z, .014), (.031, .007, .026), 7, 22, 10)
        F.ellipse(face(x, z, .010), (.023, .009, .019), 15, 22, 10)
    # Outer amber side marker
    F.tube([lamp(.88, .18, .007), lamp(.97, .26, .007), lamp(.97, .66, .007)], .0042, 13, 6)
    # Shadowline dark bezel around headlamp aperture (exposed layered DRLs & projectors)
    F.tube([lamp(0, 0, .001), lamp(1, 0, .001), lamp(1, 1, .001), lamp(0, 1, .001)], .0038, 3, 6, True)

    def wrap(u, v):
        y = FRONT + .20 * u; z = .690 + .030 * u + .024 * v
        a = arch(y); t = (z - a) / (shoulder(y) - a); x, wy, zz = side(y, max(0, min(1, t)), sg)
        return x + sg * .003, wy, zz
    F.grid(wrap, 23, 7, 14, (sg, 0, 0))
    F.tube([wrap(u, .72) for u in np.linspace(.02, .99, 24)], .0034, 8, 7)

    c = .615 if not WIDE else .665; rx = .168 if not WIDE else .194
    pts = []
    for a in np.linspace(0, 2 * pi, 84, endpoint=False):
        x = c + rx * math.copysign(abs(cos(a))**(1 / 2), cos(a))
        z = .308 - .026 * (x - c) / rx + .105 * math.copysign(abs(sin(a))**(1 / 2), sin(a))
        pts.append(face(x, z, .002))
    F.tube(pts, .0055, 3, 8, True)
    for z in [.245, .285, .325, .365]:
        for x in np.linspace(c - rx + .025, c + rx - .025, 10):
            if ((x - c) / rx)**4 + ((z - (.308 - .026 * (x - c) / rx)) / .105)**4 < .76:
                F.tube([face(x - .009, z - .009, .022), face(x + .010, z + .010, .022)], .0019, 3, 5)
    if WIDE:
        # Lowered widebody front dive-planes cleanly below the full-length air curtain (z = 0.200..0.242 vs duct z >= 0.270)
        for a, z0 in [(.78, .196), (.84, .218)]:
            poly = [face(a, z0, -.022), face(a + .082, z0 + .011, .022), face(a + .074, z0 + .026, .048), face(a, z0 + .018, -.008)]
            F.prism(poly, (0, 0, 1), .011, 4)

# Front splitter + front plate backing frame (centered on mid-lower kidney, flush within FRONT=-2.397)
F.tube([(x, max(FRONT + .014, fbase(x, .166) + (.006 if not WIDE else -.034)), .166) for x in np.linspace(-w(FRONT) * .96, w(FRONT) * .96, 104)], .013, 3, 9)
if WIDE:
    F.grid(lambda u, v: (x := (2 * v - 1) * .935, FRONT - .045 + .14 * abs(x)**3 + .12 * u, .136 + .014 * u), 14, 64, 4, (0, 0, 1))
F.prism([(-.266, -2.396, .298), (.266, -2.396, .298), (.266, -2.396, .426), (-.266, -2.396, .426)], (0, 1, 0), .014, 27)
addobj(F, 'G82 beveled kidney / layered headlamps / air-curtain apron')
for sg in [-1, 1]:
    add_air_curtain(sg)

# --- 5. Rear Fascia: Softer Sculpted Corners, L-Tails, Reverse Lamp, Side Reflectors, Deeper Diffuser ---
T = Builder()
def rt(x, z): return max(0, min(1, (z - .155) / (topline(REAR, x) - .155)))
def rb(x, z):
    t = rt(x, z)
    edge = endw(REAR, t)
    if abs(x) <= _REAR_AE * edge:
        return warp(REAR, x, t)
    # Preserve attachment offsets outside the edge by applying the edge displacement.
    new = rear_curve_y(x, t)
    if abs(x) > edge:
        return warp(REAR, x, t) + new - warp(REAR, math.copysign(edge, x), t)
    # Blend out the tiny difference caused by matching the original inner boundary.
    inner_x = _REAR_AE * edge
    delta = warp(REAR, inner_x, t) - rear_curve_y(inner_x, t)
    f = (abs(x)-inner_x)/max(1e-9, edge-inner_x)
    return new + delta*(1-smoothstep(0., .25, f))
# v9: OEM G82 taillight height aligned with blueprint trunk height (z_top ~ 0.985, roundel z=0.885)
def tailLo(x):
    a = max(0, min(1, (abs(x) - .26) / .54))
    return .740 + .046 * a - .014 * sin(pi * a)
def tailHi(x):
    a = max(0, min(1, (abs(x) - .26) / .54))
    return tailLo(x) + .084 + .016 * a
def rtype(x, z):
    u = abs(x)
    if .260 < u < .800 and tailLo(u) < z < tailHi(u): return 14
    if u < .30 and .490 < z < .650: return 27
    if z < .335: return 19
    return 1

n = 148; m = 66; vs = []; by = {}
for i in range(n + 1):
    for j in range(m + 1):
        t = j / m; a = abs(2*i/n-1); sg = -1 if i < n/2 else 1
        x = (2*i/n-1) * endw(REAR, t); z = .155 + (topline(REAR, x)-.155)*t
        typ = rtype(x,z); recess = .010 if typ in (14,27) else 0
        if a <= _REAR_AE:
            vs.append((x,rb(x,z)-recess,z))
        else:
            us, pts, _, seam_u = _rear_curve(round(float(t),5))
            f = (1-a)/(1-_REAR_AE)
            u = seam_u + f*(1-seam_u)
            cx = float(np.interp(u,us,pts[:,0]))
            cy = float(np.interp(u,us,pts[:,1]))
            cz = float(np.interp(u,us,pts[:,2]))
            zside = side(REAR,t,sg)[2]
            zinner = .155+(topline(REAR,sg*_REAR_AE*endw(REAR,t))-.155)*t
            zz = zside+(zinner-zside)*f
            if i in (0,n):
                xx,yy,_=side(REAR,t,sg)
                vs.append((xx,yy-recess,zside))
            else:
                vs.append((sg*cx,cy-recess,zz))
for i in range(n):
    for j in range(m):
        f = (i * (m + 1) + j, (i + 1) * (m + 1) + j, (i + 1) * (m + 1) + j + 1, i * (m + 1) + j + 1)
        mid = sum((Vector(vs[k]) for k in f), Vector((0, 0, 0))) * .25
        by.setdefault(rtype(mid.x, mid.z), []).append(f)
# Combine both rear-corner surfaces into the body shell so the transition shares vertices.
REAR_FACE_COUNT_BEFORE = len(T.f)
for mat, fs in by.items():
    T.add(vs, fs, mat, True, (0, 1, 0))
REAR_BASE_FACE_COUNT = len(T.f)

for sg in [-1, 1]:
    def cap(u):
        x = sg * endw(REAR, u); z = .155 + (topline(REAR, x) - .155) * u; return x, rb(x, z), z
    # Rear fascia and rear fender now meet directly on one continuous surface.
    # Keep a tiny closing strip only if needed; the shared boundary remains coincident.
    # v9: Smoked G82 LCI / CSL L-shaped Laser Taillight housing
    # Note: in coach.frag role 2 (tinted glass) is opaque, so placing a solid role 2 sheet in front of the LEDs would hide them in-game.
    # Instead, we sculpt a deep smoked reflector chamber (role 16/14), a stepped smoked dark-glass (role 2) perimeter housing & upper/outer brow,
    # and recessed smoked divider fins (role 2) behind/between the 3D floating L-shaped laser blades (role 9).
    def lens(u, v, off=.002):
        x = .266 + .556 * u
        z = tailLo(x) + (tailHi(x) - tailLo(x)) * v
        return sg * x, rb(sg * x, z) + off, z
    # Deep smoked inner reflector cavity (recessed -14 mm behind fascia plane)
    T.grid(lambda u, v: lens(u, v, -.014), 52, 12, 16, (0, 1, 0))
    # Glossy smoked dark-glass (role 2) recessed optical back-plate behind the floating laser blades
    T.grid(lambda u, v: lens(.03 + .94 * u, .05 + .90 * v, -.006), 44, 10, 2, (0, 1, 0))
    # Prominent stepped smoked dark-glass (role 2) upper & lower overhanging optical cowls (+9 mm proud at rim)
    T.grid(lambda u, v: lens(u, .80 + .20 * v, -.005 + .014 * v), 44, 5, 2, (0, 1, 0))
    T.grid(lambda u, v: lens(u, .00 + .16 * v, .009 - .014 * v), 44, 5, 2, (0, 1, 0))
    # Outer & inner beveled smoked dark-glass (role 2) side cowls
    T.grid(lambda u, v: lens(.90 + .10 * u, v, -.005 + .014 * u), 5, 10, 2, (0, 1, 0))
    T.grid(lambda u, v: lens(.00 + .07 * u, v, .009 - .014 * u), 5, 10, 2, (0, 1, 0))
    # Stepped smoked dark-glass (role 2) horizontal optical divider shelves between the floating laser filaments
    for v_fin in (.34, .52, .70):
        T.grid(lambda u, v, vf=v_fin: lens(.04 + .88 * u, vf + .028 * v, -.006 + .008 * v), 36, 3, 2, (0, 1, 0))
    # Crisp Shadowline gloss-black perimeter housing frame (role 3)
    frame_pts = ([lens(u, 0.0, .005) for u in np.linspace(0, 1, 20)]
                 + [lens(1.0, v, .005) for v in np.linspace(0, 1, 8)]
                 + [lens(u, 1.0, .005) for u in np.linspace(1, 0, 20)]
                 + [lens(0.0, v, .005) for v in np.linspace(1, 0, 8)])
    T.tube(frame_pts, .0042, 3, 6, True)
    # Iconic sweeping lower L-shaped main LED signature (role 9, unobstructed)
    l_pts = (
        [lens(u, .26 - .06 * sin(pi * u), .0065) for u in np.linspace(.03, .76, 36)]
        + [lens(.86, .20, .0065), lens(.94, .28, .0065), lens(.97, .52, .0065), lens(.95, .82, .0065), lens(.86, .88, .0065)]
    )
    T.tube(l_pts, .0068, 9, 8)
    # 3 floating stacked Laser fiber-optic filament blades (role 9, standing proud of smoked dividers)
    for v_b, u0, u1, rad in [(.78, .06, .82, .0034), (.61, .12, .88, .0036), (.44, .18, .90, .0038)]:
        bpts = [lens(u, v_b + .035 * (u - u0), .0055) for u in np.linspace(u0, u1, 28)]
        T.tube(bpts, rad, 9, 6)
    # Lower inner white reverse lamp blade (role 26)
    T.tube([lens(u, .11, .0048) for u in np.linspace(.04, .34, 16)], .0034, 26, 6)
    # Vertical rear bumper corner reflector + black trim recess
    rx_ref = .745 if not WIDE else .805
    T.tube([(sg * rx_ref, rb(sg * rx_ref, z) + .003, z) for z in np.linspace(.375, .525, 14)], .006, 9, 6)
    T.tube([(sg * (rx_ref + .018), rb(sg * (rx_ref + .018), z) + .002, z) for z in np.linspace(.365, .535, 14)], .004, 3, 6)
    def wrap(u, v):
        y = 2.065 + (REAR - 2.065) * u
        # Tapered forward-pointing G82 side taillight wing aligned with lowered rear taillight (z ~ 0.684..0.788 at REAR)
        z_lo = .818 - .030 * u
        z_hi = .854 + .034 * u
        z = z_lo + (z_hi - z_lo) * v
        a = arch(y); t = max(0, min(1, (z - a) / (shoulder(y) - a))); x, wy, zz = side(y, t, sg)
        return x + sg * .0025, wy + .001, zz
    T.grid(wrap, 28, 8, 14, (sg, 0, 0))
    T.tube([wrap(u, .32) for u in np.linspace(.02, .99, 32)], .0056, 9, 8)
    T.tube([wrap(u, .68) for u in np.linspace(.18, .99, 26)], .0036, 9, 6)
    # Quad 100mm exhausts
    for x0 in ([.465, .608] if not WIDE else [.50, .67]):
        x = sg * x0; z = .222; yy = rb(x, z) + .016
        T.grid(lambda u, v: (x + (.041 + .009 * v) * cos(2 * pi * u), yy - .009 * v, z + (.041 + .009 * v) * sin(2 * pi * u)), 48, 4, 7 if not WIDE else 3, (0, 1, 0))
        T.grid(lambda u, v: (x + .041 * cos(2 * pi * u), yy - .127 * v, z + .041 * sin(2 * pi * u)), 48, 8, 16, lambda p: (x - p.x, 0, z - p.z))
        T.grid(lambda u, v: (x + .041 * v * cos(2 * pi * u), yy - .127, z + .041 * v * sin(2 * pi * u)), 48, 4, 16, (0, 1, 0))
    # Deeper multi-fin diffuser
    for x0 in ([.11, .26, .37, .77] if not WIDE else [.10, .25, .41, .84]):
        x = sg * x0
        poly = [(x, 2.00, .152), (x, rb(x, .18) + (.018 if WIDE else -.006), .124), (x, rb(x, .26) - .016, .295), (x, 2.06, .186)]
        T.prism(poly, (sg, 0, 0), .015 if not WIDE else .021, 19, False)
    # Rear lip spoiler
    pts = []
    for x0 in np.linspace(.032, .805, 63):
        x = sg * x0; y = REAR - .075
        z = topline(y, x) + (.030 + .027 * sin(pi * x0 / .82) if WIDE else .013 + .009 * sin(pi * x0 / .82))
        pts.append((x, warp(y, x, 1) - .01, z))
    T.tube(pts, .012 if WIDE else .008, 4 if WIDE else 3, 9)

T.prism([(-.270, min(REAR - .010, rb(0, .486) - .004), .486), (.270, min(REAR - .010, rb(0, .486) - .004), .486),
         (.270, min(REAR - .010, rb(0, .656) - .004), .656), (-.270, min(REAR - .010, rb(0, .656) - .004), .656)], (0, 1, 0), .008, 27)
addobj(T, 'G82 sculpted rear fascia / L tails / diffuser / quad exhaust')

# --- 6. BMW Front & Rear Roundels + Shadowline M4 Competition Rear Emblem (existing materials only) ---
Em = Builder()
def add_roundel(cx, cy, cz, normal_y, r_outer=.041):
    # Outer black ring (mat=3), chrome bezel (mat=7), 4 inner quadrants (mat=11 blue / mat=26 white)
    ny = 1.0 if normal_y > 0 else -1.0
    def disc_ring(r0, r1, y_off, mat, a0=0.0, a1=2 * pi, steps=28):
        Em.grid(lambda u, v: (cx + (r0 + (r1 - r0) * v) * cos(a0 + (a1 - a0) * u),
                              cy + ny * y_off,
                              cz + (r0 + (r1 - r0) * v) * sin(a0 + (a1 - a0) * u)),
                steps, 2, mat, (0, ny, 0), False)
    disc_ring(0.0, r_outer, .003, 3, 0, 2 * pi, 32)
    disc_ring(r_outer * .86, r_outer * .96, .005, 7, 0, 2 * pi, 32)
    # 4 iconic BMW quadrants (top-left & bottom-right blue mat=11, top-right & bottom-left white mat=26)
    for qi, (a0, a1, mat) in enumerate([
        (0, pi / 2, 26), (pi / 2, pi, 11), (pi, 3 * pi / 2, 26), (3 * pi / 2, 2 * pi, 11)
    ]):
        disc_ring(0.0, r_outer * .68, .006, mat, a0, a1, 10)

# Front BMW Roundel on nose above kidneys (angled gently with bonnet nose)
fy_em = fbase(0, .752) - .005
add_roundel(0.0, fy_em, .752, -1.0, .040)
# Rear BMW Roundel on trunk lid (v9 blueprint-calibrated height)
ry_em = min(REAR - .004, rb(0, .885) + .001)
add_roundel(0.0, ry_em, .885, 1.0, .040)

# Rear passenger-side M4 Competition emblem
bx, bz = -.395, .868

def badge_point(h, v, offset):
    # h increases toward the viewer's right.
    hh = (h + .13 * v + .0027) * .48943
    vv = v * .455
    x = bx - hh
    z = bz + vv
    return (x, rb(x, z) + offset, z)

def badge_poly(poly, base, top, mat):
    # Convex polygons only; orient every face explicitly.
    vv = [badge_point(h, v, top) for h, v in poly] + [badge_point(h, v, base) for h, v in poly]
    n = len(poly)
    Em.add(vv[:n], [tuple(range(n))], mat, False, (0, 1, 0))
    Em.add(vv[n:], [tuple(range(n))], mat, False, (0, -1, 0))
    cy = sum(p[0] for p in vv) / len(vv)
    cz = sum(p[2] for p in vv) / len(vv)
    sides = [tuple([i, (i + 1) % n, n + (i + 1) % n, n + i]) for i in range(n)]
    Em.add(vv, sides, mat, False, lambda p: (p.x - cy, 0, p.z - cz))

def badge_stroke(points, width, mat=6):
    for (h0, v0), (h1, v1) in zip(points, points[1:]):
        dh, dv = h1 - h0, v1 - v0
        ln = math.hypot(dh, dv)
        nh, nv = -dv / ln * width / 2, dh / ln * width / 2
        eh, ev = dh / ln * width * .18, dv / ln * width * .18
        poly = [(h0 - eh + nh, v0 - ev + nv), (h1 + eh + nh, v1 + ev + nv),
                (h1 + eh - nh, v1 + ev - nv), (h0 - eh - nh, v0 - ev - nv)]
        badge_poly(poly, .0006, .0036, mat)

# Authentic 3-color slanted M stripes using closest existing non-emissive materials:
# light blue (role 15), dark blue (role 11), red (role 12)
for h, mat in [(-.104, 15), (-.090, 11), (-.076, 12)]:
    badge_poly([(h - .0048, -.022), (h + .0048, -.022), (h + .0108, .024), (h + .0012, .024)], .0006, .0034, mat)

# Chrome/bright metallic italic "M" and open "4" (role 6)
badge_stroke([(-.057, -.023), (-.054, .024)], .0128, 6)
badge_stroke([(-.054, .024), (-.025, -.008), (.004, .024)], .0122, 6)
badge_stroke([(.004, .024), (.007, -.023)], .0128, 6)
badge_stroke([(.078, .025), (.034, -.006), (.101, -.006)], .0118, 6)
badge_stroke([(.078, .025), (.078, -.024)], .0128, 6)

# Small "COMPETITION" sub-lettering directly below "///M4" (11 compact chrome glyph blocks, ~98 mm x 7 mm)
comp_v0, comp_v1 = -.046, -.031
# Subtle thin dark backing rail behind Competition micro-letters (matches OEM Competition badge bar)
badge_poly([(-.102, comp_v0 - .0025), (.102, comp_v0 - .0025), (.102, comp_v1 + .0025), (-.102, comp_v1 + .0025)], .0004, .0018, 3)
# 11 distinct glyph strokes spelling C-O-M-P-E-T-I-T-I-O-N in compact italic geometry
comp_hs = np.linspace(-.094, .094, 11)
for idx_c, ch_h in enumerate(comp_hs):
    w_c = .0056
    if idx_c in (6, 8):  # I
        badge_poly([(ch_h - .0022, comp_v0), (ch_h + .0022, comp_v0), (ch_h + .0034, comp_v1), (ch_h - .0010, comp_v1)], .0016, .0030, 6)
    elif idx_c in (5, 7):  # T
        badge_poly([(ch_h - w_c, comp_v1 - .0038), (ch_h + w_c, comp_v1 - .0038), (ch_h + w_c + .001, comp_v1), (ch_h - w_c + .001, comp_v1)], .0016, .0030, 6)
        badge_poly([(ch_h - .0020, comp_v0), (ch_h + .0020, comp_v0), (ch_h + .0030, comp_v1 - .002), (ch_h - .0010, comp_v1 - .002)], .0016, .0030, 6)
    else:
        # Left vertical + top/bottom/mid accent bars for crisp C,O,M,P,E,O,N silhouette
        badge_poly([(ch_h - w_c, comp_v0), (ch_h - w_c + .0034, comp_v0), (ch_h - w_c + .0046, comp_v1), (ch_h - w_c + .0012, comp_v1)], .0016, .0030, 6)
        if idx_c in (1, 2, 3, 9, 10):
            badge_poly([(ch_h + w_c - .0034, comp_v0), (ch_h + w_c, comp_v0), (ch_h + w_c + .0012, comp_v1), (ch_h + w_c - .0022, comp_v1)], .0016, .0030, 6)
        badge_poly([(ch_h - w_c, comp_v1 - .0036), (ch_h + w_c, comp_v1 - .0036), (ch_h + w_c + .0008, comp_v1), (ch_h - w_c + .0008, comp_v1)], .0016, .0030, 6)
        if idx_c in (0, 1, 4, 9):
            badge_poly([(ch_h - w_c, comp_v0), (ch_h + w_c, comp_v0), (ch_h + w_c + .0008, comp_v0 + .0036), (ch_h - w_c + .0008, comp_v0 + .0036)], .0016, .0030, 6)
        if idx_c in (3, 4):
            badge_poly([(ch_h - w_c, comp_v0 + .006), (ch_h + w_c * .85, comp_v0 + .006), (ch_h + w_c * .85 + .0008, comp_v0 + .0095), (ch_h - w_c + .0008, comp_v0 + .0095)], .0016, .0030, 6)
addobj(Em,'BMW front and rear roundels / M4 rear emblem')

# --- 7. Front + Rear Registration Plates (role 28, strictly 8 verts / 4 tris) ---
P = Builder()
yy_rear = min(REAR, rb(0, .571) + .004)
P.add([(-.257, yy_rear, .514), (.257, yy_rear, .514), (.257, yy_rear, .628), (-.257, yy_rear, .628)],
      [(0, 1, 2), (0, 2, 3)], 28, False, (0, 1, 0))
yy_front = -2.399
P.add([(-.257, yy_front, .305), (.257, yy_front, .305), (.257, yy_front, .419), (-.257, yy_front, .419)],
      [(0, 1, 2), (0, 2, 3)], 28, False, (0, -1, 0))
o_plate = addobj(P, 'Registration')
uv = o_plate.data.uv_layers.new(name='UVMap')
for loop in o_plate.data.loops:
    x, y, z = o_plate.data.vertices[loop.vertex_index].co
    if y > 0:
        uv.data[loop.index].uv = (1 - (x + .257) / .514, (z - .514) / .114)
    else:
        uv.data[loop.index].uv = ((x + .257) / .514, (z - .305) / .114)

# --- 8. Undertray ---
U = Builder()
U.grid(lambda u, v: ((2 * v - 1) * interp(y := FRONT + .08 + (REAR - FRONT - .16) * u,
                                          [(FRONT, .62), (YF - .55, .60), (YF - .42, .42 if not WIDE else .46),
                                           (YF + .42, .42 if not WIDE else .46), (YF + .55, .60),
                                           (YR - .50, .53 if not WIDE else .57), (YR + .50, .53 if not WIDE else .57), (REAR, .61)]),
                     y, .150 + .008 * sin(pi * u)), 40, 9, 19, (0, 0, -1))
addobj(U, 'Undertray genuine swept-tire notches')

# --- 9. Wheel Assemblies (+X = left => g1=FR, g2=FL, g3=RR, g4=RL; fixed calipers g5..g8) ---
CALIPER_MAT = 12 if WIDE else 11
wheeldata = []
for i, (sg, y, r, ww, track, dr, rimR) in enumerate([
    (-1, YF, RF, WF, TF, .380, RIMF),
    (1, YF, RF, WF, TF, .380, RIMF),
    (-1, YR, RR, WR, TR, .370, RIMR),
    (1, YR, RR, WR, TR, .370, RIMR),
]):
    tag = ['FR', 'FL', 'RR', 'RL'][i]
    cx = sg * track / 2; zc = r; centre = (cx, y, zc)
    hub = empty('Hub suspension ' + tag, root, centre)
    knuckle = empty('Steer knuckle ' + tag, hub)
    spin = empty('Spin ' + tag, knuckle)
    wheeldata.append(dict(
        group=i + 1, caliperGroup=i + 5, name=tag, center=list(centre),
        radius=r, width=ww, rimRadius=rimR, rotorDiameter=dr,
        steerable=i < 2, steerRadians=.52 if i < 2 else 0,
        hub=hub.name, knuckle=knuckle.name, spin=spin.name
    ))

    def ring(B, prof, mat, n=104):
        vs = [(cx + sg * x, y + rad * cos(2 * pi * j / n), zc + rad * sin(2 * pi * j / n)) for j in range(n) for x, rad in prof]
        m = len(prof)
        fs = [(j * m + k, ((j + 1) % n) * m + k, ((j + 1) % n) * m + (k + 1) % m, j * m + (k + 1) % m)
              for j in range(n) for k in range(m)]
        B.add(vs, fs, mat, True, lambda p: (0, p.y - y, p.z - zc) if abs(p.x - cx) < ww * .44 else (sg * math.copysign(1, p.x - cx), 0, 0))

    A = Builder()
    prof = [(-ww * .49, rimR - .003), (-ww * .5, r * .82), (-ww * .5, r * .93), (-ww * .44, r * .980),
            (-ww * .29, r), (-ww * .17, r), (-ww * .145, r - .005), (-ww * .095, r - .005), (-ww * .07, r),
            (ww * .07, r), (ww * .095, r - .005), (ww * .145, r - .005), (ww * .17, r), (ww * .29, r),
            (ww * .44, r * .980), (ww * .50, r * .93), (ww * .50, r * .82), (ww * .49, rimR - .003)]
    ring(A, prof, 10, 64)
    for j in range(22):
        a = 2 * pi * j / 44
        for s in [-1, 1]:
            A.tube([(cx + sg * s * ww * (.4 - .19 * t), y + (r - .001) * cos(a + .06 * t * s), zc + (r - .001) * sin(a + .06 * t * s))
                    for t in np.linspace(0, 1, 4)], .0018, 5, 5)
    addobj(A, 'Tyre ' + tag, i + 1, spin, centre)

    Rim = Builder()
    # Dark gloss-black inner barrel (role 3) + gunmetal inner step (role 7) + diamond-cut CNC outer lip (role 6)
    ring(Rim, [(-ww * .44, rimR - .014), (-ww * .44, rimR + .003), (ww * .438, rimR + .003),
               (ww * .442, rimR - .018), (-ww * .41, rimR - .018)], 3, 88)
    ring(Rim, [(ww * .436, rimR - .018), (ww * .476, rimR - .010), (ww * .476, rimR - .002), (ww * .436, rimR - .004)], 7, 88)
    ring(Rim, [(ww * .474, rimR - .010), (ww * .492, rimR - .004), (ww * .486, rimR + .002), (ww * .474, rimR - .002)], 6, 88)

    # Helper to add a 3-tier chamfered CNC spoke: wide dark back body -> 45-deg chamfered gunmetal bevel -> crisp bright CNC outer face
    def add_chamfered_spoke(pts_back, pts_bevel, pts_cnc, mat_back, mat_bevel, depth_back=.024):
        # Back spoke core
        Rim.prism(pts_back, (-sg, 0, 0), depth_back, mat_back, False)
        # 45-degree chamfered transition ring connecting pts_back outer plane to pts_bevel
        m_p = len(pts_back)
        vv_b = list(pts_back) + list(pts_bevel)
        ff_b = [(q, (q + 1) % m_p, m_p + (q + 1) % m_p, m_p + q) for q in range(m_p)]
        Rim.add(vv_b, ff_b, mat_bevel, False, (sg, 0, 0))
        # Crisp bright diamond-cut CNC machined outer face (role 6)
        Rim.prism(pts_cnc, (sg, 0, 0), .0028, 6, False)

    n_pairs = 7 if WIDE else 5
    if not WIDE:
        # v9 stock: OEM BMW M double-spoke 826M (Doppelspeiche 826M, bi-color).
        # 5 spoke groups; each group is one Y: a short stem from the hub boss splits into two thick arms
        # that diverge toward the rim -> 10 thick arms. Bright machined face (role 6) with dark
        # gloss-black flanks / chamfer (role 3). No secondary interlaced layer.
        def pol(rad, ang, off):
            return (cx + sg * off, y + rad * cos(ang), zc + rad * sin(ang))
        def offset_poly(poly, d):
            # offset a closed polygon (radial, tangential) outward by d (negative = inward)
            n = len(poly)
            area = sum(poly[i][0] * poly[(i + 1) % n][1] - poly[(i + 1) % n][0] * poly[i][1] for i in range(n))
            sgn = 1.0 if area > 0 else -1.0
            out = []
            for i in range(n):
                p0 = poly[i - 1]; p1 = poly[i]; p2 = poly[(i + 1) % n]
                def nrm(a_, b_):
                    dx, dy = b_[0] - a_[0], b_[1] - a_[1]
                    L = max(1e-9, (dx * dx + dy * dy) ** .5)
                    return (sgn * dy / L, -sgn * dx / L)
                n1 = nrm(p0, p1); n2 = nrm(p1, p2)
                nx, ny = n1[0] + n2[0], n1[1] + n2[1]
                L = max(1e-9, (nx * nx + ny * ny) ** .5)
                nx, ny = nx / L, ny / L
                k = 1.0 / max(.35, nx * n1[0] + ny * n1[1])
                out.append((p1[0] + nx * d * k, p1[1] + ny * d * k))
            return out
        def y_outline(side_s):
            # v9: photo-measured BMW 826M proportions (from OEM part 36108093837):
            # Inner fork vertex at r ~ 0.43*R (~104 mm on 19" rim); 10 crisp slim arms (~16 mm wide, ~3.8 deg at 0.78*R)
            # spanning +/-18 deg at the rim so all 10 arms space cleanly around the barrel.
            R = rimR - .008
            rf = 0.43 * R
            pts = [
                (.052, -.013), (.082, -.014), (.112, -.026), (.165, -.049), (R, -.079),
                (R, -.063), (.172, -.035), (.124, -.012), (rf, .000),
                (.124, .012), (.172, .035), (R, .063),
                (R, .079), (.165, .049), (.112, .026), (.082, .014), (.052, .013),
            ]
            return [(r_, side_s * t_) for r_, t_ in pts] if side_s > 0 else [(r_, side_s * t_) for r_, t_ in reversed(pts)]
        for k in range(5):
            a = 2 * pi * k / 5 + pi / 2
            base = y_outline(1)
            outer = offset_poly(base, .0028)   # dark flank body
            face = offset_poly(base, -.0026)   # bright machined outer face (~10-11 mm wide)
            # Concave dish slope: inner hub recessed at ww*.380 rising to outer rim at ww*.448
            def dish_off(r_, base_off):
                u_r = max(0.0, min(1.0, (r_ - .052) / max(.01, rimR - .060)))
                return base_off + .018 * u_r
            def to3(poly, base_off):
                return [pol(r_, a + t_ / max(r_, .02), dish_off(r_, base_off)) for r_, t_ in poly]
            back_off = ww * .345
            face_off = ww * .392
            body = to3(outer, back_off)
            Rim.prism(body, (sg, 0, 0), (face_off - .0035) - back_off, 3, False)
            m_p = len(outer)
            bev_a = to3(outer, face_off - .0035)
            bev_b = to3(face, face_off)
            # Bi-color 826M: jet-black flanks/chamfer (role 3) + crisp bright machined face (role 6)
            Rim.add(bev_a + bev_b, [(q, (q + 1) % m_p, m_p + (q + 1) % m_p, m_p + q) for q in range(m_p)], 3, False, (sg, 0, 0))
            Rim.prism(to3(face, face_off), (sg, 0, 0), .0024, 6, False)
    else:
      for k in range(n_pairs):
        a = 2 * pi * k / n_pairs
        for s_dir in [-1, 1]:
            def pt(rad, ang, off): return (cx + sg * off, y + rad * cos(a + ang), zc + rad * sin(a + ang))
            if WIDE:
                # Widebody 7-twin-spoke concave design with explicit 45-deg CNC chamfers
                p_back = [
                    pt(.064, s_dir * .072 - .078, ww * .238), pt(.128, s_dir * .148 - .054, ww * .328),
                    pt(rimR - .015, s_dir * .218 - .030, ww * .450), pt(rimR - .015, s_dir * .218 + .036, ww * .450),
                    pt(.128, s_dir * .148 + .058, ww * .328), pt(.064, s_dir * .072 + .078, ww * .238),
                ]
                p_bev = [
                    pt(.066, s_dir * .072 - .054, ww * .243), pt(.128, s_dir * .148 - .036, ww * .333),
                    pt(rimR - .014, s_dir * .218 - .020, ww * .455), pt(rimR - .014, s_dir * .218 + .024, ww * .455),
                    pt(.128, s_dir * .148 + .038, ww * .333), pt(.066, s_dir * .072 + .054, ww * .243),
                ]
                p_cnc = [
                    pt(.068, s_dir * .072 - .044, ww * .244), pt(.128, s_dir * .148 - .029, ww * .334),
                    pt(rimR - .014, s_dir * .218 - .016, ww * .456), pt(rimR - .014, s_dir * .218 + .020, ww * .456),
                    pt(.128, s_dir * .148 + .031, ww * .334), pt(.068, s_dir * .072 + .044, ww * .244),
                ]
                add_chamfered_spoke(p_back, p_bev, p_cnc, 3, 7, .026)

        # Dual-layer recessed interlaced secondary Y-spoke layer (widebody only in v9)
        a_mid = a + pi / n_pairs
        for s_dir in [-1, 1]:
            def pt_d(rad, ang, off): return (cx + sg * off, y + rad * cos(a_mid + ang), zc + rad * sin(a_mid + ang))
            if WIDE:
                # Recessed gunmetal interlaced strut bridging between widebody spoke pairs
                p_sec = [
                    pt_d(.072, s_dir * .035 - .036, ww * .215), pt_d(.138, s_dir * .110 - .024, ww * .295),
                    pt_d(rimR - .018, s_dir * .165 - .018, ww * .405), pt_d(rimR - .018, s_dir * .165 + .018, ww * .405),
                    pt_d(.138, s_dir * .110 + .024, ww * .295), pt_d(.072, s_dir * .035 + .036, ww * .215),
                ]
                Rim.prism(p_sec, (-sg, 0, 0), .016, 7, False)

    # Recessed center hub bowl with chamfered lip + 5 deep countersunk lug-bolt pockets!
    hub_base = ww * (.265 if WIDE else .375)
    # Outer beveled hub collar ring (gunmetal role 7) -> concave dished center bowl (gloss black role 3)
    ring(Rim, [
        (hub_base - .016, .068), (hub_base + .024, .068),
        (hub_base + .030, .060), (hub_base + .014, .034),
        (hub_base + .014, .026), (hub_base - .016, .026),
    ], 7, 40)
    # Gloss-black recessed center cap + bright CNC machined bezel ring (role 6)
    Rim.ellipse((cx + sg * (hub_base + .016), y, zc), (.009, .029, .029), 3, 24, 10)
    Rim.tube([(cx + sg * (hub_base + .023), y + .028 * cos(th), zc + .028 * sin(th)) for th in np.linspace(0, 2 * pi, 24, endpoint=False)], .0026, 6, 6, True)
    # 5 countersunk lug-bolt wells (dark bevel ring role 3 + recessed bright hex lug bolt role 6 seated inside)
    for j in range(5):
        a = 2 * pi * j / 5
        by_ = y + .047 * cos(a); bz_ = zc + .047 * sin(a)
        # Countersunk dark pocket collar
        Rim.tube([(cx + sg * (hub_base + .022), by_ + .011 * cos(th), bz_ + .011 * sin(th)) for th in np.linspace(0, 2 * pi, 14, endpoint=False)], .0032, 3, 5, True)
        # Recessed bright lug bolt head inside the countersunk well
        Rim.ellipse((cx + sg * (hub_base + .019), by_, bz_), (.0055, .0065, .0065), 6, 12, 6)
    addobj(Rim, ('Bi-color CNC chamfered concave rim ' if WIDE else 'Bi-color CNC 826M dual-layer rim ') + tag, i + 1, spin, centre)

    Rotor = Builder(); disk = dr * .5
    ring(Rotor, [(ww * .065, .071), (ww * .065, disk), (ww * .18, disk), (ww * .18, .071)], 6, 60)
    for j in range(17):
        a = 2 * pi * j / 17
        for rr in [disk * .74, disk * .88]:
            Rotor.ellipse((cx + sg * (ww * .18 + .0005), y + rr * cos(a), zc + rr * sin(a)), (.0015, .0033, .0033), 3, 8, 5)
    addobj(Rotor, 'Compound ventilated rotor ' + tag, i + 1, spin, centre)

    Cali = Builder(); a = pi * .72 if i < 2 else pi * .31
    def oval(ax, rad, tan, rx, rr, tt, mat=CALIPER_MAT):
        def fn(u, v):
            th = 2 * pi * u; ph = pi * v
            dr2 = rad + rr * cos(th) * sin(ph); dt = tan + tt * sin(th) * sin(ph)
            return cx + sg * (ax + rx * cos(ph)), y + dr2 * cos(a) - dt * sin(a), zc + dr2 * sin(a) + dt * cos(a)
        center = Vector((cx + sg * ax, y + rad * cos(a) - tan * sin(a), zc + rad * sin(a) + tan * cos(a)))
        Cali.grid(fn, 18, 9, mat, lambda p: p - center)
    inner = ww * .065 - .011; outer = ww * .18 + .011; arc = .050 if i < 2 else .034
    oval(inner, disk * .86, 0, .0085, .028, arc)
    oval(outer, disk * .86, 0, .0085, .028, arc)
    oval((inner + outer) * .5, disk + .017, 0, (outer - inner) * .5 + .006, .010, arc * .79)
    if i < 2:
        for t in [-.028, 0, .028]:
            oval(outer + .007, disk * .84, t, .0045, .012, .012)
            oval(inner - .007, disk * .84, t, .0045, .012, .012)
    addobj(Cali, 'Nonspinning caliper ' + tag, i + 5, knuckle, centre)

bpy.context.view_layer.update()
bpy.ops.object.select_all(action='DESELECT')
def walk(o):
    yield o
    for c in o.children:
        yield from walk(c)
for o in walk(root):
    o.select_set(True)
bpy.context.view_layer.objects.active = root
for sc in bpy.data.scenes:
    sc.render.filepath = '//render.png'
for sc in bpy.data.screens:
    for area in sc.areas:
        for sp in area.spaces:
            if sp.type == 'FILE_BROWSER' and sp.params:
                sp.params.directory = b'//'; sp.params.filename = ''


# v4: average shared shading normals across the continuous rear corner.
# Both objects retain their names; only paint/diffuser faces in the rear transition are affected.
bpy.context.view_layer.update()
from collections import defaultdict

def weld_rear_shading():
    body_obj = bpy.data.objects['G82 panel shell / creased bonnet / door / flared haunch']
    rear_obj = bpy.data.objects['G82 sculpted rear fascia / L tails / diffuser / quad exhaust']
    ids=list(M)
    accum=defaultdict(lambda: Vector((0.,0.,0.)))
    def key(co):
        return (round(co.x,4),round(co.y,4),round(co.z,4))

    # Transfer rear fascia outer-edge vertices onto matching positions is handled by the generator.
    # Build interpolated shared normals from all surface faces near the rear transition.
    entries=[]
    for obj in (body_obj,rear_obj):
        me=obj.data
        me.update()
        for poly in me.polygons:
            role=ids[poly.material_index]
            if role not in (1,19): continue
            if obj is rear_obj and poly.index >= REAR_BASE_FACE_COUNT: continue
            coords=[me.vertices[i].co for i in poly.vertices]
            if min(c.y for c in coords)<1.90: continue
            if obj is body_obj:
                vi=poly.vertices[0]
                if not any(a<=vi<b for _,a,b in SIDE_RANGES): continue
            weight=poly.normal*max(poly.area,1e-12)
            for c in coords:
                accum[(key(c),role)] += weight

    # Spatial lookup also handles the differing vertical subdivisions of the two panels.
    buckets=defaultdict(list)
    cell=.045
    for (k,role),nn in accum.items():
        if nn.length<1e-12: continue
        buckets[(role,int(math.floor(k[0]/cell)),int(math.floor(k[1]/cell)),int(math.floor(k[2]/cell)))].append((Vector(k),nn))

    changed=0
    for obj in (body_obj,rear_obj):
        me=obj.data
        normals=[tuple(cn.vector) for cn in me.corner_normals]
        cache={}
        for poly in me.polygons:
            role=ids[poly.material_index]
            if role not in (1,19): continue
            if obj is rear_obj and poly.index>=REAR_BASE_FACE_COUNT: continue
            if obj is body_obj:
                vi=poly.vertices[0]
                if not any(a<=vi<b for _,a,b in SIDE_RANGES): continue
            for li in poly.loop_indices:
                vi=me.loops[li].vertex_index
                c=me.vertices[vi].co
                if c.y<1.94: continue
                ck=(vi,role)
                if ck not in cache:
                    bx_,by_,bz_=(int(math.floor(c[j]/cell)) for j in range(3))
                    total=Vector((0.,0.,0.))
                    for dx in (-1,0,1):
                        for dy in (-1,0,1):
                            for dz in (-1,0,1):
                                for pt,nn in buckets.get((role,bx_+dx,by_+dy,bz_+dz),()):
                                    d=(pt-c).length
                                    if d<cell:
                                        wgt=1-d/cell
                                        total += nn.normalized()*wgt*wgt
                    old=Vector(normals[li])
                    if total.length>1e-10:
                        # Full smoothing across the actual seam; fade toward outer boundaries.
                        dist_seam=abs(c.x)-endw(REAR,max(0.,min(1.,(c.z-.155)/.70)))
                        fade=(1-smoothstep(.035,.16,abs(dist_seam)))*smoothstep(1.94,2.04,c.y)
                        cache[ck]=tuple((old*(1-fade)+total.normalized()*fade).normalized())
                        changed+=1
                    else:
                        cache[ck]=tuple(old)
                normals[li]=cache[ck]
        me.normals_split_custom_set(normals)
    print('REAR_SHADING_VERTICES',changed)

weld_rear_shading()

bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'G82-v9.blend'))
bpy.ops.export_scene.gltf(
    filepath=str(OUT / 'G82-v9.glb'), use_selection=True, export_extras=True,
    export_format='GLB', export_yup=True, export_apply=True, export_animations=False, export_materials='EXPORT'
)
# Original .blend and GLB files stay in private storage, outside the public repository.

# --- Binary extraction & zero-normal-free quantization ---
def read_attr(items, attr, width, dtype=np.float32):
    d = np.empty(len(items) * width, dtype=dtype)
    items.foreach_get(attr, d)
    return d.reshape(-1, width)

data = []
for o in walk(root):
    if o.type != 'MESH':
        continue
    me = o.data; me.calc_loop_triangles()
    pos = read_attr(me.vertices, 'co', 3)
    mat = np.array(o.matrix_world)
    pos = pos @ mat[:3, :3].T + mat[:3, 3]
    corners = read_attr(me.loops, 'vertex_index', 1, np.int32).ravel()
    loops = read_attr(me.loop_triangles, 'loops', 3, np.int32).ravel()
    pos = pos[corners[loops]]
    normal = read_attr(me.corner_normals, 'vector', 3)[loops] @ mat[:3, :3].T
    mi = np.repeat(np.take(list(M), read_attr(me.loop_triangles, 'material_index', 1, np.int32).ravel()), 3)
    g = int(o['gameGroup'])
    if o.name == 'Registration':
        uv_arr = read_attr(me.uv_layers['UVMap'].data, 'uv', 2)[loops]
        normal[:, 0] = uv_arr[:, 0] * 2 - 1
        normal[:, 1] = np.where(pos[:, 1] > 0, 1.0, -1.0)
        normal[:, 2] = 1 - uv_arr[:, 1] * 2
        mi[:] = 28
    data.append(np.column_stack((pos, normal, mi, np.full(len(pos), g))))

a = np.vstack(data)
keys = np.rint(a * [10000, 10000, 10000, 127, 127, 127, 1, 1]).astype('<i4')
_, first, inv = np.unique(keys, axis=0, return_index=True, return_inverse=True)
v = a[first]; faces = inv.reshape(-1, 3)

def clean(v, f):
    p = np.rint(v[:, :3] * 10000).astype(np.int64)
    q = p[f]
    return f[np.any(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]) != 0, axis=1)]

def fix_zero_normals(v, f):
    v = v.copy()
    qn = np.rint(v[:, 3:6] * 127).astype(np.int32)
    zeros = np.flatnonzero(np.all(qn == 0, axis=1) & (np.rint(v[:, 6]) != 28))
    for i in zeros:
        inc = f[np.any(f == i, axis=1)]
        nbrs = set(int(k) for row in inc for k in row if int(k) != int(i))
        tot = np.zeros(3)
        for k in sorted(nbrs):
            if np.rint(v[k, 6]) == np.rint(v[i, 6]) and np.rint(v[k, 7]) == np.rint(v[i, 7]):
                tot += v[k, 3:6]
        nrm = np.linalg.norm(tot)
        if nrm < 1e-6 and len(inc):
            p = v[:, :3]
            tot = sum(np.cross(p[r[1]] - p[r[0]], p[r[2]] - p[r[0]]) for r in inc)
            nrm = np.linalg.norm(tot)
        v[i, 3:6] = tot / nrm if nrm > 1e-9 else np.array([0.0, 0.0, 1.0])
    return v

def orient(v, f):
    p = np.rint(v[:, :3] * 10000).astype(np.int64); q = p[f]
    cross = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    unit = cross / np.maximum(1, np.linalg.norm(cross, axis=1))[:, None]
    dots = (v[f, 3:6] * unit[:, None, :]).sum(axis=2)
    bad = (dots.max(axis=1) < -.2) & (np.rint(v[f[:, 0], 6]) != 28)
    f = f.copy(); f[bad] = f[bad][:, [0, 2, 1]]
    return f

faces = clean(v, faces)
v = fix_zero_normals(v, faces)
faces = orient(v, faces)
ax = [-YF, YR, (RF + RR) / 2]

def near_reduce(v, f, grid):
    q = np.rint(v[:, :3] / grid)
    p = np.rint(v[:, 6]) == 28
    q[p, 0] = np.arange(p.sum())
    _, ix = np.unique(np.c_[q, np.rint(v[:, 6:])], axis=0, return_inverse=True)
    ix = ix.ravel()
    g = ix[f]
    g = g[np.all(g != np.roll(g, 1, axis=1), axis=1)]
    _, first = np.unique(np.sort(g, axis=1), axis=0, return_index=True)
    used, map_ = np.unique(g[np.sort(first)], return_inverse=True)
    s = np.stack([np.bincount(ix, weights=x) for x in v.T], axis=1)
    low = s[used] / np.bincount(ix)[used, None]
    norm = low[:, 3:6]
    non_plate = np.rint(low[:, 6]) != 28
    norm[non_plate] /= np.maximum(.005, np.linalg.norm(norm[non_plate], axis=1, keepdims=True))
    return low, clean(low, map_.reshape(-1, 3))

nv, nf = v, faces
for grid in [.002, .003, .004, .005, .006, .008, .010, .012, .014, .016, .018, .020, .024, .028]:
    if len(nv) <= 65535:
        break
    nv, nf = near_reduce(v, faces, grid)
assert len(nv) <= 65535
nv = fix_zero_normals(nv, nf)
nf = orient(nv, nf)

lv, lf = collapse(nv, nf)
lf = clean(lv, lf)
lv = fix_zero_normals(lv, lf)
lf = orient(lv, lf)

near_bytes = encode(nv, nf, ax)
far_bytes = encode(lv, lf, ax)
(BIN_OUT / 'near-g82.bin').write_bytes(near_bytes)
(BIN_OUT / 'far-g82.bin').write_bytes(far_bytes)

rig = {
    'coordinateSystem': {'positiveX': 'driver left', 'forward': '-Y', 'up': '+Z'},
    'reference': {
        'year': 2020, 'model': 'BMW M4 Competition Coupe', 'drive': 'RWD',
        'transmission': '8-speed M Steptronic (2 pedals + dead pedal + paddle shifters)',
        'dinKerbWeightKg': 1725, 'powerKw': 375, 'torqueNm': 650,
        'source': 'https://www.press.bmwgroup.com/global/article/detail/T0321410EN/specifications-of-the-bmw-m4-coup%C3%A9-and-the-bmw-m4-competition-coup%C3%A9-valid-from-09/2020?language=en',
    },
    'variant': variant,
    'carId': 15 if not WIDE else None,
    'tireSpecNote': '工程選定值，無實際改裝件來源，待 GPT 指定' if WIDE else 'OEM 275/35 ZR19 front, 285/30 ZR20 rear',
    'topSpeedKmh': 328,
    'topSpeedNote': 'tuned',
    'bounds': [nv[:, :3].min(0).tolist(), nv[:, :3].max(0).tolist()],
    'axles': ax,
    'wheels': wheeldata,
}
(BIN_OUT / 'rig-g82.json').write_text(json.dumps(rig, indent=2, ensure_ascii=False) + '\n')

stats = {
    'variant': variant,
    'cinemaVertices': len(v), 'cinemaTriangles': len(faces),
    'nearVertices': len(nv), 'nearTriangles': len(nf),
    'farVertices': len(lv), 'farTriangles': len(lf),
    'nearSha256': hashlib.sha256(near_bytes).hexdigest(),
    'farSha256': hashlib.sha256(far_bytes).hexdigest(),
    'bounds': [nv[:, :3].min(0).tolist(), nv[:, :3].max(0).tolist()],
}
(BIN_OUT / 'geometry-stats.json').write_text(json.dumps(stats, indent=2) + '\n')

parts=[]
for o in walk(root):
    entry={'name':o.name,'type':o.type,'parent':o.parent.name if o.parent else None}
    if o.type=='MESH':
        o.data.calc_loop_triangles()
        entry.update(gameGroup=int(o.get('gameGroup',-1)),vertices=len(o.data.vertices),triangles=len(o.data.loop_triangles))
        used=sorted(set(poly.material_index for poly in o.data.polygons))
        entry['materials']=[o.data.materials[i].name for i in used if i<len(o.data.materials)]
    parts.append(entry)
(BIN_OUT/'parts-list.json').write_text(json.dumps(parts,indent=2,ensure_ascii=False)+'\n')

print('BUILD_V9_DONE', json.dumps(stats))
