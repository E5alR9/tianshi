#!/usr/bin/env python3
"""488 Pista appearance/proportion measurements (overhangs, ride-height proxies) -> data/proportions.csv. Read-only."""
import csv, sys
sys.path.insert(0, '.')
from arch_sweep import parse_bin
import numpy as np
rows = []
for lod, p in (('near', 'meshes/car17-near.bin'), ('far', 'meshes/far17-far.bin')):
    M = parse_bin(p); P = M['p']; B = P[M['g'] == 0]
    tv = P[np.isin(M['g'], [1, 2, 3, 4]) & (M['m'] == 10)]
    ground = float(tv[:, 2].min())
    axf, axr = float(M['ax'][0]), float(M['ax'][1])
    mid = (B[:, 1] > -0.8) & (B[:, 1] < 0.8) & (np.abs(B[:, 0]) > 0.75)
    nose = B[B[:, 1] < -2.1]
    rows.append(dict(lod=lod,
        lengthMm=round(float(P[:, 1].max() - P[:, 1].min()) * 1000, 1),
        frontOverhangMm=round(float(-axf - P[:, 1].min()) * 1000, 1),
        rearOverhangMm=round(float(P[:, 1].max() - axr) * 1000, 1),
        overhangSumMm=round(float(P[:, 1].max() - P[:, 1].min()) * 1000 - (axf + axr) * 1000, 1),
        groundRefTyreBottomZMm=round(ground * 1000, 1),
        sillLowestAboveGroundMm=round(float(B[mid][:, 2].min() - ground) * 1000, 1),
        noseLowestAboveGroundMm=round(float(nose[:, 2].min() - ground) * 1000, 1),
        bodyLowestAboveGroundMm=round(float(B[:, 2].min() - ground) * 1000, 1),
        roofTopAboveGroundMm=round(float(P[:, 2].max() - ground) * 1000, 1),
        axleCentreHeightMm=round(float(M['ax'][2]) * 1000, 1)))
with open('data/proportions.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
for r in rows: print(r)
print('official overhang sum = 4605 - 2650 =', 4605 - 2650, 'mm (split front/rear not published)')
