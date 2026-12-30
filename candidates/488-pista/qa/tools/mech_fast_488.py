#!/usr/bin/env python3
"""488 Pista ACCEPTANCE item 4 (vectorised re-implementation of huracan_mech_sweep.py, same SAT test).
Rotating wheel parts (groups 1-4) vs fixed parts: caliper/knuckle groups 5-8 of the same corner and group-0 body.
Poses: compression -0.22..+0.22 m step 0.01 (generic +/-220 mm range); front wheels steer 0, +/-5..+/-inner Ackermann (rack 0.52 rad).
Reports separately for the generic range and for an engineering-estimate realistic range.
Usage: /usr/bin/python3 mech_fast_488.py <out_prefix>"""
import sys, json, csv, math, time
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from setup_488 import *

def hits_count(A, B, chunk=256):
    """number of intersecting triangle pairs (A, B) by SAT; broadphase via sorted x-intervals."""
    if len(A) == 0 or len(B) == 0: return 0, []
    loB = B.min(1); hiB = B.max(1)
    order = np.argsort(loB[:, 0]); loBs = loB[order, 0]
    total = 0; pairs = []
    for s in range(0, len(A), chunk):
        a = A[s:s + chunk]
        la = a.min(1); ha = a.max(1)
        # candidate B whose x-interval can overlap each a: loB.x <= ha.x and hiB.x >= la.x
        hi_idx = np.searchsorted(loBs, ha[:, 0], side='right')
        ia_l = []; ib_l = []
        for k in range(len(a)):
            cand = order[:hi_idx[k]]
            cand = cand[hiB[cand, 0] >= la[k, 0]]
            cand = cand[(hiB[cand, 1] >= la[k, 1]) & (loB[cand, 1] <= ha[k, 1]) & (hiB[cand, 2] >= la[k, 2]) & (loB[cand, 2] <= ha[k, 2])]
            if len(cand):
                ia_l.append(np.full(len(cand), k)); ib_l.append(cand)
        if not ia_l: continue
        ia = np.concatenate(ia_l); ib = np.concatenate(ib_l)
        ta = a[ia]; tb = B[ib]
        ea = [ta[:, 1] - ta[:, 0], ta[:, 2] - ta[:, 1], ta[:, 0] - ta[:, 2]]
        eb = [tb[:, 1] - tb[:, 0], tb[:, 2] - tb[:, 1], tb[:, 0] - tb[:, 2]]
        na = np.cross(ea[0], ea[1]); nb = np.cross(eb[0], eb[1])
        sep = np.zeros(len(ia), bool)
        for ax in [na, nb] + [np.cross(x, y) for x in ea for y in eb]:
            ok = (ax * ax).sum(1) >= 1e-18
            pa = np.einsum('ijk,ik->ij', ta, ax); pb = np.einsum('ijk,ik->ij', tb, ax)
            sep |= ok & ((pa.max(1) < pb.min(1) - 1e-12) | (pb.max(1) < pa.min(1) - 1e-12))
        hit = ~sep
        total += int(hit.sum())
        pairs += [(int(s + ia[k]), int(ib[k])) for k in np.flatnonzero(hit)]
    return total, pairs

def tris_of(path):
    M = parse_bin(path)
    I = M['idx'].reshape(-1, 3); G = M['g'][I[:, 0]]; MM = M['m'][I[:, 0]]
    return M, I, G, MM

REAL = 0.05  # engineering estimate: realistic bump/droop about +/-50 mm (see REPORT.md)
bumps = [round(i * 0.01, 2) for i in range(-22, 23)]
rows = []; summary = {}
for lod, f in MESH.items():
    C = CARS['pista_' + lod]
    M, I, G, MM = tris_of(f)
    L = C['axle'][0] + C['axle'][1]
    for g in (1, 2, 3, 4):
        t0 = time.time()
        cyl = wheel_frame(C, g)
        wsel = G == g
        WT = M['p'][I[wsel]]; WR = MM[wsel]
        CT = M['p'][I[G == g + 4]]
        body = M['p'][I[G == 0]]; BR = MM[G == 0]
        cen = body.mean(1)
        near = (np.hypot(cen[:, 1] - cyl['hy'], cen[:, 2] - cyl['hz']) < 0.8) & (np.abs(cen[:, 0] - cyl['hx']) < 0.7)
        T = body[near]; TN = BR[near]
        if g <= 2:
            inner = math.degrees(abs(ackermann(0.52, abs(cyl['hx']), L)))
            mags = steer_list(inner); steers = [0.0] + [s * d for s in mags[1:] for d in (1, -1)]
        else:
            steers = [0.0]
        for sd in steers:
            yaw = math.radians(sd); c, s_ = math.cos(yaw), math.sin(yaw)
            def place(A, bb):
                P = A.copy()
                dx = P[:, :, 0] - cyl['hx']; dy = P[:, :, 1] - cyl['hy']
                P[:, :, 0] = cyl['hx'] + c * dx + s_ * dy
                P[:, :, 1] = cyl['hy'] - s_ * dx + c * dy
                P[:, :, 2] += bb
                return P
            Cp = None
            for bb in bumps:
                Wp = place(WT, bb)
                rigid = WR != 10
                nb_, pb = hits_count(Wp[rigid], T)
                nc, pc = hits_count(Wp, place(CT, bb))
                nt, pt = hits_count(Wp[~rigid], T)
                kinds = {}
                rr = WR[rigid]
                for i, j in pb:
                    k = f'rigid_m{rr[i]}_vs_body_m{TN[j]}'; kinds[k] = kinds.get(k, 0) + 1
                for i, j in pc:
                    k = f'wheel_m{WR[i]}_vs_caliper'; kinds[k] = kinds.get(k, 0) + 1
                rows.append(dict(lod=lod, wheel=f'g{g}', steerDeg=round(sd, 2), compressionMm=round(bb * 1000), rigidVsBodyPairs=nb_,
                                 wheelVsCaliperPairs=nc, tyreVsBodyPairs=nt, kinds=json.dumps(kinds, ensure_ascii=False)))
        print(lod, 'g', g, 'done', round(time.time() - t0, 1), 's', flush=True)
with open(sys.argv[1] + '.csv', 'w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
for lod in ('near', 'far'):
    for g in ('g1', 'g2', 'g3', 'g4'):
        sel = [r for r in rows if r['lod'] == lod and r['wheel'] == g]
        out = {}
        for label, lim in (('generic220', 220), ('estimate50', 50)):
            sub = [r for r in sel if abs(r['compressionMm']) <= lim]
            kk = {}
            for r in sub:
                for k, v in json.loads(r['kinds']).items(): kk[k] = max(kk.get(k, 0), v)
            out[label] = dict(poses=len(sub), rigidVsBodyHitPoses=sum(r['rigidVsBodyPairs'] > 0 for r in sub),
                              wheelVsCaliperHitPoses=sum(r['wheelVsCaliperPairs'] > 0 for r in sub),
                              tyreVsBodyHitPoses=sum(r['tyreVsBodyPairs'] > 0 for r in sub), maxPairsByKind=kk)
        rest = [r for r in sel if r['compressionMm'] == 0 and r['steerDeg'] == 0][0]
        out['restStraight'] = {k: rest[k] for k in ('rigidVsBodyPairs', 'wheelVsCaliperPairs', 'tyreVsBodyPairs', 'kinds')}
        summary[f'{lod}_{g}'] = out
        print(lod, g, json.dumps(out, ensure_ascii=False), flush=True)
Path(sys.argv[1] + '.json').write_text(json.dumps(summary, indent=1, ensure_ascii=False))
