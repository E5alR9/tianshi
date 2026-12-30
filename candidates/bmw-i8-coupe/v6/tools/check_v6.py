#!/usr/bin/env python3
"""Minimal acceptance checks for BMW i8 v6 (ACCEPTANCE #2 format, role 12, #8 scope)."""
import json, struct, sys
from pathlib import Path
import numpy as np

V6 = Path(sys.argv[1]).resolve()
D = np.dtype([('p', '<i2', (3,)), ('n', 'i1', (3,)), ('role', 'u1'), ('group', 'u1'), ('pad', 'u1')])
ok = True
def fail(msg):
    global ok
    ok = False
    print('  FAIL:', msg)

rows = []
for lod in ('near', 'mid', 'far'):
    p = V6 / f'BMW-i8-v6-{lod}.bin'
    raw = p.read_bytes()
    nv, ni, af, ar, r = struct.unpack_from('<IIfff', raw, 0)
    wide = nv > 65535
    idx_sz = 4 if wide else 2
    exp_len = 20 + nv * 12 + ni * idx_sz
    size_ok = (len(raw) == exp_len)
    V = np.frombuffer(raw, dtype=D, count=nv, offset=20)
    I = np.frombuffer(raw, dtype=('<u4' if wide else '<u2'), count=ni, offset=20 + nv * 12)
    groups = sorted(set(int(g) for g in V['group']))
    plate = V['role'] == 28
    plate_groups = sorted(set(int(g) for g in V['group'][plate]))
    T = I.reshape(-1, 3)
    tri_plate = plate[T].all(axis=1)
    r12 = V['role'] == 12
    r12_groups = sorted(set(int(g) for g in V['group'][r12]))
    zero_n = int((np.abs(V['n'].astype(int)).sum(axis=1) == 0).sum())
    bad = int((I >= nv).sum())
    P = V['p'].astype(float) / 10000.0
    TT = P[T]
    area = np.linalg.norm(np.cross(TT[:, 1] - TT[:, 0], TT[:, 2] - TT[:, 0]), axis=1)
    degen = int((area < 1e-10).sum())
    size = (P.max(0) - P.min(0)).round(4).tolist()
    # Rear quarter max |X| (excluding mirrors Y in [-0.60, -0.30])
    rq = P[(P[:, 1] > 0.80) & (P[:, 1] < 2.00) & (P[:, 2] > 0.15) & (P[:, 2] < 0.85)]
    rq_hw = round(float(np.abs(rq[:, 0]).max()), 4) if len(rq) else 0.0
    rec = dict(lod=lod, vertices=int(nv), triangles=int(ni // 3), index='uint32' if wide else 'uint16',
               header=[round(af, 6), round(ar, 6), round(r, 6)], groups=groups,
               plate_vertices=int(plate.sum()), plate_triangles=int(tri_plate.sum()), plate_groups=plate_groups,
               role12_groups=r12_groups, role12_vertices=int(r12.sum()),
               zero_normals=zero_n, degenerate=degen, bad_indices=bad,
               size_lwh_m=[size[1], size[0], size[2]], rear_quarter_half_w=rq_hw, bytes_ok=size_ok)
    rows.append(rec)
    print(' ', json.dumps(rec, ensure_ascii=False))
    if not size_ok: fail(f'{lod} byte length')
    if abs(af - 1.4) > 1e-6 or abs(ar - 1.4) > 1e-6 or abs(r - 0.351125) > 1e-6: fail(f'{lod} header')
    if groups != list(range(9)): fail(f'{lod} groups {groups}')
    if int(plate.sum()) != 8 or int(tri_plate.sum()) != 4: fail(f'{lod} plate')
    if not set(r12_groups) <= {5, 6, 7, 8}: fail(f'{lod} role12 groups {r12_groups}')
    if zero_n or degen or bad: fail(f'{lod} zero/degen/bad')
    if lod == 'far' and wide: fail('far exceeds uint16')

# Check 0 .blend / .glb in public repo v6 folder
leaked = list(V6.rglob('*.blend')) + list(V6.rglob('*.glb'))
if leaked:
    fail(f'Public repo contains private files: {leaked}')

(V6 / 'data' / 'check_v6.json').write_text(json.dumps(rows, indent=2, ensure_ascii=False) + '\n')
print('[check_v6]', 'PASS' if ok else 'FAIL')
sys.exit(0 if ok else 1)
