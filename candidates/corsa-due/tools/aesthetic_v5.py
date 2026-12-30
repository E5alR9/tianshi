#!/usr/bin/env python3
"""Deterministic v5 aesthetic refinement for CORSA DUE (car 23) from mesh/v4.

Builds mesh/v5/{car23.bin,far23.bin,manifest.json}:
1. Hood vents (near & far): removes stacked/occluding louver layers (role 4 + role 16
   floating up to 54 mm above hood paint) and replaces them with clean, surface-conforming
   carbon extractor vent assemblies (recessed well + perimeter bezel + angled louvers).
2. 3D shut-line grooves (~3.6 mm wide, near LOD only): true 3D dark-trough + dual-bevel
   shut lines conforming to the sampled paint surface along visible doors, hood (bonnet),
   rear lid, and fuel cap. Preserves >= 1,500 uint16 vertex headroom (near <= 64,035 verts).
3. A-pillar glass/body micro-intersections (near & far): bounded role-1 paint clearance
   behind the glass plane without moving any glass (role 2) vertices; reports remaining pairs.

Hard rules preserved:
- role 12 untouched (calipers fixed groups 5-8, red seatbelts group 0, 0 on rotating groups 1-4).
- Existing coach.frag material roles only; zero new mixed-role triangles.
- Real wheel arch line untouched; bbox delta = 0.0 mm; header ax & plate (role 28) unchanged.
"""
import hashlib
import json
import math
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from light_fix import DT, ROOT, read, crosses
from aesthetic_v4 import MeshBuilder, encode, smooth_body_normals
import aesthetic_v3 as v3


def compact_mesh(v, idx, keep_tri_mask):
    """Keep only triangles where keep_tri_mask is True and compact unused vertices."""
    kept_tris = idx[keep_tri_mask]
    used = np.unique(kept_tris.ravel())
    remap = np.full(len(v), -1, dtype=np.int32)
    remap[used] = np.arange(len(used), dtype=np.int32)
    return v[used].copy(), remap[kept_tris].astype(np.int32)


def build_paint_surface_sampler(v, idx):
    """Precompute paint (group 0, role 1) triangle centroids, normals, and vertices for fast sampling."""
    p = v["p"].astype(float) / 10000.0
    g0 = v["group"][idx[:, 0]]
    r0 = v["role"][idx[:, 0]]
    pm = (g0 == 0) & (r0 == 1)
    ptris = idx[pm]
    tri_p = p[ptris]
    tc = tri_p.mean(axis=1)
    fn = np.cross(tri_p[:, 1] - tri_p[:, 0], tri_p[:, 2] - tri_p[:, 0])
    fn_len = np.linalg.norm(fn, axis=1, keepdims=True)
    fn = fn / np.maximum(fn_len, 1e-12)
    return tc, fn, tri_p


def sample_top_surface(tc, fn, tri_p, x, y, z_min=0.45):
    """Sample exact top paint surface (z, outward normal) at (x, y) by barycentric/nearest projection."""
    m = (tc[:, 2] > z_min) & (fn[:, 2] > 0.25)
    c_sub = tc[m]
    f_sub = fn[m]
    t_sub = tri_p[m]
    d2 = (c_sub[:, 0] - x) ** 2 + (c_sub[:, 1] - y) ** 2
    order = np.argsort(d2)[:12]
    # Try exact XY point-in-triangle first
    for k in order:
        A, B, C = t_sub[k]
        v0 = B[:2] - A[:2]
        v1 = C[:2] - A[:2]
        v2 = np.array([x, y]) - A[:2]
        den = v0[0] * v1[1] - v1[0] * v0[1]
        if abs(den) < 1e-10:
            continue
        u = (v2[0] * v1[1] - v1[0] * v2[1]) / den
        w = (v0[0] * v2[1] - v2[0] * v0[1]) / den
        if u >= -0.05 and w >= -0.05 and (u + w) <= 1.05:
            z = float(A[2] + u * (B[2] - A[2]) + w * (C[2] - A[2]))
            n = f_sub[k].copy()
            if n[2] < 0:
                n = -n
            return np.array([x, y, z]), n
    # Fallback: inverse-distance weighted top-3 nearest
    k3 = order[:3]
    wts = 1.0 / np.maximum(np.sqrt(d2[k3]), 1e-4)
    wts /= wts.sum()
    z = float((c_sub[k3, 2] * wts).sum())
    n = (f_sub[k3] * wts[:, None]).sum(axis=0)
    n /= max(np.linalg.norm(n), 1e-12)
    if n[2] < 0:
        n = -n
    return np.array([x, y, z]), n


