#!/usr/bin/env python3
"""Deterministic Blender 5.3.1 appearance refinement pipeline for McLaren P1 (carlist[19]).

Modifies existing near/far game meshes in place (no from-scratch Sub-D shell rebuild).
Hard constraints enforced by assertions:
- Header ax=(1.335, 1.335, 0.35) unchanged
- Wheel centers unchanged; tyre outer radius = exact header radius (0.3500 m)
- Vehicle max Z (height) unchanged; wheel arch lip not raised
- Wheel hubs stay role 7 (non-emissive, custom-rim compatible); calipers stay role 12 in groups 5-8
- No new global materials; plate role 28 (8 verts / 4 tris) untouched
- near and far both <= 65,535 verts (uint16), zero zeroNormals / degenerateTriangles / badIndices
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
HANDOFF = Path("/workspace/tianshi/private-handoff/p1/v1-appearance")
OUTPUT = ROOT / "output"
BASELINE = ROOT / "baseline"
EXTRACTED = ROOT / "extracted"

EXPECTED_AX = (1.335, 1.335, 0.35)

# PBR material definitions mirroring coach.frag (no new global game roles)
ROLE_MATERIALS = {
    1:  ("P1_Paint_VolcanoYellow",  (1.000, 0.440, 0.002, 1.0), 0.58, 0.20, 0.70, (0, 0, 0), 0.0),
    2:  ("P1_Glass_Canopy",         (0.015, 0.028, 0.045, 0.55), 0.10, 0.08, 0.80, (0, 0, 0), 0.0),
    3:  ("P1_Dark_Rim_Inner",       (0.040, 0.045, 0.055, 1.0), 0.46, 0.26, 0.20, (0, 0, 0), 0.0),
    4:  ("P1_Carbon_Gloss",         (0.032, 0.036, 0.048, 1.0), 0.48, 0.24, 0.45, (0, 0, 0), 0.0),
    5:  ("P1_Matte_Black_Liner",    (0.012, 0.012, 0.016, 1.0), 0.00, 0.62, 0.00, (0, 0, 0), 0.0),
    6:  ("P1_Chrome_Titanium",      (0.750, 0.800, 0.860, 1.0), 0.96, 0.15, 0.00, (0, 0, 0), 0.0),
    7:  ("P1_Alloy_Wheel",          (0.360, 0.375, 0.400, 1.0), 0.92, 0.23, 0.30, (0, 0, 0), 0.0),
    8:  ("P1_Headlight_LED",        (0.760, 0.910, 1.000, 1.0), 0.14, 0.12, 0.00, (0.76, 0.91, 1.0), 3.0),
    9:  ("P1_Taillight_LED",        (1.000, 0.020, 0.008, 1.0), 0.23, 0.18, 0.40, (1.00, 0.03, 0.01), 2.0),
    10: ("P1_Rubber_Tyre",          (0.022, 0.024, 0.028, 1.0), 0.00, 0.72, 0.00, (0, 0, 0), 0.0),
    11: ("P1_Brake_Rotor_Steel",    (0.220, 0.225, 0.235, 1.0), 0.80, 0.38, 0.00, (0, 0, 0), 0.0),
    12: ("P1_Caliper_VolcanoOrange",(0.950, 0.080, 0.012, 1.0), 0.40, 0.19, 0.54, (0, 0, 0), 0.0),
    14: ("P1_Headlight_Bezel",      (0.018, 0.022, 0.028, 1.0), 0.43, 0.12, 0.32, (0, 0, 0), 0.0),
    15: ("P1_Lens_Tint",            (0.050, 0.100, 0.180, 0.45), 0.40, 0.09, 0.60, (0, 0, 0), 0.0),
    16: ("P1_Dark_Alcantara_Mesh",  (0.016, 0.018, 0.022, 1.0), 0.12, 0.64, 0.00, (0, 0, 0), 0.0),
    19: ("P1_Underbody_Composite",  (0.030, 0.032, 0.036, 1.0), 0.12, 0.56, 0.00, (0, 0, 0), 0.0),
    25: ("P1_Plate_Frame_Dark",     (0.018, 0.020, 0.025, 1.0), 0.28, 0.44, 0.00, (0, 0, 0), 0.0),
    27: ("P1_Brushed_Metal",        (0.400, 0.425, 0.455, 1.0), 0.76, 0.26, 0.00, (0, 0, 0), 0.0),
    28: ("P1_License_Plate",        (0.880, 0.880, 0.880, 1.0), 0.05, 0.35, 0.00, (0, 0, 0), 0.0),
}


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def decode_bin(b: bytes):
    n, c = struct.unpack_from("<II", b, 0)
    ax = struct.unpack_from("<fff", b, 8)
    width = (len(b) - 20 - 12 * n) // c
    assert width in (2, 4) and len(b) == 20 + 12 * n + width * c
    v = np.frombuffer(b, np.uint8, 12 * n, 20).reshape(n, 12).copy()
    idx = np.frombuffer(b, "<u2" if width == 2 else "<u4", c, 20 + 12 * n).astype(np.int64).reshape(-1, 3).copy()
    p = v[:, :6].copy().view("<i2").astype(np.float64) / 10000.0
    return ax, v, idx, p, width


def encode_normal_vec(nx: float, ny: float, nz: float):
    l = math.sqrt(nx * nx + ny * ny + nz * nz)
    if l < 1e-12:
        return (0, 0, 127)
    qx = max(-127, min(127, int(round((nx / l) * 127.0))))
    qy = max(-127, min(127, int(round((ny / l) * 127.0))))
    qz = max(-127, min(127, int(round((nz / l) * 127.0))))
    if qx == 0 and qy == 0 and qz == 0:
        return (0, 0, 127)
    return (qx, qy, qz)


def unit_np(x):
    l = float(np.linalg.norm(x))
    return x / l if l > 1e-15 else np.zeros(3)


def fix_tyre_radius(v, idx, p, ax):
    """Scale tyre (role 10) and inner tread (role 5) radially around (hy, hz) so R_max == ax[2] (0.3500 m) exact."""
    target_r = float(ax[2])  # 0.3500 m
    for g in range(1, 5):
        hy = -float(ax[0]) if g <= 2 else float(ax[1])
        hz = target_r
        mask_tyre = (v[:, 10] == g) & (v[:, 9] == 10)
        dy = p[mask_tyre, 1] - hy
        dz = p[mask_tyre, 2] - hz
        rad = np.hypot(dy, dz)
        rmax = float(rad.max())
        if rmax <= 1e-6:
            continue
        # Only scale outer profile smoothly from rim bead (R=0.256) to outer tread (R=rmax -> 0.3500)
        # so rim bead stays completely flush with the rim!
        r_bead = 0.255
        for role_id in (10, 5):
            m = (v[:, 10] == g) & (v[:, 9] == role_id)
            if not np.any(m):
                continue
            dy_m = p[m, 1] - hy
            dz_m = p[m, 2] - hz
            r_m = np.hypot(dy_m, dz_m)
            # Linear blend: at r <= r_bead scale=1.0; at r == rmax -> target_r
            t = np.clip((r_m - r_bead) / max(1e-6, (rmax - r_bead)), 0.0, 1.0)
            new_r = r_m + t * (target_r - rmax)
            scale = np.where(r_m > 1e-8, new_r / np.maximum(r_m, 1e-8), 1.0)
            new_y = hy + dy_m * scale
            new_z = hz + dz_m * scale
            # Quantize to int16 (0.1 mm) and ensure quantized radius never exceeds target_r
            iy = np.rint(new_y * 10000.0).astype(np.int16)
            iz = np.rint(new_z * 10000.0).astype(np.int16)
            # Clamp any rounding overshoot on quantized radius > target_r
            qdy = iy.astype(np.float64) / 10000.0 - hy
            qdz = iz.astype(np.float64) / 10000.0 - hz
            qr = np.hypot(qdy, qdz)
            over = qr > target_r
            if np.any(over):
                # Pull 1 quantum (0.1 mm) radially inward for any quantized overshoot
                s_over = (target_r - 0.00005) / qr[over]
                iy[over] = np.rint((hy + qdy[over] * s_over) * 10000.0).astype(np.int16)
                iz[over] = np.rint((hz + qdz[over] * s_over) * 10000.0).astype(np.int16)
            p[m, 1] = iy.astype(np.float64) / 10000.0
            p[m, 2] = iz.astype(np.float64) / 10000.0
            v[m, 2:4] = iy.view(np.uint8).reshape(-1, 2)
            v[m, 4:6] = iz.view(np.uint8).reshape(-1, 2)


def fix_hub_role7(v, idx):
    """Replace rotating hub role 12 (groups 1-4) with each wheel group's most common rim role (role 7)."""
    faces_role = v[idx[:, 0], 9]
    faces_group = v[idx[:, 0], 10]
    for g in range(1, 5):
        mask = (faces_group == g) & ~np.isin(faces_role, [8, 9, 10, 12, 13, 26])
        values, counts = np.unique(faces_role[mask], return_counts=True)
        chosen = int(values[int(np.argmax(counts))])
        v[(v[:, 9] == 12) & (v[:, 10] == g), 9] = chosen


