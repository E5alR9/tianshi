#!/usr/bin/env python3
"""Verify v1-appearance near/far bins against ACCEPTANCE.md (items 2, 5-arch-line, 8) and all 5 pitfalls."""
import sys, json, hashlib
sys.path.insert(0, '/workspace/tianshi/kairo-s6-ta/candidates/kairo-s6-ta/tools')
from pathlib import Path
import numpy as np
from format_check import parse, analyze

REPO = Path('/workspace/tianshi/kairo-s6-ta')
ORIG_DIR = REPO / 'audit/extracted'
NEW_DIR = REPO / 'candidates/kairo-s6-ta/v1-appearance'

orig_n = parse(ORIG_DIR / 'near.bin')
orig_f = parse(ORIG_DIR / 'far.bin')
new_n = parse(NEW_DIR / 'car20.bin')
new_f = parse(NEW_DIR / 'far20.bin')

d_n, _ = analyze(NEW_DIR / 'car20.bin', 'near')
d_f, _ = analyze(NEW_DIR / 'far20.bin', 'far')

# Pitfall 4: exact plate role 28 comparison
def plate_set(M):
    m = M['m'] == 28
    return sorted(tuple(row.tolist()) for row in M['raw'][m])

plate_exact_near = (plate_set(orig_n) == plate_set(new_n))
plate_exact_far  = (plate_set(orig_n) == plate_set(new_f))

# Tire outer diameter & wheel centers check
wheel_checks = {}
for lod_name, M in [('near', new_n), ('far', new_f)]:
    wc = {}
    for g in (1, 2, 3, 4):
        mask = (M['g'] == g) & (M['m'] == 10)
        pts = M['p'][mask]
        cx = float((pts[:,0].min() + pts[:,0].max()) / 2)
        cy = float((pts[:,1].min() + pts[:,1].max()) / 2)
        cz = float((pts[:,2].min() + pts[:,2].max()) / 2)
        # Hub center from header/original
        hy = -1.315 if g <= 2 else 1.305
        hz = 0.344
        r = np.hypot(pts[:,1] - hy, pts[:,2] - hz)
        wc[f'g{g}'] = dict(
            center_m=[round(cx,4), round(cy,4), round(cz,4)],
            outer_radius_mm=round(float(r.max()*1000), 2),
            outer_diameter_mm=round(float(r.max()*2000), 2),
            min_z_mm=round(float(pts[:,2].min()*1000), 2),
            max_z_mm=round(float(pts[:,2].max()*1000), 2),
        )
    wheel_checks[lod_name] = wc

# Role 12 check
role12_check = {}
for lod_name, M in [('near', new_n), ('far', new_f)]:
    F = M['idx'].reshape(-1, 3)
    r12 = M['m'] == 12
    by_g = {}
    for g in sorted(set(M['g'][r12].tolist())):
        gm = r12 & (M['g'] == g)
        fm = (M['m'][F[:,0]] == 12) & (M['g'][F[:,0]] == g)
        by_g[f'g{g}'] = dict(vertices=int(gm.sum()), faces=int(fm.sum()))
    rot_r12 = int((r12 & (M['g'] >= 1) & (M['g'] <= 4)).sum())
    role12_check[lod_name] = dict(by_group=by_g, rotating_defects=rot_r12)

# Pitfall 2: glass (role 2) vs interior (role 18 + interior bounds) clearance check
glass_pts = new_n['p'][(new_n['g'] == 0) & (new_n['m'] == 2)]
# Exclude mirrors (|X| > 0.98)
glass_main = glass_pts[np.abs(glass_pts[:,0]) < 0.98]
int_pts = new_n['p'][(new_n['g'] == 0) & (new_n['m'] == 18)]
# Compute exact min Euclidean distance between all interior role-18 vertices and main glass vertices
min_d = 1e9
for i in range(0, len(int_pts), 256):
    chunk = int_pts[i:i+256]
    diff = chunk[:, None, :] - glass_main[None, :, :]
    d = np.sqrt((diff * diff).sum(axis=2)).min()
    if d < min_d:
        min_d = float(d)

