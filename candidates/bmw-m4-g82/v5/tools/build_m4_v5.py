"""BMW M4 G82 v5 aesthetic-refined parametric builder (stock 2020 M4 Competition RWD 8AT + original widebody).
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
V5 = HERE.parent
OUT = arg_val('--out', Path('/workspace/tianshi/private-handoff/bmw-m4-g82/v5') / variant)
BIN_OUT = arg_val('--bin-out', V5 / variant)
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
    4: ('Carbon roof and aero', (.018, .021, .025), .19, .39),
    5: ('Rubber gasket', (.013, .015, .017), 0, .60),
    6: ('Compound brake rotor', (.28, .31, .34), .72, .35),
    7: ('Forged wheel', (.43, .46, .49) if WIDE else (.21, .24, .27), .69, .27),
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
    if i in (1, 12):
        b.inputs['Coat Weight'].default_value = .54 if i == 12 else .23
        b.inputs['Coat Roughness'].default_value = .19 if i == 12 else .32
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

# Plan-view body width with softer sculpted front/rear bumper corner taper
W = [(FRONT, .808), (-2.26, .880), (-1.94, .913), (YF, .9435), (-1.15, .929), (-.75, .894),
     (-.08, .892), (.56, .902), (.86, .921), (YR, .9435), (1.83, .933), (2.16, .902), (REAR, .825)]
S = [(FRONT, .745), (-2.23, .785), (-1.91, .823), (YF, .889), (-1.12, .918), (-.62, .947),
     (.05, .930), (.56, .946), (YR, .970), (1.83, .945), (2.15, .893), (REAR, .855)]
C = [(FRONT, .746), (-2.23, .780), (-1.92, .818), (YF, .848), (-1.05, .901), (-.62, .951),
     (.84, .972), (1.32, .966), (1.85, .938), (2.20, .892), (REAR, .856)]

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
    cy = FRONT + (.152 if WIDE else .145)
    cz = .435 if WIDE else .400
    for k in range(K):
        a = 2*pi*k/K
        ca, sa = cos(a), sin(a)
        px = math.copysign(abs(ca)**(2/3.5), ca)
        pz = math.copysign(abs(sa)**(2/3.5), sa)
        dz = (.108 if WIDE else .137)*pz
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

    # Closed back wall and solid outer backing.
    inner=rings[-1]
    vv=inner+[tuple(center)]
    D.add(vv,[(k,(k+1)%K,K) for k in range(K)],16,False,tuple(outward))
    back_outer=[ac_surface(y,z,sg,.058) for y,z in outline]
    back_center=tuple(ac_surface(cy,cz,sg,.058))
    vv=rings[0]+back_outer
    D.add(vv,[(k,(k+1)%K,K+(k+1)%K,K+k) for k in range(K)],3,False,
          lambda p: tuple(p-center))
    vv=back_outer+[back_center]
    D.add(vv,[(k,(k+1)%K,K) for k in range(K)],3,False,tuple(-outward))

    # Closed, angled guide vane with a raised longitudinal ridge and contrasting faces.
    # Each section tapers toward both ends and remains behind the outer bumper surface.
    sections=[]
    half_len=.082 if WIDE else .105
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
        y = FRONT + 1.777 * u; x = w(y) * v
        ridge = .040 * exp(-((abs(x) - (.29 + .10 * u)) / .112)**4) * sin(pi * u)**2
        indent = -.014 * exp(-((abs(x) - (.165 + .055 * u)) / .056)**2) * sin(pi * min(1, u * 1.12))**2
        center = .014 * exp(-(x / .26)**6) * sin(pi * u)**2
        return sg * x, warp(y, x, 1), topline(y, x) + ridge + indent + center

    B.grid(hood, 87, 44, 1, (0, 0, 1))
    B.grid(lambda u, v: tuple((1 - v) * a + v * b for a, b in zip(hood(u, 1), side(FRONT + 1.777 * u, 1, sg))), 76, 6, 1, (sg, 0, 1))

    def belt(u, v):
        y = -.620 + 2.18 * u
        inner = interp(y, [(-.62, .718), (-.22, .688), (.48, .688), (1.06, .660), (1.56, .622)])
        x = inner + (w(y) - inner) * v
        return sg * x, warp(y, x, 1), topline(y, x)

    B.grid(belt, 96, 18, 1, (0, 0, 1))
    B.grid(lambda u, v: tuple((1 - v) * a + v * b for a, b in zip(belt(u, 1), side(-.62 + 2.18 * u, 1, sg))), 88, 6, 1, (sg, 0, 1))

    def deck(u, v):
        y = 1.56 + (REAR - 1.56) * u; x = w(y) * v
        return sg * x, warp(y, x, 1), topline(y, x)

    B.grid(deck, 48, 39, 1, (0, 0, 1))
    B.grid(lambda u, v: tuple((1 - v) * a + v * b for a, b in zip(deck(u, 1), side(1.56 + (REAR - 1.56) * u, 1, sg))), 48, 6, 1, (sg, 0, 1))

    # Exact OEM arch lip + wheelhouse liner
    for yc, r, ry, rz, inside in [(YF, RF, FENDER_FRONT, CROWN_FRONT, .49 if WIDE else .43),
                                   (YR, RR, FENDER_REAR, CROWN_REAR, .56 if WIDE else .54)]:
        pts = []
        for th in np.linspace(0, pi, 85):
            y = yc + ry * cos(th); z = r + rz * sin(th); x = abs(side(y, 0, sg)[0])
            pts.append((sg * (x + .0015), y, z))
        B.tube(pts, .0055, 1, 8)
        B.grid(lambda u, v: (sg * (abs(side(y := yc + ry * cos(pi * u), 0, sg)[0]) - .054 * v),
                             y, r + rz * sin(pi * u) + .018 * v), 72, 6, 3, (0, 0, -1))
        B.grid(lambda u, v: (sg * inside, y := yc + (2 * u - 1) * .51,
                             .152 + (min(.88, topline(y, inside) - .046) - .152) * v), 36, 24, 3, (sg, 0, 0))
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
    # Sleeker fastback coupé tension, exact 1.393 m OEM peak height
    return interp(y, [(-.62, .952), (-.44, 1.078), (-.22, 1.248), (.04, 1.362), (.26, 1.393),
                      (.52, 1.384), (.80, 1.330), (1.08, 1.195), (1.34, 1.048), (1.56, .950)])
def upperX(y):
    return interp(y, [(-.62, .718), (-.32, .630), (-.01, .576), (.24, .568), (.54, .565),
                      (.80, .580), (1.06, .605), (1.32, .618), (1.56, .622)])
def lowerX(y):
    return interp(y, [(-.62, .718), (-.22, .688), (.48, .688), (1.06, .660), (1.56, .622)])
def beltZ(y): return topline(y, lowerX(y))
def roofZ(y, s):
    return topZ(y) - .036 * s * s * sin(pi * (y + .62) / 2.18) - .009 * exp(-(s / .32)**2) * exp(-((y - .34) / .41)**4)

# Windshield, carbon roof, fastback rear glass
for a, b, mat in [(-.62, -.02, 2), (-.02, .74, 4), (.74, 1.56, 2)]:
    Cab.grid(lambda u, v: (upperX(y := a + (b - a) * u) * (s := 2 * v - 1), y, roofZ(y, s)), 60, 45, mat, (0, 0, 1))

# Shark-fin roof antenna
Cab.prism([(0, .55, roofZ(.55, 0) - .002), (0, .69, roofZ(.69, 0) - .002),
           (0, .675, roofZ(.675, 0) + .042), (0, .61, roofZ(.61, 0) + .022)], (1, 0, 0), .016, 3)
Cab.prism([(0, .55, roofZ(.55, 0) - .002), (0, .69, roofZ(.69, 0) - .002),
           (0, .675, roofZ(.675, 0) + .042), (0, .61, roofZ(.61, 0) + .022)], (-1, 0, 0), .016, 3)

# Hofmeister kink rear window boundary curve y_kink(t)
def y_kink(t):
    # Classic BMW forward-hooking Hofmeister kink at the lower rear corner of the C-pillar glass
    return 1.015 + .075 * t - .072 * exp(-((t - .18) / .17)**2)

for sg in [-1, 1]:
    def cabin(y, t):
        return sg * (lowerX(y) + (upperX(y) - lowerX(y)) * t + .009 * sin(pi * t)), y, beltZ(y) + (roofZ(y, sg) - beltZ(y)) * t

    # A-pillar (painted), front door glass, B-pillar (gloss black)
    for a, b, mat in [(-.62, -.49, 1), (-.49, .305, 2), (.305, .360, 3)]:
        Cab.grid(lambda u, v: cabin(a + (b - a) * u, v), 42, 22, mat, (sg, 0, 0))
    # Rear quarter glass bounded by Hofmeister kink curve y_kink(v)
    Cab.grid(lambda u, v: cabin(.360 + (y_kink(v) - .360) * u, v), 42, 24, 2, (sg, 0, 0))
    # Sculpted painted C-pillar starting cleanly from y_kink(v) to rear deck 1.56
    Cab.grid(lambda u, v: cabin(y_kink(v) + (1.56 - y_kink(v)) * u, v), 42, 24, 1, (sg, 0, 0))

    # Shadowline gloss-black window surround wrapping cleanly around Hofmeister kink
    Cab.tube([cabin(y, .035) for y in np.linspace(-.48, y_kink(.035), 90)], .006, 3, 8)
    Cab.tube([cabin(y, .965) for y in np.linspace(-.48, y_kink(.965), 90)], .006, 3, 8)
    Cab.tube([cabin(y_kink(t), t) for t in np.linspace(.035, .965, 32)], .0065, 3, 8)

    # Carbon roof twin longitudinal fins
    Cab.tube([(sg * .225, y, roofZ(y, sg * .225 / upperX(y)) + .003) for y in np.linspace(.02, .68, 55)], .0034, 4, 6)

    # Authentic M Twin-Stalk Aerodynamic Wing Mirror
    # Lower stalk + upper aerodynamic horn/wing arm (twin-stalk signature)
    Cab.tube([(sg * .702, -.516, .952), (sg * .792, -.528, .965), (sg * .852, -.535, .982)], .015, 3, 8)
    Cab.tube([(sg * .710, -.524, .996), (sg * .778, -.540, 1.032), (sg * .848, -.548, 1.046)], .013, 4 if WIDE else 3, 8)
    # Sculpted aerodynamic mirror cap with sharp inward wing horn
    def mcap(u, v):
        # u: span from inner horn (0) to outer tip (1), v: wrap around cross-section (0..1)
        th = 2 * pi * v
        span_x = .795 + .185 * u
        horn_z = .028 * exp(-((u - .16) / .18)**2)
        rx_y = .052 * (1 - .38 * (u - .45)**2) * (1 - .35 * max(0, .25 - u))
        rx_z = .044 * sin(pi * (0.12 + 0.82 * u)) + .008
        cy = -.540 + .022 * u**2
        cz = 1.015 + horn_z - .010 * u
        return sg * span_x, cy + rx_y * cos(th), cz + rx_z * sin(th)
    Cab.grid(mcap, 28, 18, 4 if WIDE else 3, lambda p: (p.x - sg * .88, p.y + .54, p.z - 1.015))
    # Slim LED turn signal blade on outer mirror cap
    Cab.tube([(sg * (.845 + .115 * t), -.586 + .018 * t, 1.016 - .008 * t) for t in np.linspace(0, 1, 14)], .0036, 8, 6)
    # Rear-facing mirror glass
    Cab.ellipse((sg * .905, -.490, 1.012), (.072, .010, .036), 15, 24, 10)

addobj(Cab, 'Carbon roof / Hofmeister kink glazing / M twin-stalk mirrors')

# --- 3. LHD Interior: BMW M4 Competition 8-Speed M Steptronic (2 Pedals + Dead Pedal + M Auto Selector + Paddles) ---
I = Builder()
# Dashboard
I.prism([(-.67, -.60, .864), (.67, -.60, .864), (.66, -.34, .803), (-.66, -.34, .803)], (0, 0, -1), .13, 3)
# Instrument cluster binnacle on +X driver side
I.ellipse((.35, -.32, .876), (.143, .065, .095), 3, 26, 14)
# Steering column + M steering wheel + twin shift paddles on +X driver side (+0.35 m)
I.tube([(.35, -.42, .845), (.35, -.275, .856)], .026, 3, 10)
I.tube([(.35 + .135 * cos(t), -.27 + .027 * sin(t), .856 + .131 * sin(t)) for t in np.linspace(0, 2 * pi, 48, endpoint=False)], .013, 3, 8, True)
I.ellipse((.35, -.27, .856), (.048, .022, .048), 3, 16, 10)
# Twin shift paddles behind steering wheel (- / +)
for sgn in [-1, 1]:
    px = .35 + sgn * .088
    I.prism([(px - .014, -.305, .838), (px + .014, -.305, .838),
             (px + .016, -.296, .912), (px - .016, -.296, .912)], (0, 1, 0), .008, 7)
# Infotainment display mirrored for +X driver
I.prism([(-.187, -.454, .865), (.105, -.454, .865), (.105, -.451, .987), (-.187, -.451, .987)], (0, 1, 0), .011, 15)
# 8-Speed M Steptronic 2-pedal layout (+ dead pedal footrest on far left; NO clutch pedal!)
# Dead pedal (+0.455), wide automatic brake pedal (+0.345), organ-style accelerator pedal (+0.255)
I.prism([(.432, -.525, .295), (.478, -.525, .295), (.478, -.495, .390), (.432, -.495, .390)], (0, 1, 0), .012, 3)
I.prism([(.308, -.515, .312), (.388, -.515, .312), (.388, -.492, .362), (.308, -.492, .362)], (0, 1, 0), .012, 7)
I.prism([(.236, -.525, .288), (.274, -.525, .288), (.274, -.495, .382), (.236, -.495, .382)], (0, 1, 0), .012, 7)
# Sport seats (front & rear)
for x in [-.355, .355]:
    I.ellipse((x, .105, .562), (.211, .287, .085), 22)
    I.ellipse((x, .31, .817), (.207, .115, .278), 22)
    I.ellipse((x, .33, 1.077), (.112, .077, .084), 22)
    for k in [-1, 1]:
        I.ellipse((x + .159 * k, .26, .74), (.068, .114, .20), 22, 24, 12)
    I.ellipse((x, .99, .585), (.205, .21, .084), 22)
    I.ellipse((x, 1.10, .785), (.214, .072, .185), 22)
# Center console + M Steptronic automatic gear selector (short sculpted pistol-grip + silver collar)
I.ellipse((0, -.04, .642), (.116, .374, .079), 3)
I.tube([(0, -.08, .700), (0, -.085, .742)], .016, 7, 8)
I.ellipse((0, -.090, .756), (.024, .036, .022), 3, 18, 10)
addobj(I, 'Sport seats / LHD 8AT cockpit / 2 pedals / M Steptronic selector')

# --- 4. Front Fascia: Beveled Kidney Grille, Layered Dual-L Laser Headlamps, Air-Curtain Recesses, BMW Roundel ---
F = Builder()
def ft(x, z): return max(0, min(1, (z - .155) / (topline(FRONT, x) - .155)))
def fbase(x, z): return warp(FRONT, x, ft(x, z))
def kidneyL(z): return interp(z, [(.214, .058), (.30, .049), (.55, .039), (.69, .034), (.737, .045)])
def kidneyR(z): return interp(z, [(.214, .255), (.265, .315), (.42, .359), (.61, .371), (.69, .344), (.737, .301)])
def lightLo(x): a = max(0, min(1, (abs(x) - .40) / .43)); return .622 + .046 * a - .010 * sin(pi * a)
def lightHi(x): a = max(0, min(1, (abs(x) - .40) / .43)); return .718 + .024 * a
def ftype(x, z):
    u = abs(x)
    if .214 < z < .737 and kidneyL(z) < u < kidneyR(z): return 16
    if .396 < u < .832 and lightLo(u) < z < lightHi(u): return 14
    c = .635 if not WIDE else .685; rx = .172 if not WIDE else .198
    if ((u - c) / rx)**6 + ((z - (.357 - .034 * (u - c) / rx)) / .148)**6 < 1 and z > .198: return 16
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
        y = FRONT + .20 * u; z = .680 + .034 * u + .027 * v
        a = arch(y); t = (z - a) / (shoulder(y) - a); x, wy, zz = side(y, max(0, min(1, t)), sg)
        return x + sg * .003, wy, zz
    F.grid(wrap, 23, 7, 14, (sg, 0, 0))
    F.tube([wrap(u, .72) for u in np.linspace(.02, .99, 24)], .0034, 8, 7)

    # Sculpted side intake surround + vertical front air-curtain aerodynamic guide vane
    c = .635 if not WIDE else .685; rx = .172 if not WIDE else .198
    pts = []
    for a in np.linspace(0, 2 * pi, 84, endpoint=False):
        x = c + rx * math.copysign(abs(cos(a))**(1 / 3), cos(a))
        z = .357 - .034 * (x - c) / rx + .148 * math.copysign(abs(sin(a))**(1 / 3), sin(a))
        pts.append(face(x, z, .002))
    F.tube(pts, .006, 3, 8, True)
    for z in [.255, .300, .345, .390, .435]:
        for x in np.linspace(c - rx + .025, c + rx - .025, 10):
            if ((x - c) / rx)**6 + ((z - (.357 - .034 * (x - c) / rx)) / .148)**6 < .76:
                F.tube([face(x - .009, z - .009, .022), face(x + .010, z + .010, .022)], .0019, 3, 5)
    if WIDE:
        for a in [.80, .86]:
            poly = [face(a, .254, -.025), face(a + .085, .267, .025), face(a + .076, .289, .055), face(a, .278, -.010)]
            F.prism(poly, (0, 0, 1), .013, 4)

# Front splitter + front plate backing frame
F.tube([(x, fbase(x, .166) - (.011 if not WIDE else .034), .166) for x in np.linspace(-w(FRONT) * .96, w(FRONT) * .96, 104)], .014, 3, 9)
if WIDE:
    F.grid(lambda u, v: (x := (2 * v - 1) * .935, FRONT - .045 + .14 * abs(x)**3 + .12 * u, .136 + .014 * u), 14, 64, 4, (0, 0, 1))
F.prism([(-.266, -2.398, .266), (.266, -2.398, .266), (.266, -2.398, .394), (-.266, -2.398, .394)], (0, 1, 0), .014, 27)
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
def tailLo(x): a = max(0, min(1, (abs(x) - .26) / .57)); return .702 + .056 * a
def tailHi(x): return tailLo(x) + .080
def rtype(x, z):
    u = abs(x)
    if .260 < u < .832 and tailLo(u) < z < tailHi(u): return 14
    if u < .30 and .432 < z < .595: return 27
    if z < .315: return 19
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
    def lens(u, v):
        x = .268 + .552 * u; z = tailLo(x) + (tailHi(x) - tailLo(x)) * v
        return sg * x, rb(sg * x, z) + .002, z
    T.grid(lens, 60, 12, 14, (0, 1, 0))
    pts = [lens(u, .74) for u in np.linspace(.03, .92, 52)] + [lens(.97, .22), lens(.78, .17)]
    T.tube([(x, y + .0045, z) for x, y, z in pts], .0062, 9, 8)
    T.tube([(x, y + .0042, z) for x, y, z in [lens(u, .32) for u in np.linspace(.04, .62, 32)]], .0044, 9, 7)
    T.tube([(x, y + .0040, z) for x, y, z in [lens(u, .14) for u in np.linspace(.05, .36, 18)]], .0036, 26, 6)
    # Vertical rear bumper corner reflector + black trim recess
    rx_ref = .745 if not WIDE else .805
    T.tube([(sg * rx_ref, rb(sg * rx_ref, z) + .003, z) for z in np.linspace(.375, .525, 14)], .006, 9, 6)
    T.tube([(sg * (rx_ref + .018), rb(sg * (rx_ref + .018), z) + .002, z) for z in np.linspace(.365, .535, 14)], .004, 3, 6)
    def wrap(u, v):
        y = 2.075 + (REAR - 2.075) * u; z = .766 + .013 * u + .045 * v
        a = arch(y); t = max(0, min(1, (z - a) / (shoulder(y) - a))); x, wy, zz = side(y, t, sg)
        return x + sg * .0025, wy + .001, zz
    T.grid(wrap, 28, 8, 14, (sg, 0, 0))
    T.tube([wrap(u, .57) for u in np.linspace(.01, .99, 36)], .005, 9, 8)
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

T.prism([(-.270, rb(0, .428) + .002, .428), (.270, rb(0, .428) + .002, .428),
         (.270, rb(0, .601) + .002, .601), (-.270, rb(0, .601) + .002, .601)], (0, 1, 0), .009, 27)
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
# Rear BMW Roundel on trunk lid
ry_em = rb(0, .808) + .004
add_roundel(0.0, ry_em, .808, 1.0, .040)


# Rear passenger-side M4 emblem. Viewer behind car sees -X on the right.
# Separate chrome letters directly on the trunk, above the right tail light.
# Reference: G82 Competition rear emblem, 105 mm wide x 31 mm overall height.
bx, bz = -.370, .823

def badge_point(h, v, offset):
    # h increases toward the viewer's right. Normalize the original letter layout
    # to a realistic emblem without a black backing plate.
    hh=(h+.13*v+.0027)*0.48942
    vv=v*0.51607
    x=bx-hh
    z=bz+vv
    return (x,rb(x,z)+offset,z)

def badge_poly(poly, base, top, mat):
    # Convex polygons only; orient every face explicitly.
    vv=[badge_point(h,v,top) for h,v in poly]+[badge_point(h,v,base) for h,v in poly]
    n=len(poly)
    Em.add(vv[:n],[tuple(range(n))],mat,False,(0,1,0))
    Em.add(vv[n:],[tuple(range(n))],mat,False,(0,-1,0))
    cy=sum(p[0] for p in vv)/len(vv)
    cz=sum(p[2] for p in vv)/len(vv)
    sides=[tuple([i,(i+1)%n,n+(i+1)%n,n+i]) for i in range(n)]
    Em.add(vv,sides,mat,False,lambda p:(p.x-cy,0,p.z-cz))

def badge_stroke(points, width, mat=6):
    for (h0,v0),(h1,v1) in zip(points,points[1:]):
        dh,dv=h1-h0,v1-v0
        ln=math.hypot(dh,dv)
        nh,nv=-dv/ln*width/2,dh/ln*width/2
        # Extend ends slightly to close joints between bold strokes.
        eh,ev=dh/ln*width*.18,dv/ln*width*.18
        poly=[(h0-eh+nh,v0-ev+nv),(h1+eh+nh,v1+ev+nv),
              (h1+eh-nh,v1+ev-nv),(h0-eh-nh,v0-ev-nv)]
        badge_poly(poly,.0006,.0035,mat)

# Three slanted M-colour stripes in available existing colours:
# blue caliper, silver wheel and dark/grey mount are replaced below by distinct solids.
for h,mat in [(-.104,6),(-.090,7),(-.076,6)]:
    badge_poly([(h-.0045,-.023),(h+.0045,-.023),(h+.0105,.023),(h+.0015,.023)],.0006,.0032,mat)

# Bold italic M and readable open 4.
badge_stroke([(-.057,-.024),(-.054,.024)],.0125,6)
badge_stroke([(-.054,.024),(-.025,-.008),(.004,.024)],.0120,6)
badge_stroke([(.004,.024),(.007,-.024)],.0125,6)
badge_stroke([(.078,.025),(.034,-.006),(.101,-.006)],.0115,6)
badge_stroke([(.078,.025),(.078,-.025)],.0125,6)
addobj(Em,'BMW front and rear roundels / M4 rear emblem')

# --- 7. Front + Rear Registration Plates (role 28, strictly 8 verts / 4 tris) ---
P = Builder()
yy_rear = rb(0, .525) + .014
P.add([(-.257, yy_rear, .467), (.257, yy_rear, .467), (.257, yy_rear, .581), (-.257, yy_rear, .581)],
      [(0, 1, 2), (0, 2, 3)], 28, False, (0, 1, 0))
yy_front = -2.400
P.add([(-.257, yy_front, .273), (.257, yy_front, .273), (.257, yy_front, .387), (-.257, yy_front, .387)],
      [(0, 1, 2), (0, 2, 3)], 28, False, (0, -1, 0))
o_plate = addobj(P, 'Registration')
uv = o_plate.data.uv_layers.new(name='UVMap')
for loop in o_plate.data.loops:
    x, y, z = o_plate.data.vertices[loop.vertex_index].co
    if y > 0:
        uv.data[loop.index].uv = (1 - (x + .257) / .514, (z - .467) / .114)
    else:
        uv.data[loop.index].uv = ((x + .257) / .514, (z - .273) / .114)

# --- 8. Undertray ---
U = Builder()
U.grid(lambda u, v: ((2 * v - 1) * interp(y := FRONT + .08 + (REAR - FRONT - .16) * u,
                                          [(FRONT, .62), (YF - .55, .60), (YF - .42, .42 if not WIDE else .46),
                                           (YF + .42, .42 if not WIDE else .46), (YF + .55, .60),
                                           (YR - .50, .53 if not WIDE else .57), (YR + .50, .53 if not WIDE else .57), (REAR, .61)]),
                     y, .150 + .008 * sin(pi * u)), 90, 22, 19, (0, 0, -1))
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
    ring(A, prof, 10)
    for j in range(44):
        a = 2 * pi * j / 44
        for s in [-1, 1]:
            A.tube([(cx + sg * s * ww * (.4 - .19 * t), y + (r - .001) * cos(a + .06 * t * s), zc + (r - .001) * sin(a + .06 * t * s))
                    for t in np.linspace(0, 1, 4)], .0018, 5, 5)
    addobj(A, 'Tyre ' + tag, i + 1, spin, centre)

    Rim = Builder()
    ring(Rim, [(-ww * .44, rimR - .014), (-ww * .44, rimR + .003), (ww * .44, rimR + .003),
               (ww * .482, rimR - .004), (ww * .44, rimR - .018), (-ww * .41, rimR - .018)], 3 if not WIDE else 7)
    ring(Rim, [(ww * .438, rimR - .015), (ww * .49, rimR - .004), (ww * .483, rimR + .001), (ww * .441, rimR - .004)], 7)
    for k in range(7 if WIDE else 5):
        a = 2 * pi * k / (7 if WIDE else 5)
        for s in [-1, 1]:
            def pt(rad, ang, off): return (cx + sg * off, y + rad * cos(a + ang), zc + rad * sin(a + ang))
            if WIDE:
                poly = [pt(.065, s * .075 - .082, ww * .24), pt(.129, s * .15 - .056, ww * .33),
                        pt(rimR - .016, s * .22 - .031, ww * .452), pt(rimR - .016, s * .22 + .038, ww * .452),
                        pt(.129, s * .15 + .060, ww * .33), pt(.065, s * .075 + .082, ww * .24)]
            else:
                poly = [pt(.061, s * .080 - .098, ww * .43), pt(.120, s * .14 - .061, ww * .42),
                        pt(rimR - .015, s * .22 - .041, ww * .448), pt(rimR - .015, s * .22 + .048, ww * .448),
                        pt(.122, s * .14 + .063, ww * .42), pt(.061, s * .08 + .098, ww * .43)]
            Rim.prism(poly, (-sg, 0, 0), .027, 7, True)
    Rim.ellipse((cx + sg * ww * (.29 if WIDE else .45), y, zc), (.024, .065, .065), 3, 30, 15)
    for j in range(5):
        a = 2 * pi * j / 5
        Rim.ellipse((cx + sg * ww * (.35 if WIDE else .488), y + .046 * cos(a), zc + .046 * sin(a)), (.007, .007, .007), 6, 14, 9)
    addobj(Rim, ('Custom concave rim ' if WIDE else 'Forged twin-spoke rim ') + tag, i + 1, spin, centre)

    Rotor = Builder(); disk = dr * .5
    ring(Rotor, [(ww * .065, .071), (ww * .065, disk), (ww * .18, disk), (ww * .18, .071)], 6, 106)
    for j in range(34):
        a = 2 * pi * j / 34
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
        Cali.grid(fn, 30, 16, mat, lambda p: p - center)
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

bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'G82-v5.blend'))
bpy.ops.export_scene.gltf(
    filepath=str(OUT / 'G82-v5.glb'), use_selection=True, export_extras=True,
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

print('BUILD_V5_DONE', json.dumps(stats))