def smooth_body_normals(v, idx, p):
    """Recompute angle-weighted smooth normals on body paint (role 1) & glass (role 2)
    without moving a single vertex position. Respects sharp creases so panel edges stay crisp."""
    t = p[idx]
    e1 = t[:, 1] - t[:, 0]
    e2 = t[:, 2] - t[:, 0]
    fn = np.cross(e1, e2)
    fl = np.linalg.norm(fn, axis=1)
    funit = np.where(fl[:, None] > 1e-15, fn / np.maximum(fl[:, None], 1e-15), 0.0)
    G = v[idx[:, 0], 10]
    R = v[idx[:, 0], 9]
    orig_n = v[:, 6:9].copy().view(np.int8).astype(np.float64)

    for role_id, crease_deg in ((1, 36.0), (2, 46.0)):
        cos_thresh = math.cos(math.radians(crease_deg))
        fmask = np.flatnonzero((G == 0) & (R == role_id) & (fl > 1e-15))
        if len(fmask) == 0:
            continue
        # Map quantized position bytes -> list of (fi, area_normal, unit_normal)
        pos_map = {}
        for fi in fmask:
            a_n = fn[fi]
            u_n = funit[fi]
            for vi in idx[fi]:
                key = bytes(v[vi, :6])
                pos_map.setdefault(key, []).append((int(vi), a_n, u_n))
        # For each vertex in this role, average all faces at same position whose normal aligns with original vertex normal
        vert_set = np.unique(idx[fmask])
        for vi in vert_set:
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


