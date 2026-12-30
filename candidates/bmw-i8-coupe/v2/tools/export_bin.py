#!/usr/bin/env python3
"""Export deterministic game .bin files (near/mid/far) from parts.json and run binary QA.

Usage:
  python3 export_bin.py <out_dir> <data_dir>
"""
import csv, hashlib, json, struct, sys
from pathlib import Path
import numpy as np

OUT = Path(sys.argv[1]).resolve()
DATA = Path(sys.argv[2]).resolve()
DATA.mkdir(parents=True, exist_ok=True)

AX_FRONT = 1.400
AX_REAR  = 1.400
HEADER_R = 0.351125  # mean of 0.35150 (front) and 0.35075 (rear)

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
        # Drop any triangle that quantizes to degenerate at 0.1 mm resolution
        P_q = np.rint(V * 10000.0)
        Tq = P_q[F]
        aq = np.linalg.norm(np.cross(Tq[:, 1] - Tq[:, 0], Tq[:, 2] - Tq[:, 0]), axis=1)
        keep = aq > 0.5  # > 0.5 * 1e-8 m^2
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
        # Ensure no zero normal after int8 quantization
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
    out_file = OUT / f'BMW-i8-v2-{lod}.bin'
    out_file.write_bytes(B_bytes)

    # Full binary verification
    groups = sorted(set(map(int, U['group'])))
    roles = sorted(set(map(int, U['role'])))
    assert groups == list(range(9)), f"{lod} missing groups: {groups}"
    tris_idx = ind.reshape(-1, 3)
    r12_tri_mask = np.any(U['role'][tris_idx] == 12, axis=1)
    r12_by_group = {}
    for g in range(9):
        gm = np.all(U['group'][tris_idx] == g, axis=1)
        r12_by_group[str(g)] = int(np.sum(r12_tri_mask & gm))
    r12_rotating = sum(r12_by_group[str(g)] for g in (1, 2, 3, 4))
    r12_calipers = sum(r12_by_group[str(g)] for g in (5, 6, 7, 8))
    assert r12_rotating == 0, f"{lod} has role 12 on rotating wheels: {r12_rotating}"
    assert r12_calipers > 0, f"{lod} missing role 12 on orange calipers" 
    reg_v = int(np.sum(U['role'] == 28))
    reg_t = int(np.sum(np.all(U['role'][ind.reshape(-1, 3)] == 28, axis=1)))
    assert reg_v == 8 and reg_t == 4, f"{lod} plate mismatch: {reg_v}v/{reg_t}t"
    nl = np.linalg.norm(U['n'].astype(float) / 127.0, axis=1)
    zero_n = int(np.sum(nl < 0.5))
    P_bin = U['p'].astype(float) / 10000.0
    T_bin = P_bin[ind.reshape(-1, 3)]
    areas = np.linalg.norm(np.cross(T_bin[:, 1] - T_bin[:, 0], T_bin[:, 2] - T_bin[:, 0]), axis=1)
    degen = int(np.sum(areas < 1e-10))
    bad_idx = int(np.sum((ind < 0) | (ind >= nverts)))
    assert zero_n == 0 and degen == 0 and bad_idx == 0, f"{lod} bad geo: {zero_n}/{degen}/{bad_idx}"

    bmin = P_bin.min(0).round(5).tolist()
    bmax = P_bin.max(0).round(5).tolist()
    rec = dict(
        file=out_file.name,
        vertices=nverts,
        triangles=nidx // 3,
        index_type='uint32' if wide else 'uint16',
        bytes=len(B_bytes),
        sha256=hashlib.sha256(B_bytes).hexdigest(),
        header_axles_m=[AX_FRONT, AX_REAR],
        header_radius_m=HEADER_R,
        physical_radii_m=[0.35150, 0.35075],
        groups=groups,
        roles=roles,
        role12_present=(12 in roles),
        role12_tris_by_group=r12_by_group,
        role12_tris_calipers=r12_calipers,
        role12_tris_rotating_wheels=r12_rotating,
        registration_vertices=reg_v,
        registration_triangles=reg_t,
        zero_normals=zero_n,
        degenerate_tris=degen,
        bad_indices=bad_idx,
        bounds_min_m=bmin,
        bounds_max_m=bmax,
        size_lwh_m=[round(bmax[1]-bmin[1], 5), round(bmax[0]-bmin[0], 5), round(bmax[2]-bmin[2], 5)],
        fleet_id='待分配',
    )
    bin_qa[lod] = rec
    stats_rows.append(dict(
        lod=lod, vertices=nverts, triangles=nidx // 3, index_type=rec['index_type'],
        bytes=len(B_bytes), zero_normals=zero_n, degenerate_tris=degen, bad_indices=bad_idx,
        role12_caliper_tris=r12_calipers, role12_rot_tris=r12_rotating, reg_verts=reg_v, reg_tris=reg_t, sha256=rec['sha256']
    ))
    print(f"[export_bin] {lod}: verts={nverts} ({rec['index_type']}), tris={nidx//3}, bytes={len(B_bytes)}, sha256={rec['sha256'][:16]}...", flush=True)

(DATA / 'binary-qa.json').write_text(json.dumps(bin_qa, indent=2) + '\n')
with (DATA / 'lod-stats.csv').open('w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(stats_rows[0].keys()))
    w.writeheader(); w.writerows(stats_rows)
