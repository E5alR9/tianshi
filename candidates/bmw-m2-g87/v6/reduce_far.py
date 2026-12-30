#!/usr/bin/env python3
"""v6 far LOD reduction: structured resampling of closed two-sheet grid panels.

Only far/parts.json is modified. Every reduced part is a closed shell made of an
outer sheet and an inner sheet stored as a rows x cols grid (inner = outer + h),
joined by side walls. Rows and/or columns are replaced by a kept subset that
always contains both ends, so every boundary vertex of the panel stays exactly
where it was; only interior samples are dropped. Winding is copied from the
original faces.

Usage: python3 reduce_far.py <root>      (root contains far/parts.json)
"""
import json, sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np

root = Path(sys.argv[1])

# name -> (axis, keep_every)  axis 'rows' or 'cols'; keep index i if i % k == 0, plus both ends.
# Arch parts: the arch contour runs along rows, so rows are kept and only the
# across-profile columns (3-4 samples) may be thinned; here arch lips/liners are untouched.
PLAN = {
    # large smooth panels: thin the dense direction, keep both boundary ends
    'Bonnet': ('cols', 2),
    'Trunk lid': ('cols', 2),
    'M Carbon roof center': ('cols', 2),
    'Front windscreen': ('cols', 2),
    'Rear window': ('cols', 2),
    'Rear diffuser base': ('rows', 2),
    'M trunk lip spoiler': ('cols', 2),
    'Black lower front splitter': ('rows', 2),
    'R door closed side skin': ('rows', 2),
    'L door closed side skin': ('rows', 2),
    'R Door glass': ('cols', 2),
    'L Door glass': ('cols', 2),
    'R front fender upper': ('rows', 2),
    'L front fender upper': ('rows', 2),
    'R M rocker skirt': ('rows', 2),
    'L M rocker skirt': ('rows', 2),
    'R shadowline upper trim': ('rows', 2),
    'L shadowline upper trim': ('rows', 2),
    'R shadowline lower trim': ('rows', 2),
    'L shadowline lower trim': ('rows', 2),
    'R C pillar sail': ('cols', 2),
    'L C pillar sail': ('cols', 2),
    'R Rear shoulder deck': ('cols', 2),
    'L Rear shoulder deck': ('cols', 2),
    'Painted C pillar upper buttress': ('rows', 2),
    'R roof painted rail': ('rows', 2),
    'L roof painted rail': ('rows', 2),
    'R Rear quarter glass': ('cols', 2),
    'L Rear quarter glass': ('cols', 2),
    'Painted outer windshield rail': ('rows', 2),
    # side skins carrying the arch contour: rows follow the arch -> keep all rows,
    # thin only the 4-sample vertical profile to its two edges (lower arch edge kept)
    'R front fender closed side skin': ('cols', 3),
    'L front fender closed side skin': ('cols', 3),
    'R rear quarter closed side skin': ('cols', 3),
    'L rear quarter closed side skin': ('cols', 3),
    # hidden from outside: wheelhouse inner walls, hood shutline backing, chassis, engine
    'R wheelhouse inner 0': ('rows', 2),
    'R wheelhouse inner 1': ('rows', 2),
    'L wheelhouse inner 0': ('rows', 2),
    'L wheelhouse inner 1': ('rows', 2),
    'R hood shutline backing': ('rows', 2),
    'L hood shutline backing': ('rows', 2),
}

def grid_info(o):
    n = len(o['vertices'])
    if n % 2 or n < 8:
        return None
    h = n // 2
    V = np.array(o['vertices'])
    d = np.linalg.norm(V[:h] - V[h:], axis=1)
    if d.max() - d.min() > 1e-6:
        return None
    adj = defaultdict(set)
    for f in o['faces']:
        if all(i < h for i in f):
            for a, b in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])):
                adj[a].add(b); adj[b].add(a)
    nb = sorted(adj[0])
    c = [x for x in nb if x != 1]
    if not c or 1 not in nb:
        return None
    w = c[0]
    if h % w:
        return None
    rows = h // w
    # verify regular grid topology on the outer sheet
    fo = [tuple(sorted(f)) for f in o['faces'] if all(i < h for i in f)]
    exp = set()
    for r in range(rows - 1):
        for cc in range(w - 1):
            a = r * w + cc; b = a + 1; c2 = a + w; d2 = c2 + 1
            exp.add(tuple(sorted((a, b, d2)))); exp.add(tuple(sorted((a, d2, c2))))
    if sorted(exp) != sorted(fo):
        return None
    fi = sorted(tuple(sorted(i - h for i in f)) for f in o['faces'] if all(i >= h for i in f))
    if fi != sorted(fo):
        return None
    return h, w, rows

def kept(n, k, must=()):
    ks = set(i for i in range(n) if i % k == 0)
    ks.add(n - 1)
    ks.update(int(i) for i in must)
    return sorted(ks)

