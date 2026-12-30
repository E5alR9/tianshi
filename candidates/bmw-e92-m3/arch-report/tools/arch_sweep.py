#!/usr/bin/env python3
"""Arch envelope measurement for the faithful M2 G87 and ORBIT Z (original / v9).

Measurement only: reads meshes, writes JSON/CSV. No geometry is modified.

Tyre model: solid cylinder (same math as GPT's wheel-sweep.py and the v3 full_sweep.py),
built from the tyre tread mesh of each wheel group. Body = every group-0 triangle except
M2 visual suspension arms (category 'suspension'), matching v3 full_sweep.py.

Pose convention (coach.vert): wheels stay at hub height; the body drops by the compression
and pitches/rolls about z=0.48. Relative to the body the wheel centre rises by the
compression. Front wheels steer about the vertical axis through the hub with the
Ackermann angle of coach.vert:85-89.

Compression is measured from the modelled ride pose (bump = 0).

Usage:
  python3 arch_sweep.py envelope <out.json>      # dynamic envelope tables
  python3 arch_sweep.py profile  <out.json>      # static arch profile
"""
import json, math, sys, struct
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
TS = Path('/workspace/tianshi')

# ---------------------------------------------------------------- geometry io
def parse_bin(path):
    b = open(path, 'rb').read()
    n, c = struct.unpack_from('<II', b, 0)
    ax = struct.unpack_from('<fff', b, 8)
    wide = len(b) == 20 + n * 12 + c * 4
    raw = np.frombuffer(b, dtype=np.uint8, count=n * 12, offset=20).reshape(n, 12)
    p = np.frombuffer(b, dtype='<i2', count=n * 6, offset=20).reshape(n, 6)[:, :3].astype(np.float64) / 10000
    m = raw[:, 9].astype(int); g = raw[:, 10].astype(int)
    idx = np.frombuffer(b, dtype='<u4' if wide else '<u2', count=c, offset=20 + n * 12).astype(np.int64)
    return dict(ax=ax, p=p, m=m, g=g, idx=idx)

def load_m2(parts_path):
    parts = json.loads(Path(parts_path).read_text())
    cats = {'panel','trim','bumper','light','intake','glass','louver','mirror','registration','wheelhouse','underbody','chassis','interior','engine'}
    body = []
    for o in parts:
        if o['group'] or o['category'] not in cats or 'axle shaft' in o['name']:
            continue
        p = np.array(o['vertices']); f = np.array(o['faces'])
        body.append((p[f], [f"{o['name']}|{o['category']}"] * len(f)))
    T = np.concatenate([b[0] for b in body]); N = np.array([n for b in body for n in b[1]])
    wheels = {}
    for g in (1, 2, 3, 4):
        tv = np.concatenate([np.array(o['vertices']) for o in parts if o['group'] == g and 'tyre' in o['name']])
        wheels[g] = tv
    cal = {}
    for g in (5, 6, 7, 8):
        cal[g] = np.concatenate([np.array(o['vertices']) for o in parts if o['group'] == g])
    return T, N, wheels, cal

ORBIT_MAT = {1: 'm1 paint body', 4: 'm4 trim', 5: 'm5 sidewall/liner', 16: 'm16 black plastic liner',
             7: 'm7 alloy', 14: 'm14 dark gloss', 19: 'm19 underbody', 8: 'm8 lamp', 9: 'm9 tail lamp'}

def load_orbit(path):
    M = parse_bin(path)
    I = M['idx'].reshape(-1, 3)
    G = M['g'][I[:, 0]]; MM = M['m'][I[:, 0]]
    sel = G == 0
    T = M['p'][I[sel]]
    N = np.array([f"{ORBIT_MAT.get(int(x), 'm%d' % x)}|g0" for x in MM[sel]])
    wheels = {}
    for g in (1, 2, 3, 4):
        wheels[g] = M['p'][np.unique(I[(G == g) & (MM == 10)])]
    cal = {}
    for g in (5, 6, 7, 8):
        cal[g] = M['p'][np.unique(I[G == g])]
    return T, N, wheels, cal, M['ax']

