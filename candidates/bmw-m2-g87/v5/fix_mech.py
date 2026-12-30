#!/usr/bin/env python3
"""v4 mechanical clearance fixes on parts.json.
1. Rear bench cushion/back narrowed so the rear knuckle upper mounts clear them.
2. Stationary control arms and struts/dampers shortened at the outboard end so they
   stop inboard of the knuckle mounts across the test travel.
Usage: python3 fix_mech.py <root>
"""
import json, sys
from pathlib import Path
root = Path(sys.argv[1])
SEAT_HALF = 0.575
LINK_OUTER = 0.608

def narrow_seat(o):
    # scale in X instead of clamping, so rounded side faces do not collapse
    mx = max(abs(v[0]) for v in o['vertices'])
    if mx <= SEAT_HALF:
        return
    k = SEAT_HALF / mx
    for v in o['vertices']:
        v[0] *= k

def cen(vs):
    return [sum(v[k] for v in vs) / len(vs) for k in range(3)]

def shorten(o):
    V = o['vertices']
    s = 1 if sum(v[0] for v in V) > 0 else -1
    # end caps are the two vertices closest to the part centre along the axis: centres of caps
    # identify cap centres as vertices that are inside the convex ring: use unique x extremes of centres
    # Simpler: cap centre vertices are those with no neighbours? Use faces: a cap centre is a vertex shared by many triangles.
    from collections import Counter
    cnt = Counter(i for f in o['faces'] for i in f)
    centres = [i for i, c in cnt.items() if c >= 6]
    if len(centres) != 2:
        # far LOD cylinders have no cap-centre vertex: cap centres are the two
        # vertices whose distance to the centroid is smallest along... use the
        # vertex nearest the mean of each end cluster.
        sx = [s * v[0] for v in V]
        lo_i = min(range(len(V)), key=lambda i: sx[i]); hi_i = max(range(len(V)), key=lambda i: sx[i])
        # end cluster = vertices close in axis projection to extreme; approximate by |x|
        inner_vs = [v for v in V if s * v[0] < min(sx) + 0.02]
        outer_vs = [v for v in V if s * v[0] > max(sx) - 0.02]
        ci = cen(inner_vs); co = cen(outer_vs)
        centres = None
    if centres is not None:
        a, b = (V[i] for i in centres)
        inner_i, outer_i = (centres[0], centres[1]) if s * a[0] < s * b[0] else (centres[1], centres[0])
        ci = V[inner_i]; co = V[outer_i]
    axis = [co[k] - ci[k] for k in range(3)]
    L2 = sum(x * x for x in axis)
    def proj(v):
        return sum((v[k] - ci[k]) * axis[k] for k in range(3)) / L2
    outer = [v for v in V if proj(v) > 0.85]
    xmax = max(s * v[0] for v in outer)
    if xmax <= LINK_OUTER:
        return False
    ov = max(outer, key=lambda v: s * v[0])
    dx = ci[0] - co[0]
    t = (s * LINK_OUTER - ov[0]) / dx
    for v in outer:
        for k in range(3):
            v[k] = v[k] + t * (ci[k] - co[k])
    return True

for lod in ('near', 'far'):
    p = root / lod / 'parts.json'
    parts = json.loads(p.read_text())
    nseat = nlink = 0
    for o in parts:
        if o['name'] in ('Rear bench cushion', 'Rear bench back'):
            narrow_seat(o); nseat += 1
        if o['group'] == 0 and ('control arm' in o['name'] or 'strut/damper' in o['name']):
            if shorten(o):
                nlink += 1
    p.write_text(json.dumps(parts, separators=(',', ':')))
    print(lod, 'seat parts', nseat, 'shortened links', nlink)
