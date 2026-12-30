#!/usr/bin/env python3
"""488 Pista: which rotating-wheel roles overlap the fixed caliper groups 5-8 at rest (near/far).
Usage: /usr/bin/python3 caliper_overlap_488.py <out.json>"""
import sys, json
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from setup_488 import *
src = (HERE / 'mech_488.py').read_text()
exec(src[src.index('def sat'):src.index('out = {}')])
out = {}
for lod, f in MESH.items():
    M, I, G, MM = tris_of(f)
    res = {}
    for g in (1, 2, 3, 4):
        CT = M['p'][I[G == g + 4]]
        wsel = G == g; WT = M['p'][I[wsel]]; WR = MM[wsel]
        hp = tri_pairs(CT, WT)
        kinds = {}
        for i, j in hp:
            k = f'caliper_vs_wheel_role{WR[j]}'; kinds[k] = kinds.get(k, 0) + 1
        # caliper radial position
        cyl = wheel_frame(CARS['pista_' + lod], g)
        P = CT.reshape(-1, 3)
        rr = np.hypot(P[:, 1] - cyl['hy'], P[:, 2] - cyl['hz'])
        res[f'g{g}'] = dict(pairs=len(hp), byWheelRole=kinds, caliperRadiusMm=[round(float(rr.min()) * 1000, 1), round(float(rr.max()) * 1000, 1)],
                            caliperX=[round(float(P[:, 0].min()), 4), round(float(P[:, 0].max()), 4)],
                            wheelOuterX=round(float(M['p'][M['g'] == g][:, 0].min() if cyl['hx'] < 0 else M['p'][M['g'] == g][:, 0].max()), 4))
        print(lod, 'g', g, res[f'g{g}'], flush=True)
    out[lod] = res
Path(sys.argv[1]).write_text(json.dumps(out, indent=1))
