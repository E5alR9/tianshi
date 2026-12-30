#!/usr/bin/env python3
"""Format / integrity checks on rebuilt v6 bins and parts.
Usage: python3 format_check.py <rebuilt_root> <v5_root> <out.json>
"""
import json, sys, struct, hashlib
from pathlib import Path
import numpy as np
rb, v5, outp = map(Path, sys.argv[1:4])
D = np.dtype([('p', '<i2', (3,)), ('n', 'i1', (3,)), ('role', 'u1'), ('group', 'u1'), ('pad', 'u1')])
def load(path):
    b = path.read_bytes()
    n, c = struct.unpack_from('<II', b, 0)
    ax = struct.unpack_from('<fff', b, 8)
    U = np.frombuffer(b, dtype=D, count=n, offset=20)
    idx = np.frombuffer(b, dtype='<u2', count=c, offset=20 + n * 12)
    return b, n, c, ax, U, idx
res = {}
bad = []
for lod in ('near', 'far'):
    b, n, c, ax, U, idx = load(rb / f'BMW-M2-G87-{lod}.bin')
    T = idx.reshape(-1, 3)
    roles_tri = U['role'][T]
    plate_tris = int(np.sum(np.all(roles_tri == 28, axis=1)))
    plate_verts = int(np.sum(U['role'] == 28))
    nl = np.linalg.norm(U['n'].astype(float) / 127.0, axis=1)
    P = U['p'].astype(float) / 10000.0
    TT = P[T]
    area = np.linalg.norm(np.cross(TT[:, 1] - TT[:, 0], TT[:, 2] - TT[:, 0]), axis=1)
    parts = json.loads((rb / lod / 'parts.json').read_text())
    allv = np.concatenate([np.array(o['vertices']) for o in parts])
    body = np.concatenate([np.array(o['vertices']) for o in parts if o['group'] == 0 and o.get('category') != 'mirror'])
    tyres = {}
    for o in parts:
        if 'tyre' in o['name'] and o['group'] in (1, 2, 3, 4):
            v = np.array(o['vertices'])
            tyres[o['name']] = dict(radiusMm=round(float(v[:, 2].max() - v[:, 2].min()) / 2 * 1000, 2),
                                    widthMm=round(float(v[:, 0].max() - v[:, 0].min()) * 1000, 2))
    r = dict(bytes=len(b), sha256=hashlib.sha256(b).hexdigest(), vertices=int(n), triangles=int(c // 3),
             sizeConsistent=len(b) == 20 + n * 12 + c * 2,
             header_axles_m=[round(float(ax[0]), 4), round(float(ax[1]), 4)], header_radius_m=round(float(ax[2]), 6),
             groups=sorted(set(map(int, U['group']))), roles=sorted(set(map(int, U['role']))),
             role12=bool(np.any(U['role'] == 12) or any(o['role'] == 12 for o in parts)),
             registration_vertices=plate_verts, registration_triangles=plate_tris,
             zero_normals=int(np.sum(nl < 0.5)), degenerate_tris=int(np.sum(area < 1e-10)),
             bad_indices=int(np.sum(idx >= n)), index_count_mod3=int(c % 3),
             bbox_all_m=[np.round(allv.min(0), 4).tolist(), np.round(allv.max(0), 4).tolist()],
             panel_width_mm=round(float(body[:, 0].max() - body[:, 0].min()) * 1000, 1),
             width_incl_mirrors_mm=round(float(allv[:, 0].max() - allv[:, 0].min()) * 1000, 1),
             length_mm=round(float(allv[:, 1].max() - allv[:, 1].min()) * 1000, 1),
             height_mm=round(float(allv[:, 2].max() - allv[:, 2].min()) * 1000, 1),
             tyres=tyres)
    v5parts = json.loads((v5 / lod / 'parts.json').read_text())
    v5all = np.concatenate([np.array(o['vertices']) for o in v5parts])
    r['bbox_same_as_v5'] = bool(np.array_equal(np.round(allv.min(0), 6), np.round(v5all.min(0), 6)) and np.array_equal(np.round(allv.max(0), 6), np.round(v5all.max(0), 6)))
    # parts identical except reduced ones
    changed = [b_['name'] for a_, b_ in zip(v5parts, parts) if a_ != b_]
    r['parts_changed_vs_v5'] = changed
    r['part_count_same'] = len(v5parts) == len(parts)
    res[lod] = r
res['near_bin_identical_to_v5'] = (rb / 'BMW-M2-G87-near.bin').read_bytes() == (v5 / 'BMW-M2-G87-near.bin').read_bytes()
res['near_parts_identical_to_v5'] = (rb / 'near' / 'parts.json').read_bytes() == (v5 / 'near' / 'parts.json').read_bytes()
# wheel groups 1..8 identical in far
f5 = json.loads((v5 / 'far' / 'parts.json').read_text()); f6 = json.loads((rb / 'far' / 'parts.json').read_text())
w5 = [a for a in f5 if a['group'] != 0]; w6 = [b for b in f6 if b['group'] != 0]
res['far_wheel_groups_1_8_identical'] = w5 == w6
keep = ['rolled arch lip', 'wheel arch liner', 'registration', 'Headlight', 'tail', 'LED', 'lamp', 'reflector', 'marker', 'mirror']
res['far_protected_parts_changed'] = [b['name'] for a, b in zip(f5, f6) if a != b and any(k.lower() in a['name'].lower() or a['role'] in (27, 28) for k in keep)]
Path(outp).write_text(json.dumps(res, indent=1))
for lod in ('near', 'far'):
    r = res[lod]
    print(lod, 'verts', r['vertices'], 'tris', r['triangles'], 'role12', r['role12'], 'plate', r['registration_vertices'], r['registration_triangles'], 'zeroN', r['zero_normals'], 'degen', r['degenerate_tris'], 'badIdx', r['bad_indices'], 'groups', r['groups'], 'panelWidth', r['panel_width_mm'], 'bboxSame', r['bbox_same_as_v5'])
print('near bin identical', res['near_bin_identical_to_v5'], 'wheels identical', res['far_wheel_groups_1_8_identical'], 'protected changed', res['far_protected_parts_changed'])
