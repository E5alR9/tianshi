#!/usr/bin/env python3
"""
Exact 360-deg (144-step, 2.5 deg) rotating wheel (g1..g4, ALL materials: rim m7,
spokes, lip m6, barrel m3, rotor/hat m4/m11/m16, tire m10/m5) vs fixed caliper
(g5..g8) triangle-triangle BVH intersection & minimum distance checker.
Matches coach.vert rotation about hub (hx, y = -ax_f / +ax_r, z = ax_rad) around X axis.
"""
import sys, os, math, json, struct
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

def parse_bin(path):
    b = open(path, 'rb').read()
    n, c = struct.unpack_from('<II', b, 0)
    ax = struct.unpack_from('<fff', b, 8)
    wide = len(b) == 20 + n * 12 + c * 4
    raw = np.frombuffer(b, dtype=np.uint8, count=n * 12, offset=20).reshape(n, 12)
    p = np.frombuffer(b, dtype='<i2', count=n * 6, offset=20).reshape(n, 6)[:, :3].astype(np.float64) / 10000.0
    m = raw[:, 9].astype(int)
    g = raw[:, 10].astype(int)
    idx = np.frombuffer(b, dtype='<u4' if wide else '<u2', count=c, offset=20 + n * 12).astype(np.int64).reshape(-1, 3)
    return dict(ax=ax, p=p, m=m, g=g, idx=idx)

def min_dist_between_meshes(bvh_a, pts_b, bvh_b, pts_a):
    dmin = 1e9
    for pt in pts_b:
        loc, nor, idx, d = bvh_a.find_nearest(pt)
        if d is not None and d < dmin:
            dmin = d
    for pt in pts_a:
        loc, nor, idx, d = bvh_b.find_nearest(pt)
        if d is not None and d < dmin:
            dmin = d
    return dmin

def check_bin(label, path, steps=144):
    M = parse_bin(path)
    ax_f, ax_r, ax_rad = M['ax']
    I = M['idx']
    G = M['g'][I[:, 0]]
    MM = M['m'][I[:, 0]]
    P = M['p']
    out = {"label": label, "path": path, "steps": steps, "wheels": {}, "all_zero": True}

    print(f"=== {label} ({os.path.basename(path)}) ===")
    for g in (1, 2, 3, 4):
        cg = g + 4
        hy = -ax_f if g in (1, 2) else ax_r
        hz = ax_rad

        w_sel = (G == g)
        c_sel = (G == cg)
        w_tris = I[w_sel]
        w_mats = MM[w_sel]
        c_tris = I[c_sel]

        # Local compact vertex arrays for wheel and caliper
        w_u, w_inv = np.unique(w_tris, return_inverse=True)
        w_tris_loc = w_inv.reshape(-1, 3).tolist()
        w_pts0 = P[w_u]

        c_u, c_inv = np.unique(c_tris, return_inverse=True)
        c_tris_loc = c_inv.reshape(-1, 3).tolist()
        c_pts = [Vector(p) for p in P[c_u]]
        c_bvh = BVHTree.FromPolygons(c_pts, c_tris_loc)

        # Caliper bounds for reporting
        cp_np = P[c_u]
        cr = np.hypot(cp_np[:, 1] - hy, cp_np[:, 2] - hz)
        cal_bounds = {
            "verts": int(len(c_u)),
            "tris": int(len(c_tris)),
            "x_range": [round(float(cp_np[:,0].min()), 4), round(float(cp_np[:,0].max()), 4)],
            "r_range": [round(float(cr.min()), 4), round(float(cr.max()), 4)],
            "y_range": [round(float(cp_np[:,1].min()), 4), round(float(cp_np[:,1].max()), 4)],
            "z_range": [round(float(cp_np[:,2].min()), 4), round(float(cp_np[:,2].max()), 4)],
        }

        dy0 = w_pts0[:, 1] - hy
        dz0 = w_pts0[:, 2] - hz
        wx0 = w_pts0[:, 0]

        hit_poses = 0
        total_pairs = 0
        mat_hits = {}
        min_clear_m = 1e9
        sample_hit_xr = None

        # Check 144 angles (0, 2.5, ..., 357.5 deg) - exact coach.vert X-axis spin around (hy, hz)
        for k in range(steps):
            ang = 2.0 * math.pi * k / steps
            cs, sn = math.cos(ang), math.sin(ang)
            wy = hy + dy0 * cs - dz0 * sn
            wz = hz + dy0 * sn + dz0 * cs
            w_vecs = [Vector((float(wx0[i]), float(wy[i]), float(wz[i]))) for i in range(len(w_u))]
            w_bvh = BVHTree.FromPolygons(w_vecs, w_tris_loc)
            ov = w_bvh.overlap(c_bvh)
            if ov:
                hit_poses += 1
                total_pairs += len(ov)
                min_clear_m = 0.0
                for wt_i, ct_i in ov:
                    m_id = int(w_mats[wt_i])
                    mat_hits[f"m{m_id}"] = mat_hits.get(f"m{m_id}", 0) + 1
                    if sample_hit_xr is None:
                        tri = w_tris_loc[wt_i]
                        cx_h = sum(w_vecs[vi].x for vi in tri) / 3.0
                        cy_h = sum(w_vecs[vi].y for vi in tri) / 3.0
                        cz_h = sum(w_vecs[vi].z for vi in tri) / 3.0
                        sample_hit_xr = (f"m{m_id}", round(cx_h, 4), round(math.hypot(cy_h - hy, cz_h - hz), 4))
            else:
                # Sample exact min distance every 6th step (or all steps if fast)
                if k % 3 == 0:
                    d = min_dist_between_meshes(c_bvh, w_vecs, w_bvh, c_pts)
                    if d < min_clear_m:
                        min_clear_m = d

        # If 0 hits, also check remaining steps for exact min distance across all 144 poses
        if hit_poses == 0:
            for k in range(steps):
                if k % 3 == 0:
                    continue
                ang = 2.0 * math.pi * k / steps
                cs, sn = math.cos(ang), math.sin(ang)
                wy = hy + dy0 * cs - dz0 * sn
                wz = hz + dy0 * sn + dz0 * cs
                w_vecs = [Vector((float(wx0[i]), float(wy[i]), float(wz[i]))) for i in range(len(w_u))]
                w_bvh = BVHTree.FromPolygons(w_vecs, w_tris_loc)
                d = min_dist_between_meshes(c_bvh, w_vecs, w_bvh, c_pts)
                if d < min_clear_m:
                    min_clear_m = d

        if hit_poses > 0:
            out["all_zero"] = False
        out["wheels"][f"g{g}_vs_g{cg}"] = {
            "hit_poses": hit_poses,
            "total_poses": steps,
            "total_overlap_pairs": total_pairs,
            "min_clear_mm": round(min_clear_m * 1000.0, 2),
            "hit_materials": mat_hits,
            "sample_hit_xr": sample_hit_xr,
            "caliper_bounds": cal_bounds,
        }
        print(f"  g{g} vs g{cg}: hit_poses={hit_poses}/{steps}, pairs={total_pairs}, min_clear={min_clear_m*1000:.2f}mm, mats={mat_hits}, sample={sample_hit_xr}, cal_x={cal_bounds['x_range']}, cal_r={cal_bounds['r_range']}")
    return out

if __name__ == "__main__":
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    results = []
    for i in range(0, len(argv), 2):
        if argv[i] == "--out":
            continue
        results.append(check_bin(argv[i], argv[i+1]))
    if "--out" in argv:
        out_p = argv[argv.index("--out") + 1]
        with open(out_p, "w") as fp:
            json.dump(results, fp, indent=2)
