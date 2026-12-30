#!/usr/bin/env python3
"""v6: add the steering column behind the left-hand-drive steering wheel (+X side).

The column is a closed cylinder on the steering-wheel axis, starting just ahead of
the airbag hub (dashboard side of the wheel) and ending just before the dashboard
rear face, plus a slightly wider shroud where it meets the dashboard.
near: 20 segments, far: 10 segments (same axis, same length, same radii).
Only these new parts are appended; every existing part is left untouched.

Usage: python3 add_column.py <root>     (root contains near/parts.json and far/parts.json)
"""
import json, math, sys
from pathlib import Path
import numpy as np

root = Path(sys.argv[1])
NAME = 'Steering column'
NAME2 = 'Steering column shroud'

def wheel_axis(parts):
    ring = [o for o in parts if o['name'] == 'Steering wheel leather ring'][0]
    V = np.array(ring['vertices'])
    c = V.mean(0)
    w, v = np.linalg.eigh((V - c).T @ (V - c))
    a = v[:, 0]
    if a[1] > 0:
        a = -a  # point toward the dashboard (-Y)
    return c, a / np.linalg.norm(a)

def basis(a):
    u = np.cross(a, [1.0, 0, 0]); u /= np.linalg.norm(u)
    w = np.cross(a, u)
    return u, w

def cylinder(c, a, t0, t1, r, n):
    u, w = basis(a)
    verts = []
    for t in (t0, t1):
        for k in range(n):
            ang = 2 * math.pi * k / n
            verts.append((c + a * t + r * (math.cos(ang) * u + math.sin(ang) * w)).tolist())
    c0 = len(verts); verts.append((c + a * t0).tolist())
    c1 = len(verts); verts.append((c + a * t1).tolist())
    faces = []
    for k in range(n):
        k2 = (k + 1) % n
        a0, b0, a1, b1 = k, k2, n + k, n + k2
        faces += [[a0, b0, b1], [a0, b1, a1]]
        faces += [[c0, b0, a0]]
        faces += [[c1, a1, b1]]
    # orient outward: signed volume positive
    V = np.array(verts); F = np.array(faces)
    T = V[F]
    vol = np.einsum('ij,ij->i', T[:, 0], np.cross(T[:, 1], T[:, 2])).sum()
    if vol < 0:
        faces = [f[::-1] for f in faces]
    return verts, faces

def dash_hit_t(parts, c, a):
    dash = [o for o in parts if o['name'] == 'Dashboard'][0]
    V = np.array(dash['vertices']); F = np.array(dash['faces'])
    best = None
    for f in F:
        p0, p1, p2 = V[f]
        e1, e2 = p1 - p0, p2 - p0
        h = np.cross(a, e2); det = e1 @ h
        if abs(det) < 1e-12:
            continue
        s = c - p0; uu = (s @ h) / det
        q = np.cross(s, e1); vv = (a @ q) / det
        t = (e2 @ q) / det
        if uu >= -1e-9 and vv >= -1e-9 and uu + vv <= 1 + 1e-9 and t > 0:
            if best is None or t < best:
                best = t
    return best

SEG = {'near': 20, 'far': 10}
R_COL = 0.024
R_SHROUD = 0.034
for lod in ('near', 'far'):
    path = root / lod / 'parts.json'
    parts = json.loads(path.read_text())
    if any(o['name'] in (NAME, NAME2) for o in parts):
        raise SystemExit('column already present')
    if lod == 'near':
        c, a = wheel_axis(parts)
        hub = [o for o in parts if o['name'] == 'Steering wheel airbag'][0]
        th = ((np.array(hub['vertices']) - c) @ a).max()
        td = dash_hit_t(parts, c, a)
        params = dict(c=c.tolist(), a=a.tolist(), hub_front_t=float(th), dash_t=float(td))
    n = SEG[lod]
    t0 = params['hub_front_t'] + 0.0015
    t1 = params['dash_t'] - 0.002
    ts = t1 - 0.022
    v1, f1 = cylinder(np.array(params['c']), np.array(params['a']), t0, t1, R_COL, n)
    v2, f2 = cylinder(np.array(params['c']), np.array(params['a']), ts, t1, R_SHROUD, n)
    base = dict(group=0, role=3, category='interior', smooth=True, closed=True, pivot=[0, 0, 0])
    parts.append(dict(name=NAME, vertices=v1, faces=f1, **base))
    parts.append(dict(name=NAME2, vertices=v2, faces=f2, **base))
    path.write_text(json.dumps(parts, separators=(',', ':')))
    print(lod, 'axis', np.round(params['a'], 5).tolist(), 'hub front t', round(params['hub_front_t'], 4),
          'dash t', round(params['dash_t'], 4), 'column t', round(t0, 4), round(t1, 4),
          'faces', len(f1) + len(f2))
(root / 'column_params.json').write_text(json.dumps(params, indent=1))