# ---------------------------------------------------------------- cylinder test
def _clip(poly, x, sign):
    res = []; n = len(poly)
    for i in range(n):
        a = poly[i]; b = poly[(i + 1) % n]
        ina = sign * (a[0] - x) >= -1e-12; inb = sign * (b[0] - x) >= -1e-12
        if ina: res.append(a)
        if ina != inb:
            t = (x - a[0]) / (b[0] - a[0]); res.append(a + t * (b - a))
    return res

def _radial(poly):
    n = len(poly); dist = 1e9; pos = neg = False; area = 0.0
    for i in range(n):
        y = poly[i][1]; z = poly[i][2]; yy = poly[(i + 1) % n][1]; zz = poly[(i + 1) % n][2]
        dy = yy - y; dz = zz - z
        cross = dy * (-z) - dz * (-y)
        if cross > 1e-10: pos = True
        if cross < -1e-10: neg = True
        t = min(1.0, max(0.0, -(y * dy + z * dz) / max(dy * dy + dz * dz, 1e-30)))
        dist = min(dist, math.hypot(y + t * dy, z + t * dz))
        area += y * zz - z * yy
    return 0.0 if (not (pos and neg) and abs(area) > 1e-12) else dist

def clearance(T, N, hx, hy, hz, yaw, halfw, R):
    """min signed clearance of body triangles to the tyre cylinder; returns (clear, part, point)."""
    c = math.cos(yaw); s = math.sin(yaw)
    dx = T[:, :, 0] - hx; dy = T[:, :, 1] - hy; dz = T[:, :, 2] - hz
    X = c * dx + s * dy; Y = -s * dx + c * dy
    slab = (X.min(1) <= halfw) & (X.max(1) >= -halfw)
    if not slab.any(): return 1e9, None, None
    idxs = np.flatnonzero(slab)
    Xs, Ys, Zs = X[idxs], Y[idxs], dz[idxs]
    yl = np.maximum(0.0, np.maximum(Ys.min(1), -Ys.max(1)))
    zl = np.maximum(0.0, np.maximum(Zs.min(1), -Zs.max(1)))
    bounds = np.hypot(yl, zl) - R
    best = 1e9; bi = -1
    for oi in np.argsort(bounds):
        if bounds[oi] > best and bounds[oi] >= 0.0: break
        poly = [np.array([Xs[oi, k], Ys[oi, k], Zs[oi, k]]) for k in range(3)]
        p1 = _clip(poly, -halfw, 1.0)
        if len(p1) < 3: continue
        p2 = _clip(p1, halfw, -1.0)
        if len(p2) < 3: continue
        d = _radial(p2) - R
        if d < best: best = d; bi = int(idxs[oi])
    if bi < 0: return 1e9, None, None
    cen = T[bi].mean(0)
    return best, str(N[bi]), cen

# ---------------------------------------------------------------- car configs
def ackermann(rack, track, L):
    t = math.tan(rack)
    return math.atan(t / (1.0 - track * t / L))

def tyre_cyl(tv, hy, hz):
    xlo, xhi = tv[:, 0].min(), tv[:, 0].max()
    R = np.hypot(tv[:, 1] - hy, tv[:, 2] - hz).max()
    return dict(hx=(xlo + xhi) / 2, xlo=xlo, xhi=xhi, halfw=(xhi - xlo) / 2, R=float(R))

CARS = {}

def setup():
    # M2
    m2 = {
        'faithful': ROOT / 'faithful',
        'v2': TS / 'bmw-m2/work',
        'v3': TS / 'bmw-m2/git-wt/candidates/bmw-m2-g87/v3',
    }
    for key, root in m2.items():
        for lod in ('near', 'far'):
            T, N, W, CAL = load_m2(root / lod / 'parts.json')
            CARS[f'm2_{key}_{lod}'] = dict(T=T, N=N, W=W, CAL=CAL, axle=(1.3735, 1.3735, None), car='m2')
    for key, near, far in [('orig', 'original/car9.bin', 'original/far9.bin'), ('v9', 'v9/car9_v9_near.bin', 'v9/far9_v9_far.bin')]:
        for lod, f in (('near', near), ('far', far)):
            T, N, W, CAL, ax = load_orbit(TS / 'orbit-z' / f)
            CARS[f'orbit_{key}_{lod}'] = dict(T=T, N=N, W=W, CAL=CAL, axle=(ax[0], ax[1], ax[2]), car='orbit')

