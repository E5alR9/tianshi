"""Build dedicated multi-piece convex collision hull (I8CH v2) for BMW i8 Coupe (2014) v2.
Source: near LOD group-0 exterior body parts (excluding mirrors, interior, wheels, calipers, plates).
Each region is hulled and simplified to an inner Fibonacci support-point approximation
so no piece can grow into the swept wheel envelopes.

Format I8CH version 2, little-endian:
  char[4] magic 'I8CH'
  uint32 version = 2
  uint32 npieces
  npieces records of (uint32 nverts, uint32 ntris)
  then for each piece:
    nverts * 3 * float32 xyz
    ntris  * 3 * uint16  local triangle indices

Usage:
  blender -b --disable-autoexec --factory-startup -t 4 --python-exit-code 1 \
    --python build_collision.py -- <out_dir>
"""
import json, sys, struct, hashlib, math
from pathlib import Path
import bmesh
import numpy as np

args = sys.argv[sys.argv.index('--') + 1:]
OUT = Path(args[0]).resolve()
parts = json.loads((OUT / 'near' / 'parts.json').read_text())

# Sample exterior group-0 triangles densely (excluding mirrors, interior, wheels, calipers, plates)
pts = []
for o in parts:
    if o['group'] != 0 or o['category'] in ('interior', 'wheel', 'caliper', 'registration'):
        continue
    if 'Mirror' in o['name']:
        continue
    V = np.array(o['vertices'], dtype=float)
    F = np.array(o['faces'], dtype=int)
    T = V[F]
    pts.append(V)
    pts.append(T.mean(axis=1))
    # Edge midpoints for dense arch coverage
    pts.append(0.5 * (T[:, 0] + T[:, 1]))
    pts.append(0.5 * (T[:, 1] + T[:, 2]))
    pts.append(0.5 * (T[:, 2] + T[:, 0]))
P = np.concatenate(pts, axis=0)

def make_hull(arr):
    arr = np.unique(np.round(arr, 5), axis=0)
    if len(arr) < 4:
        return None
    bm = bmesh.new()
    for p in arr:
        bm.verts.new(p.tolist())
    res = bmesh.ops.convex_hull(bm, input=bm.verts, use_existing_faces=False)
    bmesh.ops.delete(bm, geom=[g for g in res['geom_interior'] if isinstance(g, bmesh.types.BMVert)], context='VERTS')
    bmesh.ops.triangulate(bm, faces=bm.faces)
    used = [v for v in bm.verts if v.link_faces]
    idx = {v: i for i, v in enumerate(used)}
    V = np.array([v.co[:] for v in used], dtype=float)
    F = [tuple(idx[v] for v in f.verts) for f in bm.faces]
    bm.free()
    if len(F) < 4:
        return None
    c = V.mean(0)
    FF = []
    for f in F:
        a, b, d = V[f[0]], V[f[1]], V[f[2]]
        n = np.cross(b - a, d - a)
        FF.append(f if np.dot(n, a - c) >= 0 else (f[0], f[2], f[1]))
    return V, FF

def fib_dirs(n):
    i = np.arange(n)
    phi = np.arccos(1.0 - 2.0 * (i + 0.5) / n)
    th = np.pi * (1.0 + 5.0 ** 0.5) * i
    return np.stack([np.cos(th) * np.sin(phi), np.sin(th) * np.sin(phi), np.cos(phi)], axis=1)

def simplify_hull(V, ndir):
    D = fib_dirs(ndir)
    keep = sorted({int(np.argmax(V @ d)) for d in D})
    return make_hull(V[keep])

def hull_planes(V, F):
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

# Build swept wheel point clouds for intrusion check (static + compression up to 60mm F / 42mm R)
def wheel_cloud(hx, hy, hz, R, hw, comp_max, steer_deg):
    pts_w = []
    ang = np.linspace(0, 2 * np.pi, 36, endpoint=False)
    xs = np.linspace(-hw, hw, 5)
    for dz in np.linspace(-0.072, comp_max, 8):
        for sd in ([-steer_deg, 0.0, steer_deg] if steer_deg > 0 else [0.0]):
            yaw = math.radians(sd)
            cy, sy = math.cos(yaw), math.sin(yaw)
            for xx in xs:
                yy = R * np.cos(ang)
                zz = R * np.sin(ang)
                wx = hx + cy * xx - sy * yy
                wy = hy + sy * xx + cy * yy
                wz = hz + dz + zz
                pts_w.append(np.stack([wx, wy, wz], axis=1))
    return np.concatenate(pts_w, axis=0)

ENV = {
    'FL': wheel_cloud( 0.8220, -1.400, 0.35150, 0.35150, 0.0975, 0.055, 34.54),
    'FR': wheel_cloud(-0.8220, -1.400, 0.35150, 0.35150, 0.0975, 0.055, 34.54),
    'RL': wheel_cloud( 0.8605,  1.400, 0.35075, 0.35075, 0.1075, 0.038, 0.0),
    'RR': wheel_cloud(-0.8605,  1.400, 0.35075, 0.35075, 0.1075, 0.038, 0.0),
}

