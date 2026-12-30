#!/usr/bin/env python3
"""Format / inventory QA for Huracan EVO (car 13) near & far meshes. Read-only measurement.
Usage: python3 tools/format_qa.py <near.bin> <far.bin> <out.json>
Checks follow /workspace/tianshi/ACCEPTANCE.md item 2 and orbit-z validate_v9.mjs conventions.
"""
import json, sys, struct, hashlib
import numpy as np

def parse(path):
    b = open(path, 'rb').read()
    n, c = struct.unpack_from('<II', b, 0)
    ax = struct.unpack_from('<fff', b, 8)
    wide = len(b) == 20 + n * 12 + c * 4
    assert wide or len(b) == 20 + n * 12 + c * 2, 'bad size'
    raw = np.frombuffer(b, dtype=np.uint8, count=n * 12, offset=20).reshape(n, 12)
    p = np.frombuffer(b, dtype='<i2', count=n * 6, offset=20).reshape(n, 6)[:, :3].astype(np.float64) / 10000
    nrm = np.frombuffer(b, dtype=np.int8, count=n * 12, offset=20).reshape(n, 12)[:, 6:9].astype(np.float64) / 127
    idx = np.frombuffer(b, dtype='<u4' if wide else '<u2', count=c, offset=20 + n * 12).astype(np.int64)
    return dict(b=b, n=n, c=c, ax=ax, wide=wide, p=p, nrm=nrm, m=raw[:, 9].astype(int), g=raw[:, 10].astype(int), spare=raw[:, 11].astype(int), idx=idx, raw=raw)

ROLE_NAME = {1: 'paint body', 2: 'glass', 3: 'wheel part (m3)', 4: 'trim', 5: 'dark plastic/liner', 6: 'metal', 7: 'alloy/rotor',
             8: 'lamp', 9: 'tail lamp', 10: 'tyre rubber', 12: 'fixed orange-red paint (shader m==12)', 13: 'amber lamp',
             14: 'dark gloss', 16: 'black plastic', 19: 'underbody', 25: 'plate area', 27: 'chrome', 28: 'licence plate (UV in normal)'}

def check(path):
    M = parse(path)
    I = M['idx']
    bad_idx = int((I >= M['n']).sum())
    T = I.reshape(-1, 3)
    ok = (T < M['n']).all(1)
    Tv = T[ok]
    rep = (Tv[:, 0] == Tv[:, 1]) | (Tv[:, 1] == Tv[:, 2]) | (Tv[:, 0] == Tv[:, 2])
    P = M['p'][Tv]
    area = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) / 2
    degen = int((rep | (area < 1e-10)).sum())
    nl = np.linalg.norm(M['nrm'], axis=1)
    zero_n = int((nl < 0.5).sum())
    # unique vertex records (12-byte identity)
    uniq = len(np.unique(M['raw'], axis=0))
    uniq_pos = len(np.unique(np.round(M['p'] * 10000).astype(int), axis=0))
    lo, hi = M['p'].min(0), M['p'].max(0)
    plate = M['m'] == 28
    plate_tris = int((M['m'][T[ok][:, 0]] == 28).sum())
    groups = sorted(set(M['g'].tolist()))
    roles = sorted(set(M['m'].tolist()))
    # per (group, role) triangle counts
    gr = {}
    tri_g = M['g'][T[ok][:, 0]]; tri_m = M['m'][T[ok][:, 0]]
    mixed = int(((M['g'][Tv] != tri_g[:, None]).any(1) | (M['m'][Tv] != tri_m[:, None]).any(1)).sum())
    for g, m in zip(tri_g, tri_m):
        gr[f'g{g}/role{m}'] = gr.get(f'g{g}/role{m}', 0) + 1
    # wheels
    wheels = {}
    for g in (1, 2, 3, 4):
        tv = M['p'][(M['g'] == g) & (M['m'] == 10)]
        allv = M['p'][M['g'] == g]
        cy = float((tv[:, 1].min() + tv[:, 1].max()) / 2); cz = float((tv[:, 2].min() + tv[:, 2].max()) / 2)
        r = float(np.hypot(tv[:, 1] - cy, tv[:, 2] - cz).max())
        wheels[g] = dict(tyreCentreY=round(cy, 4), tyreCentreZ=round(cz, 4), tyreRadius=round(r, 4),
                         tyreWidth=round(float(tv[:, 0].max() - tv[:, 0].min()), 4),
                         tyreX=[round(float(tv[:, 0].min()), 4), round(float(tv[:, 0].max()), 4)],
                         tyreCentreX=round(float((tv[:, 0].min() + tv[:, 0].max()) / 2), 4),
                         groupX=[round(float(allv[:, 0].min()), 4), round(float(allv[:, 0].max()), 4)],
                         tyreBottomZ=round(float(tv[:, 2].min()), 4))
    r12 = M['m'] == 12
    r12_groups = {}
    for g in sorted(set(M['g'][r12].tolist())):
        q = r12 & (M['g'] == g)
        r12_groups[f'g{g}'] = dict(verts=int(q.sum()), tris=int(((tri_m == 12) & (tri_g == g)).sum()),
                                  bbox=[[round(float(v), 4) for v in M['p'][q].min(0)], [round(float(v), 4) for v in M['p'][q].max(0)]])
    body = M['g'] == 0
    return dict(
        file=path, sha256=hashlib.sha256(M['b']).hexdigest(), bytes=len(M['b']),
        vertices=M['n'], uniqueVertexRecords=uniq, uniquePositions=uniq_pos, triangles=M['c'] // 3,
        indexType='uint32' if M['wide'] else 'uint16', headerAx=[round(float(v), 4) for v in M['ax']],
        groups=groups, roles=roles, spareValues=sorted(set(M['spare'].tolist())),
        bboxLo=[round(float(v), 4) for v in lo], bboxHi=[round(float(v), 4) for v in hi], bboxSize=[round(float(v), 4) for v in hi - lo],
        bodyBboxSize=[round(float(v), 4) for v in M['p'][body].max(0) - M['p'][body].min(0)],
        plate28=dict(vertices=int(plate.sum()), triangles=plate_tris),
        zeroNormals=zero_n, degenerateTris=degen, badIndices=bad_idx, mixedAttributeTris=mixed,
        role12=dict(vertices=int(r12.sum()), byGroup=r12_groups),
        wheels=wheels, groupRoleTris=dict(sorted(gr.items(), key=lambda kv: -kv[1])),
    )

if __name__ == '__main__':
    near, far, out = sys.argv[1:4]
    res = {'near': check(near), 'far': check(far)}
    open(out, 'w').write(json.dumps(res, indent=1, ensure_ascii=False))
    for lod, r in res.items():
        print(lod, 'verts', r['vertices'], 'uniq', r['uniqueVertexRecords'], 'tris', r['triangles'], r['indexType'], 'ax', r['headerAx'],
              'groups', r['groups'], 'plate', r['plate28'], 'zeroN', r['zeroNormals'], 'degen', r['degenerateTris'], 'badIdx', r['badIndices'],
              'role12', r['role12']['vertices'], 'bbox', r['bboxSize'])