def wheel_frame(C, g):
    axf, axr, hz = C['axle']
    hy = -axf if g <= 2 else axr
    tv = C['W'][g]
    if hz is None:
        hz = float((tv[:, 2].min() + tv[:, 2].max()) / 2)
    cyl = tyre_cyl(tv, hy, hz)
    cyl.update(hy=hy, hz=hz)
    return cyl

def candidates(T, cyl):
    cen = T.mean(1)
    m = (np.abs(cen[:, 1] - cyl['hy']) < cyl['R'] + 0.45) & (cen[:, 2] < cyl['hz'] + cyl['R'] + 0.45) & \
        (T[:, :, 0].max(1) > cyl['xlo'] - 0.35) & (T[:, :, 0].min(1) < cyl['xhi'] + 0.35)
    return m

# ---------------------------------------------------------------- envelope
BUMP_LO, BUMP_HI, STEP = -0.080, 0.225, 0.001

def max_free_compression(clear_fn, hi=BUMP_HI):
    """Largest compression b in [BUMP_LO, hi] such that clearance >= 0 for every bump in [min(0,b), max(0,b)]
    sampled at STEP. Returns (value_m, limiting_part, limiting_bump, rest_clear)."""
    bumps = np.round(np.arange(BUMP_LO, hi + 1e-9, STEP), 4)
    cl = []; parts = []
    for b in bumps:
        d, p = clear_fn(b)
        cl.append(d); parts.append(p)
    cl = np.array(cl)
    i0 = int(np.argmin(np.abs(bumps)))
    rest = cl[i0]
    if rest < 0:
        # already touching at rest: how far must the wheel droop (negative bump) before it is free
        j = i0
        while j > 0 and cl[j] < 0: j -= 1
        return float(bumps[j]) if cl[j] >= 0 else None, parts[i0], float(bumps[i0]), float(rest)
    j = i0
    while j + 1 < len(bumps) and cl[j + 1] >= 0: j += 1
    lim_part = parts[j + 1] if j + 1 < len(bumps) else None
    return float(bumps[j]), lim_part, float(bumps[j + 1]) if j + 1 < len(bumps) else None, float(rest)

def steer_list(maxdeg):
    s = list(np.arange(0, maxdeg, 5.0)) + [maxdeg]
    return [round(float(x), 2) for x in s]

def run_envelope(keys):
    out = {}
    for key in keys:
        C = CARS[key]
        L = C['axle'][0] + C['axle'][1]
        res = {}
        for g in (1, 2, 3, 4):
            cyl = wheel_frame(C, g)
            m = candidates(C['T'], cyl)
            T = C['T'][m]; N = C['N'][m]
            if g <= 2:
                track = cyl['hx']  # signed hub x (coach.vert: track = hub.x)
                inner = math.degrees(abs(ackermann(0.52, +abs(track), L)))
                outer = math.degrees(abs(ackermann(0.52, -abs(track), L)))
                steers = steer_list(inner)
            else:
                inner = outer = 0.0
                steers = [0.0]
            rows = []
            for sd in steers:
                for direction in ((1, -1) if g <= 2 and sd > 0 else (1,)):
                    yaw = math.radians(sd * direction)
                    def cf(b, yaw=yaw):
                        d, p, cen = clearance(T, N, cyl['hx'], cyl['hy'], cyl['hz'] + b, yaw, cyl['halfw'], cyl['R'])
                        return d, p
                    val, lim, limb, rest = max_free_compression(cf)
                    # location description of limiting part
                    d0, p0, cen0 = clearance(T, N, cyl['hx'], cyl['hy'], cyl['hz'] + (limb if limb is not None else 0.0), yaw, cyl['halfw'], cyl['R'])
                    loc = None
                    if cen0 is not None:
                        ang = math.degrees(math.atan2(cen0[2] - (cyl['hz'] + (limb or 0.0)), cen0[1] - cyl['hy']))
                        loc = dict(part=p0, angleDeg=round(ang, 1), x=round(float(cen0[0]), 3), y=round(float(cen0[1]), 3), z=round(float(cen0[2]), 3))
                    rows.append(dict(steerDeg=sd, yawSign=direction, maxCompressionMm=None if val is None else round(val * 1000, 1),
                                     restClearMm=round(rest * 1000, 2), limiting=loc))
            res[f'g{g}'] = dict(tyre=dict(R=round(cyl['R'], 4), width=round(2 * cyl['halfw'], 4), hx=round(cyl['hx'], 4), hy=round(cyl['hy'], 4), hz=round(cyl['hz'], 4)),
                                innerAckermannDeg=round(inner, 2), outerAckermannDeg=round(outer, 2), rows=rows)
            print(key, 'g', g, 'inner', round(inner, 2), [(r['steerDeg'], r['yawSign'], r['maxCompressionMm'], r['limiting']['part'] if r['limiting'] else None) for r in rows], flush=True)
        out[key] = res
    return out