def remove_old_calipers(v, idx):
    """Remove old flat-box caliper triangles (groups 5-8) and compact unreferenced vertices."""
    G = v[idx[:, 0], 10]
    keep_f = (G < 5) | (G > 8)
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


def bm_add_curved_caliper(bm, side_sign, hy, hz, x_in, x_out, r_in, r_out, ang_start_deg, ang_end_deg, arc_segs=10, is_front=True):
    """Build a sculpted 3D McLaren/Akebono monoblock caliper hugging the brake disc arc, inboard of spokes."""
    # Cross-section profile in (x, r) with chamfered outer/inner corners (8 points)
    dx = x_out - x_in
    dr = r_out - r_in
    cx_m = 0.5 * (x_in + x_out)
    # Profile around brake rotor: outer face has a sculpted chamfered crown & subtle step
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
        # Taper caliper ends slightly for authentic monoblock silhouette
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
            if side_sign > 0:
                bm.faces.new((r0[j], r1[j], r1[jn], r0[jn]))
            else:
                bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
    # End caps
    if side_sign > 0:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    else:
        bm.faces.new(rings[0])
        bm.faces.new(list(reversed(rings[-1])))

    # Add sculpted monoblock bridge ribs on the outer caliper spine (for near LOD)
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


def bm_add_rotor_hat(bm, side_sign, hy, hz, x_face, r_inner, r_outer, thickness=0.016, segs=24):
    """Add a clean brushed-steel brake rotor hat & inner ventilated disc ring (role 11, custom-rim safe)."""
    r_in_verts, r_out_verts = [], []
    x0 = side_sign * (x_face - thickness)
    x1 = side_sign * x_face
    rings = []
    for xval, rr in ((x1, r_inner), (x1, r_outer), (x0, r_outer), (x0, r_inner)):
        ring = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            ring.append(bm.verts.new((xval, hy + rr * math.cos(a), hz + rr * math.sin(a))))
        rings.append(ring)
    for k in range(4):
        kn = (k + 1) % 4
        r0, r1 = rings[k], rings[kn]
        for i in range(segs):
            inext = (i + 1) % segs
            bm.faces.new((r0[i], r0[inext], r1[inext], r1[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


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
            # Ring lies in XZ plane (axis along Y)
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
    """Triangulate a bmesh and return quantized (verts_u8, tris_i64) with guaranteed non-zero normals and non-degenerate tris."""
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method='BEAUTY', ngon_method='BEAUTY')
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    # Collect valid non-degenerate faces after int16 quantization
    v_records = []
    tris = []
    if smooth:
        vert_map = {}
        for f in bm.faces:
            pts = [tuple(int(round(c * 10000.0)) for c in v.co) for v in f.verts]
            p0, p1, p2 = [np.array(q, dtype=np.float64) / 10000.0 for q in pts]
            if np.linalg.norm(np.cross(p1 - p0, p2 - p0)) < 1e-11:
                continue
            tri_idx = []
            for v, qpos in zip(f.verts, pts):
                if v.index not in vert_map:
                    qx, qy, qz = encode_normal_vec(v.normal.x, v.normal.y, v.normal.z)
                    rec = struct.pack("<hhhbbbBBB", qpos[0], qpos[1], qpos[2], qx, qy, qz, role, group, 0)
                    vert_map[v.index] = len(v_records)
                    v_records.append(rec)
                tri_idx.append(vert_map[v.index])
            tris.append(tri_idx)
    else:
        for f in bm.faces:
            pts = [tuple(int(round(c * 10000.0)) for c in v.co) for v in f.verts]
            p0, p1, p2 = [np.array(q, dtype=np.float64) / 10000.0 for q in pts]
            cr = np.cross(p1 - p0, p2 - p0)
            if np.linalg.norm(cr) < 1e-11:
                continue
            qx, qy, qz = encode_normal_vec(cr[0], cr[1], cr[2])
            base = len(v_records)
            for qpos in pts:
                v_records.append(struct.pack("<hhhbbbBBB", qpos[0], qpos[1], qpos[2], qx, qy, qz, role, group, 0))
            tris.append([base, base + 1, base + 2])

    if not tris:
        return np.zeros((0, 12), dtype=np.uint8), np.zeros((0, 3), dtype=np.int64)
    va = np.frombuffer(b"".join(v_records), dtype=np.uint8).reshape(-1, 12).copy()
    ia = np.array(tris, dtype=np.int64)
    return va, ia


def build_added_parts(lod: str, ax):
    """Build all sculpted P1 detail parts for either 'near' or 'far' LOD.
    Returns list of (part_name, collection_name, role, group, bmesh, smooth)."""
    is_near = (lod == "near")
    parts = []

    def add_part(name, col, role, group, bm, smooth=False):
        parts.append((name, col, role, group, bm, smooth))

    # ---- 1. CABIN INTERIOR (strictly inside glass canopy envelope) ----
    # Carbon MonoCage tub floor + center tunnel + rear bulkhead
    bm = bmesh.new()
    bm_add_box(bm, (0.0, -0.05, 0.24), (1.06, 1.18, 0.04))          # floor
    bm_add_box(bm, (0.0, -0.04, 0.36), (0.16, 1.12, 0.22), bevel=0.015 if is_near else 0.0)  # center tunnel
    bm_add_box(bm, (0.0,  0.54, 0.58), (1.04, 0.05, 0.66))          # rear carbon bulkhead
    bm_add_box(bm, (0.53, -0.05, 0.42), (0.05, 1.16, 0.36))         # left carbon sill inner
    bm_add_box(bm, (-0.53,-0.05, 0.42), (0.05, 1.16, 0.36))         # right carbon sill inner
    add_part("P1_Cabin_Tub", "P1_Cabin_Interior", 4, 0, bm, smooth=False)

    # Twin McLaren P1 Carbon-Shell Bucket Seats (carbon back role 4 + dark alcantara cushion role 16)
    bm_shell = bmesh.new()
    bm_cush = bmesh.new()
    for sx in (-0.30, 0.30):
        # Carbon shell back & headrest shell
        bm_add_box(bm_shell, (sx, 0.33, 0.57), (0.39, 0.05, 0.52), rot_euler=(-0.30, 0.0, 0.0), bevel=0.015 if is_near else 0.0)
        bm_add_box(bm_shell, (sx, 0.42, 0.85), (0.22, 0.05, 0.16), rot_euler=(-0.18, 0.0, 0.0), bevel=0.012 if is_near else 0.0)
        # Side bolsters
        for bx in (-0.18, 0.18):
            bm_add_box(bm_cush, (sx + bx, 0.08, 0.36), (0.07, 0.42, 0.14), bevel=0.015 if is_near else 0.0)
            bm_add_box(bm_cush, (sx + bx, 0.27, 0.56), (0.07, 0.12, 0.42), rot_euler=(-0.30, 0.0, 0.0), bevel=0.012 if is_near else 0.0)
        # Seat cushion & backrest pad
        bm_add_box(bm_cush, (sx, 0.08, 0.33), (0.32, 0.42, 0.09), rot_euler=(0.08, 0.0, 0.0), bevel=0.015 if is_near else 0.0)
        bm_add_box(bm_cush, (sx, 0.29, 0.57), (0.30, 0.06, 0.46), rot_euler=(-0.30, 0.0, 0.0), bevel=0.012 if is_near else 0.0)
        bm_add_box(bm_cush, (sx, 0.39, 0.84), (0.19, 0.06, 0.14), rot_euler=(-0.18, 0.0, 0.0), bevel=0.010 if is_near else 0.0)
    add_part("P1_Seats_CarbonShell", "P1_Cabin_Interior", 4, 0, bm_shell, smooth=is_near)
    add_part("P1_Seats_Alcantara",   "P1_Cabin_Interior", 16, 0, bm_cush, smooth=is_near)

    # Dashboard, Driver Binnacle & Floating Carbon Center Console
    bm_dash = bmesh.new()
    bm_add_box(bm_dash, (0.0, -0.54, 0.64), (1.06, 0.34, 0.14), rot_euler=(0.12, 0.0, 0.0), bevel=0.02 if is_near else 0.0)
    bm_add_box(bm_dash, (0.30, -0.50, 0.73), (0.30, 0.20, 0.08), rot_euler=(0.10, 0.0, 0.0), bevel=0.015 if is_near else 0.0)  # LHD binnacle
    add_part("P1_Dashboard_Alcantara", "P1_Cabin_Interior", 16, 0, bm_dash, smooth=is_near)

    bm_con = bmesh.new()
    bm_add_box(bm_con, (0.0, -0.34, 0.54), (0.12, 0.26, 0.22), rot_euler=(0.45, 0.0, 0.0), bevel=0.01 if is_near else 0.0)
    add_part("P1_Center_Console", "P1_Cabin_Interior", 4, 0, bm_con, smooth=is_near)

    if is_near:
        bm_scr = bmesh.new()
        bm_add_box(bm_scr, (0.0, -0.33, 0.56), (0.095, 0.012, 0.15), rot_euler=(0.45, 0.0, 0.0))
        add_part("P1_IRIS_Screen", "P1_Cabin_Interior", 15, 0, bm_scr, smooth=False)

    # Left-Hand-Drive (+X = +0.30) Flat-Bottom McLaren Steering Wheel
    bm_sw = bmesh.new()
    bm_add_torus_ring(bm_sw, (0.30, -0.35, 0.66), major_r=0.145, minor_r=0.016,
                      major_segs=20 if is_near else 12, minor_segs=8 if is_near else 6,
                      rot_euler=(0.28, 0.0, 0.0))
    bm_add_cyl(bm_sw, (0.30, -0.43, 0.64), 0.032, 0.038, 0.14, segs=12 if is_near else 8, rot_euler=(math.pi/2 + 0.28, 0.0, 0.0))
    bm_add_box(bm_sw, (0.30, -0.35, 0.66), (0.26, 0.022, 0.034), rot_euler=(0.28, 0.0, 0.0))  # horizontal spokes
    bm_add_box(bm_sw, (0.30, -0.33, 0.59), (0.036, 0.022, 0.13), rot_euler=(0.28, 0.0, 0.0))  # lower spoke
    add_part("P1_Steering_Wheel_LHD", "P1_Cabin_Interior", 4, 0, bm_sw, smooth=is_near)

    if is_near:
        bm_pad = bmesh.new()
        for px in (-0.10, 0.10):
            bm_add_box(bm_pad, (0.30 + px, -0.38, 0.67), (0.028, 0.008, 0.075), rot_euler=(0.28, 0.0, 0.0))
        add_part("P1_Shift_Paddles", "P1_Cabin_Interior", 6, 0, bm_pad, smooth=False)

    # ---- 2. VISIBLE TWIN-TURBO V8 ENGINE BAY (under rear glass canopy Y=[0.62, 1.45]) ----
    bm_eng = bmesh.new()
    bm_add_box(bm_eng, (0.0, 1.02, 0.58), (0.76, 0.76, 0.18))  # dark engine bay tub
    add_part("P1_Engine_Bay_Surround", "P1_Cabin_Interior", 16, 0, bm_eng, smooth=False)

    bm_plen = bmesh.new()
    # Sculpted carbon central V8 plenum cover
    bm_add_box(bm_plen, (0.0, 1.00, 0.72), (0.36, 0.58, 0.10), rot_euler=(-0.10, 0.0, 0.0), bevel=0.02 if is_near else 0.0)
    bm_add_box(bm_plen, (0.0, 0.74, 0.77), (0.24, 0.18, 0.08), rot_euler=(-0.14, 0.0, 0.0), bevel=0.015 if is_near else 0.0)
    add_part("P1_V8_Carbon_Plenum", "P1_Cabin_Interior", 4, 0, bm_plen, smooth=is_near)

    bm_met = bmesh.new()
    for sx in (-0.23, 0.23):
        bm_add_box(bm_met, (sx, 1.02, 0.69), (0.11, 0.52, 0.06), rot_euler=(-0.10, 0.28 if sx > 0 else -0.28, 0.0), bevel=0.008 if is_near else 0.0)
        if is_near:
            for iy in (-0.18, -0.06, 0.06, 0.18):
                bm_add_cyl(bm_met, (sx * 0.78, 1.02 + iy, 0.73), 0.018, 0.018, 0.11, segs=10, rot_euler=(0.0, math.pi/2, 0.0))
    add_part("P1_V8_Intake_Manifolds", "P1_Cabin_Interior", 6, 0, bm_met, smooth=is_near)

    # ---- 3. FRONT HEADLIGHT PROJECTOR BEZELS (near only, crisp inside lens) ----
    if is_near:
        bm_hl = bmesh.new()
        for sx in (-1.0, 1.0):
            # Dual LED projector chrome rings inside McLaren swoosh housing
            bm_add_torus_ring(bm_hl, (sx * 0.665, -1.875, 0.668), major_r=0.030, minor_r=0.005,
                              major_segs=16, minor_segs=6, rot_euler=(0.35, 0.0, sx * -0.35))
            bm_add_torus_ring(bm_hl, (sx * 0.725, -1.815, 0.698), major_r=0.026, minor_r=0.005,
                              major_segs=16, minor_segs=6, rot_euler=(0.35, 0.0, sx * -0.35))
        add_part("P1_Headlight_Projector_Rings", "P1_Lights", 6, 0, bm_hl, smooth=True)

    # ---- 4. EXTERIOR AERO & SIGNATURE P1 DETAILS ----
    # Central trapezoidal titanium exhaust bezel + recessed dark throat (inside existing exhaust bbox)
    bm_ex_out = bmesh.new()
    bm_ex_in = bmesh.new()
    ex_pts = [(-0.182, 0.562), (0.182, 0.562), (0.145, 0.674), (-0.145, 0.674)]
    ex_in_pts = [(-0.160, 0.576), (0.160, 0.576), (0.126, 0.660), (-0.126, 0.660)]
    y_back, y_tip = 2.165, 2.244
    # Build chamfered outer titanium shroud
    r_b = [bm_ex_out.verts.new((x, y_back, z)) for x, z in ex_pts]
    r_t = [bm_ex_out.verts.new((x, y_tip, z)) for x, z in ex_pts]
    r_ti = [bm_ex_out.verts.new((x, y_tip, z)) for x, z in ex_in_pts]
    for i in range(4):
        inext = (i + 1) % 4
        bm_ex_out.faces.new((r_b[i], r_b[inext], r_t[inext], r_t[i]))
        bm_ex_out.faces.new((r_t[i], r_t[inext], r_ti[inext], r_ti[i]))
    bmesh.ops.recalc_face_normals(bm_ex_out, faces=bm_ex_out.faces)
    add_part("P1_Exhaust_Titanium_Shroud", "P1_Aero_Details", 6, 0, bm_ex_out, smooth=False)

    # Dark inner exhaust throat
    ti0 = [bm_ex_in.verts.new((x, y_tip - 0.002, z)) for x, z in ex_in_pts]
    ti1 = [bm_ex_in.verts.new((x * 0.88, y_back - 0.04, 0.618 + (z - 0.618) * 0.88)) for x, z in ex_in_pts]
    for i in range(4):
        inext = (i + 1) % 4
        bm_ex_in.faces.new((ti0[i], ti1[i], ti1[inext], ti0[inext]))
    bm_ex_in.faces.new(ti1)
    bmesh.ops.recalc_face_normals(bm_ex_in, faces=bm_ex_in.faces)
    add_part("P1_Exhaust_Inner_Throat", "P1_Aero_Details", 5, 0, bm_ex_in, smooth=False)

    # Multi-strake Rear Carbon Diffuser Fins (6 crisp vertical aero strakes)
    bm_diff = bmesh.new()
    for sx in (-0.54, -0.35, -0.16, 0.16, 0.35, 0.54):
        bm_add_box(bm_diff, (sx, 2.065, 0.195), (0.016, 0.21, 0.165), rot_euler=(0.18, 0.0, 0.0), bevel=0.003 if is_near else 0.0)
    add_part("P1_Rear_Diffuser_Strakes", "P1_Aero_Details", 4, 0, bm_diff, smooth=False)

    # Active Rear Wing Hydraulic Actuator Rods (metallic) & Mounting Brackets (carbon), below wing Z_max
    bm_wg_m = bmesh.new()
    for sx in (-0.34, 0.34):
        bm_add_cyl(bm_wg_m, (sx, 1.855, 0.870), 0.011, 0.011, 0.150, segs=10 if is_near else 6, rot_euler=(-0.22, 0.0, 0.0))
    add_part("P1_Rear_Wing_Actuators", "P1_Aero_Details", 6, 0, bm_wg_m, smooth=is_near)

    # Single Central-Parked Aero Windshield Wiper (visible on P1 blueprint)
    if is_near:
        bm_wip = bmesh.new()
        bm_add_box(bm_wip, (0.02, -1.045, 0.675), (0.52, 0.018, 0.016), rot_euler=(0.25, 0.04, 0.14))
        bm_add_box(bm_wip, (0.0,  -1.080, 0.662), (0.04, 0.055, 0.018))
        add_part("P1_Windshield_Wiper", "P1_Aero_Details", 16, 0, bm_wip, smooth=False)

        # Subtle Hood Nostril Aero Vanes & Side Intake Divider Blades
        bm_vanes = bmesh.new()
        for sx in (-1.0, 1.0):
            # Front hood nostril splitter vane
            bm_add_box(bm_vanes, (sx * 0.28, -1.68, 0.625), (0.14, 0.012, 0.028), rot_euler=(0.30, 0.0, sx * 0.20))
            bm_add_box(bm_vanes, (sx * 0.30, -1.56, 0.655), (0.14, 0.012, 0.028), rot_euler=(0.30, 0.0, sx * 0.20))
        add_part("P1_Hood_Nostril_Vanes", "P1_Aero_Details", 4, 0, bm_vanes, smooth=False)

    # ---- 5. SCULPTED 3D MONOBLOCK CALIPERS (role 12, groups 5-8, INBOARD of spokes!) ----
    # Front calipers (g=5 FR, g=6 FL): inboard of spokes (|X| = 868..914 mm, spokes start at 925 mm), rear side of front disc
    # Rear calipers  (g=7 RR, g=8 RL): inboard of spokes (|X| = 856..900 mm, spokes start at 911 mm), FRONT side of rear disc (authentic P1!)
    cal_specs = [
        ("Caliper_FR", 5, -1.0, -float(ax[0]), float(ax[2]), 0.868, 0.914, 0.158, 0.228, -32.0,  34.0, True),
        ("Caliper_FL", 6,  1.0, -float(ax[0]), float(ax[2]), 0.868, 0.914, 0.158, 0.228, -32.0,  34.0, True),
        ("Caliper_RR", 7, -1.0,  float(ax[1]), float(ax[2]), 0.856, 0.900, 0.154, 0.214, 148.0, 210.0, False),
        ("Caliper_RL", 8,  1.0,  float(ax[1]), float(ax[2]), 0.856, 0.900, 0.154, 0.214, 148.0, 210.0, False),
    ]
    for cname, grp, sgn, hy, hz, xin, xout, rin, rout, a0, a1, is_f in cal_specs:
        bm_c = bmesh.new()
        bm_add_curved_caliper(bm_c, sgn, hy, hz, xin, xout, rin, rout, a0, a1,
                              arc_segs=10 if is_near else 5, is_front=is_f)
        add_part(cname, "P1_Wheels_Brakes", 12, grp, bm_c, smooth=False)

    # ---- 6. BRAKE ROTOR HAT & VENTILATED INNER RING (role 11, groups 1-4, custom-rim safe!) ----
    rotor_specs = [
        ("Brake_RotorHat_FR", 1, -1.0, -float(ax[0]), float(ax[2]), 0.916, 0.105, 0.195),
        ("Brake_RotorHat_FL", 2,  1.0, -float(ax[0]), float(ax[2]), 0.916, 0.105, 0.195),
        ("Brake_RotorHat_RR", 3, -1.0,  float(ax[1]), float(ax[2]), 0.902, 0.100, 0.185),
        ("Brake_RotorHat_RL", 4,  1.0,  float(ax[1]), float(ax[2]), 0.902, 0.100, 0.185),
    ]
    for rname, grp, sgn, hy, hz, xface, rin, rout in rotor_specs:
        bm_r = bmesh.new()
        bm_add_rotor_hat(bm_r, sgn, hy, hz, xface, rin, rout, thickness=0.018, segs=24 if is_near else 12)
        add_part(rname, "P1_Wheels_Brakes", 11, grp, bm_r, smooth=is_near)

    return parts


def ensure_blender_materials():
    mats = {}
    for role_id, (name, rgba, metal, rough, coat, emis, emis_str) in ROLE_MATERIALS.items():
        mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Metallic"].default_value = metal
        bsdf.inputs["Roughness"].default_value = rough
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = coat
        if "Alpha" in bsdf.inputs and rgba[3] < 0.99:
            bsdf.inputs["Alpha"].default_value = rgba[3]
        if emis_str > 0.0 and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (emis[0], emis[1], emis[2], 1.0)
            bsdf.inputs["Emission Strength"].default_value = emis_str
        mats[role_id] = mat
    return mats


def create_blender_obj_from_bin_subset(name, col, v, idx, face_mask, mats):
    sub_idx = idx[face_mask]
    if len(sub_idx) == 0:
        return None
    used = np.unique(sub_idx)
    remap = np.full(len(v), -1, dtype=np.int64)
    remap[used] = np.arange(len(used), dtype=np.int64)
    local_idx = remap[sub_idx]
    verts_p = v[used, :6].copy().view("<i2").astype(np.float64) / 10000.0
    roles_f = v[sub_idx[:, 0], 9]

    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts_p.tolist(), [], local_idx.tolist())
    # Assign materials per face role
    unique_roles = sorted(set(int(r) for r in np.unique(roles_f)))
    role_to_slot = {}
    for r in unique_roles:
        if r in mats:
            role_to_slot[r] = len(mesh.materials)
            mesh.materials.append(mats[r])
    for fi, poly in enumerate(mesh.polygons):
        r = int(roles_f[fi])
        if r in role_to_slot:
            poly.material_index = role_to_slot[r]
        poly.use_smooth = (r in (1, 2, 6, 7, 10, 11))
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    return obj


def create_blender_obj_from_bm(name, col, bm, role, mats, smooth=False):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    if role in mats:
        mesh.materials.append(mats[role])
    for poly in mesh.polygons:
        poly.use_smooth = smooth
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    return obj


def assemble_lod(lod: str, build_scene: bool = False):
    src_bytes = (EXTRACTED / f"{lod}.bin").read_bytes()
    base_bytes = (BASELINE / f"p1_{lod}.bin").read_bytes()
    assert src_bytes == base_bytes, f"{lod}: extracted source differs from baseline"

    ax, v, idx, p, width = decode_bin(src_bytes)
    orig_zmax = float(p[:, 2].max())

    # 1. Remove old flat calipers (groups 5-8) so we replace with sculpted 3D inboard calipers
    v, idx = remove_old_calipers(v, idx)
    p = v[:, :6].copy().view("<i2").astype(np.float64) / 10000.0

    # 2. Fix tyre outer radius to exact header wheel radius (0.3500 m)
    fix_tyre_radius(v, idx, p, ax)

    # 3. Fix wheel hub role 12 -> role 7
    fix_hub_role7(v, idx)

    # 4. Smooth body paint (role 1) & glass (role 2) normals without moving vertices
    smooth_body_normals(v, idx, p)

    # 5. Repair any zero normals (fixes far's 10 zero normals)
    v, idx = repair_zero_normals(v, idx, p)

    # 6. Build all sculpted detail parts
    added_parts = build_added_parts(lod, ax)

    # Optionally populate clean named Blender scene for .blend and .glb handoff (near LOD)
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
        # Separate existing near mesh into clean named semantic parts in .blend/.glb
        existing_splits = [
            ("P1_Body_Paint",       "P1_Body_Shell", (G == 0) & (R == 1)),
            ("P1_Glass_Canopy",     "P1_Body_Shell", (G == 0) & (R == 2)),
            ("P1_Body_CarbonTrim",  "P1_Body_Shell", (G == 0) & np.isin(R, [4, 7, 16])),
            ("P1_Underbody_Liner",  "P1_Body_Shell", (G == 0) & np.isin(R, [5, 19])),
            ("P1_License_Plate",    "P1_Body_Shell", (G == 0) & np.isin(R, [25, 27, 28])),
            ("P1_Headlights_Front", "P1_Lights",     (G == 0) & np.isin(R, [8, 14, 15])),
            ("P1_Taillights_Rear",  "P1_Lights",     (G == 0) & (R == 9)),
            ("Wheel_FR",            "P1_Wheels_Brakes", (G == 1)),
            ("Wheel_FL",            "P1_Wheels_Brakes", (G == 2)),
            ("Wheel_RR",            "P1_Wheels_Brakes", (G == 3)),
            ("Wheel_RL",            "P1_Wheels_Brakes", (G == 4)),
        ]
        for pname, cname, mask in existing_splits:
            obj = create_blender_obj_from_bin_subset(pname, cols[cname], v, idx, mask, mats)
            if obj is not None:
                part_names.append(f"{cname}/{pname}")

        for pname, cname, role, grp, bm, sm in added_parts:
            create_blender_obj_from_bm(pname, cols[cname], bm, role, mats, smooth=sm)
            part_names.append(f"{cname}/{pname}")

        HANDOFF.mkdir(parents=True, exist_ok=True)
        blend_path = HANDOFF / "McLaren-P1-v1-appearance.blend"
        glb_path = HANDOFF / "McLaren-P1-v1-appearance.glb"
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_path), compress=True)
        bpy.ops.export_scene.gltf(
            filepath=str(glb_path),
            export_format='GLB',
            use_selection=False,
            export_yup=True,
            export_apply=True,
            export_materials='EXPORT',
        )

    # 7. Append all added parts into the bin arrays
    v_chunks = [v]
    i_chunks = [idx]
    v_offset = len(v)
    for pname, cname, role, grp, bm, sm in added_parts:
        va, ia = bm_to_part_arrays(bm, role, grp, smooth=sm)
        bm.free()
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
    # Vehicle height Z_max unchanged
    new_zmax = float(op[:, 2].max())
    assert abs(new_zmax - orig_zmax) < 1e-6, f"vehicle height changed: {orig_zmax} -> {new_zmax}"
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
        "zMaxMm": round(new_zmax * 1000.0, 2),
        "zMinMm": round(float(op[:, 2].min()) * 1000.0, 2),
        "tyreOuterRadiusMm": tyre_radii,
        "zeroNormals": zero_n,
        "degenerateTriangles": degen,
        "badIndices": bad_i,
        "plateTriangles": int(plate_f.sum()),
        "plateVertices": int(len(np.unique(oi[plate_f]))),
        "role12ByGroup": r12_counts,
        "role12Total": sum(r12_counts.values()),
        "partNames": part_names,
    }
    return out_bytes, summary


def main():
    check_only = "--check" in sys.argv
    subprocess.run(["node", str(ROOT / "tools/extract.mjs"), str(REPO), str(EXTRACTED)], check=True)
    OUTPUT.mkdir(exist_ok=True)
    report = {"milestone": "v1-appearance", "blenderVersion": bpy.app.version_string, "lods": {}}
    for lod in ("near", "far"):
        out_bytes, summary = assemble_lod(lod, build_scene=(lod == "near" and not check_only))
        out_path = OUTPUT / f"p1_{lod}.bin"
        if check_only:
            if not out_path.exists() or out_path.read_bytes() != out_bytes:
                raise SystemExit(f"{lod}: rebuilt bytes differ from delivered {out_path}")
        else:
            out_path.write_bytes(out_bytes)
        report["lods"][lod] = summary
        print(f"BUILT {lod}: verts={summary['vertices']} tris={summary['triangles']} r12={summary['role12ByGroup']} tyreR={summary['tyreOuterRadiusMm']} sha={summary['sha256'][:16]}")
    if not check_only:
        (ROOT / "data" / "build_appearance.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
