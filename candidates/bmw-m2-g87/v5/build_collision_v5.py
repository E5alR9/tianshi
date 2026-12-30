#!/usr/bin/env python3
"""Multi-piece convex collision decomposition for BMW M2 G87 (v5).

Source: near LOD group-0 exterior, excluding mirrors, interior, suspension,
engine, chassis, wheels and brakes. Surface is sampled densely, split by
region, each region hulled, then each hull is reduced to support points of a
fibonacci direction set (inner approximation, so it cannot grow into a wheel).

Regions: center tub split nose / hood / cabin / rear / tail; outer nose L/R;
outer tail L/R; sill+door sides L/R; front and rear arch fenders sliced along Y
so the convex pieces stay above the arch opening. The low inboard underbody
strip inside the arches (z<0.22, |x|<0.52) is left out of the fender pieces.

Format M2CH version 2, little-endian:
  char[4] magic 'M2CH'
  uint32 version = 2
  uint32 npieces
  npieces records of (uint32 nverts, uint32 ntris)
  then for each piece, in order:
    nverts * 3 * float32  xyz
    ntris  * 3 * uint16   triangle indices, local to that piece
JSON sidecar lists piece names, counts and bounds.

Usage: blender -b --python build_collision_v5.py -- <samples.npy> <out_dir>
"""
import json, sys, struct, math
from pathlib import Path
import bmesh
import numpy as np

args = sys.argv[sys.argv.index('--') + 1:]
P = np.load(args[0]); out = Path(args[1]); out.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(Path(__file__).resolve().parent))
import envelope as E

def hull(pts):
    pts = np.unique(np.round(pts, 5), axis=0)
    if len(pts) < 4:
        return None
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(p.tolist())
    res = bmesh.ops.convex_hull(bm, input=bm.verts, use_existing_faces=False)
    bmesh.ops.delete(bm, geom=[g for g in res['geom_interior'] if isinstance(g, bmesh.types.BMVert)], context='VERTS')
    bmesh.ops.triangulate(bm, faces=bm.faces)
    used = [v for v in bm.verts if v.link_faces]
    idx = {v: i for i, v in enumerate(used)}
    V = np.array([v.co[:] for v in used], float)
    F = [tuple(idx[v] for v in f.verts) for f in bm.faces]
    bm.free()
    if len(F) < 4:
        return None
    # orient outward
    c = V.mean(0)
    FF = []
    for f in F:
        a, b, d = V[f[0]], V[f[1]], V[f[2]]
        n = np.cross(b - a, d - a)
        FF.append(f if np.dot(n, a - c) >= 0 else (f[0], f[2], f[1]))
    return V, FF

def directions(n):
    i = np.arange(n)
    phi = np.arccos(1 - 2 * (i + 0.5) / n)
    th = np.pi * (1 + 5 ** 0.5) * i
    return np.stack([np.cos(th) * np.sin(phi), np.sin(th) * np.sin(phi), np.cos(phi)], 1)

def simplify(V, ndir):
    D = directions(ndir)
    keep = sorted({int(np.argmax(V @ d)) for d in D})
    return hull(V[keep])

def planes(V, F):
    outp = []
    c = V.mean(0)
    for f in F:
        a, b, d = V[f[0]], V[f[1]], V[f[2]]
        n = np.cross(b - a, d - a)
        ln = np.linalg.norm(n)
        if ln < 1e-12:
            continue
        n /= ln
        if np.dot(n, c - a) > 0:
            n = -n
        outp.append((n, float(np.dot(n, a))))
    return outp

ENV = {k: E.envelope(k) for k in E.W}

def intrusion(V, F):
    pl = planes(V, F)
    hits = 0; worst = 0.0
    lo, hi = V.min(0), V.max(0)
    for e in ENV.values():
        m = np.all((e >= lo) & (e <= hi), axis=1)
        if not m.any():
            continue
        pts = e[m]
        inside = np.ones(len(pts), bool)
        dep = np.full(len(pts), 1e9)
        for n, d in pl:
            s = d - pts @ n
            inside &= s >= -1e-6
            dep = np.minimum(dep, s)
        if inside.any():
            hits += int(inside.sum())
            worst = max(worst, float(dep[inside].max()))
    return hits, worst