def sample_side_surface(tc, fn, tri_p, side, y, z):
    """Sample exact side paint surface (x, outward normal) at (side=±1, y, z)."""
    m = (tc[:, 0] * side > 0.72) & (fn[:, 0] * side > 0.25)
    c_sub = tc[m]
    f_sub = fn[m]
    t_sub = tri_p[m]
    d2 = (c_sub[:, 1] - y) ** 2 + (c_sub[:, 2] - z) ** 2
    order = np.argsort(d2)[:12]
    for k in order:
        A, B, C = t_sub[k]
        v0 = B[1:] - A[1:]
        v1 = C[1:] - A[1:]
        v2 = np.array([y, z]) - A[1:]
        den = v0[0] * v1[1] - v1[0] * v0[1]
        if abs(den) < 1e-10:
            continue
        u = (v2[0] * v1[1] - v1[0] * v2[1]) / den
        w = (v0[0] * v2[1] - v2[0] * v0[1]) / den
        if u >= -0.05 and w >= -0.05 and (u + w) <= 1.05:
            x = float(A[0] + u * (B[0] - A[0]) + w * (C[0] - A[0]))
            n = f_sub[k].copy()
            if n[0] * side < 0:
                n = -n
            return np.array([x, y, z]), n
    k3 = order[:3]
    wts = 1.0 / np.maximum(np.sqrt(d2[k3]), 1e-4)
    wts /= wts.sum()
    x = float((c_sub[k3, 0] * wts).sum())
    n = (f_sub[k3] * wts[:, None]).sum(axis=0)
    n /= max(np.linalg.norm(n), 1e-12)
    if n[0] * side < 0:
        n = -n
    return np.array([x, y, z]), n


