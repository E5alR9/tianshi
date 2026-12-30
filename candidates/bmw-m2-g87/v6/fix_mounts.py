#!/usr/bin/env python3
"""Pull the inner end of each knuckle upper/lower mount out of the hub spindle.
The mount is a cylinder whose inner cap centre sits on the hub axis, inside the
rotating spindle. Move that inner cap outward along the mount axis until every
inner-end vertex is at least CLEAR from the spindle axis.
Usage: python3 fix_mounts.py <root>
"""
import json, sys, math
from pathlib import Path
root = Path(sys.argv[1])
CLEAR = 0.040

def cen(vs):
    return [sum(v[k] for v in vs) / len(vs) for k in range(3)]

def fix(o, hub):
    V = o['vertices']
    from collections import Counter
    cnt = Counter(i for f in o['faces'] for i in f)
    centres = [i for i, c in cnt.items() if c >= 6]
    if len(centres) == 2:
        cs = [V[i] for i in centres]
    else:
        # cluster by z relative to hub
        pass
    # inner centre = closer to hub axis (y,z)
    def rad(p):
        return math.hypot(p[1] - hub[1], p[2] - hub[2])
    if len(centres) == 2:
        inner_c, outer_c = sorted(cs, key=rad)
    else:
        # far: cap centres are average of end rings. Use vertex closest to axis as inner centre.
        inner_c = min(V, key=rad)
        outer_c = max(V, key=rad)
        # if inner_c is not a centre, estimate centre as mean of nearest ring? use it if near axis
    axis = [outer_c[k] - inner_c[k] for k in range(3)]
    L2 = sum(a * a for a in axis)
    def proj(v):
        return sum((v[k] - inner_c[k]) * axis[k] for k in range(3)) / L2
    inner = [v for v in V if proj(v) < 0.15]
    # move inner vertices along axis by t until min radial distance >= CLEAR
    def minrad(t):
        m = 1e9
        for v in inner:
            p = [v[k] + t * axis[k] for k in range(3)]
            m = min(m, rad(p))
        return m
    if minrad(0) >= CLEAR:
        return False
    t = 0.0
    while minrad(t) < CLEAR and t < 0.9:
        t += 0.005
    for v in inner:
        for k in range(3):
            v[k] = v[k] + t * axis[k]
    return True

for lod in ('near', 'far'):
    p = root / lod / 'parts.json'
    parts = json.loads(p.read_text())
    n = 0
    for o in parts:
        if 'knuckle' in o['name'] and 'mount' in o['name']:
            xs = [v[0] for v in o['vertices']]
            # hub from name side
            hub = [0, 0, 0]
            # infer hub y,z from mount? use known
            ys = [v[1] for v in o['vertices']]
            hub = [0, -1.3735 if sum(ys) < 0 else 1.3735, 0.33755 if sum(ys) < 0 else 0.3395]
            if fix(o, hub):
                n += 1
    p.write_text(json.dumps(parts, separators=(',', ':')))
    print(lod, 'mounts trimmed', n)