AX = np.abs(P[:, 0])
Y = P[:, 1]
defs = []
for name, y0, y1 in (('center_nose', -9, -1.82), ('center_hood', -1.82, -0.35),
                     ('center_cabin', -0.35, 0.95), ('center_rear', 0.95, 1.82),
                     ('center_tail', 1.82, 9)):
    defs.append((name, (AX <= 0.46) & (Y >= y0) & (Y < y1), 34))
for side, sgn in (('L', 1), ('R', -1)):
    S = (AX > 0.46) & (np.sign(P[:, 0]) == sgn)
    defs.append((f'nose_{side}', S & (Y < -1.82), 26))
    defs.append((f'tail_{side}', S & (Y > 1.82), 26))
    defs.append((f'sill_door_{side}', S & (Y >= -0.98) & (Y <= 0.98), 30))
    for tag, y0, y1 in (('fender_front', -1.82, -0.98), ('fender_rear', 0.98, 1.82)):
        edges = np.linspace(y0, y1, 8)
        for i in range(len(edges) - 1):
            m = S & (Y >= edges[i]) & (Y <= edges[i + 1] + 1e-9)
            m = m & ~((P[:, 2] < 0.22) & (AX < 0.52))
            defs.append((f'{tag}_{side}{i}', m, 22))

pieces = []
for name, m, nd in defs:
    h = hull(P[m])
    if h is None:
        print('skip', name); continue
    hs = simplify(h[0], nd)
    V, F = hs
    hits, worst = intrusion(V, F)
    pieces.append(dict(name=name, V=V, F=F, hits=hits, worst=worst))
    print(f'{name:16s} v{len(V):3d} t{len(F):3d} hits {hits} depth_mm {worst*1000:.2f}')

bad = [p for p in pieces if p['hits']]
print('intruding pieces', len(bad))

buf = bytearray()
buf += b'M2CH' + struct.pack('<II', 2, len(pieces))
for p in pieces:
    buf += struct.pack('<II', len(p['V']), len(p['F']))
for p in pieces:
    for v in p['V']:
        buf += struct.pack('<fff', *map(float, v))
    for f in p['F']:
        buf += struct.pack('<HHH', *f)
(out / 'M2-collision.bin').write_bytes(buf)

meta = {
    'format': 'M2CH version 2',
    'endianness': 'little',
    'layout': [
        "char[4] magic 'M2CH'",
        'uint32 version = 2',
        'uint32 npieces',
        'npieces * (uint32 nverts, uint32 ntris)',
        'for each piece: nverts * float32 xyz, then ntris * 3 * uint16 indices local to the piece',
    ],
    'coordinates': 'engine frame, metres, +X driver left, front -Y, +Z up',
    'excluded': 'mirrors, interior, suspension, engine, chassis, wheels, brakes',
    'wheel_envelope': 'front heave +/-75 mm and rack +/-0.52 rad with Ackermann; rear heave +/-70 mm',
    'npieces': len(pieces),
    'total_verts': int(sum(len(p['V']) for p in pieces)),
    'total_tris': int(sum(len(p['F']) for p in pieces)),
    'pieces': [{
        'name': p['name'], 'verts': len(p['V']), 'tris': len(p['F']),
        'bounds_min': [round(float(x), 5) for x in p['V'].min(0)],
        'bounds_max': [round(float(x), 5) for x in p['V'].max(0)],
        'envelope_hits': p['hits'],
    } for p in pieces],
}
(out / 'M2-collision.json').write_text(json.dumps(meta, indent=1))
print('wrote', len(buf), 'bytes', 'pieces', len(pieces),
      'verts', meta['total_verts'], 'tris', meta['total_tris'])