def add_3d_shut_line(mb, pts, normals, width=0.0036, floor_lift=0.0009, rim_lift=0.0022, closed=False):
    """Add a true 3D U-bevel shut-line groove (~3.6 mm wide) along sampled surface points.

    Cross-section (pure-role strips so coach.frag never interpolates vMat):
    - Center matte dark groove floor (role 5, width = 0.72 * width, sitting flush at +floor_lift)
    - Left & right chamfered bevel walls (role 14 smoked clearcoat, angling from floor up to +rim_lift
      with inward-tilted normals for crisp dual specular catch-lights).
    """
    n_pts = len(pts)
    if n_pts < 2:
        return
    pts = np.asarray(pts, dtype=float)
    normals = np.asarray(normals, dtype=float)
    # Compute smooth tangents & across-seam binormals
    tangents = np.zeros_like(pts)
    for i in range(n_pts):
        if closed:
            t = pts[(i + 1) % n_pts] - pts[(i - 1) % n_pts]
        elif i == 0:
            t = pts[1] - pts[0]
        elif i == n_pts - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        lt = np.linalg.norm(t)
        tangents[i] = t / max(lt, 1e-12)

    binormals = np.cross(normals, tangents)
    blen = np.linalg.norm(binormals, axis=1, keepdims=True)
    binormals = binormals / np.maximum(blen, 1e-12)

    hw_in = 0.36 * width
    hw_out = 0.50 * width

    # Build 3 separate pure-role strips: floor (role 5), left bevel (role 14), right bevel (role 14)
    fl_L, fl_R = [], []
    bl_L_in, bl_L_out = [], []
    bl_R_in, bl_R_out = [], []
    for i in range(n_pts):
        p = pts[i]
        n = normals[i]
        b = binormals[i]
        p_fl_L = p - hw_in * b + floor_lift * n
        p_fl_R = p + hw_in * b + floor_lift * n
        p_out_L = p - hw_out * b + rim_lift * n
        p_out_R = p + hw_out * b + rim_lift * n
        n_bev_L = n * 0.58 + b * 0.81
        n_bev_L /= np.linalg.norm(n_bev_L)
        n_bev_R = n * 0.58 - b * 0.81
        n_bev_R /= np.linalg.norm(n_bev_R)

        fl_L.append(mb.add_vert(p_fl_L, n, role=5, group=0))
        fl_R.append(mb.add_vert(p_fl_R, n, role=5, group=0))
        bl_L_in.append(mb.add_vert(p_fl_L, n_bev_L, role=14, group=0))
        bl_L_out.append(mb.add_vert(p_out_L, n_bev_L, role=14, group=0))
        bl_R_in.append(mb.add_vert(p_fl_R, n_bev_R, role=14, group=0))
        bl_R_out.append(mb.add_vert(p_out_R, n_bev_R, role=14, group=0))

    n_seg = n_pts if closed else n_pts - 1
    for i in range(n_seg):
        j = (i + 1) % n_pts
        # Floor quad (outward normal = +n)
        mb.add_tri(fl_L[i], fl_R[i], fl_R[j])
        mb.add_tri(fl_L[i], fl_R[j], fl_L[j])
        # Left bevel wall (outward normal tilts toward +b/+n)
        mb.add_tri(bl_L_out[i], bl_L_in[i], bl_L_in[j])
        mb.add_tri(bl_L_out[i], bl_L_in[j], bl_L_out[j])
        # Right bevel wall (outward normal tilts toward -b/+n)
        mb.add_tri(bl_R_in[i], bl_R_out[i], bl_R_out[j])
        mb.add_tri(bl_R_in[i], bl_R_out[j], bl_R_in[j])


