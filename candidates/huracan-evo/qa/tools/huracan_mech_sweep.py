#!/usr/bin/env python3
"""Huracan EVO item 4: rotating wheel parts (groups 1-4) vs fixed parts, over compression and steering.
Fixed parts = caliper/knuckle groups 5-8 of the same corner + every group-0 triangle (body, liner, underbody, interior...).
Rotating parts are classified by role: m10 tyre, m5 inner sidewall ring, others = rim/rotor/hub (m3,m4,m6,m7,m12,m16).
Poses: compression 0..220 mm step 10 (relative to body); front wheels also steer 0, +/-outer, +/-inner Ackermann.
The wheel spin is irrelevant for the tyre (axisymmetric assumption is NOT used: exact mesh triangles are tested at the modelled spin angle).
Triangle SAT copied from arch-report/tools/caliper_body.py.
Usage: python3 tools/huracan_mech_sweep.py data/mech_sweep.json
"""
import json, sys, math
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from huracan_setup import *
src = (HERE / 'huracan_mech.py').read_text()
exec(src[src.index('def sat'):src.index('out = {}')])

out = {}
for lod, f in (('near', 'car13-near.bin'), ('far', 'far13-far.bin')):
    C = CARS['huracan_' + lod]
    M, I, G, MM = tris_of(QA / 'meshes' / f)
    L = C['axle'][0] + C['axle'][1]
    res = {}
    for g in (1, 2, 3, 4):
        cyl = wheel_frame(C, g)
        wsel = G == g
        WT = M['p'][I[wsel]]; WR = MM[wsel]
        CT = M['p'][I[G == g + 4]]
        body = M['p'][I[G == 0]]; BR = MM[G == 0]
        cen = body.mean(1)
        near = (np.hypot(cen[:, 1] - cyl['hy'], cen[:, 2] - cyl['hz']) < 0.8) & (np.abs(cen[:, 0] - cyl['hx']) < 0.7)
        T = body[near]; TN = BR[near]
        if g <= 2:
            inn = math.degrees(abs(ackermann(0.52, abs(cyl['hx']), L)))
            outr = math.degrees(abs(ackermann(0.52, -abs(cyl['hx']), L)))
            steers = [0, inn, -inn, outr, -outr]
        else:
            steers = [0]
        rows = []; poses = 0
        for sd in steers:
            yaw = math.radians(sd); c, s = math.cos(yaw), math.sin(yaw)
            def place(A, bb):
                P = A.copy()
                dx = P[:, :, 0] - cyl['hx']; dy = P[:, :, 1] - cyl['hy']
                P[:, :, 0] = cyl['hx'] + c * dx + s * dy
                P[:, :, 1] = cyl['hy'] - s * dx + c * dy
                P[:, :, 2] += bb
                return P
            for bb in np.arange(0, 0.2201, 0.01):
                poses += 1
                Wp = place(WT, bb)
                # rotating non-tyre parts vs body
                rigid = WR != 10
                hb = tri_pairs(Wp[rigid], T)
                rr = WR[rigid]
                # rotating parts vs caliper (caliper moves/steers with the knuckle exactly like the wheel, no spin)
                Cp = place(CT, bb)
                hc = tri_pairs(Wp, Cp)
                if hb or hc:
                    kinds = {}
                    for i, j in hb:
                        k = 'wheel_m%d_vs_body_m%d' % (rr[i], TN[j]); kinds[k] = kinds.get(k, 0) + 1
                    for i, j in hc:
                        k = 'wheel_m%d_vs_caliper' % WR[i]; kinds[k] = kinds.get(k, 0) + 1
                    rows.append(dict(steerDeg=round(sd, 2), bumpMm=round(float(bb) * 1000), rigidVsBodyPairs=len(hb), wheelVsCaliperPairs=len(hc), kinds=kinds))
        rest = [r for r in rows if r['bumpMm'] == 0]
        res[f'g{g}'] = dict(poses=poses, hitPoses=len(rows), restHits=rest, rows=rows)
        kinds_all = {}
        for r in rows:
            for k, v in r['kinds'].items(): kinds_all[k] = max(kinds_all.get(k, 0), v)
        print(lod, 'g', g, 'poses', poses, 'hit poses', len(rows), 'rest rows', rest[:1], 'max pairs by kind', kinds_all, flush=True)
    out['huracan_' + lod] = res
Path(sys.argv[1]).write_text(json.dumps(out, indent=1))