# ---------------------------------------------------------------- static profile
def sample_tri(Tr, n=10):
    pts = []
    for i in range(n + 1):
        for j in range(n + 1 - i):
            a = i / n; b = j / n; c = 1 - a - b
            pts.append(a * Tr[0] + b * Tr[1] + c * Tr[2])
    return np.array(pts)

def run_profile(keys):
    out = {}
    for key in keys:
        C = CARS[key]
        res = {}
        for g in (1, 2, 3, 4):
            cyl = wheel_frame(C, g)
            m = candidates(C['T'], cyl)
            T = C['T'][m]; N = C['N'][m]
            P = []; PN = []; PO = []
            for j in range(len(T)):
                S = sample_tri(T[j], 12)
                P.append(S); PN.extend([N[j]] * len(S))
            P = np.concatenate(P); PN = np.array(PN)
            # outer band: samples on the outer 45% of the tyre width (the visible arch lip region)
            outer_edge = cyl['xlo'] if cyl['hx'] < 0 else cyl['xhi']
            sgn = -1 if cyl['hx'] < 0 else 1
            outb = (sgn * (P[:, 0] - outer_edge) > -0.45 * 2 * cyl['halfw'])
            inslab = (P[:, 0] >= cyl['xlo'] - 0.002) & (P[:, 0] <= cyl['xhi'] + 0.002)
            rows = []
            for a in range(0, 181, 10):
                rec = dict(angleDeg=a)
                for label, mask0 in (('lip', inslab & outb), ('well', inslab)):
                    best = None
                    for da in (0,):
                        pass
                    ang = np.degrees(np.arctan2(P[:, 2] - cyl['hz'], P[:, 1] - cyl['hy']))
                    r = np.hypot(P[:, 1] - cyl['hy'], P[:, 2] - cyl['hz'])
                    sel = mask0 & (np.abs(((ang - a + 180) % 360) - 180) <= 5.0) & (r < cyl['R'] + 0.35)
                    if sel.any():
                        k = np.flatnonzero(sel)[np.argmin(r[sel])]
                        rec[label] = dict(radiusMm=round(float(r[k]) * 1000, 1), gapMm=round(float(r[k] - cyl['R']) * 1000, 1),
                                          heightAboveCentreMm=round(float(P[k, 2] - cyl['hz']) * 1000, 1), part=str(PN[k]),
                                          x=round(float(P[k, 0]), 3))
                    else:
                        rec[label] = None
                rows.append(rec)
            # arch lip height directly above wheel centre (angle 90) and vertical gap tyre top -> lip
            top = [r for r in rows if r['angleDeg'] == 90][0]
            res[f'g{g}'] = dict(tyreRadiusMm=round(cyl['R'] * 1000, 1), tyreTopAboveCentreMm=round(cyl['R'] * 1000, 1),
                                centreHeightMm=round(cyl['hz'] * 1000, 1), topLip=top['lip'], topWell=top['well'], rows=rows)
            print(key, 'g', g, 'top lip', top['lip'], flush=True)
        out[key] = res
    return out

if __name__ == '__main__':
    mode, outp = sys.argv[1], sys.argv[2]
    keys = sys.argv[3:] or None
    setup()
    keys = keys or list(CARS)
    data = run_envelope(keys) if mode == 'envelope' else run_profile(keys)
    Path(outp).write_text(json.dumps(data, indent=1))