def check_intrusion(V, F):
    pl = hull_planes(V, F)
    hits = 0; worst = 0.0
    lo, hi = V.min(0), V.max(0)
    for e in ENV.values():
        m = np.all((e >= lo) & (e <= hi), axis=1)
        if not m.any():
            continue
        pts_e = e[m]
        inside = np.ones(len(pts_e), dtype=bool)
        dep = np.full(len(pts_e), 1e9)
        for n, d in pl:
            s = d - pts_e @ n
            inside &= s >= -1e-6
            dep = np.minimum(dep, s)
        if inside.any():
            hits += int(inside.sum())
            worst = max(worst, float(dep[inside].max()))
    return hits, worst

AX = np.abs(P[:, 0])
Y = P[:, 1]
Z = P[:, 2]

# i8 wheel centers: front Y = -1.400 (arch -1.82..-0.98), rear Y = +1.400 (arch +0.98..+1.82)
defs = []
for name, y0, y1 in (
    ('center_nose',  -9.0,  -1.84),
    ('center_hood',  -1.84, -0.40),
    ('center_cabin', -0.40,  0.96),
    ('center_rear',   0.96,  1.84),
    ('center_tail',   1.84,  9.0),
):
    defs.append((name, (AX <= 0.48) & (Y >= y0) & (Y < y1), 34))

for side, sgn in (('L', 1), ('R', -1)):
    S = (AX > 0.48) & (np.sign(P[:, 0]) == sgn)
    defs.append((f'nose_{side}',      S & (Y < -1.84), 26))
    defs.append((f'tail_{side}',      S & (Y >  1.84), 26))
    defs.append((f'sill_door_{side}', S & (Y >= -0.96) & (Y <= 0.96), 30))
    for tag, y0, y1 in (('fender_front', -1.84, -0.96), ('fender_rear', 0.96, 1.84)):
        edges = np.linspace(y0, y1, 10)
        for i in range(len(edges) - 1):
            m = S & (Y >= edges[i]) & (Y <= edges[i + 1] + 1e-9)
            # Exclude low inboard undertray strip inside arches
            m = m & ~((Z < 0.35) & (AX < 0.80))
            defs.append((f'{tag}_{side}{i}', m, 22))

pieces = []
for name, m, nd in defs:
    if int(m.sum()) < 4:
        continue
    h = make_hull(P[m])
    if h is None:
        continue
    hs = simplify_hull(h[0], nd)
    if hs is None:
        continue
    V, F = hs
    hits, worst = check_intrusion(V, F)
    pieces.append(dict(name=name, V=V, F=F, hits=hits, worst=worst))

buf = bytearray(b'I8CH')
buf += struct.pack('<II', 2, len(pieces))
for p in pieces:
    buf += struct.pack('<II', len(p['V']), len(p['F']))
for p in pieces:
    for v in p['V']:
        buf += struct.pack('<3f', *map(float, v))
    for f in p['F']:
        buf += struct.pack('<3H', *f)

bin_path = OUT / 'BMW-i8-v2-collision.bin'
bin_path.write_bytes(buf)

all_v = np.concatenate([p['V'] for p in pieces], axis=0)
doc = {
    'format': 'tianshi-i8-collision-hull-v2',
    'magic': 'I8CH',
    'version': 2,
    'units': 'metres',
    'coordinates': 'engine model space: +X driver left, -Y forward, +Z up',
    'source': 'near LOD group 0 exterior parts (excluding mirrors, interior, wheels, calipers, plates)',
    'pieceCount': len(pieces),
    'totalVertices': int(sum(len(p['V']) for p in pieces)),
    'totalTriangles': int(sum(len(p['F']) for p in pieces)),
    'intrudingPieces': int(sum(p['hits'] > 0 for p in pieces)),
    'binBytes': int(len(buf)),
    'binSha256': hashlib.sha256(buf).hexdigest(),
    'sourceBounds': {'min': [round(float(c), 5) for c in P.min(0)], 'max': [round(float(c), 5) for c in P.max(0)]},
    'hullBounds': {'min': [round(float(c), 5) for c in all_v.min(0)], 'max': [round(float(c), 5) for c in all_v.max(0)]},
    'pieces': [
        dict(name=p['name'], vertices=len(p['V']), triangles=len(p['F']),
             wheelIntrusionSamples=p['hits'], maxIntrusionMm=round(p['worst']*1000, 3),
             boundsMin=[round(float(c), 4) for c in p['V'].min(0)],
             boundsMax=[round(float(c), 4) for c in p['V'].max(0)])
        for p in pieces
    ],
}
(OUT / 'BMW-i8-v2-collision.json').write_text(json.dumps(doc, indent=1) + '\n')
print(f"[build_collision] pieces={len(pieces)}, verts={doc['totalVertices']}, tris={doc['totalTriangles']}, intruding={doc['intrudingPieces']}, bytes={len(buf)}, sha256={doc['binSha256'][:16]}...", flush=True)
