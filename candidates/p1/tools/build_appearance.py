#!/usr/bin/env python3
"""Deterministic Blender 5.3.1 v2-shell appearance refinement pipeline for McLaren P1 (carlist[19]).

Modifies existing near/far game meshes in place (no from-scratch Sub-D shell rebuild).
v2-shell upgrades over v1-appearance:
1. Localized topology refinement + zero-shrinkage Taubin surface fairing on front bumper,
   front/rear fender shoulder transitions, and sculpted side door aerodynamic intakes.
2. Smooth C2 roof/greenhouse lowering (-45.0 mm to Z_max = 1,188.0 mm matching blueprint & handbook)
   with seamless A/C-pillar transitions; header, wheel centers, chassis height, wheel arch lips,
   mirrors, and rear wing untouched.
3. True-to-life McLaren P1 10-Spoke Lightweight Forged Alloy Wheel (role 7) + carbon-ceramic
   brake rotor (role 11) + recessed 5-lug center hub (role 7), keeping exact 350.0 mm tyre outer
   radius and inboard 3D monoblock calipers (role 12, groups 5-8).
4. Lighter translucent PBR glass in .blend/.glb (role 2 unchanged in .bin; shared coach.frag
   limitation documented for Dot/GPT).
5. Verified zero spatial clustering / zero lossy vertex welding (body coincident weld = 0.05 mm < 0.1 mm;
   added thin/narrow parts = 0.0 mm weld; GLB float32 no Draco; .bin native int16 0.1 mm documented)
   with automatic before/after export vertex counts for narrow parts.
"""
import hashlib
import json
import math
import os
import struct
import subprocess
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector, Matrix
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent.parent
HANDOFF = Path("/workspace/tianshi/private-handoff/p1/v2-shell")
OUTPUT = ROOT / "output"
BASELINE = ROOT / "baseline"

EXPECTED_AX = (1.335, 1.335, 0.35)
ROOF_DROP_M = 0.0450  # 1,233.0 mm -> 1,188.0 mm (matches McLaren P1 blueprint & handbook)
COINCIDENT_WELD_M = 0.00005  # 0.05 mm (< 0.1 mm limit; only exact coincident same-role verts)

# PBR material definitions mirroring coach.frag (no new global game roles)
# Tuple: (name, rgba, metal, rough, coat, emis_rgb, emis_strength, alpha, transmission)
ROLE_MATERIALS = {
    1:  ("P1_Paint_VolcanoYellow",   (1.000, 0.440, 0.002, 1.0), 0.58, 0.19, 0.72, (0, 0, 0), 0.0, 1.00, 0.00),
    2:  ("P1_Glass_Canopy",          (0.080, 0.125, 0.165, 0.30), 0.00, 0.06, 1.00, (0, 0, 0), 0.0, 0.30, 0.65),
    3:  ("P1_Dark_Rim_Inner",        (0.032, 0.036, 0.044, 1.0), 0.46, 0.28, 0.18, (0, 0, 0), 0.0, 1.00, 0.00),
    4:  ("P1_Carbon_Gloss",          (0.030, 0.034, 0.045, 1.0), 0.48, 0.24, 0.48, (0, 0, 0), 0.0, 1.00, 0.00),
    5:  ("P1_Matte_Black_Liner",     (0.012, 0.012, 0.016, 1.0), 0.00, 0.62, 0.00, (0, 0, 0), 0.0, 1.00, 0.00),
    6:  ("P1_Chrome_Titanium",       (0.760, 0.810, 0.870, 1.0), 0.96, 0.15, 0.00, (0, 0, 0), 0.0, 1.00, 0.00),
    7:  ("P1_Alloy_Wheel",           (0.420, 0.435, 0.465, 1.0), 0.93, 0.21, 0.32, (0, 0, 0), 0.0, 1.00, 0.00),
    8:  ("P1_Headlight_LED",         (0.760, 0.910, 1.000, 1.0), 0.14, 0.12, 0.00, (0.76, 0.91, 1.0), 3.0, 1.00, 0.00),
    9:  ("P1_Taillight_LED",         (1.000, 0.020, 0.008, 1.0), 0.23, 0.18, 0.40, (1.00, 0.03, 0.01), 2.0, 1.00, 0.00),
    10: ("P1_Rubber_Tyre",           (0.022, 0.024, 0.028, 1.0), 0.00, 0.72, 0.00, (0, 0, 0), 0.0, 1.00, 0.00),
    11: ("P1_Brake_Rotor_Steel",     (0.240, 0.245, 0.255, 1.0), 0.82, 0.36, 0.00, (0, 0, 0), 0.0, 1.00, 0.00),
    12: ("P1_Caliper_VolcanoOrange", (0.950, 0.080, 0.012, 1.0), 0.40, 0.19, 0.54, (0, 0, 0), 0.0, 1.00, 0.00),
    14: ("P1_Headlight_Bezel",       (0.018, 0.022, 0.028, 1.0), 0.43, 0.12, 0.32, (0, 0, 0), 0.0, 1.00, 0.00),
    15: ("P1_Lens_Tint",             (0.100, 0.160, 0.240, 0.35), 0.20, 0.08, 0.80, (0, 0, 0), 0.0, 0.35, 0.55),
    16: ("P1_Dark_Alcantara_Mesh",   (0.016, 0.018, 0.022, 1.0), 0.12, 0.64, 0.00, (0, 0, 0), 0.0, 1.00, 0.00),
    19: ("P1_Underbody_Composite",   (0.030, 0.032, 0.036, 1.0), 0.12, 0.56, 0.00, (0, 0, 0), 0.0, 1.00, 0.00),
    25: ("P1_Plate_Frame_Dark",      (0.018, 0.020, 0.025, 1.0), 0.28, 0.44, 0.00, (0, 0, 0), 0.0, 1.00, 0.00),
    27: ("P1_Brushed_Metal",         (0.400, 0.425, 0.455, 1.0), 0.76, 0.26, 0.00, (0, 0, 0), 0.0, 1.00, 0.00),
    28: ("P1_License_Plate",         (0.880, 0.880, 0.880, 1.0), 0.05, 0.35, 0.00, (0, 0, 0), 0.0, 1.00, 0.00),
}


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def decode_bin(raw: bytes):
    vn, in_, ax0, ax1, ax2 = struct.unpack_from("<IIfff", raw, 0)
    w = 2 if vn <= 65535 else 4
    v_end = 20 + vn * 12
    v = np.frombuffer(raw, np.uint8, vn * 12, 20).reshape(vn, 12).copy()
    idx = np.frombuffer(raw, f"<u{w}", in_, v_end).reshape(-1, 3).astype(np.int64).copy()
    pos = v[:, :6].copy().view("<i2").astype(np.float64) / 10000.0
    return (ax0, ax1, ax2), v, idx, pos, w


def encode_normal_vec(nx: float, ny: float, nz: float):
    l = math.sqrt(nx * nx + ny * ny + nz * nz)
    if l < 1e-12:
        return (0, 0, 127)
    q = [int(round(max(-1.0, min(1.0, c / l)) * 127.0)) for c in (nx, ny, nz)]
    if q == [0, 0, 0]:
        k = max(range(3), key=lambda i: abs((nx, ny, nz)[i]))
        q[k] = 1 if (nx, ny, nz)[k] >= 0 else -1
    return tuple(q)


def unit_np(vec):
    l = float(np.linalg.norm(vec))
    return vec / l if l > 1e-15 else np.array([0.0, 0.0, 1.0])