def reduce_part(o, axis, k):
    info = grid_info(o)
    if info is None:
        raise SystemExit(f"not a regular grid: {o['name']}")
    h, w, rows = info
    # always keep the slices that carry an extreme coordinate (silhouette / roof crown)
    G = np.array(o['vertices'])[:h].reshape(rows, w, 3)
    must_r, must_c = set(), set()
    for ax in range(3):
        for f in (np.argmin, np.argmax):
            rr, cc = np.unravel_index(f(G[:, :, ax]), (rows, w))
            must_r.add(int(rr)); must_c.add(int(cc))
    rk = kept(rows, k, must_r) if axis == 'rows' else list(range(rows))
    ck = kept(w, k, must_c) if axis == 'cols' else list(range(w))
    if len(rk) < 2 or len(ck) < 2:
        raise SystemExit('bad subset')
    V = o['vertices']
    R2, C2 = len(rk), len(ck)
    h2 = R2 * C2
    newV = []
    for sheet in (0, 1):
        for r in rk:
            for c in ck:
                newV.append(V[sheet * h + r * w + c])
    # map old index -> (sheet, r, c)
    def old(i):
        return (i // h, (i % h) // w, (i % h) % w)
    rpos = {r: i for i, r in enumerate(rk)}
    cpos = {c: i for i, c in enumerate(ck)}
    def new(sheet, r, c):
        return sheet * h2 + rpos[r] * C2 + cpos[c]
    # orientation templates from original faces
    faces = [tuple(f) for f in o['faces']]
    outer = [f for f in faces if all(i < h for i in f)]
    inner = [tuple(i - h for i in f) for f in faces if all(i >= h for i in f)]
    side = [f for f in faces if not all(i < h for i in f) and not all(i >= h for i in f)]
    def cell_order(fs):
        cell = [f for f in fs if set(f) <= {0, 1, w, w + 1}]
        # order relative to (0,0),(0,1),(1,0),(1,1)
        lab = {0: 'a', 1: 'b', w: 'c', w + 1: 'd'}
        return [tuple(lab[i] for i in f) for f in cell]
    out_pat = cell_order(outer)
    in_pat = cell_order(inner)
    # side patterns: classify by which boundary
    # record for each side face the sheet/boundary coordinates
    def side_pattern(f):
        s = [old(i) for i in f]
        return s
    # Build boundary edge orientation from original side faces.
    # Each side face uses two consecutive boundary vertices on one sheet.
    # Determine boundary loops.
    newF = []
    for ri in range(R2 - 1):
        for ci in range(C2 - 1):
            q = {'a': (rk[ri], ck[ci]), 'b': (rk[ri], ck[ci + 1]), 'c': (rk[ri + 1], ck[ci]), 'd': (rk[ri + 1], ck[ci + 1])}
            for pat in out_pat:
                newF.append([new(0, *q[x]) for x in pat])
            for pat in in_pat:
                newF.append([new(1, *q[x]) for x in pat])
    # side walls: reconstruct from original side faces mapped onto boundary segments between kept indices
    # Original boundary vertices in grid coords, ordered around the rectangle.
    loop = []
    for c in range(w):
        loop.append((0, c))
    for r in range(1, rows):
        loop.append((r, w - 1))
    for c in range(w - 2, -1, -1):
        loop.append((rows - 1, c))
    for r in range(rows - 2, 0, -1):
        loop.append((r, 0))
    pos = {rc: i for i, rc in enumerate(loop)}
    # original side faces: pair of outer boundary vertices + inner
    seg = defaultdict(list)
    for f in side:
        s = [old(i) for i in f]
        pts = [(r, c) for _, r, c in s]
        uniq = sorted(set(pts))
        if len(uniq) != 2:
            raise SystemExit(f'side face not on one edge {o["name"]} {f}')
        seg[tuple(uniq)].append(s)
    # For each boundary segment of the reduced loop, find original orientation by
    # looking at an original side face on the same boundary edge direction.
    keptloop = [rc for rc in loop if rc[0] in rpos and rc[1] in cpos]
    L = len(loop)
    for i in range(len(keptloop)):
        a = keptloop[i]; b = keptloop[(i + 1) % len(keptloop)]
        ia = pos[a]; ib = pos[b]
        # walk forward from a to b along loop; use first original segment for orientation
        j = ia
        first = loop[j]; second = loop[(j + 1) % L]
        key = tuple(sorted((first, second)))
        templ = seg.get(key)
        if not templ:
            raise SystemExit(f'missing side segment {o["name"]} {key}')
        # template uses first/second; map to a/b if direction matches, else reversed segment
        for s in templ:
            out = []
            for sheet, r, c in s:
                if (r, c) == first:
                    rr, cc = a
                elif (r, c) == second:
                    rr, cc = b
                else:
                    raise SystemExit('unexpected')
                out.append(new(sheet, rr, cc))
            newF.append(out)
    o['vertices'] = newV
    o['faces'] = newF
    return len(faces), len(newF)

parts = json.loads((root / 'far' / 'parts.json').read_text())
before = sum(len(o['faces']) for o in parts)
log = []
for o in parts:
    if o['name'] in PLAN and o['group'] == 0:
        axis, k = PLAN[o['name']]
        b, a = reduce_part(o, axis, k)
        log.append((o['name'], b, a))
after = sum(len(o['faces']) for o in parts)
(root / 'far' / 'parts.json').write_text(json.dumps(parts, separators=(',', ':')))
for n, b, a in log:
    print(f'{n}: {b} -> {a}')
print(f'far faces {before} -> {after}')
