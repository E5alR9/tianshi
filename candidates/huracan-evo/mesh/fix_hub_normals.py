#!/usr/bin/env python3
"""Huracán EVO (car 13): two lightweight fixes, always rebuilt from the untouched baseline.
1. near + far: role 12 on rotating groups 1-4 (wheel centre caps) -> existing role 7
   (alloy). Role 7 is the main rim material: it forms the spokes, rim barrel and hub,
   and has the most rim triangles in both near and far after excluding tyre (10, 5)
   and recorded brake discs (exact role 7 records in engine.js getStockRotorVertexKeys).
   Role 7 is in the custom-rim replacement set (engine.js: 6, 7, 4, 12), so
   aftermarket rims replace the stock cap together with the rim.
   Calipers in fixed groups 5-8 keep role 12.
2. far: body group-0 centre-line vertices whose normal is zero or short (< 0.5)
   get the dominant area-weighted normal axis of their incident triangles.
   These vertices are shared by double-sided faces, so a plain sum cancels to zero.
   The shader flips normals toward the viewer (coach.frag:519).

Only bytes 6-8 (normals) and byte 9 (role) of vertex records change.
Usage: /usr/bin/python3 candidates/huracan-evo/mesh/fix_hub_normals.py [output_dir]
"""
import hashlib, json, struct, sys
from pathlib import Path
import numpy as np

MESH = Path(__file__).resolve().parent
BASE = MESH.parent / 'qa' / 'meshes'
OUT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else MESH
CAP_ROLE = 7

def load(b):
    n, c = struct.unpack_from('<II', b, 0)
    a = 20 + n * 12
    if len(b) == a + c * 2:
        dt = '<u2'
    elif len(b) == a + c * 4:
        dt = '<u4'
    else:
        raise ValueError('bad mesh size')
    raw = np.frombuffer(b, dtype=np.uint8, count=n * 12, offset=20).reshape(n, 12).copy()
    idx = np.frombuffer(b, dtype=dt, count=c, offset=a).astype(np.int64).reshape(-1, 3)
    p = raw[:, :6].copy().view('<i2').reshape(n, 3).astype(np.float64) / 10000
    return n, c, raw, idx, p

def bad_normals(raw):
    nr = raw[:, 6:9].copy().view(np.int8).astype(np.float64) / 127
    return np.linalg.norm(nr, axis=1) < 0.5

def surface_normal(i, p, idx):
    tris = idx[(idx == i).any(1)]
    if not len(tris):
        raise ValueError(f'vertex {i} is unused')
    T = p[tris]
    cross = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    length = np.linalg.norm(cross, axis=1)
    ok = length > 1e-12
    if not ok.any():
        raise ValueError(f'vertex {i} has only degenerate triangles')
    unit = cross[ok] / length[ok, None]
    area = length[ok] / 2
    # Opposite faces define the same axis; the outer-product tensor does not cancel.
    unit[:, 0] = 0.0  # symmetric about the centre line x = 0
    tensor = (unit * area[:, None]).T @ unit
    vals, vecs = np.linalg.eigh(tensor)
    n = vecs[:, -1]
    n[0] = 0.0
    n /= np.linalg.norm(n)
    outward = np.array([0.0, p[i, 1], p[i, 2] - 0.4])
    d = float(n @ outward)
    if d < 0 or (d == 0 and n[1] < 0):
        n = -n
    return [int(v) for v in np.clip(np.rint(n * 127), -127, 127)]

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    report = {'source': 'candidates/huracan-evo/qa/meshes (unchanged main baseline)',
              'capRole': {'from': 12, 'to': CAP_ROLE, 'meaning': 'existing alloy; main rim material'},
              'meshes': {}}
    for lod, name in (('near', 'car13-near.bin'), ('far', 'far13-far.bin')):
        src = (BASE / name).read_bytes()
        n, c, raw, idx, p = load(src)
        out = raw.copy()
        role, group = raw[:, 9], raw[:, 10]
        caps = (role == 12) & np.isin(group, [1, 2, 3, 4])
        out[caps, 9] = CAP_ROLE
        cap_tris = caps[idx].any(1)
        assert (caps[idx][cap_tris].all(1)).all(), 'mixed centre-cap triangle'
        before_bad = bad_normals(raw)
        fixed = []
        if lod == 'far':
            for i in np.flatnonzero(before_bad):
                i = int(i)
                assert group[i] == 0 and p[i, 0] == 0 and role[i] != 28, f'unexpected normal vertex {i}'
                nn = surface_normal(i, p, idx)
                out[i, 6:9] = np.array(nn, dtype=np.int8).view(np.uint8)
                fixed.append(dict(vertex=i, role=int(role[i]), position=[round(float(v), 4) for v in p[i]],
                                  before=[int(v) for v in raw[i, 6:9].view(np.int8)], after=nn,
                                  triangles=int((idx == i).any(1).sum())))
        dst = src[:20] + out.tobytes() + src[20 + n * 12:]

        n2, c2, r2, idx2, _ = load(dst)
        diff = raw != r2
        allowed = np.zeros_like(diff)
        allowed[caps, 9] = True
        for f in fixed:
            allowed[f['vertex'], 6:9] = True
        assert not (diff & ~allowed).any(), 'unexpected byte change'
        assert (n, c) == (n2, c2) and dst[20 + n * 12:] == src[20 + n * 12:] and dst[:20] == src[:20]
        remaining_rot = int(((r2[:, 9] == 12) & np.isin(r2[:, 10], [1, 2, 3, 4])).sum())
        cal_before = int(((role == 12) & np.isin(group, [5, 6, 7, 8])).sum())
        cal_after = int(((r2[:, 9] == 12) & np.isin(r2[:, 10], [5, 6, 7, 8])).sum())
        assert remaining_rot == 0 and cal_before == cal_after
        assert int(bad_normals(r2).sum()) == 0

        (OUT / name).write_bytes(dst)
        per = {}
        for g in (1, 2, 3, 4):
            per[f'g{g}'] = dict(vertices=int((caps & (group == g)).sum()),
                                triangles=int((cap_tris & (group[idx[:, 0]] == g)).sum()))
        rec = dict(file=name, vertices=n, triangles=c // 3, indicesUnchanged=True,
                   capVerticesChanged=int(caps.sum()), capTrianglesChanged=int(cap_tris.sum()), perGroup=per,
                   role12RotatingAfter=remaining_rot, role12CaliperVerticesBefore=cal_before,
                   role12CaliperVerticesAfter=cal_after,
                   badNormalsBefore=int(before_bad.sum()), badNormalsAfter=int(bad_normals(r2).sum()),
                   normalFixes=fixed,
                   sourceSha256=hashlib.sha256(src).hexdigest(), sha256=hashlib.sha256(dst).hexdigest())
        report['meshes'][lod] = rec
        print(f"{lod}: {name} verts {n} tris {c//3} indices unchanged; role12->role{CAP_ROLE} "
              f"{rec['capVerticesChanged']} verts / {rec['capTrianglesChanged']} tris; "
              f"rotating role12 after {remaining_rot}; caliper role12 {cal_before}->{cal_after}; "
              f"bad normals {rec['badNormalsBefore']}->{rec['badNormalsAfter']}; sha256 {rec['sha256']}")
        for f in fixed:
            print('   normal', f['vertex'], 'role', f['role'], f['position'], f['before'], '->', f['after'])
    (OUT / 'fix-report.json').write_text(json.dumps(report, indent=1, ensure_ascii=False) + '\n')

if __name__ == '__main__':
    main()
