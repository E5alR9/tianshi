#!/usr/bin/env python3
"""Caliper/knuckle (groups 5-8) vs body: exact triangle-triangle intersection count.
The caliper group is fixed to the knuckle: it rises with the wheel under compression and steers with
the front wheel about the vertical axis through the hub, but does not spin (coach.vert).
Poses: compression 0..220 mm step 10; front steer 0, +/-inner Ackermann, +/-outer Ackermann.
Usage: python3 caliper_body.py <out.json>
"""
import json, sys, math
from pathlib import Path
import numpy as np
src = (Path(__file__).resolve().parent / 'arch_sweep.py').read_text().split("if __name__")[0]
exec(src)
setup()

def load_cal_tris_m2(parts_path):
    parts = json.loads(Path(parts_path).read_text())
    out = {}
    for g in (5, 6, 7, 8):
        ts = []
        for o in parts:
            if o['group'] == g:
                p = np.array(o['vertices']); f = np.array(o['faces']); ts.append(p[f])
        out[g] = np.concatenate(ts)
    return out

def load_cal_tris_bin(path):
    M = parse_bin(path)
    I = M['idx'].reshape(-1, 3); G = M['g'][I[:, 0]]
    return {g: M['p'][I[G == g]] for g in (5, 6, 7, 8)}

def tri_tri_intersect(A, B):
    """Boolean mask over pairs (len(A),) x ... vectorised separating axis test. A,B: (n,3,3),(m,3,3). Returns count of intersecting pairs."""
    count = 0
    for a in A:
        # bbox reject
        lo = B.min(1); hi = B.max(1)
        m = np.all(hi >= a.min(0) - 1e-9, 1) & np.all(lo <= a.max(0) + 1e-9, 1)
        if not m.any():
            continue
        for b in B[m]:
            if sat(a, b):
                count += 1
    return count

def sat(a, b):
    ea = [a[1] - a[0], a[2] - a[1], a[0] - a[2]]
    eb = [b[1] - b[0], b[2] - b[1], b[0] - b[2]]
    na = np.cross(ea[0], ea[1]); nb = np.cross(eb[0], eb[1])
    axes = [na, nb] + [np.cross(x, y) for x in ea for y in eb]
    for ax in axes:
        if np.dot(ax, ax) < 1e-18:
            continue
        pa = a @ ax; pb = b @ ax
        if pa.max() < pb.min() - 1e-12 or pb.max() < pa.min() - 1e-12:
            return False
    # coplanar case: if both normals parallel and separated, handled by axes; coplanar overlap counted as intersection
    return True

KEYS = {
 'm2_faithful_near': ('m2', ROOT / 'faithful/near/parts.json'),
 'm2_faithful_far': ('m2', ROOT / 'faithful/far/parts.json'),
 'orbit_orig_near': ('bin', TS / 'orbit-z/original/car9.bin'),
 'orbit_v9_near': ('bin', TS / 'orbit-z/v9/car9_v9_near.bin'),
}
out = {}
for key, (kind, path) in KEYS.items():
    C = CARS[key]
    CAL = load_cal_tris_m2(path) if kind == 'm2' else load_cal_tris_bin(path)
    L = C['axle'][0] + C['axle'][1]
    res = {}
    for g in (1, 2, 3, 4):
        cyl = wheel_frame(C, g)
        CT = CAL[g + 4]
        m = candidates(C['T'], cyl)
        T = C['T'][m]; N = C['N'][m]
        # restrict body to triangles within 0.45 m of hub
        cen = T.mean(1)
        T = T[np.hypot(cen[:, 1] - cyl['hy'], cen[:, 2] - cyl['hz']) < 0.6]
        if g <= 2:
            inn = math.degrees(abs(ackermann(0.52, abs(cyl['hx']), L)))
            outr = math.degrees(abs(ackermann(0.52, -abs(cyl['hx']), L)))
            steers = [0, inn, -inn, outr, -outr]
        else:
            steers = [0]
        hits = []
        poses = 0
        for sd in steers:
            yaw = math.radians(sd)
            c, s = math.cos(yaw), math.sin(yaw)
            for b in np.arange(0, 0.2201, 0.01):
                P = CT.copy()
                dx = P[:, :, 0] - cyl['hx']; dy = P[:, :, 1] - cyl['hy']
                P[:, :, 0] = cyl['hx'] + c * dx + s * dy
                P[:, :, 1] = cyl['hy'] - s * dx + c * dy
                P[:, :, 2] = P[:, :, 2] + b
                n = tri_tri_intersect(P, T)
                poses += 1
                if n:
                    hits.append(dict(steerDeg=round(sd, 2), bumpMm=round(float(b) * 1000), pairs=n))
        first = min((h['bumpMm'] for h in hits), default=None)
        res[f'g{g}'] = dict(caliperTris=int(len(CT)), poses=poses, hitPoses=len(hits), firstHitBumpMm=first, hits=hits[:12])
        print(key, 'g', g, 'caliper tris', len(CT), 'poses', poses, 'hit poses', len(hits), 'first hit bump', first, flush=True)
    out[key] = res
Path(sys.argv[1]).write_text(json.dumps(out, indent=1))
