
"""Full-range wheel sweep for BMW M2 G87 candidates.
Tire = solid cylinder containing the rotating tire (same math as GPT wheel-sweep.py).
Poses: front steer -36..+36 deg step 2 (covers rigid-physics inner Ackermann 34.55 deg),
rear steer 0; bump from -0.072 m (droop) to +0.220 m (rigid max travel) step 0.005.
Also reports the legacy-physics range and GPT's +55 mm range for comparison.
Usage: blender -b --python full_sweep.py -- <parts_root> <out.json>
"""
import numpy as np, json, math, sys
from pathlib import Path
from collections import Counter

args = sys.argv[sys.argv.index('--') + 1:]
root = Path(args[0]); out = Path(args[1])
BUMP_MAX = 0.075
STEER_MAX = 34.55

def clip_plane_one(poly, x, sign):
    res = []; n = len(poly)
    for i in range(n):
        a = poly[i]; b = poly[(i + 1) % n]
        di = sign * (a[0] - x); dj = sign * (b[0] - x)
        ina = di >= -1e-12; inb = dj >= -1e-12
        if ina: res.append(a)
        if ina != inb:
            t = (x - a[0]) / (b[0] - a[0]); res.append(a + t * (b - a))
    return res

def radialdist_one(poly):
    n = len(poly); dist = 1e9; pos = False; neg = False; area = 0.0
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

def evaluate(T, hx, hy, hz, yaw, halfwidth, radius):
    c = math.cos(yaw); s = math.sin(yaw)
    dx = T[:, :, 0] - hx; dy = T[:, :, 1] - hy; dz = T[:, :, 2] - hz
    X = c * dx + s * dy; Y = -s * dx + c * dy
    slab = (X.min(1) <= halfwidth) & (X.max(1) >= -halfwidth)
    if not slab.any(): return 1e9, -1, 0, 0.0
    idxs = np.flatnonzero(slab)
    Xs, Ys, Zs = X[idxs], Y[idxs], dz[idxs]
    yl = np.maximum(0.0, np.maximum(Ys.min(1), -Ys.max(1)))
    zl = np.maximum(0.0, np.maximum(Zs.min(1), -Zs.max(1)))
    bounds = np.hypot(yl, zl) - radius
    best = 1e9; bi = -1; hits = 0; worst = 0.0
    for oi in np.argsort(bounds):
        if bounds[oi] > best and bounds[oi] >= 0.0: break
        poly = [np.array([Xs[oi, k], Ys[oi, k], Zs[oi, k]]) for k in range(3)]
        p1 = clip_plane_one(poly, -halfwidth, 1.0)
        if len(p1) < 3: continue
        p2 = clip_plane_one(p1, halfwidth, -1.0)
        if len(p2) < 3: continue
        d = radialdist_one(p2) - radius
        if d < best: best = d; bi = int(idxs[oi])
        if d < 0.0:
            hits += 1; worst = min(worst, d)
    return best, bi, hits, worst

CATS = {'panel','trim','bumper','light','intake','glass','louver','mirror','registration','wheelhouse','underbody','chassis','interior','engine'}
WHEELS = [(-0.8085,-1.3735,0.33755,0.275),(0.8085,-1.3735,0.33755,0.275),(-0.8025,1.3735,0.3395,0.285),(0.8025,1.3735,0.3395,0.285)]
res = []
for lod in ['near', 'far']:
    parts = json.loads((root / lod / 'parts.json').read_text())
    tri = []; names = []
    for o in parts:
        if o['group'] or o['category'] not in CATS or 'axle shaft' in o['name']: continue
        p = np.array(o['vertices']); f = np.array(o['faces']); t = p[f]
        tri.append(t); names.extend([o['name']] * len(t))
    T = np.concatenate(tri); names = np.array(names)
    rr = []
    for g, (hx, hy, R, W) in enumerate(WHEELS, 1):
        center = np.array([hx, hy, R]); lo = T.min(1); hi = T.max(1)
        mask = (np.maximum(np.maximum(lo - center, center - hi), 0) <= 0.60).all(1)
        U = T[mask]; N = names[mask]
        yaws = np.arange(-STEER_MAX, STEER_MAX + 0.01, 2.0) if g <= 2 else [0.0]
        lim_dn = 0.075 if g <= 2 else 0.070
        lim_up = 0.075 if g <= 2 else 0.070
        bumps = np.round(np.arange(-lim_dn, lim_up + 0.0001, 0.005), 4)
        if g <= 2:
            yaws = sorted(set([float(y) for y in yaws] + [-34.55, 34.55, -26.10, 26.10]))
        poses = 0; clip = 0; worst = 1e9; deepest = 0.0; first = None; parts_hit = Counter(); worstpose = None
        legacy_clip = 0; gpt_clip = 0
        for deg in yaws:
            for b in bumps:
                d, idx, hits, pen = evaluate(U, hx, hy, R + b, math.radians(deg), W / 2, R)
                poses += 1
                if d < worst:
                    worst = float(d); worstpose = {'yawDeg': float(deg), 'bumpM': float(b), 'part': str(N[idx]) if idx >= 0 else None}
                if hits:
                    clip += 1; deepest = min(deepest, pen)
                    parts_hit[str(N[idx])] += 1
                    if first is None or b < first: first = float(b)
                    if -0.105 - 1e-9 <= b <= 0.072 + 1e-9: legacy_clip += 1
                    if -0.04 - 1e-9 <= b <= 0.055 + 1e-9: gpt_clip += 1
        rec = {'group': g, 'poses': poses, 'clipPoses': clip, 'deepestPenetrationM': round(float(deepest), 5),
               'firstClipBumpM': first, 'minClearanceM': round(float(worst), 5), 'worstPose': worstpose,
               'clipParts': parts_hit.most_common(6), 'steerDeg': [float(yaws[0]), float(yaws[-1])], 'bumpM': [float(bumps[0]), float(bumps[-1])]}
        rr.append(rec)
        print('[FULL %s g%d] poses=%d clip=%d deepest=%.1fmm firstClip=%s minClear=%.1fmm parts=%s' % (
            lod, g, poses, clip, deepest * 1000, first, worst * 1000, parts_hit.most_common(4)), flush=True)
    res.append({'lod': lod, 'samples': rr})
out.write_text(json.dumps(res, indent=2))