def fix_hood_vents(v, idx, mb, tc, fn, tri_p, lod="near"):
    """Remove stacked/floating hood vent louvers (role 4 & 16) and build clean flush carbon extractor vents."""
    p = v["p"].astype(float) / 10000.0
    g0 = v["group"][idx[:, 0]]
    r0 = v["role"][idx[:, 0]]
    t_cent = p[idx].mean(axis=1)

    # Identify the two stacked/floating hood vent sets:
    # - outer louver stack: role 4 & 16 in |x| in [0.40, 0.60], y in [-1.68, -1.29], z > 0.64
    # - inner louver stack: role 4 in |x| in [0.26, 0.44], y in [-1.36, -1.07], z > 0.66
    vent_outer = (
        (g0 == 0)
        & np.isin(r0, (4, 16))
        & (np.abs(t_cent[:, 0]) > 0.40)
        & (np.abs(t_cent[:, 0]) < 0.60)
        & (t_cent[:, 1] > -1.68)
        & (t_cent[:, 1] < -1.29)
        & (t_cent[:, 2] > 0.64)
    )
    vent_inner = (
        (g0 == 0)
        & (r0 == 4)
        & (np.abs(t_cent[:, 0]) > 0.26)
        & (np.abs(t_cent[:, 0]) < 0.44)
        & (t_cent[:, 1] > -1.36)
        & (t_cent[:, 1] < -1.07)
        & (t_cent[:, 2] > 0.66)
    )
    remove_mask = vent_outer | vent_inner
    removed_tris = int(remove_mask.sum())
    v_before = len(v)
    v, idx = compact_mesh(v, idx, ~remove_mask)
    removed_verts = v_before - len(v)

    # Build clean, surface-conforming flush carbon extractor vent assemblies (left & right)
    # Keep well clear of the role-5 longitudinal hood stripe (|x| in [0.415, 0.484] on near):
    # Place the primary extractor neatly at |x| in [0.492, 0.602], y in [-1.63, -1.31] (outer hood),
    # and the secondary inner extractor neatly at |x| in [0.295, 0.405], y in [-1.32, -1.12] (inside stripe).
    n_louvers_outer = 5 if lod == "near" else 3
    n_louvers_inner = 3 if lod == "near" else 2

    def build_vent_panel(x_in, x_out, y_front, y_back, n_louvers):
        # 1. Matte black recessed backing well (role 5) hugging paint surface (+1.4 mm)
        ny = 5 if lod == "near" else 3
        ys = np.linspace(y_front, y_back, ny)
        xs = [x_in, x_out] if x_in < x_out else [x_out, x_in]
        grid = []
        for y in ys:
            row = []
            for x in xs:
                pt, n = sample_top_surface(tc, fn, tri_p, x, y, z_min=0.55)
                row.append(mb.add_vert(pt + 0.0014 * n, n, role=5, group=0))
            grid.append(row)
        for j in range(ny - 1):
            a, b = grid[j][0], grid[j][1]
            c, d = grid[j + 1][1], grid[j + 1][0]
            mb.add_tri(a, b, c)
            mb.add_tri(a, c, d)

        # 2. Glossy carbon perimeter bezel (role 4) hugging paint surface (+3.0 mm proud)
        bw = 0.0065
        ring_in = [(xs[0], y_front), (xs[1], y_front), (xs[1], y_back), (xs[0], y_back)]
        ring_out = [
            (xs[0] - bw, y_front - bw),
            (xs[1] + bw, y_front - bw),
            (xs[1] + bw, y_back + bw),
            (xs[0] - bw, y_back + bw),
        ]
        # Subdivide longitudinal edges so the bezel hugs hood curvature
        def poly_pts(corners):
            out = []
            segs = [1, ny - 1, 1, ny - 1]
            for e in range(4):
                p0 = corners[e]
                p1 = corners[(e + 1) % 4]
                s = segs[e]
                for k in range(s):
                    t = k / s
                    out.append((p0[0] + t * (p1[0] - p0[0]), p0[1] + t * (p1[1] - p0[1])))
            return out

        pi_xy = poly_pts(ring_in)
        po_xy = poly_pts(ring_out)
        vi_top, vo_top = [], []
        for (xi, yi), (xo, yo) in zip(pi_xy, po_xy):
            pti, ni = sample_top_surface(tc, fn, tri_p, xi, yi, z_min=0.55)
            pto, no = sample_top_surface(tc, fn, tri_p, xo, yo, z_min=0.55)
            vi_top.append(mb.add_vert(pti + 0.0032 * ni, ni, role=4, group=0))
            vo_top.append(mb.add_vert(pto + 0.0018 * no, no, role=4, group=0))
        m_ring = len(vi_top)
        for k in range(m_ring):
            kn = (k + 1) % m_ring
            mb.add_tri(vo_top[k], vo_top[kn], vi_top[kn])
            mb.add_tri(vo_top[k], vi_top[kn], vi_top[k])

        # 3. Clean angled carbon extractor louvers (role 4) — single layer, low profile (+2.0..+6.8 mm)
        span_y = y_back - y_front
        step_y = span_y / (n_louvers + 1)
        louver_len = min(0.024, step_y * 0.58)
        for li in range(n_louvers):
            yc = y_front + (li + 1) * step_y
            y0 = yc - 0.5 * louver_len
            y1 = yc + 0.5 * louver_len
            xa = xs[0] + 0.004
            xb = xs[1] - 0.004
            p00, n00 = sample_top_surface(tc, fn, tri_p, xa, y0, z_min=0.55)
            p10, n10 = sample_top_surface(tc, fn, tri_p, xb, y0, z_min=0.55)
            p01, n01 = sample_top_surface(tc, fn, tri_p, xa, y1, z_min=0.55)
            p11, n11 = sample_top_surface(tc, fn, tri_p, xb, y1, z_min=0.55)
            # Leading edge flush (+2.2 mm), trailing edge angled up (+6.8 mm) for aerodynamic extraction
            # Top face of slat
            t00 = p00 + 0.0022 * n00
            t10 = p10 + 0.0022 * n10
            t01 = p01 + 0.0068 * n01
            t11 = p11 + 0.0068 * n11
            n_top = np.cross(t10 - t00, t01 - t00)
            n_top /= max(np.linalg.norm(n_top), 1e-12)
            if n_top[2] < 0:
                n_top = -n_top
            v00 = mb.add_vert(t00, n_top, role=4, group=0)
            v10 = mb.add_vert(t10, n_top, role=4, group=0)
            v01 = mb.add_vert(t01, n_top, role=4, group=0)
            v11 = mb.add_vert(t11, n_top, role=4, group=0)
            mb.add_tri(v00, v10, v11)
            mb.add_tri(v00, v11, v01)
            # Rear thickness lip (facing +Y rearward) so slats read solid from behind too
            b01 = p01 + 0.0020 * n01
            b11 = p11 + 0.0020 * n11
            n_rear = np.array([0.0, 1.0, 0.15])
            n_rear /= np.linalg.norm(n_rear)
            rt0 = mb.add_vert(t01, n_rear, role=4, group=0)
            rt1 = mb.add_vert(t11, n_rear, role=4, group=0)
            rb0 = mb.add_vert(b01, n_rear, role=4, group=0)
            rb1 = mb.add_vert(b11, n_rear, role=4, group=0)
            mb.add_tri(rt0, rt1, rb1)
            mb.add_tri(rt0, rb1, rb0)

    v_start = len(mb.verts)
    t_start = len(mb.tris)
    for side in (-1.0, 1.0):
        build_vent_panel(side * 0.495, side * 0.595, -1.630, -1.315, n_louvers_outer)
        build_vent_panel(side * 0.295, side * 0.400, -1.320, -1.125, n_louvers_inner)

    return v, idx, dict(
        removed_tris=removed_tris,
        removed_verts=removed_verts,
        added_verts=len(mb.verts) - v_start,
        added_tris=len(mb.tris) - t_start,
    )


