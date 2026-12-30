#!/usr/bin/env python3
"""Huracan EVO: separate static end-wall interference (present at rest) from arch-zone compression capacity.
Adapted from arch-report/tools/orbit_split.py (copied verbatim beside this file); only the car list changed.
Also records the deepest rest penetration per wheel over ALL body triangles and its location.
Usage: python3 tools/huracan_split.py data/split.json
"""
import json, sys, math
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from huracan_setup import *
out = {}
for key in ['huracan_near', 'huracan_far']:
    C = CARS[key]
    L = C['axle'][0] + C['axle'][1]
    res = {}
    for g in (1, 2, 3, 4):
        cyl = wheel_frame(C, g)
        m = candidates(C['T'], cyl)
        T = C['T'][m]; N = C['N'][m]
        cen = T.mean(1)
        ang = np.degrees(np.arctan2(cen[:, 2] - cyl['hz'], cen[:, 1] - cyl['hy']))
        end = (np.abs(np.abs(ang) - 180) <= 40) if g <= 2 else (np.abs(ang) <= 40)
        Ta, Na = T[~end], N[~end]
        Te, Ne = T[end], N[end]
        de, pe, ce = clearance(Te, Ne, cyl['hx'], cyl['hy'], cyl['hz'], 0, cyl['halfw'], cyl['R'])
        da, pa, ca = clearance(T, N, cyl['hx'], cyl['hy'], cyl['hz'], 0, cyl['halfw'], cyl['R'])
        inner = math.degrees(abs(ackermann(0.52, abs(cyl['hx']), L)))
        steers = steer_list(inner) if g <= 2 else [0.0]
        rows = []
        for sd in steers:
            for direction in ((1, -1) if g <= 2 and sd > 0 else (1,)):
                yaw = math.radians(sd * direction)
                def cf(b, yaw=yaw):
                    d, p, c = clearance(Ta, Na, cyl['hx'], cyl['hy'], cyl['hz'] + b, yaw, cyl['halfw'], cyl['R'])
                    return d, p
                val, lim, limb, rest = max_free_compression(cf)
                d0, p0, c0 = clearance(Ta, Na, cyl['hx'], cyl['hy'], cyl['hz'] + (limb if limb is not None else 0), yaw, cyl['halfw'], cyl['R'])
                loc = None
                if c0 is not None:
                    a0 = math.degrees(math.atan2(c0[2] - (cyl['hz'] + (limb or 0)), c0[1] - cyl['hy']))
                    loc = dict(part=p0, angleDeg=round(a0, 1), x=round(float(c0[0]), 3), y=round(float(c0[1]), 3), z=round(float(c0[2]), 3))
                rows.append(dict(steerDeg=sd, yawSign=direction, archMaxCompressionMm=None if val is None else round(val * 1000, 1),
                                 archRestClearMm=round(rest * 1000, 2), limiting=loc))
        res[f'g{g}'] = dict(endZoneRestClearMm=round(de * 1000, 2), endZonePart=pe,
                            endZonePoint=None if ce is None else [round(float(x), 3) for x in ce],
                            allRestClearMm=round(da * 1000, 2), allRestPart=pa,
                            allRestPoint=None if ca is None else [round(float(x), 3) for x in ca], rows=rows)
        print(key, 'g', g, 'end rest', round(de * 1000, 1), pe, 'all rest', round(da * 1000, 1), pa,
              [(r['steerDeg'], r['yawSign'], r['archMaxCompressionMm'], r['archRestClearMm'], r['limiting']['part'] if r['limiting'] else None) for r in rows], flush=True)
    out[key] = res
Path(sys.argv[1]).write_text(json.dumps(out, indent=1))