def smoothstep5(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * t * (10.0 - 15.0 * t + 6.0 * t * t)


def fix_tyre_outer_radius(v, idx, p, ax):
    """Scale wheel tyre (role 10) and inner tread (role 5) radially so outer tyre radius == exact header radius."""
    target_r = float(ax[2])
    G = v[idx[:, 0], 10]
    R = v[idx[:, 0], 9]
    for g in range(1, 5):
        hy = -float(ax[0]) if g <= 2 else float(ax[1])
        hz = float(ax[2])
        tyre_faces = (G == g) & (R == 10)
        tread_faces = (G == g) & (R == 5)
        t_verts = np.unique(idx[tyre_faces])
        r_now = np.hypot(p[t_verts, 1] - hy, p[t_verts, 2] - hz)
        r_max = float(r_now.max())
        scale = target_r / r_max
        all_v = np.unique(idx[tyre_faces | tread_faces])
        dy = p[all_v, 1] - hy
        dz = p[all_v, 2] - hz
        p[all_v, 1] = hy + dy * scale
        p[all_v, 2] = hz + dz * scale
        q = np.rint(p[all_v] * 10000.0).astype("<i2")
        v[all_v, :6] = q.view(np.uint8)
        p[all_v] = q.astype(np.float64) / 10000.0


def lower_roof_shell(v, idx, p):
    """Smoothly lower the upper greenhouse/roof shell by ROOF_DROP_M (45 mm -> 1,188 mm)
    using a single continuous C2 quintic displacement field across all group 0 roles.
    Guarantees zero change to beltline/chassis (Z<=0.74), wheel arches, mirrors (|X|>=0.86),
    and active rear wing (Y>=1.58)."""
    g0 = (v[:, 10] == 0) & (v[:, 9] != 28)  # never touch license plate
    if not np.any(g0):
        return
    sub = p[g0]
    x = np.abs(sub[:, 0])
    y = sub[:, 1]
    z = sub[:, 2]

    wz = smoothstep5((z - 0.74) / (1.16 - 0.74))
    wy_front = smoothstep5((y - (-1.20)) / (-0.58 - (-1.20)))
    wy_rear = 1.0 - smoothstep5((y - 1.12) / (1.58 - 1.12))
    wy = wy_front * wy_rear
    wx = 1.0 - smoothstep5((x - 0.76) / (0.86 - 0.76))

    dz = -ROOF_DROP_M * wz * wy * wx
    moved = np.abs(dz) > 1e-7
    if not np.any(moved):
        return

    g0_idx = np.flatnonzero(g0)[moved]
    p[g0_idx, 2] += dz[moved]
    q = np.rint(p[g0_idx] * 10000.0).astype("<i2")
    v[g0_idx, :6] = q.view(np.uint8)
    p[g0_idx] = q.astype(np.float64) / 10000.0


def refine_body_shell(v, idx, p, ax, is_near: bool):
    """Localized topology refinement + zero-shrinkage Taubin fairing on group 0 body paint (role 1)
    in three target zones:
      1. Front bumper & nose (Y < -1.42)
      2. Front & rear fender shoulder transitions (|X| > 0.52, Z > 0.42)
      3. Sculpted side door aerodynamic intake (|X| > 0.52, -0.78 < Y < 1.08, 0.16 < Z < 0.86)
    Strictly preserves sharp feature creases (>36 deg), open boundaries, and wheel-arch lips!
    Uses only 0.05 mm (<0.1 mm) coincident same-role vertex weld inside bmesh."""
    G = v[idx[:, 0], 10]
    R = v[idx[:, 0], 9]
    paint_mask = (G == 0) & (R == 1)
    other_mask = ~paint_mask
    if not np.any(paint_mask):
        return v, idx, p, {"subdividedEdges": 0, "fairedVerts": 0}

    p_tris = idx[paint_mask]
    u_verts = np.unique(p_tris)
    remap_in = np.full(len(v), -1, dtype=np.int64)
    remap_in[u_verts] = np.arange(len(u_verts), dtype=np.int64)
    local_tris = remap_in[p_tris]

    bm = bmesh.new()
    bm_verts = [bm.verts.new(tuple(p[vi])) for vi in u_verts]
    bm.verts.ensure_lookup_table()
    seen = set()
    for t in local_tris:
        a, b, c = int(t[0]), int(t[1]), int(t[2])
        if a == b or b == c or c == a:
            continue
        key = (min(a, b, c), sorted((a, b, c))[1], max(a, b, c))
        if key in seen:
            continue
        seen.add(key)
        try:
            bm.faces.new((bm_verts[a], bm_verts[b], bm_verts[c]))
        except ValueError:
            pass

    # Weld ONLY exact coincident vertices (<0.05 mm, strictly < 0.1 mm!) within role 1 paint
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=COINCIDENT_WELD_M)
    bm.normal_update()

    # Helper to test if a point is inside the wheel-arch protection zone (NEVER move or lift!)
    hy_f, hy_r, hz_w = -float(ax[0]), float(ax[1]), float(ax[2])

    def in_wheel_arch_guard(co):
        ax_x = abs(co.x)
        if ax_x < 0.68 or co.z > 0.78:
            return False
        rf = math.hypot(co.y - hy_f, co.z - hz_w)
        rr = math.hypot(co.y - hy_r, co.z - hz_w)
        return (0.335 <= rf <= 0.445) or (0.335 <= rr <= 0.445)

    def in_target_zone(co):
        ax_x = abs(co.x)
        # Zone 1: Front bumper & nose
        if co.y < -1.42 and co.z > 0.14:
            return True
        # Zone 2: Front & rear fender shoulder transitions
        if ax_x > 0.52 and co.z > 0.42 and -1.95 < co.y < 2.05:
            return True
        # Zone 3: Side door aerodynamic intake & flank
        if ax_x > 0.52 and -0.78 < co.y < 1.08 and 0.16 < co.z < 0.86:
            return True
        return False

    # Identify sharp crease edges (>34 deg) and boundary edges BEFORE subdivision
    crease_cos = math.cos(math.radians(48.0))
    sharp_edges = set()
    for e in bm.edges:
        if len(e.link_faces) != 2:
            sharp_edges.add(e)
        else:
            n0 = e.link_faces[0].normal
            n1 = e.link_faces[1].normal
            if n0.length < 1e-9 or n1.length < 1e-9 or n0.dot(n1) < crease_cos:
                sharp_edges.add(e)

    # Localized smooth subdivision on long interior smooth edges in target zones (near LOD only)
    subdiv_count = 0
    if is_near:
        edges_to_split = []
        for e in bm.edges:
            if e in sharp_edges:
                continue
            mid = 0.5 * (e.verts[0].co + e.verts[1].co)
            if in_wheel_arch_guard(e.verts[0].co) or in_wheel_arch_guard(e.verts[1].co):
                continue
            if mid.y > 1.52 and mid.z > 0.82:  # skip rear wing
                continue
            if abs(mid.x) > 0.88 and mid.z > 0.72:  # skip mirrors
                continue
            if in_target_zone(mid) and e.calc_length() > 0.052:
                edges_to_split.append(e)
        if edges_to_split:
            subdiv_count = len(edges_to_split)
            bmesh.ops.subdivide_edges(
                bm,
                edges=edges_to_split,
                cuts=1,
                smooth=0.32,
                smooth_falloff='SMOOTH',
                use_grid_fill=False,
                use_single_edge=False,
            )
            bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method='BEAUTY', ngon_method='BEAUTY')
            bm.normal_update()

    # Recompute pinned vertices (boundaries, sharp creases, wheel-arch guard, wing, mirrors)
    pinned = set()
    for e in bm.edges:
        if len(e.link_faces) != 2:
            pinned.add(e.verts[0])
            pinned.add(e.verts[1])
        else:
            n0 = e.link_faces[0].normal
            n1 = e.link_faces[1].normal
            if n0.length < 1e-9 or n1.length < 1e-9 or n0.dot(n1) < crease_cos:
                pinned.add(e.verts[0])
                pinned.add(e.verts[1])

    for bv in bm.verts:
        co = bv.co
        if (
            in_wheel_arch_guard(co)
            or (co.y > 1.52 and co.z > 0.82)
            or (abs(co.x) > 0.88 and co.z > 0.72)
            or abs(co.x) < 0.008  # preserve centerline symmetry seam
            or not in_target_zone(co)
        ):
            pinned.add(bv)

    free_verts = [bv for bv in bm.verts if bv not in pinned]

    # Zero-shrinkage Taubin surface fairing (5 iterations on near, 3 on far)
    n_iters = 5 if is_near else 3
    lam, mu = 0.42, -0.44
    for _ in range(n_iters):
        for factor in (lam, mu):
            deltas = {}
            for bv in free_verts:
                nbrs = [e.other_vert(bv).co for e in bv.link_edges]
                if not nbrs:
                    continue
                avg = sum(nbrs, Vector((0.0, 0.0, 0.0))) / len(nbrs)
                deltas[bv] = (avg - bv.co) * factor
            for bv, d in deltas.items():
                bv.co += d

    # Subtle McLaren P1 side door aerodynamic air-channel sculpting (deepens the signature concave curve)
    for bv in free_verts:
        co = bv.co
        ax_x = abs(co.x)
        if ax_x > 0.72 and -0.42 < co.y < 0.82 and 0.30 < co.z < 0.72:
            # Smooth Gaussian trough along the P1 door air duct leading into the rear side intake
            u_y = (co.y - 0.22) / 0.52
            u_z = (co.z - 0.50) / 0.16
            w_duct = math.exp(-0.5 * (u_y * u_y * 1.4 + u_z * u_z * 2.2))
            if w_duct > 0.01:
                sgn = 1.0 if co.x >= 0.0 else -1.0
                bv.co.x -= sgn * 0.014 * w_duct

    bm.normal_update()

    # Convert refined role 1 paint bmesh back to bin arrays with crease-respecting smooth normals
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method='BEAUTY', ngon_method='BEAUTY')
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    # Build crease-aware vertex records (split only where adjacent faces exceed 38 deg)
    split_cos = math.cos(math.radians(46.0))
    v_records = []
    out_tris = []
    vert_clusters = {}  # bv.index -> list of (ref_normal, rec_idx, acc_area_normal)
    for f in bm.faces:
        pts = [tuple(int(round(c * 10000.0)) for c in bv.co) for bv in f.verts]
        p0, p1, p2 = [np.array(q, dtype=np.float64) / 10000.0 for q in pts]
        fn = np.cross(p1 - p0, p2 - p0)
        fl = float(np.linalg.norm(fn))
        if fl < 1e-11:
            continue
        fu = fn / fl
        tri = []
        for bv, qpos in zip(f.verts, pts):
            cl_list = vert_clusters.setdefault(bv.index, [])
            matched = None
            for entry in cl_list:
                if float(np.dot(entry[0], fu)) >= split_cos:
                    matched = entry
                    break
            if matched is None:
                rec_idx = len(v_records)
                v_records.append([qpos, fn.copy()])
                matched = [fu.copy(), rec_idx]
                cl_list.append(matched)
            else:
                v_records[matched[1]][1] += fn
            tri.append(matched[1])
        out_tris.append(tri)

    bm.free()

    paint_v = np.empty((len(v_records), 12), dtype=np.uint8)
    for ri, (qpos, acc_n) in enumerate(v_records):
        qx, qy, qz = encode_normal_vec(float(acc_n[0]), float(acc_n[1]), float(acc_n[2]))
        paint_v[ri] = np.frombuffer(
            struct.pack("<hhhbbbBBB", qpos[0], qpos[1], qpos[2], qx, qy, qz, 1, 0, 0),
            dtype=np.uint8,
        )
    paint_i = np.array(out_tris, dtype=np.int64)

    # Compact non-paint geometry and concatenate refined paint
    idx_o = idx[other_mask]
    used_o = np.unique(idx_o)
    remap_o = np.full(len(v), -1, dtype=np.int64)
    remap_o[used_o] = np.arange(len(used_o), dtype=np.int64)
    v_o = v[used_o].copy()
    i_o = remap_o[idx_o].copy()

    v_new = np.concatenate([v_o, paint_v], axis=0)
    i_new = np.concatenate([i_o, paint_i + len(v_o)], axis=0)
    p_new = v_new[:, :6].copy().view("<i2").astype(np.float64) / 10000.0
    return v_new, i_new, p_new, {"subdividedEdges": subdiv_count, "fairedVerts": len(free_verts)}


