#!/usr/bin/env python3
"""Minimal v3 checks: GLB opens, PBR kept, bin format (ACCEPTANCE item 2), role 12.
Usage: python3 check_v4.py <v3_dir>"""
import json, struct, sys
from pathlib import Path
import numpy as np

V3 = Path(sys.argv[1]).resolve()
GLB_DIR = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else Path('/workspace/tianshi/private-handoff/bmw-i8-coupe/v4')
ok = True
def fail(msg):
    global ok
    ok = False
    print('  FAIL', msg)

def glb_json(p):
    b = p.read_bytes()
    assert b[:4] == b'glTF'
    n = struct.unpack('<I', b[12:16])[0]
    return json.loads(b[20:20+n])

print('[check_v4] GLB open + PBR')
for lod in ('near', 'mid', 'far'):
    j = glb_json(GLB_DIR / f'BMW-i8-v4-{lod}.glb')
    mats = j.get('materials', [])
    pbr = sum(1 for m in mats if 'pbrMetallicRoughness' in m)
    meshes = len(j.get('meshes', []))
    prims = sum(len(m['primitives']) for m in j.get('meshes', []))
    print(f'  {lod}: meshes={meshes} primitives={prims} materials={len(mats)} pbrMetallicRoughness={pbr}')
    if pbr != len(mats) or meshes == 0:
        fail(f'{lod} GLB material/mesh')
    names = [nd.get('name', '') for nd in j['nodes']]
    if lod == 'far':
        print('  far nodes:', ', '.join(names))

DT = {5121: 'u1', 5123: 'u2', 5125: 'u4'}
print('[check_v4] bin format (item 2) and role 12')
rows = []
for lod in ('near', 'mid', 'far'):
    b = (V3 / 'out' / f'BMW-i8-v4-{lod}.bin').read_bytes()
    nv, ni, af, ar, r = struct.unpack('<IIfff', b[:20])
    V = np.frombuffer(b, dtype=np.dtype([('p', '<i2', 3), ('n', 'i1', 3), ('role', 'u1'), ('group', 'u1'), ('pad', 'u1')]), count=nv, offset=20)
    idx_off = 20 + nv * 12
    wide = nv > 65535
    I = np.frombuffer(b, dtype='<u4' if wide else '<u2', count=ni, offset=idx_off)
    size_ok = len(b) == idx_off + ni * (4 if wide else 2)
    groups = sorted(set(int(g) for g in V['group']))
    plate = V['role'] == 28
    plate_groups = sorted(set(int(g) for g in V['group'][plate]))
    # plate faces: triangles whose three vertices are role 28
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
    rec = dict(lod=lod, vertices=int(nv), triangles=int(ni // 3), index='uint32' if wide else 'uint16',
               header=[round(af, 6), round(ar, 6), round(r, 6)], groups=groups,
               plate_vertices=int(plate.sum()), plate_triangles=int(tri_plate.sum()), plate_groups=plate_groups,
               role12_groups=r12_groups, role12_vertices=int(r12.sum()),
               zero_normals=zero_n, degenerate=degen, bad_indices=bad, size_lwh_m=[size[1], size[0], size[2]], bytes_ok=size_ok)
    rows.append(rec)
    print(' ', json.dumps(rec, ensure_ascii=False))
    if not size_ok: fail(f'{lod} byte length')
    if abs(af - 1.4) > 1e-6 or abs(ar - 1.4) > 1e-6 or abs(r - 0.351125) > 1e-6: fail(f'{lod} header')
    if groups != list(range(9)): fail(f'{lod} groups {groups}')
    if int(plate.sum()) != 8 or int(tri_plate.sum()) != 4: fail(f'{lod} plate')
    if not set(r12_groups) <= {5, 6, 7, 8}: fail(f'{lod} role12 groups {r12_groups}')
    if zero_n or degen or bad: fail(f'{lod} zero/degen/bad')
    if lod == 'far' and wide: fail('far exceeds uint16')
    if lod != 'far' and wide: print(f'  NOTE {lod} uses uint32 fallback')
(V3 / 'data' / 'check_v4.json').write_text(json.dumps(rows, indent=2, ensure_ascii=False) + '\n')
print('[check_v4]', 'PASS' if ok else 'FAIL')
sys.exit(0 if ok else 1)