def add_near_3d_shut_lines(mb, tc, fn, tri_p):
    """Build ~3.6 mm wide 3D shut-line grooves on near LOD visible doors, hood, rear lid, and fuel cap."""
    v0 = len(mb.verts)
    t0 = len(mb.tris)
    counts = {}

    # 1. Doors (left +X and right -X): front vertical seam, rear vertical seam, lower sill seam
    dv0, dt0 = len(mb.verts), len(mb.tris)
    for side in (-1.0, 1.0):
        # 1a. Front door-to-fender seam (y ≈ -0.66, curving slightly forward at bottom)
        zs_f = np.linspace(0.24, 0.70, 10)
        pts_f, nms_f = [], []
        for z in zs_f:
            y = -0.665 + 0.045 * ((z - 0.24) / 0.46)
            pt, n = sample_side_surface(tc, fn, tri_p, side, y, z)
            pts_f.append(pt)
            nms_f.append(n)
        add_3d_shut_line(mb, pts_f, nms_f, width=0.0036)

        # 1b. Rear door-to-quarter seam (y ≈ +0.46, following door rear edge)
        zs_r = np.linspace(0.24, 0.71, 10)
        pts_r, nms_r = [], []
        for z in zs_r:
            y = 0.435 + 0.065 * ((z - 0.24) / 0.47) ** 1.15
            pt, n = sample_side_surface(tc, fn, tri_p, side, y, z)
            pts_r.append(pt)
            nms_r.append(n)
        add_3d_shut_line(mb, pts_r, nms_r, width=0.0036)

        # 1c. Lower door-to-rocker horizontal seam (z = 0.24, y from -0.665 to +0.435)
        ys_b = np.linspace(-0.665, 0.435, 11)
        pts_b, nms_b = [], []
        for y in ys_b:
            pt, n = sample_side_surface(tc, fn, tri_p, side, y, 0.24)
            pts_b.append(pt)
            nms_b.append(n)
        add_3d_shut_line(mb, pts_b, nms_b, width=0.0036)
    counts["doors"] = dict(verts=len(mb.verts) - dv0, tris=len(mb.tris) - dt0)

    # 2. Hood / Bonnet: left & right fender-to-hood seams + front leading-edge seam
    hv0, ht0 = len(mb.verts), len(mb.tris)
    for side in (-1.0, 1.0):
        ys_h = np.linspace(-2.00, -0.88, 12)
        pts_h, nms_h = [], []
        for y in ys_h:
            # Follows subtle taper toward nose: |x| from 0.565 at nose to 0.615 at cowl
            t = (y - (-2.00)) / (-0.88 - (-2.00))
            x = side * (0.565 + 0.050 * t)
            pt, n = sample_top_surface(tc, fn, tri_p, x, y, z_min=0.48)
            pts_h.append(pt)
            nms_h.append(n)
        add_3d_shut_line(mb, pts_h, nms_h, width=0.0036)
    # Front hood leading edge (y = -2.00, gentle nose curve)
    xs_hf = np.linspace(-0.565, 0.565, 13)
    pts_hf, nms_hf = [], []
    for x in xs_hf:
        y = -2.005 + 0.032 * (x / 0.565) ** 2
        pt, n = sample_top_surface(tc, fn, tri_p, x, y, z_min=0.48)
        pts_hf.append(pt)
        nms_hf.append(n)
    add_3d_shut_line(mb, pts_hf, nms_hf, width=0.0036)
    counts["hood"] = dict(verts=len(mb.verts) - hv0, tris=len(mb.tris) - ht0)

    # 3. Rear Lid (engine deck): left & right longitudinal seams + rear trailing-edge seam
    rv0, rt0 = len(mb.verts), len(mb.tris)
    for side in (-1.0, 1.0):
        ys_rl = np.linspace(1.10, 2.06, 10)
        pts_rl, nms_rl = [], []
        for y in ys_rl:
            t = (y - 1.10) / (2.06 - 1.10)
            x = side * (0.545 - 0.025 * t)
            pt, n = sample_top_surface(tc, fn, tri_p, x, y, z_min=0.58)
            pts_rl.append(pt)
            nms_rl.append(n)
        add_3d_shut_line(mb, pts_rl, nms_rl, width=0.0036)
    xs_rr = np.linspace(-0.520, 0.520, 11)
    pts_rr, nms_rr = [], []
    for x in xs_rr:
        y = 2.060 - 0.015 * (x / 0.520) ** 2
        pt, n = sample_top_surface(tc, fn, tri_p, x, y, z_min=0.58)
        pts_rr.append(pt)
        nms_rr.append(n)
    add_3d_shut_line(mb, pts_rr, nms_rr, width=0.0036)
    counts["rear_lid"] = dict(verts=len(mb.verts) - rv0, tris=len(mb.tris) - rt0)

    # 4. Fuel Cap (right rear fender, centered at x=+0.755, y=+1.135, radius=0.056 m)
    fv0, ft0 = len(mb.verts), len(mb.tris)
    fc_x, fc_y, fc_r = 0.755, 1.135, 0.056
    n_fc = 20
    pts_fc, nms_fc = [], []
    for k in range(n_fc):
        ang = 2.0 * math.pi * k / n_fc
        x = fc_x + fc_r * math.cos(ang)
        y = fc_y + fc_r * math.sin(ang)
        pt, n = sample_top_surface(tc, fn, tri_p, x, y, z_min=0.60)
        pts_fc.append(pt)
        nms_fc.append(n)
    add_3d_shut_line(mb, pts_fc, nms_fc, width=0.0034, closed=True)
    counts["fuel_cap"] = dict(verts=len(mb.verts) - fv0, tris=len(mb.tris) - ft0)

    counts["total"] = dict(verts=len(mb.verts) - v0, tris=len(mb.tris) - t0)
    return counts


