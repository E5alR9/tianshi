#!/usr/bin/env python3
"""Sample near exterior surface (no mirrors) for the v5 collision decomposition.
Usage: blender -b --python sample_surface.py -- <parts_root> <samples.npy>
"""
import json, sys
from pathlib import Path
import numpy as np
args = sys.argv[sys.argv.index('--') + 1:]
root = Path(args[0]); dst = Path(args[1])
SKIP = {'interior', 'suspension', 'engine', 'chassis', 'wheel', 'hub', 'rotor', 'caliper', 'knuckle', 'mirror'}
parts = json.loads((root / 'near' / 'parts.json').read_text())
tris = []
for o in parts:
    if o['group'] != 0 or o['category'] in SKIP or 'mirror' in o['name'].lower():
        continue
    V = o['vertices']
    for f in o['faces']:
        for k in range(1, len(f) - 1):
            tris.append((V[f[0]], V[f[k]], V[f[k + 1]]))
tris = np.array(tris, float)
step = 0.03
pts = [tris.reshape(-1, 3)]
a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
la = np.linalg.norm(b - a, axis=1); lb = np.linalg.norm(c - b, axis=1); lc = np.linalg.norm(a - c, axis=1)
n = np.maximum(1, np.ceil(np.maximum(la, np.maximum(lb, lc)) / step)).astype(int)
for i in range(len(tris)):
    m = int(n[i])
    if m <= 1:
        continue
    for u in range(m + 1):
        for v in range(m + 1 - u):
            s = u / m; t = v / m
            pts.append((a[i] + (b[i] - a[i]) * s + (c[i] - a[i]) * t)[None])
P = np.vstack(pts)
dst.parent.mkdir(parents=True, exist_ok=True)
np.save(dst, P)
print('samples', len(P), 'tris', len(tris))