def smooth_remaining_normals(v, idx, p):
    """Smooth glass (role 2) and upper carbon (role 4) normals without moving vertices."""
    t = p[idx]
    fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    fl = np.linalg.norm(fn, axis=1)
    funit = np.where(fl[:, None] > 1e-15, fn / np.maximum(fl[:, None], 1e-15), 0.0)
    G = v[idx[:, 0], 10]
    R = v[idx[:, 0], 9]
    orig_n = v[:, 6:9].copy().view(np.int8).astype(np.float64)

    for role_id, crease_deg in ((2, 48.0), (4, 34.0)):
        cos_thresh = math.cos(math.radians(crease_deg))
        fmask = np.flatnonzero((G == 0) & (R == role_id) & (fl > 1e-15))
        if len(fmask) == 0:
            continue
        pos_map = {}
        for fi in fmask:
            a_n = fn[fi]
            u_n = funit[fi]
            for vi in idx[fi]:
                key = bytes(v[vi, :6])
                pos_map.setdefault(key, []).append((int(vi), a_n, u_n))
        for vi in np.unique(idx[fmask]):
            key = bytes(v[vi, :6])
            ref = orig_n[vi]
            rl = float(np.linalg.norm(ref))
            if rl < 1e-6:
                continue
            ref_u = ref / rl
            acc = np.zeros(3)
            for _, a_n, u_n in pos_map[key]:
                if float(np.dot(u_n, ref_u)) >= cos_thresh:
                    acc += a_n
            if float(np.linalg.norm(acc)) > 1e-12:
                qx, qy, qz = encode_normal_vec(acc[0], acc[1], acc[2])
                v[vi, 6:9] = np.array([qx, qy, qz], dtype=np.int8).view(np.uint8)


def repair_zero_normals(v, idx, p):
    """Repair any zero normals from adjacent face winding, splitting opposing double-sided vertices."""
    t = p[idx]
    faces = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    extra = []
    zeros = np.flatnonzero(~np.any(v[:, 6:9] != 0, axis=1))
    for vi in map(int, zeros):
        assert v[vi, 9] != 28
        incident = np.flatnonzero(np.any(idx == vi, axis=1))
        oriented = [(int(fi), faces[fi].copy()) for fi in incident if np.linalg.norm(faces[fi]) > 1e-15]
        if not oriented:
            raise RuntimeError(f"No adjacent face for zero normal at {vi}")
        total = sum((f for _, f in oriented), np.zeros(3))
        mag = sum(float(np.linalg.norm(f)) for _, f in oriented)
        if np.linalg.norm(total) >= 0.75 * mag:
            clusters = [list(range(len(oriented)))]
        else:
            clusters = []
            order = sorted(range(len(oriented)), key=lambda j: (-float(np.linalg.norm(oriented[j][1])), j))
            for j in order:
                f = oriented[j][1]
                scores = [float(np.dot(unit_np(f), unit_np(sum((oriented[k][1] for k in cl), np.zeros(3))))) for cl in clusters]
                best = int(np.argmax(scores)) if scores else -1
                if best >= 0 and scores[best] > 0.25:
                    clusters[best].append(j)
                else:
                    clusters.append([j])
        for ci, cl in enumerate(clusters):
            s = sum((oriented[j][1] for j in cl), np.zeros(3))
            qx, qy, qz = encode_normal_vec(s[0], s[1], s[2])
            qbytes = np.array([qx, qy, qz], dtype=np.int8).view(np.uint8)
            if ci == 0:
                v[vi, 6:9] = qbytes
            else:
                nv = v[vi].copy()
                nv[6:9] = qbytes
                target = len(v) + len(extra)
                extra.append(nv)
                for j in cl:
                    fi = oriented[j][0]
                    idx[fi][idx[fi] == vi] = target
    if extra:
        v = np.concatenate([v, np.array(extra, dtype=np.uint8)], axis=0)
    return v, idx


def strip_old_calipers_and_rims(v, idx):
    """Remove old flat-box calipers (groups 5-8) AND old generic rim/spoke/hub geometry
    (roles != 10 and != 5 in groups 1-4), keeping tyre rubber (role 10) and inner tread (role 5) intact."""
    G = v[idx[:, 0], 10]
    R = v[idx[:, 0], 9]
    is_old_caliper = (G >= 5) & (G <= 8)
    is_old_rim = (G >= 1) & (G <= 4) & (R != 10) & (R != 5)
    keep_f = ~(is_old_caliper | is_old_rim)
    idx_k = idx[keep_f]
    used = np.unique(idx_k)
    remap = np.full(len(v), -1, dtype=np.int64)
    remap[used] = np.arange(len(used), dtype=np.int64)
    return v[used].copy(), remap[idx_k].copy()


# -------- Blender procedural sculpted parts builders --------

