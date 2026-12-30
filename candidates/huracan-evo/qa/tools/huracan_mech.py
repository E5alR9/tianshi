#!/usr/bin/env python3
"""Huracan EVO mechanical-part interference QA (numpy, no Blender).
Triangle-triangle SAT test copied from arch-report/tools/caliper_body.py.

Checks, for near and far:
 A. caliper groups 5-8 vs body (group 0): compression 0..220 mm step 5; front steer 0, +/-outer, +/-inner Ackermann (rack 0.52).
    The caliper is fixed to the knuckle: rises with compression, steers with the front wheel, does not spin (coach.vert).
 B. caliper groups 5-8 vs rotating wheel parts of the same corner (groups 1-4, all roles): rest pose, spin-invariant
    (intersection count is independent of spin only if reported as static overlap; reported at modelled pose).
 C. wheel rotating parts (groups 1-4) vs body (group 0), exact triangle intersection at rest (static clipping incl. rim/rotor).
Usage: python3 tools/huracan_mech.py data/mech.json
"""
import json, sys, math
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from huracan_setup import *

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
    return True

def tri_pairs(A, B, want_ids=False):
    hits = []
    lo = B.min(1); hi = B.max(1)
    for i, a in enumerate(A):
        m = np.all(hi >= a.min(0) - 1e-9, 1) & np.all(lo <= a.max(0) + 1e-9, 1)
        for j in np.flatnonzero(m):
            if sat(a, B[j]):
                hits.append((i, int(j)))
    return hits

def tris_of(path):
    M = parse_bin(path)
    I = M['idx'].reshape(-1, 3); G = M['g'][I[:, 0]]; MM = M['m'][I[:, 0]]
    return M, I, G, MM

out = {}
for lod, f in (('near', 'car13-near.bin'), ('far', 'far13-far.bin')):
    key = 'huracan_' + lod
    C = CARS[key]
    M, I, G, MM = tris_of(QA / 'meshes' / f)
    body = M['p'][I[G == 0]]; bodyN = MM[G == 0]
    L = C['axle'][0] + C['axle'][1]
    res = {}
    for g in (1, 2, 3, 4):
        cyl = wheel_frame(C, g)
        CT = M['p'][I[G == g + 4]]
        WT = M['p'][I[G == g]]
        cen = body.mean(1)
        near = (np.hypot(cen[:, 1] - cyl['hy'], cen[:, 2] - cyl['hz']) < 0.75) & (np.abs(cen[:, 0] - cyl['hx']) < 0.6)
        T = body[near]; TN = bodyN[near]
        if g <= 2:
            inn = math.degrees(abs(ackermann(0.52, abs(cyl['hx']), L)))
            outr = math.degrees(abs(ackermann(0.52, -abs(cyl['hx']), L)))
            steers = [0, inn, -inn, outr, -outr]
        else:
            steers = [0]
        hits = []; poses = 0
        for sd in steers:
            yaw = math.radians(sd); c, s = math.cos(yaw), math.sin(yaw)
            for bb in np.arange(0, 0.2201, 0.005):
                P = CT.copy()
                dx = P[:, :, 0] - cyl['hx']; dy = P[:, :, 1] - cyl['hy']
                P[:, :, 0] = cyl['hx'] + c * dx + s * dy
                P[:, :, 1] = cyl['hy'] - s * dx + c * dy
                P[:, :, 2] = P[:, :, 2] + bb
                hp = tri_pairs(P, T)
                poses += 1
                if hp:
                    parts = sorted(set('m%d' % TN[j] for _, j in hp))
                    hits.append(dict(steerDeg=round(sd, 2), bumpMm=round(float(bb) * 1000), pairs=len(hp), bodyRoles=parts))
        # B: caliper vs rotating wheel parts at rest
        hb = tri_pairs(CT, WT)
        # C: wheel parts vs body at rest
        hc = tri_pairs(WT, T)
        wrole = MM[G == g]
        hc_roles = {}
        for i, j in hc:
            k = 'wheel_m%d_vs_body_m%d' % (wrole[i], TN[j]); hc_roles[k] = hc_roles.get(k, 0) + 1
        res[f'g{g}'] = dict(
            caliperTris=int(len(CT)), wheelTris=int(len(WT)),
            caliperVsBody=dict(poses=poses, hitPoses=len(hits), firstHitBumpMm=min((h['bumpMm'] for h in hits), default=None),
                               restHits=sum(h['pairs'] for h in hits if h['bumpMm'] == 0), hits=hits[:10]),
            caliperVsWheelRestPairs=len(hb),
            wheelVsBodyRestPairs=len(hc), wheelVsBodyRestByRole=hc_roles)
        print(lod, 'g', g, 'cal tris', len(CT), 'cal-body poses', poses, 'hit poses', len(hits), 'first', res[f'g{g}']['caliperVsBody']['firstHitBumpMm'],
              '| cal-wheel rest pairs', len(hb), '| wheel-body rest pairs', len(hc), hc_roles, flush=True)
    out[key] = res
Path(sys.argv[1]).write_text(json.dumps(out, indent=1))
