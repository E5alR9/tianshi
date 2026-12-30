#!/usr/bin/env python3
"""488 Pista: tyre vs body over droop (negative compression) -0.22..0 step 0.01, same steer grid as tyre_sweep_488.py.
Usage: /usr/bin/python3 droop_sweep_488.py <out.csv>"""
import sys, csv, math
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import setup_488 as S
rows = []
for key in ('pista_near', 'pista_far'):
    C = S.CARS[key]; L = C['axle'][0] + C['axle'][1]
    for g in (1, 2, 3, 4):
        cyl = S.wheel_frame(C, g)
        m = S.candidates(C['T'], cyl); T = C['T'][m]; N = C['N'][m]
        if g <= 2:
            inner = math.degrees(abs(S.ackermann(0.52, abs(cyl['hx']), L)))
            mags = S.steer_list(inner); steers = [0.0] + [s * d for s in mags[1:] for d in (1, -1)]
        else:
            steers = [0.0]
        for sd in steers:
            for b in [round(-i * 0.01, 3) for i in range(22, -1, -1)]:
                d, p, cen = S.clearance(T, N, cyl['hx'], cyl['hy'], cyl['hz'] + b, math.radians(sd), cyl['halfw'], cyl['R'])
                rows.append(dict(lod=key.split('_')[1], wheel=f'g{g}', steerDeg=round(sd, 2), compressionMm=round(b * 1000), clearanceMm=round(d * 1000, 2),
                                 collision=int(d < 0), part=(p or '').split('|')[0]))
with open(sys.argv[1], 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
for lod in ('near', 'far'):
    for g in ('g1', 'g2', 'g3', 'g4'):
        sel = [r for r in rows if r['lod'] == lod and r['wheel'] == g]
        hits = [r for r in sel if r['collision']]
        wmin = min(sel, key=lambda r: r['clearanceMm'])
        print(lod, g, 'droop poses', len(sel), 'collisions', len(hits), 'min', wmin['clearanceMm'], 'at', wmin['steerDeg'], wmin['compressionMm'],
              'hit droop range', (min(r['compressionMm'] for r in hits), max(r['compressionMm'] for r in hits)) if hits else None, flush=True)
