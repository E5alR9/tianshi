#!/usr/bin/env python3
"""488 Pista ACCEPTANCE item 3: tyre cylinder vs group-0 body, explicit pose grid.
Poses: compression 0..0.22 m step 0.01 (relative to body; wheel rises by compression);
front wheels steer 0, +/-5, +/-10, ... up to the inner-wheel Ackermann angle of rack 0.52 rad
(coach.vert Ackermann formula), rear wheels steer 0.
Tyre = solid cylinder from the role-10 tread of each wheel group (arch_sweep.clearance).
Body = all group-0 triangles (setup_488) or group 0 without role 12 (setup_488_body).
Usage: /usr/bin/python3 tyre_sweep_488.py <setup_module> <out_prefix>
Writes <out_prefix>.csv (one row per pose) and <out_prefix>.json (per-wheel summary).
"""
import sys, json, csv, math, importlib
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
S = importlib.import_module(sys.argv[1]); prefix = sys.argv[2]
TRAVEL = 0.22
bumps = [round(i * 0.01, 3) for i in range(int(round(TRAVEL / 0.01)) + 1)]
rows = []; summary = {}
for key in ('pista_near', 'pista_far'):
    C = S.CARS[key]; L = C['axle'][0] + C['axle'][1]
    for g in (1, 2, 3, 4):
        cyl = S.wheel_frame(C, g)
        m = S.candidates(C['T'], cyl); T = C['T'][m]; N = C['N'][m]
        if g <= 2:
            inner = math.degrees(abs(S.ackermann(0.52, abs(cyl['hx']), L)))
            outer = math.degrees(abs(S.ackermann(0.52, -abs(cyl['hx']), L)))
            mags = S.steer_list(inner)
            steers = [0.0] + [s * d for s in mags[1:] for d in (1, -1)]
        else:
            inner = outer = 0.0; steers = [0.0]
        wrows = []
        for sd in steers:
            yaw = math.radians(sd)
            for b in bumps:
                d, p, cen = S.clearance(T, N, cyl['hx'], cyl['hy'], cyl['hz'] + b, yaw, cyl['halfw'], cyl['R'])
                ang = None if cen is None else round(math.degrees(math.atan2(cen[2] - (cyl['hz'] + b), cen[1] - cyl['hy'])), 1)
                r = dict(lod=key.split('_')[1], wheel=f'g{g}', corner={1: 'FL(+X)', 2: 'FR(-X)', 3: 'RL(+X)', 4: 'RR(-X)'}[g],
                         steerDeg=round(sd, 2), compressionMm=round(b * 1000), clearanceMm=round(d * 1000, 2),
                         collision=int(d < 0), part=(p or '').split('|')[0], partAngleDeg=ang,
                         partX=None if cen is None else round(float(cen[0]), 3), partY=None if cen is None else round(float(cen[1]), 3),
                         partZ=None if cen is None else round(float(cen[2]), 3))
                rows.append(r); wrows.append(r)
        hits = [r for r in wrows if r['collision']]
        rest = [r for r in wrows if r['compressionMm'] == 0]
        worst = min(wrows, key=lambda r: r['clearanceMm'])
        summary[f'{key}_g{g}'] = dict(poses=len(wrows), collisionPoses=len(hits), restCollisionPoses=sum(r['collision'] for r in rest),
            restClearStraightMm=[r['clearanceMm'] for r in rest if r['steerDeg'] == 0][0],
            minRestClearMm=min(r['clearanceMm'] for r in rest), minClearMm=worst['clearanceMm'],
            worst=dict((k, worst[k]) for k in ('steerDeg', 'compressionMm', 'part', 'partAngleDeg', 'partX', 'partY', 'partZ')),
            firstCollisionCompressionStraightMm=min([r['compressionMm'] for r in wrows if r['collision'] and r['steerDeg'] == 0], default=None),
            innerAckermannDeg=round(inner, 2), outerAckermannDeg=round(outer, 2),
            tyreRadiusMm=round(cyl['R'] * 1000, 1), tyreWidthMm=round(2 * cyl['halfw'] * 1000, 1))
        print(key, 'g', g, summary[f'{key}_g{g}'], flush=True)
with open(prefix + '.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
Path(prefix + '.json').write_text(json.dumps(summary, indent=1))