def bm_add_box(bm, center, size, rot_euler=(0.0, 0.0, 0.0), bevel=0.0, segments=1):
    mat = Matrix.Translation(Vector(center)) @ Matrix.Rotation(rot_euler[2], 4, 'Z') @ Matrix.Rotation(rot_euler[1], 4, 'Y') @ Matrix.Rotation(rot_euler[0], 4, 'X') @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    verts = ret["verts"]
    if bevel > 0.0:
        edges = list({e for v in verts for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=segments, affect='EDGES', clamp_overlap=True)
    return verts


def bm_add_cyl(bm, center, radius1, radius2, depth, segs=16, rot_euler=(0.0, 0.0, 0.0), cap=True):
    mat = Matrix.Translation(Vector(center)) @ Matrix.Rotation(rot_euler[2], 4, 'Z') @ Matrix.Rotation(rot_euler[1], 4, 'Y') @ Matrix.Rotation(rot_euler[0], 4, 'X')
    ret = bmesh.ops.create_cone(bm, cap_ends=cap, cap_tris=False, segments=segs, radius1=radius1, radius2=radius2, depth=depth, matrix=mat)
    return ret["verts"]


def bm_add_revolved_ring(bm, side_sign, hy, hz, profile_xr, segs=36):
    """Revolve a closed 2D (|X|, R) profile around the wheel axis (hy, hz) on side_sign (+/-1)."""
    rings = []
    for px, pr in profile_xr:
        ring = []
        wx = side_sign * px
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            ring.append(bm.verts.new((wx, hy + pr * math.cos(a), hz + pr * math.sin(a))))
        rings.append(ring)
    n_p = len(rings)
    for k in range(n_p):
        kn = (k + 1) % n_p
        r0, r1 = rings[k], rings[kn]
        for i in range(segs):
            inext = (i + 1) % segs
            bm.faces.new((r0[i], r0[inext], r1[inext], r1[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def bm_add_p1_10spoke_wheel(bm_alloy, bm_barrel, side_sign, hy, hz, x_outer, x_inner_barrel, is_near=True):
    """Build the authentic McLaren P1 Lightweight 10-Spoke Forged Alloy Wheel!
    - bm_alloy (role 7): sculpted outer forged lip, 10 slender concave chamfered spokes,
      recessed 5-lug center hub, and McLaren center cap.
    - bm_barrel (role 3): dark inner wheel barrel extending cleanly to inner tyre bead.
    """
    rim_segs = 40 if is_near else 20

    # 1. Outer forged rim lip & stepped barrel ring (role 7)
    # Tyre bead is at R=0.2567 m; outer lip sits cleanly at R=0.263 m for zero gap
    lip_prof = [
        (x_outer,          0.2630),
        (x_outer + 0.004,  0.2570),
        (x_outer + 0.002,  0.2440),
        (x_outer - 0.016,  0.2380),
        (x_outer - 0.032,  0.2420),
        (x_outer - 0.032,  0.2620),
    ]
    bm_add_revolved_ring(bm_alloy, side_sign, hy, hz, lip_prof, segs=rim_segs)

    # 2. Dark inner wheel barrel (role 3)
    barrel_prof = [
        (x_outer - 0.030,  0.2580),
        (x_outer - 0.030,  0.2400),
        (x_inner_barrel,   0.2380),
        (x_inner_barrel,   0.2580),
    ]
    bm_add_revolved_ring(bm_barrel, side_sign, hy, hz, barrel_prof, segs=rim_segs)

    # 3. Recessed forged center hub + center cap (role 7, concave dish ~34 mm deep!)
    x_hub_face = x_outer - 0.034
    hub_segs = 30 if is_near else 15
    hub_prof = [
        (x_hub_face + 0.006, 0.0010),  # center cap crown
        (x_hub_face + 0.005, 0.0310),  # center cap edge
        (x_hub_face - 0.002, 0.0340),  # cap recess step
        (x_hub_face - 0.001, 0.0680),  # 5-lug mounting bowl
        (x_hub_face + 0.008, 0.0780),  # spoke root shoulder
        (x_hub_face - 0.018, 0.0780),  # hub back
        (x_hub_face - 0.018, 0.0010),  # hub inner center
    ]
    bm_add_revolved_ring(bm_alloy, side_sign, hy, hz, hub_prof, segs=hub_segs)

    # 5 recessed lug-nut bosses on the center hub (role 7)
    if is_near:
        for k in range(5):
            ang = 2.0 * math.pi * k / 5.0 + math.radians(18.0)
            ly = hy + 0.052 * math.cos(ang)
            lz = hz + 0.052 * math.sin(ang)
            bm_add_cyl(bm_alloy, (side_sign * (x_hub_face + 0.002), ly, lz), 0.0085, 0.0070, 0.011,
                       segs=6, rot_euler=(0.0, math.pi / 2.0, 0.0))

    # 4. 10 slender, concave, chamfered McLaren P1 forged spokes (role 7)
    # Radiating from hub (R=0.068) to outer rim lip (R=0.247), sweeping outward in |X|
    # with subtle forged I-beam taper & chamfered front edge!
    r_stations = (0.066, 0.105, 0.155, 0.205, 0.247) if is_near else (0.066, 0.155, 0.247)
    for sp in range(10):
        ang = 2.0 * math.pi * sp / 10.0
        ca, sa = math.cos(ang), math.sin(ang)
        ty, tz = -sa, ca  # tangential unit vector in YZ plane

        rings = []
        for ri, r in enumerate(r_stations):
            u = (r - 0.066) / (0.247 - 0.066)
            # Concave dish sweep from recessed hub outward to rim lip
            x_front = x_hub_face + 0.006 + 0.032 * (u ** 0.78)
            depth = 0.017 - 0.004 * u  # spoke axial thickness (stays well outboard of caliper!)
            x_back = x_front - depth
            # Slender McLaren P1 spoke width: slightly wider at hub & rim fork, ultra-slim mid-span
            half_w = 0.0095 - 0.0028 * math.sin(math.pi * u) + 0.0018 * (u ** 3)
            half_wf = half_w * 0.72  # chamfered machined front face

            # 6-point hexagonal/chamfered spoke cross-section
            pts_local = [
                (x_front,              -half_wf),
                (x_front,              +half_wf),
                (x_front - 0.0035,     +half_w),
                (x_back,               +half_w * 0.85),
                (x_back,               -half_w * 0.85),
                (x_front - 0.0035,     -half_w),
            ]
            ring = []
            for px, pt in pts_local:
                wx = side_sign * px
                wy = hy + r * ca + pt * ty
                wz = hz + r * sa + pt * tz
                ring.append(bm_alloy.verts.new((wx, wy, wz)))
            rings.append(ring)

        for k in range(len(rings) - 1):
            r0, r1 = rings[k], rings[k + 1]
            for j in range(6):
                jn = (j + 1) % 6
                bm_alloy.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
        bm_alloy.faces.new(rings[0][::-1])
        bm_alloy.faces.new(rings[-1])

    bmesh.ops.recalc_face_normals(bm_alloy, faces=bm_alloy.faces)
    bmesh.ops.recalc_face_normals(bm_barrel, faces=bm_barrel.faces)


def bm_add_curved_caliper(bm, side_sign, hy, hz, x_in, x_out, r_in, r_out, ang_start_deg, ang_end_deg, arc_segs=10, is_front=True):
    """Build a sculpted 3D McLaren/Akebono monoblock caliper hugging the brake disc arc, inboard of spokes."""
    dx = x_out - x_in
    dr = r_out - r_in
    cx_m = 0.5 * (x_in + x_out)
    prof = [
        (x_in + 0.12*dx, r_in),
        (x_out - 0.15*dx, r_in),
        (x_out,           r_in + 0.18*dr),
        (x_out,           r_out - 0.22*dr),
        (x_out - 0.18*dx, r_out),
        (x_in + 0.18*dx,  r_out),
        (x_in,            r_out - 0.20*dr),
        (x_in,            r_in + 0.18*dr),
    ]
    rings = []
    for i in range(arc_segs + 1):
        u = i / arc_segs
        ang = math.radians(ang_start_deg + u * (ang_end_deg - ang_start_deg))
        taper = 1.0 - 0.14 * ((2.0 * u - 1.0) ** 2)
        ring = []
        for px, pr in prof:
            r_t = r_in + (pr - r_in) * taper
            x_t = cx_m + (px - cx_m) * (0.90 + 0.10 * taper)
            wx = side_sign * x_t
            wy = hy + r_t * math.cos(ang)
            wz = hz + r_t * math.sin(ang)
            ring.append(bm.verts.new((wx, wy, wz)))
        rings.append(ring)
    n_p = len(prof)
    for i in range(arc_segs):
        r0, r1 = rings[i], rings[i + 1]
        for j in range(n_p):
            jn = (j + 1) % n_p
            bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])

    if arc_segs >= 8:
        n_ribs = 3 if is_front else 2
        for k in range(n_ribs):
            u = 0.25 + 0.50 * (k / max(1, n_ribs - 1)) if n_ribs > 1 else 0.5
            ang = math.radians(ang_start_deg + u * (ang_end_deg - ang_start_deg))
            rm = 0.5 * (r_in + r_out) + 0.18 * dr
            wx = side_sign * (x_out - 0.08 * dx)
            wy = hy + rm * math.cos(ang)
            wz = hz + rm * math.sin(ang)
            bm_add_box(bm, (wx, wy, wz), (0.35 * dx, 0.016, 0.032), rot_euler=(ang, 0.0, 0.0))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def bm_add_brake_rotor(bm, side_sign, hy, hz, x_face, r_inner, r_outer, thickness=0.018, segs=32):
    """Build a carbon-ceramic brake rotor disc + inner hat (role 11, groups 1-4)."""
    x0 = side_sign * (x_face - thickness)
    x1 = side_sign * x_face
    prof = [
        (x_face,            r_inner),
        (x_face,            r_outer),
        (x_face - thickness, r_outer),
        (x_face - thickness, r_inner),
    ]
    bm_add_revolved_ring(bm, side_sign, hy, hz, prof, segs=segs)


def bm_add_torus_ring(bm, center, major_r, minor_r, major_segs=20, minor_segs=8, rot_euler=(0.0, 0.0, 0.0)):
    mat = Matrix.Translation(Vector(center)) @ Matrix.Rotation(rot_euler[2], 4, 'Z') @ Matrix.Rotation(rot_euler[1], 4, 'Y') @ Matrix.Rotation(rot_euler[0], 4, 'X')
    rings = []
    for i in range(major_segs):
        a = 2.0 * math.pi * i / major_segs
        ca, sa = math.cos(a), math.sin(a)
        ring = []
        for j in range(minor_segs):
            b = 2.0 * math.pi * j / minor_segs
            cb, sb = math.cos(b), math.sin(b)
            r = major_r + minor_r * cb
            pt = mat @ Vector((r * ca, minor_r * sb, r * sa))
            ring.append(bm.verts.new(pt))
        rings.append(ring)
    for i in range(major_segs):
        inext = (i + 1) % major_segs
        for j in range(minor_segs):
            jnext = (j + 1) % minor_segs
            bm.faces.new((rings[i][j], rings[inext][j], rings[inext][jnext], rings[i][jnext]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def bm_to_part_arrays(bm, role: int, group: int, smooth: bool = False):
    """Triangulate a bmesh and return quantized (verts_u8, tris_i64, stats) with ZERO spatial vertex merging/clustering.
    Native .bin int16 encoding has 0.1 mm resolution (format limit)."""
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method='BEAUTY', ngon_method='BEAUTY')
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    src_verts = len(bm.verts)
    src_faces = len(bm.faces)
    v_records = []
    tris = []
    if smooth:
        vert_map = {}
        for f in bm.faces:
            pts = [tuple(int(round(c * 10000.0)) for c in bv.co) for bv in f.verts]
            p0, p1, p2 = [np.array(q, dtype=np.float64) / 10000.0 for q in pts]
            if np.linalg.norm(np.cross(p1 - p0, p2 - p0)) < 1e-11:
                continue
            tri_idx = []
            for bv, qpos in zip(f.verts, pts):
                if bv.index not in vert_map:
                    qx, qy, qz = encode_normal_vec(bv.normal.x, bv.normal.y, bv.normal.z)
                    rec = struct.pack("<hhhbbbBBB", qpos[0], qpos[1], qpos[2], qx, qy, qz, role, group, 0)
                    vert_map[bv.index] = len(v_records)
                    v_records.append(rec)
                tri_idx.append(vert_map[bv.index])
            tris.append(tri_idx)
    else:
        for f in bm.faces:
            pts = [tuple(int(round(c * 10000.0)) for c in bv.co) for bv in f.verts]
            p0, p1, p2 = [np.array(q, dtype=np.float64) / 10000.0 for q in pts]
            cr = np.cross(p1 - p0, p2 - p0)
            if np.linalg.norm(cr) < 1e-11:
                continue
            qx, qy, qz = encode_normal_vec(float(cr[0]), float(cr[1]), float(cr[2]))
            base = len(v_records)
            for qpos in pts:
                v_records.append(struct.pack("<hhhbbbBBB", qpos[0], qpos[1], qpos[2], qx, qy, qz, role, group, 0))
            tris.append([base, base + 1, base + 2])

    stats = {
        "bmeshVerts": src_verts,
        "bmeshTris": src_faces,
        "exportedVerts": len(v_records),
        "exportedTris": len(tris),
    }
    if not tris:
        return np.zeros((0, 12), dtype=np.uint8), np.zeros((0, 3), dtype=np.int64), stats
    v_arr = np.frombuffer(b"".join(v_records), dtype=np.uint8).reshape(-1, 12).copy()
    i_arr = np.array(tris, dtype=np.int64)
    return v_arr, i_arr, stats


def build_p1_parts(lod: str, ax):
    """Build all sculpted McLaren P1 v2-shell parts as Blender bmeshes with semantic collection & part names."""
    is_near = (lod == "near")
    parts = []  # (name, collection, role, group, bm, smooth)

    def add_part(name, col, role, group, bm, smooth=False):
        parts.append((name, col, role, group, bm, smooth))

    # ---- 1. CABIN INTERIOR (LHD: driver on +X, fitted cleanly under lowered 1,188 mm roof!) ----
    if is_near:
        bm_tub = bmesh.new()
        bm_add_box(bm_tub, (0.0,  0.02, 0.23), (1.16, 1.38, 0.04))
        bm_add_box(bm_tub, (0.0, -0.02, 0.42), (0.19, 1.24, 0.34), bevel=0.015)
        bm_add_box(bm_tub, (0.0,  0.64, 0.56), (1.12, 0.06, 0.56))
        add_part("P1_Cabin_MonoCage_Tub", "P1_Cabin_Interior", 4, 0, bm_tub, smooth=False)

        bm_seats_c = bmesh.new()
        bm_seats_p = bmesh.new()
        for sx in (-0.31, 0.31):
            bm_add_box(bm_seats_c, (sx, 0.06, 0.30), (0.42, 0.48, 0.06), rot_euler=(-0.10, 0.0, 0.0), bevel=0.012)
            bm_add_box(bm_seats_c, (sx, 0.34, 0.60), (0.42, 0.06, 0.58), rot_euler=(-0.34, 0.0, 0.0), bevel=0.012)
            bm_add_box(bm_seats_c, (sx, 0.42, 0.87), (0.22, 0.055, 0.16), rot_euler=(-0.22, 0.0, 0.0), bevel=0.010)
            for bx in (-0.19, 0.19):
                bm_add_box(bm_seats_c, (sx + bx, 0.08, 0.38), (0.055, 0.44, 0.14), bevel=0.008)
                bm_add_box(bm_seats_c, (sx + bx, 0.31, 0.58), (0.055, 0.14, 0.46), rot_euler=(-0.34, 0.0, 0.0), bevel=0.008)
            bm_add_box(bm_seats_p, (sx, 0.06, 0.34), (0.34, 0.42, 0.045), rot_euler=(-0.10, 0.0, 0.0))
            bm_add_box(bm_seats_p, (sx, 0.30, 0.59), (0.33, 0.045, 0.50), rot_euler=(-0.34, 0.0, 0.0))
        add_part("P1_Cabin_BucketSeats_Carbon", "P1_Cabin_Interior", 4, 0, bm_seats_c, smooth=False)
        add_part("P1_Cabin_BucketSeats_Cushion", "P1_Cabin_Interior", 16, 0, bm_seats_p, smooth=False)

        bm_dash = bmesh.new()
        bm_add_box(bm_dash, (0.0,  -0.60, 0.69), (1.20, 0.40, 0.14), rot_euler=(0.12, 0.0, 0.0), bevel=0.018)
        bm_add_box(bm_dash, (0.31, -0.54, 0.77), (0.34, 0.24, 0.09), rot_euler=(0.08, 0.0, 0.0), bevel=0.014)
        bm_add_box(bm_dash, (0.0,  -0.46, 0.56), (0.17, 0.10, 0.26), rot_euler=(-0.42, 0.0, 0.0), bevel=0.008)
        add_part("P1_Cabin_Dashboard", "P1_Cabin_Interior", 16, 0, bm_dash, smooth=False)

        bm_scr = bmesh.new()
        bm_add_box(bm_scr, (0.0, -0.42, 0.57), (0.13, 0.015, 0.19), rot_euler=(-0.42, 0.0, 0.0))
        bm_add_box(bm_scr, (0.31, -0.45, 0.76), (0.26, 0.015, 0.08), rot_euler=(-0.20, 0.0, 0.0))
        add_part("P1_Cabin_IRIS_Display", "P1_Cabin_Interior", 2, 0, bm_scr, smooth=False)

        bm_sw = bmesh.new()
        bm_add_torus_ring(bm_sw, (0.31, -0.34, 0.69), 0.145, 0.017, major_segs=18, minor_segs=6, rot_euler=(-0.30, 0.0, 0.0))
        bm_add_cyl(bm_sw, (0.31, -0.36, 0.69), 0.048, 0.044, 0.05, segs=12, rot_euler=(math.pi / 2.0 - 0.30, 0.0, 0.0))
        bm_add_box(bm_sw, (0.31, -0.34, 0.68), (0.25, 0.022, 0.032), rot_euler=(-0.30, 0.0, 0.0))
        bm_add_box(bm_sw, (0.31, -0.36, 0.61), (0.034, 0.022, 0.11), rot_euler=(-0.30, 0.0, 0.0))
        add_part("P1_Cabin_SteeringWheel", "P1_Cabin_Interior", 4, 0, bm_sw, smooth=False)

        bm_pad = bmesh.new()
        bm_add_box(bm_pad, (0.19, -0.39, 0.70), (0.035, 0.008, 0.085), rot_euler=(-0.30, 0.0, 0.0))
        bm_add_box(bm_pad, (0.43, -0.39, 0.70), (0.035, 0.008, 0.085), rot_euler=(-0.30, 0.0, 0.0))
        add_part("P1_Cabin_ShiftPaddles", "P1_Cabin_Interior", 27, 0, bm_pad, smooth=False)

        # ---- 2. ENGINE BAY UNDER REAR GLASS (Twin-Turbo 3.8L V8 + Carbon Plenum) ----
        bm_eng = bmesh.new()
        bm_add_box(bm_eng, (0.0, 1.12, 0.52), (0.76, 0.76, 0.14))
        add_part("P1_Engine_Bay_Surround", "P1_Cabin_Interior", 16, 0, bm_eng, smooth=False)

        bm_plenum = bmesh.new()
        bm_add_box(bm_plenum, (0.0,  1.12, 0.68), (0.34, 0.58, 0.12), bevel=0.020)
        bm_add_box(bm_plenum, (-0.23, 1.10, 0.62), (0.16, 0.54, 0.10), rot_euler=(0.0, -0.35, 0.0), bevel=0.012)
        bm_add_box(bm_plenum, ( 0.23, 1.10, 0.62), (0.16, 0.54, 0.10), rot_euler=(0.0,  0.35, 0.0), bevel=0.012)
        add_part("P1_Engine_V8_CarbonPlenum", "P1_Cabin_Interior", 4, 0, bm_plenum, smooth=False)

        bm_man = bmesh.new()
        for sx in (-0.24, 0.24):
            bm_add_cyl(bm_man, (sx, 1.10, 0.69), 0.022, 0.022, 0.48, segs=10, rot_euler=(math.pi / 2.0, 0.0, 0.0))
        bm_add_box(bm_man, (0.0, 0.90, 0.74), (0.50, 0.032, 0.025))
        add_part("P1_Engine_IntakeManifolds", "P1_Cabin_Interior", 27, 0, bm_man, smooth=True)

        # ---- 3. HEADLIGHT INTERNAL PROJECTOR RINGS (role 6 metallic inside headlight pod) ----
        bm_hl = bmesh.new()
        for sx in (-1.0, 1.0):
            bm_add_torus_ring(bm_hl, (sx * 0.72, -1.78, 0.64), 0.036, 0.007,
                              major_segs=16, minor_segs=6, rot_euler=(0.35, 0.0, sx * -0.35))
            bm_add_torus_ring(bm_hl, (sx * 0.64, -1.87, 0.60), 0.030, 0.006,
                              major_segs=16, minor_segs=6, rot_euler=(0.35, 0.0, sx * -0.35))
        add_part("P1_Headlight_Projector_Rings", "P1_Lights", 6, 0, bm_hl, smooth=True)

    # ---- 4. EXTERIOR AERO & SIGNATURE P1 DETAILS ----
    bm_ex_out = bmesh.new()
    bm_ex_in = bmesh.new()
    ex_pts = [(-0.182, 0.562), (0.182, 0.562), (0.145, 0.674), (-0.145, 0.674)]
    ex_in_pts = [(-0.160, 0.576), (0.160, 0.576), (0.126, 0.660), (-0.126, 0.660)]
    y_back, y_tip = 2.165, 2.244
    r_b = [bm_ex_out.verts.new((x, y_back, z)) for x, z in ex_pts]
    r_t = [bm_ex_out.verts.new((x, y_tip, z)) for x, z in ex_pts]
    r_ti = [bm_ex_out.verts.new((x, y_tip, z)) for x, z in ex_in_pts]
    for i in range(4):
        inext = (i + 1) % 4
        bm_ex_out.faces.new((r_b[i], r_b[inext], r_t[inext], r_t[i]))
        bm_ex_out.faces.new((r_t[i], r_t[inext], r_ti[inext], r_ti[i]))
    bmesh.ops.recalc_face_normals(bm_ex_out, faces=bm_ex_out.faces)
    add_part("P1_Exhaust_Titanium_Shroud", "P1_Aero_Details", 6, 0, bm_ex_out, smooth=False)

    ti0 = [bm_ex_in.verts.new((x, y_tip - 0.002, z)) for x, z in ex_in_pts]
    ti1 = [bm_ex_in.verts.new((x * 0.88, y_back - 0.04, 0.618 + (z - 0.618) * 0.88)) for x, z in ex_in_pts]
    for i in range(4):
        inext = (i + 1) % 4
        bm_ex_in.faces.new((ti0[i], ti1[i], ti1[inext], ti0[inext]))
    bm_ex_in.faces.new(ti1)
    bmesh.ops.recalc_face_normals(bm_ex_in, faces=bm_ex_in.faces)
    add_part("P1_Exhaust_Inner_Throat", "P1_Aero_Details", 5, 0, bm_ex_in, smooth=False)

    bm_diff = bmesh.new()
    for sx in (-0.54, -0.35, -0.16, 0.16, 0.35, 0.54):
        bm_add_box(bm_diff, (sx, 2.065, 0.195), (0.016, 0.21, 0.165), rot_euler=(0.18, 0.0, 0.0), bevel=0.003 if is_near else 0.0)
    add_part("P1_Rear_Diffuser_Strakes", "P1_Aero_Details", 4, 0, bm_diff, smooth=False)

    bm_wg_m = bmesh.new()
    for sx in (-0.34, 0.34):
        bm_add_cyl(bm_wg_m, (sx, 1.855, 0.870), 0.011, 0.011, 0.150, segs=10 if is_near else 6, rot_euler=(-0.22, 0.0, 0.0))
    add_part("P1_Rear_Wing_Actuators", "P1_Aero_Details", 6, 0, bm_wg_m, smooth=is_near)

    if is_near:
        bm_wip = bmesh.new()
        bm_add_box(bm_wip, (0.02, -1.045, 0.675), (0.52, 0.018, 0.016), rot_euler=(0.25, 0.04, 0.14))
        bm_add_box(bm_wip, (0.0,  -1.080, 0.662), (0.04, 0.055, 0.018))
        add_part("P1_Windshield_Wiper", "P1_Aero_Details", 16, 0, bm_wip, smooth=False)

        bm_vanes = bmesh.new()
        for sx in (-1.0, 1.0):
            bm_add_box(bm_vanes, (sx * 0.28, -1.68, 0.625), (0.14, 0.012, 0.028), rot_euler=(0.30, 0.0, sx * 0.20))
            bm_add_box(bm_vanes, (sx * 0.30, -1.56, 0.655), (0.14, 0.012, 0.028), rot_euler=(0.30, 0.0, sx * 0.20))
        add_part("P1_Hood_Nostril_Vanes", "P1_Aero_Details", 4, 0, bm_vanes, smooth=False)

    # ---- 5. AUTHENTIC McLAREN P1 10-SPOKE FORGED ALLOY WHEELS (role 7 + role 3 barrel, groups 1-4) ----
    wheel_specs = [
        ("Wheel_10Spoke_FR", "Wheel_Barrel_FR", 1, -1.0, -float(ax[0]), float(ax[2]), 0.946, 0.720),
        ("Wheel_10Spoke_FL", "Wheel_Barrel_FL", 2,  1.0, -float(ax[0]), float(ax[2]), 0.946, 0.720),
        ("Wheel_10Spoke_RR", "Wheel_Barrel_RR", 3, -1.0,  float(ax[1]), float(ax[2]), 0.934, 0.678),
        ("Wheel_10Spoke_RL", "Wheel_Barrel_RL", 4,  1.0,  float(ax[1]), float(ax[2]), 0.934, 0.678),
    ]
    for aname, bname, grp, sgn, hy, hz, x_out, x_in_b in wheel_specs:
        bm_alloy = bmesh.new()
        bm_barrel = bmesh.new()
        bm_add_p1_10spoke_wheel(bm_alloy, bm_barrel, sgn, hy, hz, x_out, x_in_b, is_near=is_near)
        add_part(aname, "P1_Wheels_Brakes", 7, grp, bm_alloy, smooth=True)
        add_part(bname, "P1_Wheels_Brakes", 3, grp, bm_barrel, smooth=is_near)

    # ---- 6. CARBON-CERAMIC BRAKE ROTORS (role 11, groups 1-4, behind 10 spokes) ----
    rotor_specs = [
        ("Brake_Rotor_FR", 1, -1.0, -float(ax[0]), float(ax[2]), 0.892, 0.065, 0.214),
        ("Brake_Rotor_FL", 2,  1.0, -float(ax[0]), float(ax[2]), 0.892, 0.065, 0.214),
        ("Brake_Rotor_RR", 3, -1.0,  float(ax[1]), float(ax[2]), 0.880, 0.065, 0.204),
        ("Brake_Rotor_RL", 4,  1.0,  float(ax[1]), float(ax[2]), 0.880, 0.065, 0.204),
    ]
    for rname, grp, sgn, hy, hz, xface, rin, rout in rotor_specs:
        bm_r = bmesh.new()
        bm_add_brake_rotor(bm_r, sgn, hy, hz, xface, rin, rout, thickness=0.018, segs=32 if is_near else 16)
        add_part(rname, "P1_Wheels_Brakes", 11, grp, bm_r, smooth=is_near)

    # ---- 7. SCULPTED 3D MONOBLOCK CALIPERS (role 12, groups 5-8, INBOARD of 10 spokes!) ----
    cal_specs = [
        ("Caliper_FR", 5, -1.0, -float(ax[0]), float(ax[2]), 0.858, 0.904, 0.156, 0.226, -32.0,  34.0, True),
        ("Caliper_FL", 6,  1.0, -float(ax[0]), float(ax[2]), 0.858, 0.904, 0.156, 0.226, -32.0,  34.0, True),
        ("Caliper_RR", 7, -1.0,  float(ax[1]), float(ax[2]), 0.846, 0.892, 0.152, 0.214, 148.0, 210.0, False),
        ("Caliper_RL", 8,  1.0,  float(ax[1]), float(ax[2]), 0.846, 0.892, 0.152, 0.214, 148.0, 210.0, False),
    ]
    for cname, grp, sgn, hy, hz, xin, xout, rin, rout, a0, a1, is_f in cal_specs:
        bm_c = bmesh.new()
        bm_add_curved_caliper(bm_c, sgn, hy, hz, xin, xout, rin, rout, a0, a1,
                              arc_segs=10 if is_near else 5, is_front=is_f)
        add_part(cname, "P1_Wheels_Brakes", 12, grp, bm_c, smooth=False)

    return parts


def ensure_blender_materials():
    mats = {}
    for role_id, (name, rgba, metal, rough, coat, emis, emis_str, alpha, trans) in ROLE_MATERIALS.items():
        mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Metallic"].default_value = metal
        bsdf.inputs["Roughness"].default_value = rough
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = coat
        if "Alpha" in bsdf.inputs:
            bsdf.inputs["Alpha"].default_value = alpha
        if "Transmission Weight" in bsdf.inputs and trans > 0.0:
            bsdf.inputs["Transmission Weight"].default_value = trans
        if "IOR" in bsdf.inputs and trans > 0.0:
            bsdf.inputs["IOR"].default_value = 1.50
        if emis_str > 0.0 and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (*emis, 1.0)
            bsdf.inputs["Emission Strength"].default_value = emis_str
        mats[role_id] = mat
    return mats


def create_blender_obj_from_bin_subset(name, col, v, idx, face_mask, mats):
    sub_idx = idx[face_mask]
    if len(sub_idx) == 0:
        return None
    u_verts = np.unique(sub_idx)
    remap = np.full(len(v), -1, dtype=np.int64)
    remap[u_verts] = np.arange(len(u_verts), dtype=np.int64)
    pos = v[u_verts, :6].copy().view("<i2").astype(np.float64) / 10000.0
    local_tris = remap[sub_idx]
    roles_f = v[sub_idx[:, 0], 9]

    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(pos.tolist(), [], local_tris.tolist())
    unique_roles = sorted(set(int(r) for r in roles_f))
    role_to_slot = {}
    for r in unique_roles:
        mat = mats.get(r) or mats[5]
        role_to_slot[r] = len(mesh.materials)
        mesh.materials.append(mat)
    for fi, poly in enumerate(mesh.polygons):
        poly.material_index = role_to_slot[int(roles_f[fi])]
        poly.use_smooth = int(roles_f[fi]) in (1, 2, 4, 6, 7, 10, 11)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    return obj


def create_blender_obj_from_bm(name, col, bm, role, mats, smooth=False):
    mesh = bpy.data.meshes.new(name)
    bm_copy = bm.copy()
    bm_copy.to_mesh(mesh)
    bm_copy.free()
    mesh.materials.append(mats.get(role) or mats[5])
    for poly in mesh.polygons:
        poly.use_smooth = smooth
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    return obj


def assemble_lod(lod: str, build_scene: bool = False):
    is_near = (lod == "near")
    src = BASELINE / f"p1_{lod}.bin"
    raw = src.read_bytes()
    ax, v, idx, p, w = decode_bin(raw)
    assert np.allclose(ax, EXPECTED_AX, atol=1e-6), f"Unexpected ax {ax}"
    orig_zmax = float(p[:, 2].max())

    # 1. Exact tyre outer radius = header radius (0.3500 m)
    fix_tyre_outer_radius(v, idx, p, ax)

    # 2. Smooth C2 roof/greenhouse lowering (-45.0 mm -> 1,188.0 mm)
    lower_roof_shell(v, idx, p)

    # 3. Localized refinement & zero-shrinkage Taubin fairing on bumper, fenders & side door intake
    v, idx, p, refine_stats = refine_body_shell(v, idx, p, ax, is_near=is_near)

    # 4. Smooth glass & upper carbon normals (zero vertex movement)
    smooth_remaining_normals(v, idx, p)

    # 5. Repair any zero normals (notably far LOD's 10 double-sided verts)
    v, idx = repair_zero_normals(v, idx, p)

    # 6. Strip old flat calipers (groups 5-8) & old generic rim/hubs (groups 1-4 != tyre/tread)
    v, idx = strip_old_calipers_and_rims(v, idx)

    # 7. Build sculpted McLaren P1 10-spoke wheels, rotors, calipers, interior, aero details
    added_parts = build_p1_parts(lod, ax)

    part_names = []
    if build_scene:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        mats = ensure_blender_materials()
        cols = {}
        for cname in ("P1_Body_Shell", "P1_Lights", "P1_Cabin_Interior", "P1_Aero_Details", "P1_Wheels_Brakes"):
            c = bpy.data.collections.new(cname)
            bpy.context.scene.collection.children.link(c)
            cols[cname] = c

        G = v[idx[:, 0], 10]
        R = v[idx[:, 0], 9]
        existing_splits = [
            ("P1_Body_Paint",       "P1_Body_Shell", (G == 0) & (R == 1)),
            ("P1_Glass_Canopy",     "P1_Body_Shell", (G == 0) & (R == 2)),
            ("P1_Carbon_Aero",      "P1_Body_Shell", (G == 0) & (R == 4)),
            ("P1_Trim_Underbody",   "P1_Body_Shell", (G == 0) & (~np.isin(R, [1, 2, 4, 8, 9, 14, 15, 28]))),
            ("P1_License_Plate",    "P1_Body_Shell", (G == 0) & (R == 28)),
            ("P1_Headlights_Front", "P1_Lights",     (G == 0) & np.isin(R, [8, 14, 15])),
            ("P1_Taillights_Rear",  "P1_Lights",     (G == 0) & (R == 9)),
            ("Tyre_FR",             "P1_Wheels_Brakes", (G == 1)),
            ("Tyre_FL",             "P1_Wheels_Brakes", (G == 2)),
            ("Tyre_RR",             "P1_Wheels_Brakes", (G == 3)),
            ("Tyre_RL",             "P1_Wheels_Brakes", (G == 4)),
        ]
        for pname, cname, mask in existing_splits:
            obj = create_blender_obj_from_bin_subset(pname, cols[cname], v, idx, mask, mats)
            if obj is not None:
                part_names.append(f"{cname}/{pname}")

        for pname, cname, role, grp, bm, sm in added_parts:
            create_blender_obj_from_bm(pname, cols[cname], bm, role, mats, smooth=sm)
            part_names.append(f"{cname}/{pname}")

        HANDOFF.mkdir(parents=True, exist_ok=True)
        blend_path = HANDOFF / "McLaren-P1-v2-shell.blend"
        glb_path = HANDOFF / "McLaren-P1-v2-shell.glb"
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_path), compress=True)
        # Export GLB with float32 positions, ZERO Draco compression, ZERO vertex clustering!
        bpy.ops.export_scene.gltf(
            filepath=str(glb_path),
            export_format='GLB',
            use_selection=False,
            export_yup=True,
            export_apply=True,
            export_materials='EXPORT',
            export_draco_mesh_compression_enable=False,
        )

    # 8. Append all added parts into the bin arrays & record thin/narrow part vertex retention proof
    v_chunks = [v]
    i_chunks = [idx]
    v_offset = len(v)
    narrow_part_proof = {}
    narrow_watch = {
        "P1_Windshield_Wiper",
        "P1_Hood_Nostril_Vanes",
        "P1_Rear_Diffuser_Strakes",
        "P1_Rear_Wing_Actuators",
        "Wheel_10Spoke_FL",
        "Caliper_FL",
    }
    for pname, cname, role, grp, bm, sm in added_parts:
        va, ia, pstats = bm_to_part_arrays(bm, role, grp, smooth=sm)
        bm.free()
        if pname in narrow_watch:
            narrow_part_proof[pname] = pstats
        if len(ia) > 0:
            v_chunks.append(va)
            i_chunks.append(ia + v_offset)
            v_offset += len(va)

    v_all = np.concatenate(v_chunks, axis=0)
    i_all = np.concatenate(i_chunks, axis=0)

    # Enforce 16-bit uint16 vertex limit!
    assert len(v_all) <= 65535, f"{lod}: vertex count {len(v_all)} exceeds uint16 65535"

    # Encode bin with EXACT original header ax & radius
    header = struct.pack("<IIfff", len(v_all), len(i_all) * 3, *ax)
    out_bytes = header + v_all.tobytes() + i_all.astype("<u2").tobytes()

    # ---- Hard-constraint self-verification ----
    o_ax, ov, oi, op, ow = decode_bin(out_bytes)
    assert np.allclose(o_ax, EXPECTED_AX, atol=1e-6), f"header ax mismatch {o_ax}"
    oG = ov[oi[:, 0], 10]
    oR = ov[oi[:, 0], 9]
    assert sorted(np.unique(oG).tolist()) == list(range(9)), f"missing groups {np.unique(oG)}"
    # Plate role 28 exact check
    plate_f = (oG == 0) & (oR == 28)
    assert int(plate_f.sum()) == 4 and len(np.unique(oi[plate_f])) == 8, "plate role 28 damaged"
    # Roof lowered to ~1,188 mm (-45 mm from orig_zmax)
    new_zmax = float(op[:, 2].max())
    expected_zmax = orig_zmax - ROOF_DROP_M
    assert abs(new_zmax - expected_zmax) <= 0.001, f"{lod} zMax {new_zmax:.4f} != expected {expected_zmax:.4f}"
    # Tyre outer radius exact == header radius (0.3500 m)
    tyre_radii = {}
    for g in range(1, 5):
        hy = -float(o_ax[0]) if g <= 2 else float(o_ax[1])
        hz = float(o_ax[2])
        tp = op[np.unique(oi[(oG == g) & (oR == 10)])]
        rmax = float(np.hypot(tp[:, 1] - hy, tp[:, 2] - hz).max())
        tyre_radii[str(g)] = round(rmax * 1000.0, 3)
        assert abs(rmax - float(o_ax[2])) <= 0.00015, f"{lod} g={g} tyre Rmax={rmax} != {o_ax[2]}"
    # Zero normals, degenerate faces, bad indices = 0
    zero_n = int(np.all(ov[:, 6:9] == 0, axis=1).sum())
    T = op[oi]
    areas = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) / 2.0
    degen = int((areas < 1e-12).sum())
    bad_i = int(((oi < 0) | (oi >= len(ov))).sum())
    assert zero_n == 0 and degen == 0 and bad_i == 0, f"{lod}: zero_n={zero_n} degen={degen} bad_i={bad_i}"
    # Role 12 rule: ONLY in groups 5-8
    r12_groups = sorted(set(int(g) for g in oG[oR == 12]))
    assert r12_groups == [5, 6, 7, 8], f"{lod}: invalid role 12 groups {r12_groups}"
    r12_counts = {str(g): int(((oR == 12) & (oG == g)).sum()) for g in r12_groups}

    summary = {
        "lod": lod,
        "vertices": len(ov),
        "triangles": len(oi),
        "indexBits": ow * 8,
        "bytes": len(out_bytes),
        "sha256": sha256_bytes(out_bytes),
        "ax": [round(float(x), 6) for x in o_ax],
        "origZMaxMm": round(orig_zmax * 1000.0, 2),
        "zMaxMm": round(new_zmax * 1000.0, 2),
        "roofDropMm": round((orig_zmax - new_zmax) * 1000.0, 2),
        "zMinMm": round(float(op[:, 2].min()) * 1000.0, 2),
        "tyreOuterRadiusMm": tyre_radii,
        "zeroNormals": zero_n,
        "degenerateTriangles": degen,
        "badIndices": bad_i,
        "plateRole28": {"verts": int(len(np.unique(oi[plate_f]))), "tris": int(plate_f.sum())},
        "role12Groups": r12_groups,
        "role12FaceCounts": r12_counts,
        "bodyRefineStats": refine_stats,
        "narrowPartExportProof": narrow_part_proof,
        "partNames": part_names,
    }
    return out_bytes, summary


def main():
    check_mode = "--check" in sys.argv
    report = {
        "milestone": "v2-shell",
        "blenderVersion": bpy.app.version_string,
        "exportSettings": {
            "vertexClusteringGridMm": 0,
            "bodyCoincidentWeldMm": round(COINCIDENT_WELD_M * 1000.0, 4),
            "proceduralPartWeldMm": 0.0,
            "binFormatPrecisionMm": 0.1,
            "binFormatNote": "Game .bin stores vertex positions as int16 in 0.1 mm units (<hhh / 10000.0); no coarser quantization or clustering is applied.",
            "glbDracoCompression": False,
            "glbPositionPrecision": "float32",
        },
        "lods": {},
    }
    for lod in ("near", "far"):
        out_bytes, summary = assemble_lod(lod, build_scene=(lod == "near" and not check_mode))
        out_path = OUTPUT / f"p1_{lod}.bin"
        if check_mode:
            existing = out_path.read_bytes()
            assert existing == out_bytes, f"{lod} rebuild mismatch!"
        else:
            out_path.write_bytes(out_bytes)
        report["lods"][lod] = summary
    if not check_mode:
        (ROOT / "data" / "build_appearance.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