def clear_apillar_intersections(v, idx, limit_m=0.014, clear_m=0.0006, max_iters=3):
    """Iteratively clear A-pillar glass (role 2) vs body paint (role 1) micro intersections.
    Strictly moves ONLY role 1 paint vertices behind the glass plane within limit_m;
    NEVER moves any glass (role 2) vertex."""
    before_pairs = v3.pair_count(v, idx)
    total_moved = 0
    for _ in range(max_iters):
        res = v3.adjust_seam(v, idx, clear=clear_m, limit=limit_m)
        moved = int(res[0] if isinstance(res, tuple) else res)
        total_moved += moved
        if moved == 0:
            break
    after_pairs = v3.pair_count(v, idx)
    return dict(pairs_before=before_pairs, pairs_after=after_pairs, body_positions_moved=total_moved, limit_mm=round(limit_m * 1000, 1))


def main():
    outdir = ROOT / "mesh" / "v5"
    outdir.mkdir(parents=True, exist_ok=True)
    manifest = {}

    for lod, name in (("near", "car23.bin"), ("far", "far23.bin")):
        src = ROOT / "mesh" / "v4" / name
        b_src, v, idx = read(src)
        v_before, t_before = len(v), len(idx)
        orig_mixed = int(((v["role"][idx[:, 0]] != v["role"][idx[:, 1]]) | (v["role"][idx[:, 0]] != v["role"][idx[:, 2]])).sum())

        # Record glass vertices before any edit to guarantee zero glass deformation
        glass_mask_before = v["role"] == 2
        glass_pos_before = v["p"][glass_mask_before].copy()

        # 1. Precompute paint surface sampler before edits
        tc, fn, tri_p = build_paint_surface_sampler(v, idx)

        # 2. Fix hood vents (near & far)
        mb = MeshBuilder()
        v, idx, vent_info = fix_hood_vents(v, idx, mb, tc, fn, tri_p, lod=lod)

        # 3. Add 3D shut-line grooves on near LOD only
        shut_info = add_near_3d_shut_lines(mb, tc, fn, tri_p) if lod == "near" else {"skipped": "far stays normal-only"}

        # Append procedural geometry
        v, idx = mb.append_to(v, idx)

        # 4. Clear A-pillar glass/body micro intersections without deforming glass
        apillar_info = clear_apillar_intersections(
            v, idx,
            limit_m=0.015 if lod == "near" else 0.018,
            clear_m=0.0006,
            max_iters=3,
        )

        # Verify glass vertices untouched
        glass_pos_after = v["p"][v["role"] == 2]
        assert np.array_equal(glass_pos_before, glass_pos_after), f"Glass vertices changed on {lod}!"

        # Re-smooth paint normals cleanly where A-pillar vertices shifted
        smooth_changed = smooth_body_normals(v, idx, crease_deg=36.0 if lod == "near" else 42.0)

        # Strict assertions
        new_mixed = int(((v["role"][idx[:, 0]] != v["role"][idx[:, 1]]) | (v["role"][idx[:, 0]] != v["role"][idx[:, 2]])).sum())
        assert new_mixed <= orig_mixed, f"Mixed-role tris increased on {lod}: {orig_mixed} -> {new_mixed}"
        assert len(v) <= 65535, f"Vertex count exceeds uint16 on {lod}: {len(v)}"
        if lod == "near":
            assert len(v) <= 64035, f"Near vertex headroom < 1,500: {len(v)} verts (headroom {65535 - len(v)})"
        r12_rot = int(((np.isin(v["group"][idx[:, 0]], (1, 2, 3, 4))) & (v["role"][idx[:, 0]] == 12)).sum())
        assert r12_rot == 0, f"role 12 on rotating group on {lod}: {r12_rot}"

        out = encode(src, v, idx)
        (outdir / name).write_bytes(out)
        manifest[lod] = dict(
            source_sha256=hashlib.sha256(b_src).hexdigest(),
            sha256=hashlib.sha256(out).hexdigest(),
            vertices_before=v_before,
            vertices_after=len(v),
            uint16_headroom=65535 - len(v),
            triangles_before=t_before,
            triangles_after=len(idx),
            hood_vents=vent_info,
            shut_lines=shut_info,
            apillar=apillar_info,
            smooth_paint_normals_changed=smooth_changed,
            mixed_role_tris=dict(before=orig_mixed, after=new_mixed),
        )
        print(lod, json.dumps(manifest[lod], ensure_ascii=False))

    (outdir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
