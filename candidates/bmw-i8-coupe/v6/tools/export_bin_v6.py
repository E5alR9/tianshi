#!/usr/bin/env python3
"""Export deterministic game .bin files (near/mid/far) for BMW i8 v6 from parts.json."""
import csv, hashlib, json, struct, sys
from pathlib import Path
import numpy as np

OUT = Path(sys.argv[1]).resolve()
DATA = Path(sys.argv[2]).resolve()
DATA.mkdir(parents=True, exist_ok=True)

AX_FRONT = 1.400
AX_REAR  = 1.400
HEADER_R = 0.351125

def corner_normals(V, F, smooth):
    T = V[F]
    C = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    L = np.linalg.norm(C, axis=1, keepdims=True)
    U = C / np.maximum(L, 1e-12)
    if not smooth:
        return np.repeat(U, 3, axis=0)
    inc = [[] for _ in range(len(V))]
    for j, t in enumerate(F):
        for k in t:
            inc[int(k)].append(j)
    out = np.empty((len(F) * 3, 3), dtype=np.float64)
    idx = 0
    for j, t in enumerate(F):
        n = U[j]
        for k in t:
            a = inc[int(k)]
            Ua = U[a]
            good = (Ua @ n) > 0.68
            v = C[np.array(a)[good]].sum(0)
            nv = np.linalg.norm(v)
            out[idx] = v / nv if nv > 1e-12 else n
            idx += 1
    return out

D = np.dtype([('p', '<i2', (3,)), ('n', 'i1', (3,)), ('role', 'u1'), ('group', 'u1'), ('pad', 'u1')])

bin_qa = {}
stats_rows = []
for lod in ('near', 'mid', 'far'):
    parts = json.loads((OUT / lod / 'parts.json').read_text())
    blocks = []
    for q in parts:
        V = np.array(q['vertices'], dtype=np.float64)
        F = np.array(q['faces'], dtype=np.int64)
        if len(F) == 0:
            continue
        P_q = np.rint(V * 10000.0)
        Tq = P_q[F]
        aq = np.linalg.norm(np.cross(Tq[:, 1] - Tq[:, 0], Tq[:, 2] - Tq[:, 0]), axis=1)
        keep = aq > 0.5
        if not np.all(keep):
            F = F[keep]
            if len(F) == 0:
                continue
        a = np.zeros(F.size, dtype=D)
        a['p'] = P_q[F.ravel()].astype('<i2')
        a['role'] = q['role']
        a['group'] = q['group']
        if q['role'] == 28:
            uv = np.array(q['uv'], dtype=np.float64)[F.ravel()]
            sign = np.sign(V[:, 1].mean())
            N = np.column_stack([2.0 * uv[:, 0] - 1.0, np.full(len(uv), sign), 1.0 - 2.0 * uv[:, 1]])
        else:
            N = corner_normals(V, F, q['smooth'])
        Nq = np.rint(np.clip(N, -1.0, 1.0) * 127.0).astype('i1')
        nl = np.linalg.norm(Nq.astype(np.float64), axis=1)
        bad_n = nl < 64.0
        if np.any(bad_n):
            Nq[bad_n] = np.array([0, 0, 127], dtype='i1')
        a['n'] = Nq
        blocks.append(a)

    A = np.concatenate(blocks)
    U, I = np.unique(A, return_inverse=True)
    nverts = int(len(U))
    nidx = int(len(I))
    assert nidx % 3 == 0
    wide = nverts > 65535
    if lod == 'far':
        assert not wide, f"far exceeded uint16 limit: {nverts}"
    ind = I.ravel().astype('<u4' if wide else '<u2')
    header = struct.pack('<IIfff', nverts, nidx, AX_FRONT, AX_REAR, HEADER_R)
    B_bytes = header + U.tobytes() + ind.tobytes()
    out_file = OUT / f'BMW-i8-v6-{lod}.bin'
    out_file.write_bytes(B_bytes)

    groups = sorted(set(map(int, U['group'])))
    roles = sorted(set(map(int, U['role'])))
    assert groups == list(range(9)), f"{lod} missing groups: {groups}"
    tris_idx = ind.reshape(-1, 3)
    r12_tri_mask = np.any(U['role'][tris_idx] == 12, axis=1)
    r12_by_group = {str(g): int(np.sum(r12_tri_mask & np.all(U['group'][tris_idx] == g, axis=1))) for g in range(9)}
    assert sum(r12_by_group[str(g)] for g in (1, 2, 3, 4)) == 0
    sha = hashlib.sha256(B_bytes).hexdigest()
    P_m = U['p'].astype(np.float64) / 10000.0
    bin_qa[lod] = dict(
        file=out_file.name, bytes=len(B_bytes), sha256=sha,
        vertices=nverts, triangles=nidx // 3, index='uint32' if wide else 'uint16',
        groups=groups, roles=roles, role12_by_group=r12_by_group,
        bbox_min=P_m.min(0).round(4).tolist(), bbox_max=P_m.max(0).round(4).tolist(),
    )
    stats_rows.append(dict(lod=lod, vertices=nverts, triangles=nidx // 3,
                           index='uint32' if wide else 'uint16', bytes=len(B_bytes), sha256=sha))
    print(f"[export_bin_v6] {lod}: verts={nverts}, tris={nidx//3}, idx={'u32' if wide else 'u16'}, sha256={sha[:12]}", flush=True)

(DATA / 'bin_qa.json').write_text(json.dumps(bin_qa, indent=2) + '\n')
with (DATA / 'v6_stats.csv').open('w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=['lod', 'vertices', 'triangles', 'index', 'bytes', 'sha256'])
    w.writeheader()
    w.writerows(stats_rows)