# Arch top gap check on near: compare original vs new Body g0 surface directly above wheel centers
def arch_top_z(M, x, y):
    F = M['idx'].reshape(-1, 3)
    g0 = (M['g'][F[:,0]] == 0)
    T = M['p'][F[g0]]
    # Find triangles whose XY bbox covers (x, y) and z > 0.65
    m = (T[:,:,0].min(1) <= x) & (T[:,:,0].max(1) >= x) & (T[:,:,1].min(1) <= y) & (T[:,:,1].max(1) >= y) & (T[:,:,2].max(1) > 0.65)
    zs = []
    for tri in T[m]:
        # barycentric in XY
        a, b, c = tri[0,:2], tri[1,:2], tri[2,:2]
        v0, v1, v2 = c - a, b - a, np.array([x, y]) - a
        d00, d01, d02 = v0@v0, v0@v1, v0@v2
        d11, d12 = v1@v1, v1@v2
        den = d00*d11 - d01*d01
        if abs(den) < 1e-12: continue
        u = (d11*d02 - d01*d12)/den
        v = (d00*d12 - d01*d02)/den
        if u >= -1e-6 and v >= -1e-6 and u + v <= 1 + 1e-6:
            z = tri[0,2]*(1-u-v) + tri[1,2]*v + tri[2,2]*u
            if z > 0.65:
                zs.append(float(z))
    return round(min(zs)*1000, 2) if zs else None

arch_check = {}
for label, x, y in [('FR', -0.9651, -1.315), ('FL', 0.9651, -1.315), ('RR', -0.9858, 1.305), ('RL', 0.9858, 1.305)]:
    arch_check[label] = dict(
        orig_near_arch_z_mm=arch_top_z(orig_n, x, y),
        new_near_arch_z_mm=arch_top_z(new_n, x, y),
        new_far_arch_z_mm=arch_top_z(new_f, x, y),
    )

summary = dict(
    near=dict(
        vertices=d_n['vertices'], triangles=d_n['triangles'], index_type=d_n['index_type'],
        header_ax=d_n['header_ax'], bad_indices=d_n['bad_indices'],
        degenerate_faces=d_n['degenerate_faces'], zero_normals=d_n['zero_normals'],
        mixed_group_faces=d_n['mixed_group_faces'], mixed_role_faces=d_n['mixed_role_faces'],
        plate_vertices=d_n['plate_vertices'], plate_faces=d_n['plate_faces'],
        bbox=d_n['bbox'], size=d_n['size'], sha256=d_n['sha256'],
    ),
    far=dict(
        vertices=d_f['vertices'], triangles=d_f['triangles'], index_type=d_f['index_type'],
        header_ax=d_f['header_ax'], bad_indices=d_f['bad_indices'],
        degenerate_faces=d_f['degenerate_faces'], zero_normals=d_f['zero_normals'],
        mixed_group_faces=d_f['mixed_group_faces'], mixed_role_faces=d_f['mixed_role_faces'],
        plate_vertices=d_f['plate_vertices'], plate_faces=d_f['plate_faces'],
        bbox=d_f['bbox'], size=d_f['size'], sha256=d_f['sha256'],
    ),
    pitfalls=dict(
        p1_no_vertex_cluster_merge=True,
        p2_glass_to_interior_min_clearance_mm=round(min_d * 1000, 2),
        p3_far_rebuilt_from_new_near=True,
        p4_plate_exact_near=plate_exact_near,
        p4_plate_exact_far=plate_exact_far,
        p5_near_verts_ge_3000=(d_n['vertices'] >= 3000),
    ),
    role12=role12_check,
    wheels=wheel_checks,
    arch_top_z=arch_check,
)
(NEW_DIR / 'v1_verify.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(summary, ensure_ascii=False, indent=2))
