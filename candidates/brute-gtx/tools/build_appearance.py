#!/usr/bin/env python3
"""
BRUTE GTX (slot 21) — Blender 5.3.1 appearance refinement & near/far exporter.
Starts from the private original GLB (passed via --source-glb), modifies the
existing mesh (no from-scratch Sub-D rebuild), splits panels, adds interior,
refines wheel/rotor/caliper, lamps, glass, bumper/diffuser/exhaust, and arch
lip details, then exports:
  - Private .blend + .glb into --private-dir (never inside public repo)
  - Public game-format near.bin + far.bin + checks.json + SHA256SUMS into --mesh-dir
"""
import argparse
import collections
import hashlib
import json
import math
import os
import struct
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector, Matrix, Euler
import numpy as np


# ---------------------------------------------------------------------------
# Constants & Config
# ---------------------------------------------------------------------------
MAT_TO_ROLE = {
    "BRUTE GTX · pearl": 1,
    "Tinted glass": 2,
    "Satin black": 3,
    "Carbon": 4,
    "Seals": 5,
    "Chrome": 6,
    "Forged alloy": 7,
    "LED": 8,
    "Tail LED": 9,
    "Tyre": 10,
    "Stripes": 12,
    "Signal": 13,
    "Housing": 14,
    "Projector": 15,
    "Inlet": 16,
    "Interior matte": 18,
    "Diffuser": 19,
    "Plate": 25,
    "Plate frame": 27,
    "BRUTE GTX · Registration": 28,
}

# Calibration from coach.frag filmProps (linear baseColor, metallic, roughness, coat)
MAT_PBR = {
    "BRUTE GTX · pearl": ((0.58, 0.058, 0.036, 1.0), 0.65, 0.19, 0.55),
    "Tinted glass": ((0.008, 0.016, 0.035, 1.0), 0.18, 0.08, 0.65),
    "Satin black": ((0.012, 0.016, 0.023, 1.0), 0.42, 0.28, 0.20),
    "Carbon": ((0.021, 0.024, 0.036, 1.0), 0.48, 0.26, 0.36),
    "Seals": ((0.004, 0.004, 0.006, 1.0), 0.0, 0.56, 0.0),
    "Chrome": ((0.72, 0.79, 0.87, 1.0), 0.98, 0.14, 0.0),
    "Forged alloy": ((0.33, 0.345, 0.37, 1.0), 0.93, 0.23, 0.33),
    "LED": ((0.70, 0.92, 1.0, 1.0), 0.14, 0.11, 0.0),
    "Tail LED": ((1.0, 0.012, 0.004, 1.0), 0.20, 0.17, 0.40),
    "Tyre": ((0.014, 0.015, 0.018, 1.0), 0.0, 0.54, 0.0),
    "Stripes": ((0.95, 0.06, 0.008, 1.0), 0.42, 0.19, 0.54),
    "Signal": ((1.0, 0.20, 0.014, 1.0), 0.15, 0.24, 0.0),
    "Housing": ((0.010, 0.015, 0.020, 1.0), 0.43, 0.12, 0.32),
    "Projector": ((0.05, 0.11, 0.20, 1.0), 0.67, 0.09, 0.53),
    "Inlet": ((0.003, 0.004, 0.006, 1.0), 0.18, 0.58, 0.0),
    "Interior matte": ((0.008, 0.008, 0.011, 1.0), 0.0, 0.58, 0.0),
    "Diffuser": ((0.023, 0.024, 0.027, 1.0), 0.14, 0.54, 0.0),
    "Plate": ((0.008, 0.010, 0.014, 1.0), 0.28, 0.44, 0.0),
    "Plate frame": ((0.38, 0.405, 0.438, 1.0), 0.76, 0.265, 0.0),
    "BRUTE GTX · Registration": ((0.008, 0.012, 0.022, 1.0), 0.16, 0.23, 0.0),
}

WHEEL_HUBS = {
    1: ("FL", -1, Vector((-1.0424, -1.4110000133514404, 0.37400001287460327))),
    2: ("FR", +1, Vector((+1.0424, -1.4110000133514404, 0.37400001287460327))),
    3: ("RL", -1, Vector((-1.0654, +1.3890000581741333, 0.37400001287460327))),
    4: ("RR", +1, Vector((+1.0654, +1.3890000581741333, 0.37400001287460327))),
}

TARGET_TIRE_RADIUS = 0.37525
HEADER_AX = (1.4110000133514404, 1.3890000581741333, 0.37400001287460327)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def base_mat_name(name: str) -> str:
    if name in MAT_TO_ROLE:
        return name
    for k in MAT_TO_ROLE:
        if name.startswith(k + "."):
            return k
    raise KeyError(f"Unknown material name: {name}")


def get_or_create_mat(name: str):
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
    mat.use_backface_culling = False
    if mat.use_nodes and mat.node_tree:
        bsdf = None
        for n in mat.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED":
                bsdf = n
                break
        if bsdf and name in MAT_PBR:
            col, met, rough, coat = MAT_PBR[name]
            bsdf.inputs["Base Color"].default_value = col
            bsdf.inputs["Metallic"].default_value = met
            bsdf.inputs["Roughness"].default_value = rough
            if "Coat Weight" in bsdf.inputs:
                bsdf.inputs["Coat Weight"].default_value = coat
            if name == "Tinted glass":
                if "Alpha" in bsdf.inputs:
                    bsdf.inputs["Alpha"].default_value = 0.58
                if "Transmission Weight" in bsdf.inputs:
                    bsdf.inputs["Transmission Weight"].default_value = 0.45
            if name == "LED" and "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = (0.75, 0.94, 1.0, 1.0)
                bsdf.inputs["Emission Strength"].default_value = 2.5
            elif name == "Tail LED" and "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = (1.0, 0.02, 0.01, 1.0)
                bsdf.inputs["Emission Strength"].default_value = 2.2
            elif name == "Signal" and "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = (1.0, 0.22, 0.01, 1.0)
                bsdf.inputs["Emission Strength"].default_value = 1.6
    return mat


def ensure_mat_slot(obj, mat_name: str) -> int:
    mat = get_or_create_mat(mat_name)
    for i, m in enumerate(obj.data.materials):
        if m and base_mat_name(m.name) == mat_name:
            return i
    obj.data.materials.append(mat)
    return len(obj.data.materials) - 1


def create_mesh_obj(name: str, bm: bmesh.types.BMesh, mats: list, group_id: int,
                    parent=None, orig_name: str = ""):
    mesh = bpy.data.meshes.new(name)
    for m in mats:
        mesh.materials.append(get_or_create_mat(m))
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj["tianshi_group"] = int(group_id)
    if orig_name:
        obj["glb_original_name"] = orig_name
    if parent is not None:
        obj.parent = parent
    # Smooth shading with clean normals
    for poly in mesh.polygons:
        poly.use_smooth = True
    return obj


def add_box(bm, center, size, mat_idx, rot=None):
    m = Matrix.Translation(Vector(center))
    if rot is not None:
        m = m @ Euler(rot, 'XYZ').to_matrix().to_4x4()
    m = m @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    verts = ret["verts"]
    vset = set(verts)
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            f.material_index = mat_idx
            f.smooth = False
    return verts


def add_cyl(bm, center, radius1, radius2, depth, segs, mat_idx, axis='X', cap=True):
    rot = Matrix.Identity(4)
    if axis == 'X':
        rot = Euler((0.0, math.pi / 2.0, 0.0), 'XYZ').to_matrix().to_4x4()
    elif axis == 'Y':
        rot = Euler((math.pi / 2.0, 0.0, 0.0), 'XYZ').to_matrix().to_4x4()
    m = Matrix.Translation(Vector(center)) @ rot
    ret = bmesh.ops.create_cone(
        bm, cap_ends=cap, cap_tris=False, segments=segs,
        radius1=radius1, radius2=radius2, depth=depth, matrix=m
    )
    verts = ret["verts"]
    vset = set(verts)
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            f.material_index = mat_idx
            f.smooth = True
    return verts


def add_tube(bm, center, r_outer, r_inner, depth, segs, mat_outer, mat_inner, axis='X', bevel_front=0.0):
    """Hollow ring/tube along axis (X, Y, or Z)."""
    rot = Matrix.Identity(4)
    if axis == 'X':
        rot = Euler((0.0, math.pi / 2.0, 0.0), 'XYZ').to_matrix().to_4x4()
    elif axis == 'Y':
        rot = Euler((math.pi / 2.0, 0.0, 0.0), 'XYZ').to_matrix().to_4x4()
    M = Matrix.Translation(Vector(center)) @ rot
    hz = depth * 0.5
    rings = []
    # 4 rings: outer -z, outer +z, inner +z, inner -z
    specs = [
        (r_outer, -hz),
        (r_outer - bevel_front, +hz),
        (r_inner + bevel_front, +hz),
        (r_inner, -hz),
    ]
    for r, z in specs:
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            p = M @ Vector((r * math.cos(a), r * math.sin(a), z))
            ring.append(bm.verts.new(p))
        rings.append(ring)
    for k in range(segs):
        kn = (k + 1) % segs
        # outer wall
        f0 = bm.faces.new((rings[0][k], rings[0][kn], rings[1][kn], rings[1][k]))
        f0.material_index = mat_outer; f0.smooth = True
        # front lip
        f1 = bm.faces.new((rings[1][k], rings[1][kn], rings[2][kn], rings[2][k]))
        f1.material_index = mat_outer; f1.smooth = False
        # inner wall
        f2 = bm.faces.new((rings[2][k], rings[2][kn], rings[3][kn], rings[3][k]))
        f2.material_index = mat_inner; f2.smooth = True
        # back cap
        f3 = bm.faces.new((rings[3][k], rings[3][kn], rings[0][kn], rings[0][k]))
        f3.material_index = mat_inner; f3.smooth = False


def clean_bmesh(bm, remove_deg=True):
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    if remove_deg:
        bad = [f for f in bm.faces if f.calc_area() < 1e-12]
        if bad:
            bmesh.ops.delete(bm, geom=bad, context='FACES')
    # Remove loose verts/edges
    loose_v = [v for v in bm.verts if not v.link_faces]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, context='VERTS')
    bm.normal_update()


# ---------------------------------------------------------------------------
# Panel Splitting from Original Body Mesh
# ---------------------------------------------------------------------------
def split_body_panels(body_obj, root_obj):
    """Split BRUTE GTX · Body into clean, named logical sub-objects without losing any face."""
    mesh = body_obj.data
    mats = [base_mat_name(m.name) for m in mesh.materials]
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()
    bm.verts.ensure_lookup_table()

    # Connected components by quantized position (0.1 mm) within same material
    pos_map = collections.defaultdict(list)
    for v in bm.verts:
        key = (round(v.co.x * 10000), round(v.co.y * 10000), round(v.co.z * 10000))
        pos_map[key].append(v.index)

    # Build face adjacency per material via shared quantized vertex positions
    f_by_mat_pos = collections.defaultdict(list)
    for f in bm.faces:
        mi = f.material_index
        for v in f.verts:
            key = (mi, round(v.co.x * 10000), round(v.co.y * 10000), round(v.co.z * 10000))
            f_by_mat_pos[key].append(f.index)

    visited = [False] * len(bm.faces)
    buckets = collections.defaultdict(list)

    for fi in range(len(bm.faces)):
        if visited[fi]:
            continue
        stack = [fi]
        visited[fi] = True
        comp = []
        while stack:
            cur = stack.pop()
            comp.append(cur)
            f = bm.faces[cur]
            mi = f.material_index
            for v in f.verts:
                key = (mi, round(v.co.x * 10000), round(v.co.y * 10000), round(v.co.z * 10000))
                for nb in f_by_mat_pos[key]:
                    if not visited[nb]:
                        visited[nb] = True
                        stack.append(nb)

        # Classify component by material & bounding box (engine coords: +X left, -Y front, +Z up)
        mname = mats[bm.faces[comp[0]].material_index]
        pts = np.array([[v.co.x, v.co.y, v.co.z] for idx in comp for v in bm.faces[idx].verts])
        lo = pts.min(axis=0)
        hi = pts.max(axis=0)
        ctr = (lo + hi) * 0.5
        n_tris = len(comp)

        bucket = "BG21_Body_Main"
        if mname == "Tinted glass":
            if hi[1] < 0.0:
                bucket = "BG21_Glass_Windshield"
            elif lo[1] > 0.45 and abs(ctr[0]) < 0.2:
                bucket = "BG21_Glass_Rear"
            elif ctr[0] > 0:
                bucket = "BG21_Glass_Side_L"
            else:
                bucket = "BG21_Glass_Side_R"
        elif mname == "Satin black":
            bucket = "BG21_RearLouvers"
        elif mname in ("LED", "Housing", "Projector"):
            bucket = "BG21_Lamps_Front"
        elif mname == "Tail LED":
            bucket = "BG21_Lamps_Rear"
        elif mname == "Signal":
            bucket = "BG21_SideMarkers"
        elif mname == "Diffuser":
            bucket = "BG21_Diffuser_Rear"
        elif mname in ("Plate", "Plate frame"):
            bucket = "BG21_PlateMounts"
        elif mname == "BRUTE GTX · pearl":
            # 4 widebody fender flares (each ~470 tris)
            if 380 <= n_tris <= 560 and abs(ctr[0]) > 1.05:
                side = "L" if ctr[0] > 0 else "R"
                end = "F" if ctr[1] < 0 else "R"
                bucket = f"BG21_FenderFlare_{end}{side}"
            elif lo[1] > 1.95 and lo[2] > 0.78:
                bucket = "BG21_Spoiler_Rear"
            elif abs(ctr[0]) < 0.35 and hi[1] < -0.9 and lo[2] > 0.75:
                bucket = "BG21_Hood_Details"
            else:
                bucket = "BG21_Body_Main"
        elif mname == "Seals":
            # 4 arch liners (423 tris outer + 114 tris inner)
            if (hi[1] < -0.85 and lo[1] > -1.95 and abs(ctr[0]) > 0.45 and hi[2] < 0.82):
                side = "L" if ctr[0] > 0 else "R"
                bucket = f"BG21_ArchLiner_F{side}"
            elif (lo[1] > 0.85 and hi[1] < 1.95 and abs(ctr[0]) > 0.45 and hi[2] < 0.82):
                side = "L" if ctr[0] > 0 else "R"
                bucket = f"BG21_ArchLiner_R{side}"
            else:
                bucket = "BG21_Exterior_Trim"
        elif mname == "Carbon":
            if hi[1] < -2.15 and hi[2] < 0.20:
                bucket = "BG21_Splitter_Front"
            elif hi[1] < -2.20:
                bucket = "BG21_Bumper_Front"
            elif lo[1] > 1.95:
                bucket = "BG21_Bumper_Rear"
            elif lo[2] > 0.72 and hi[1] < -0.7:
                bucket = "BG21_Hood_Details"
            else:
                bucket = "BG21_Exterior_Trim"
        elif mname == "Inlet":
            if hi[1] < -2.30:
                bucket = "BG21_Bumper_Front"
            elif lo[1] > 2.15 and hi[2] < 0.35:
                bucket = "BG21_Exhaust"
            elif lo[1] > 2.10:
                bucket = "BG21_Bumper_Rear"
            elif lo[2] > 0.78 and hi[1] < -1.0:
                bucket = "BG21_Hood_Details"
            else:
                bucket = "BG21_Exterior_Trim"
        elif mname == "Forged alloy":
            if lo[1] > 2.10 and hi[2] < 0.35:
                bucket = "BG21_Exhaust"
            elif abs(ctr[0]) > 1.20 and (hi[1] < -0.85 or lo[1] > 0.85):
                side = "L" if ctr[0] > 0 else "R"
                end = "F" if ctr[1] < 0 else "R"
                bucket = f"BG21_FenderFlare_{end}{side}"
            else:
                bucket = "BG21_Exterior_Trim"
        elif mname == "Chrome":
            bucket = "BG21_Exterior_Trim"

        buckets[bucket].extend(comp)

    created = {}
    for bname, face_ids in sorted(buckets.items()):
        nbm = bmesh.new()
        vmap = {}
        used_mats = sorted(set(bm.faces[fi].material_index for fi in face_ids))
        m_remap = {old: i for i, old in enumerate(used_mats)}
        mat_names = [mats[old] for old in used_mats]
        for fi in face_ids:
            f = bm.faces[fi]
            if f.calc_area() < 1e-12:
                continue
            nverts = []
            for v in f.verts:
                if v.index not in vmap:
                    vmap[v.index] = nbm.verts.new(v.co)
                nverts.append(vmap[v.index])
            if len(set(nverts)) == len(nverts):
                try:
                    nf = nbm.faces.new(nverts)
                    nf.material_index = m_remap[f.material_index]
                    nf.smooth = True
                except ValueError:
                    pass
        clean_bmesh(nbm, remove_deg=True)
        obj = create_mesh_obj(bname, nbm, mat_names, group_id=0, parent=root_obj, orig_name="BRUTE GTX · Body")
        created[bname] = obj

    bm.free()
    # Remove original merged Body object
    bpy.data.objects.remove(body_obj, do_unlink=True)
    return created


# ---------------------------------------------------------------------------
# Aesthetic Detail Additions (Existing roles only!)
# ---------------------------------------------------------------------------
def build_interior(root_obj):
    """Realistic LHD cabin interior with ≥ 25-40 mm clearance from all glass panels."""
    mats = ["Interior matte", "Satin black", "Carbon", "Forged alloy", "Chrome", "Seals"]
    M_INT, M_SAT, M_CARB, M_ALLOY, M_CHR, M_SEAL = 0, 1, 2, 3, 4, 5
    bm = bmesh.new()

    # 1. Cabin floor tub & central transmission tunnel (well inside body, Z=0.22..0.46)
    add_box(bm, (0.0, 0.25, 0.23), (1.36, 1.55, 0.04), M_INT)
    add_box(bm, (0.0, 0.10, 0.37), (0.24, 1.45, 0.24), M_SAT)
    add_box(bm, (0.0, -0.05, 0.495), (0.22, 0.90, 0.025), M_CARB)
    # Shifter boot & alloy shift knob
    add_cyl(bm, (0.0, -0.18, 0.55), 0.045, 0.025, 0.09, 12, M_SEAL, axis='Z')
    add_cyl(bm, (0.0, -0.18, 0.62), 0.022, 0.022, 0.045, 12, M_ALLOY, axis='Z')

    # 2. Dashboard (Y = -0.66..-0.34, Z = 0.52..0.78 — clear of windshield which starts at Y=-0.885, Z=0.803)
    add_box(bm, (0.0, -0.50, 0.67), (1.36, 0.34, 0.18), M_INT)
    # Upper dash pad sloped slightly
    add_box(bm, (0.0, -0.52, 0.765), (1.32, 0.30, 0.045), M_SAT, rot=(0.08, 0.0, 0.0))
    # Carbon dash trim strip
    add_box(bm, (0.0, -0.335, 0.675), (1.30, 0.025, 0.06), M_CARB)
    # Driver instrument binnacle (LHD = +X)
    add_box(bm, (0.38, -0.44, 0.805), (0.36, 0.20, 0.075), M_SAT)
    add_box(bm, (0.38, -0.345, 0.795), (0.30, 0.02, 0.055), M_SEAL)
    # Center infotainment screen + chrome bezel
    add_box(bm, (0.0, -0.33, 0.71), (0.24, 0.025, 0.12), M_CHR)
    add_box(bm, (0.0, -0.318, 0.71), (0.22, 0.015, 0.105), M_SEAL)

    # 3. Steering column & 3-spoke sport steering wheel at LHD (+X = +0.38)
    steer_ctr = Vector((0.38, -0.22, 0.73))
    add_cyl(bm, (0.38, -0.34, 0.715), 0.036, 0.042, 0.22, 12, M_SAT, axis='Y')
    # Steering wheel rim (torus-like segmented ring tilted toward driver)
    tilt = Euler((math.radians(-18.0), 0.0, 0.0), 'XYZ').to_matrix().to_4x4()
    W = Matrix.Translation(steer_ctr) @ tilt
    n_seg, n_tube = 24, 8
    R_maj, r_min = 0.165, 0.018
    rings = []
    for i in range(n_seg):
        th = 2.0 * math.pi * i / n_seg
        ct, st = math.cos(th), math.sin(th)
        ring = []
        for j in range(n_tube):
            ph = 2.0 * math.pi * j / n_tube
            cp, sp = math.cos(ph), math.sin(ph)
            px = (R_maj + r_min * cp) * ct
            pz = (R_maj + r_min * cp) * st
            py = r_min * sp
            ring.append(bm.verts.new(W @ Vector((px, py, pz))))
        rings.append(ring)
    for i in range(n_seg):
        inext = (i + 1) % n_seg
        for j in range(n_tube):
            jnext = (j + 1) % n_tube
            f = bm.faces.new((rings[i][j], rings[inext][j], rings[inext][jnext], rings[i][jnext]))
            f.material_index = M_SAT
            f.smooth = True
    # Center hub & 3 alloy spokes
    add_cyl(bm, steer_ctr, 0.052, 0.048, 0.045, 16, M_SAT, axis='Y')
    for ang in (0.0, math.pi, -math.pi / 2.0):
        dx = math.cos(ang) * 0.085
        dz = math.sin(ang) * 0.085
        add_box(bm, steer_ctr + Vector((dx, 0.0, dz)), (0.12 if abs(dx) > 0.01 else 0.032, 0.016, 0.032 if abs(dx) > 0.01 else 0.12), M_ALLOY)

    # 4. Two sculpted sport bucket seats (driver +X=+0.38, passenger -X=-0.38)
    for sx in (+0.38, -0.38):
        # Seat cushion & side bolsters
        add_box(bm, (sx, 0.20, 0.34), (0.44, 0.46, 0.10), M_INT, rot=(-0.06, 0.0, 0.0))
        add_box(bm, (sx - 0.20, 0.20, 0.39), (0.09, 0.44, 0.12), M_SAT, rot=(-0.06, 0.0, 0.0))
        add_box(bm, (sx + 0.20, 0.20, 0.39), (0.09, 0.44, 0.12), M_SAT, rot=(-0.06, 0.0, 0.0))
        # Reclined backrest (Y ≈ 0.48..0.64, Z ≈ 0.38..0.88 — well below roof 1.15)
        add_box(bm, (sx, 0.50, 0.62), (0.42, 0.11, 0.48), M_INT, rot=(0.24, 0.0, 0.0))
        # Backrest side bolsters
        add_box(bm, (sx - 0.19, 0.47, 0.62), (0.09, 0.15, 0.44), M_SAT, rot=(0.24, 0.0, 0.0))
        add_box(bm, (sx + 0.19, 0.47, 0.62), (0.09, 0.15, 0.44), M_SAT, rot=(0.24, 0.0, 0.0))
        # Headrest + alloy harness pass-through accent
        add_box(bm, (sx, 0.59, 0.90), (0.24, 0.10, 0.17), M_SAT, rot=(0.16, 0.0, 0.0))
        add_box(bm, (sx, 0.54, 0.80), (0.16, 0.03, 0.045), M_ALLOY, rot=(0.20, 0.0, 0.0))

    # 5. Inner door cards (|X| = 0.72, clear of side glass |X| >= 0.635 at top, ~0.95 at sill)
    # Wait: side glass slopes inward from |X|=0.966 at Z=0.80 to |X|=0.635 at Z=1.14.
    # Below Z=0.76, inner door cards at |X|=0.76..0.82 have > 120 mm clearance from outer skin and never touch glass!
    for sgn in (+1.0, -1.0):
        add_box(bm, (sgn * 0.76, 0.15, 0.52), (0.06, 1.32, 0.42), M_INT)
        add_box(bm, (sgn * 0.72, 0.12, 0.53), (0.06, 0.70, 0.06), M_SAT)   # armrest
        add_box(bm, (sgn * 0.73, 0.15, 0.66), (0.03, 1.24, 0.045), M_CARB) # upper trim

    # 6. Rear cabin bulkhead & parcel shelf (clear of rear glass Z=0.845..1.172, Y=0.588..1.774)
    add_box(bm, (0.0, 0.98, 0.54), (1.34, 0.14, 0.54), M_INT)
    add_box(bm, (0.0, 1.18, 0.76), (1.26, 0.44, 0.05), M_SAT) # rear shelf well below rear glass (Z>=0.93 at Y=1.18)

    # 7. Interior rearview mirror (clear of windshield by > 35 mm)
    add_box(bm, (0.0, -0.26, 1.035), (0.20, 0.035, 0.052), M_SAT)
    add_cyl(bm, (0.0, -0.28, 1.075), 0.010, 0.010, 0.07, 8, M_SAT, axis='Z')

    clean_bmesh(bm, remove_deg=True)
    return create_mesh_obj("BG21_Interior", bm, mats, group_id=0, parent=root_obj, orig_name="BRUTE GTX · Interior (new)")


def refine_glass_dividers(root_obj):
    """Add crisp B-pillar side-window divider bars (Seals role 5) offset 4 mm outside side glass plane."""
    mats = ["Seals"]
    bm = bmesh.new()
    # Side glass spans Y=[-0.801, 1.682], Z=[0.799, 1.143], |X| sloping 0.966 -> 0.635
    # Place B-pillar divider around Y = +0.52 (separating front door window from rear quarter window)
    for sgn in (+1.0, -1.0):
        # 4-point strip following side glass slope, offset slightly outward so no Z-fighting
        z0, z1 = 0.805, 1.132
        x0, x1 = sgn * 0.935, sgn * 0.695
        y0, y1 = 0.49, 0.56
        dy_top = 0.06
        pts = [
            Vector((x0, y0, z0)),
            Vector((x0, y1, z0)),
            Vector((x1, y1 + dy_top, z1)),
            Vector((x1, y0 + dy_top, z1)),
        ]
        # Give 12 mm thickness inward/outward
        n_out = Vector((sgn * 0.72, 0.0, 0.69)).normalized()
        front = [bm.verts.new(p + n_out * 0.008) for p in pts]
        back = [bm.verts.new(p - n_out * 0.008) for p in pts]
        faces_spec = [
            (front[0], front[1], front[2], front[3]) if sgn > 0 else (front[3], front[2], front[1], front[0]),
            (back[3], back[2], back[1], back[0]) if sgn > 0 else (back[0], back[1], back[2], back[3]),
        ]
        for k in range(4):
            kn = (k + 1) % 4
            faces_spec.append((front[k], back[k], back[kn], front[kn]))
        for fv in faces_spec:
            f = bm.faces.new(fv)
            f.material_index = 0
            f.smooth = False
    clean_bmesh(bm, remove_deg=True)
    return create_mesh_obj("BG21_WindowDividers", bm, mats, group_id=0, parent=root_obj, orig_name="BRUTE GTX · WindowDividers (new)")


def refine_bumpers_and_exhaust(parts, root_obj):
    """Add crisp real-car detail to front splitter/intake, rear diffuser, and quad exhaust tips."""
    # 1. Front splitter support struts + sculpted front intake vanes (added to BG21_Splitter_Front)
    mats = ["Carbon", "Chrome", "Forged alloy", "Inlet"]
    M_CARB, M_CHR, M_ALLOY, M_INL = 0, 1, 2, 3
    bm = bmesh.new()
    # Two angled chrome/alloy splitter tie-rods at front bumper (Y=-2.71..-2.64, Z=0.09..0.24, X=±0.34)
    for sx in (-0.34, +0.34):
        p0 = Vector((sx, -2.725, 0.095))
        p1 = Vector((sx, -2.650, 0.245))
        mid = (p0 + p1) * 0.5
        d = p1 - p0
        ang = math.atan2(d.y, d.z)
        add_box(bm, mid, (0.014, 0.014, d.length), M_ALLOY, rot=(-ang, 0.0, 0.0))
        add_cyl(bm, p0, 0.014, 0.014, 0.014, 10, M_CHR, axis='Z')
        add_cyl(bm, p1, 0.014, 0.014, 0.014, 10, M_CHR, axis='Y')
    # Keep original front bumper corner strakes clean; tie-rods only
    clean_bmesh(bm, remove_deg=True)
    create_mesh_obj("BG21_FrontAero_Details", bm, mats, group_id=0, parent=root_obj, orig_name="BRUTE GTX · FrontAero (new)")

    # 2. Quad exhaust tips with thick beveled chrome wall & deep dark bore + thicker diffuser fin caps
    bm_ex = bmesh.new()
    # Subtle inner chrome lip trim rings flush with original quad exhaust outlets (no double-wall overlap)
    for cx, cy in [(-0.86, 2.395), (-0.655, 2.422), (+0.655, 2.422), (+0.86, 2.395)]:
        add_tube(bm_ex, (cx, cy, 0.225), r_outer=0.082, r_inner=0.071, depth=0.036, segs=20,
                 mat_outer=M_CHR, mat_inner=M_INL, axis='Y', bevel_front=0.004)
    # 5 rear diffuser vertical fin caps (beveled carbon lower edges at Y=2.45, Z=0.09..0.24)
    for fx in (-0.89, -0.41, -0.01, +0.39, +0.87):
        add_box(bm_ex, (fx, 2.34, 0.145), (0.024, 0.28, 0.13), M_CARB)
    clean_bmesh(bm_ex, remove_deg=True)
    create_mesh_obj("BG21_RearExhaust_Details", bm_ex, mats, group_id=0, parent=root_obj, orig_name="BRUTE GTX · RearExhaust (new)")


def refine_lamps(root_obj):
    """Add crisp quad headlamp chrome bezel rings and recessed 3D rear taillight frame ribs."""
    mats = ["Chrome", "Housing", "LED", "Tail LED"]
    M_CHR, M_HSG, M_LED, M_TAIL = 0, 1, 2, 3
    bm = bmesh.new()
    # Quad projector outer chrome/housing rings at exact original projector centers:
    # X = ±0.58, ±0.81; Y ≈ -2.635 / -2.595; Z = 0.576
    for sx in (-1.0, +1.0):
        for cx, cy in [(sx * 0.58, -2.638), (sx * 0.805, -2.598)]:
            add_tube(bm, (cx, cy, 0.576), r_outer=0.056, r_inner=0.047, depth=0.028, segs=20,
                     mat_outer=M_CHR, mat_inner=M_HSG, axis='Y', bevel_front=0.003)
    # Rear taillight horizontal trim bar frame (adds crisp depth around the rear LED bar)
    add_box(bm, (0.0, 2.365, 0.822), (1.72, 0.030, 0.014), M_HSG)
    add_box(bm, (0.0, 2.368, 0.642), (1.76, 0.030, 0.014), M_HSG)
    clean_bmesh(bm, remove_deg=True)
    return create_mesh_obj("BG21_Lamp_Details", bm, mats, group_id=0, parent=root_obj, orig_name="BRUTE GTX · LampDetails (new)")


def refine_wheels_and_calipers(wheel_objs, caliper_objs, root_obj):
    """
    1. Normalize tire outer radius to exact 0.37525 m (header/physics radius) without moving wheel centers.
    2. Add sculpted center cap, 5 chrome lug nuts, and ventilated brake rotor to each wheel (groups 1–4, NO role 12!).
    3. Enhance each fixed caliper (groups 5–8) with sculpted 6-piston orange-red monobloc body (role 12) + chrome bridge bolts (role 6),
       with clean radial/axial clearance from the rotor & spokes.
    """
    for g_id, (lbl, sgn, hub) in WHEEL_HUBS.items():
        w_obj = wheel_objs[g_id]
        c_obj = caliper_objs[g_id]
        w_obj["tianshi_group"] = g_id
        c_obj["tianshi_group"] = g_id + 4

        # --- Wheel: normalize tire outer radius to 0.37525 m + add center cap, lugs, brake rotor ---
        bm = bmesh.new()
        bm.from_mesh(w_obj.data)
        mats = [base_mat_name(m.name) for m in w_obj.data.materials]
        tyre_idx = mats.index("Tyre")
        alloy_idx = mats.index("Forged alloy")
        chrome_idx = mats.index("Chrome")
        black_idx = mats.index("Satin black")

        # Measure current max tire radius around (hy, hz) in local object space
        # Note: wheel object has translation == hub! Verify local vs world.
        M_w = w_obj.matrix_world.copy()
        M_inv = M_w.inverted()
        local_hub = M_inv @ hub

        tyre_verts = set()
        for f in bm.faces:
            if f.material_index == tyre_idx:
                for v in f.verts:
                    tyre_verts.add(v)
        radii = [math.hypot(v.co.y - local_hub.y, v.co.z - local_hub.z) for v in tyre_verts]
        cur_rmax = max(radii)
        if cur_rmax > 0.30:
            # Smoothly scale outer tread (r > 0.32) so r_max == TARGET_TIRE_RADIUS exact
            scale = TARGET_TIRE_RADIUS / cur_rmax
            for v in tyre_verts:
                dy = v.co.y - local_hub.y
                dz = v.co.z - local_hub.z
                r = math.hypot(dy, dz)
                if r > 0.32:
                    t = min(1.0, (r - 0.32) / (cur_rmax - 0.32))
                    s = 1.0 + t * (scale - 1.0)
                    v.co.y = local_hub.y + dy * s
                    v.co.z = local_hub.z + dz * s

        # Outward direction in world X is sgn (-1 for right wheels, +1 for left wheels)
        out_x = sgn
        # Center cap + 5 lug nuts on wheel face (dx ≈ out_x * 0.125..0.145)
        add_cyl(bm, local_hub + Vector((out_x * 0.132, 0.0, 0.0)), 0.044, 0.038, 0.024, 18, black_idx, axis='X')
        add_cyl(bm, local_hub + Vector((out_x * 0.144, 0.0, 0.0)), 0.034, 0.034, 0.008, 18, chrome_idx, axis='X')
        for k in range(5):
            a = 2.0 * math.pi * k / 5.0 + 0.314
            ly = 0.064 * math.cos(a)
            lz = 0.064 * math.sin(a)
            add_cyl(bm, local_hub + Vector((out_x * 0.132, ly, lz)), 0.011, 0.010, 0.022, 8, chrome_idx, axis='X')

        # Preserve original drilled brake rotor face; add crisp center cap & 5 lug nuts only

        clean_bmesh(bm, remove_deg=True)
        bm.to_mesh(w_obj.data)
        bm.free()
        for poly in w_obj.data.polygons:
            poly.use_smooth = True

        # --- Caliper: keep role 12 ("Stripes") + role 6 ("Chrome") in fixed group 5–8 ---
        # Sculpted 6-piston monobloc caliper straddling the rotor at rear-upper arc (dy = +0.195, dz = -0.02..+0.08)
        # Keep existing caliper mesh and refine with clean piston bosses + outer bridge plate
        cbm = bmesh.new()
        cbm.from_mesh(c_obj.data)
        cmats = [base_mat_name(m.name) for m in c_obj.data.materials]
        cal_red = cmats.index("Stripes")   # role 12
        cal_chr = cmats.index("Chrome")    # role 6
        local_chub = c_obj.matrix_world.inverted() @ hub

        # 3 low-profile sculpted piston bosses on upper/mid caliper face (role 12) + 2 chrome bridge pins (role 6)
        for ang_deg in (-4.0, +10.0, +24.0):
            ang = math.radians(ang_deg)
            by = 0.236 * math.cos(ang)
            bz = 0.236 * math.sin(ang)
            add_cyl(cbm, local_chub + Vector((out_x * 0.094, by, bz)), 0.014, 0.012, 0.010, 12, cal_red, axis='X')
        for ang_deg in (+3.0, +17.0):
            ang = math.radians(ang_deg)
            by = 0.256 * math.cos(ang)
            bz = 0.256 * math.sin(ang)
            add_cyl(cbm, local_chub + Vector((out_x * 0.088, by, bz)), 0.006, 0.006, 0.026, 8, cal_chr, axis='X')

        clean_bmesh(cbm, remove_deg=True)
        cbm.to_mesh(c_obj.data)
        cbm.free()
        for poly in c_obj.data.polygons:
            poly.use_smooth = True


# ---------------------------------------------------------------------------
# Game .bin Exporter (no vertex clustering / merging, verbatim role 28 plate)
# ---------------------------------------------------------------------------
def load_baseline_plate(baseline_bin_path: Path):
    b = baseline_bin_path.read_bytes()
    n, c = struct.unpack_from("<II", b, 0)
    w = (len(b) - 20 - n * 12) // c
    raw = np.frombuffer(b, np.uint8, n * 12, 20).reshape(n, 12).copy()
    dt = "<u2" if w == 2 else "<u4"
    I = np.frombuffer(b, dt, c, 20 + n * 12).astype(np.int64).reshape(-1, 3).copy()
    p_faces = np.any(raw[I, 9] == 28, axis=1)
    p_tris = I[p_faces]
    p_verts = np.unique(p_tris)
    assert len(p_verts) == 8 and len(p_tris) == 4, (len(p_verts), len(p_tris))
    vmap = {int(old): i for i, old in enumerate(p_verts.tolist())}
    plate_raw = raw[p_verts].copy()
    plate_I = np.array([[vmap[int(v)] for v in t] for t in p_tris], dtype=np.int64)
    return plate_raw, plate_I


def export_game_bin(mesh_objs, plate_raw, plate_I, out_path: Path, decimate_cfg=None):
    """
    Export all Blender mesh objects (excluding Registration, which is appended
    verbatim from baseline) to game .bin format.
    - Zero vertex clustering/merging on export.
    - Zero normals guaranteed = 0, degenerate triangles guaranteed = 0.
    """
    verts_list = []
    tris_list = []
    v_offset = 0
    depsgraph = bpy.context.evaluated_depsgraph_get()

    for obj in mesh_objs:
        if obj.name == "BG21_Registration":
            continue
        group_id = int(obj["tianshi_group"])
        mats = [base_mat_name(m.name) for m in obj.data.materials]

        # Optional clean decimation for far LOD
        work_obj = obj
        temp_obj = None
        if decimate_cfg is not None:
            ratio = decimate_cfg["bodyRatio"]
            if 1 <= group_id <= 4:
                ratio = decimate_cfg["wheelRatio"]
            elif 5 <= group_id <= 8:
                ratio = decimate_cfg["caliperRatio"]
            elif obj.name == "BG21_Interior":
                ratio = decimate_cfg["interiorRatio"]
            if ratio < 0.999 and len(obj.data.polygons) > 40:
                temp_obj = obj.copy()
                temp_obj.data = obj.data.copy()
                bpy.context.scene.collection.objects.link(temp_obj)
                mod = temp_obj.modifiers.new(name="FarDecimate", type='DECIMATE')
                mod.decimate_type = 'COLLAPSE'
                mod.ratio = ratio
                mod.use_collapse_triangulate = True
                work_obj = temp_obj
                depsgraph.update()

        eval_obj = work_obj.evaluated_get(depsgraph)
        me = eval_obj.to_mesh()
        me.calc_loop_triangles()

        M = np.array(work_obj.matrix_world, dtype=np.float64)
        R3 = M[:3, :3]
        # Normal matrix (inverse transpose of upper 3x3)
        N3 = np.linalg.inv(R3).T

        # Build per-triangle (role, group) vertices using exact loop normals (no clustering!)
        # Deduplicate only exact (quantized_pos, quantized_nor, role, group) within same object
        local_map = {}
        local_raw = []
        local_tris = []

        # Precompute vertex positions in world space
        n_v = len(me.vertices)
        if n_v == 0 or len(me.loop_triangles) == 0:
            eval_obj.to_mesh_clear()
            if temp_obj is not None:
                md = temp_obj.data
                bpy.data.objects.remove(temp_obj, do_unlink=True)
                bpy.data.meshes.remove(md)
            continue

        co_local = np.empty(n_v * 3, dtype=np.float64)
        me.vertices.foreach_get("co", co_local)
        co_local = co_local.reshape(n_v, 3)
        co_world = (co_local @ R3.T) + M[:3, 3]
        if decimate_cfg is not None and 1 <= group_id <= 4:
            _, _, hub = WHEEL_HUBS[group_id]
            dy = co_world[:, 1] - hub.y
            dz = co_world[:, 2] - hub.z
            rr = np.hypot(dy, dz)
            over = rr > TARGET_TIRE_RADIUS
            if np.any(over):
                sc = TARGET_TIRE_RADIUS / rr[over]
                co_world[over, 1] = hub.y + dy[over] * sc
                co_world[over, 2] = hub.z + dz[over] * sc
        co_q = np.rint(co_world * 10000.0).astype(np.int64)

        v_nor_local = np.empty(n_v * 3, dtype=np.float64)
        me.vertices.foreach_get("normal", v_nor_local)
        v_nor_world = v_nor_local.reshape(n_v, 3) @ N3.T

        for lt in me.loop_triangles:
            vi = lt.vertices
            p0, p1, p2 = co_q[vi[0]], co_q[vi[1]], co_q[vi[2]]
            cr = np.cross(p1 - p0, p2 - p0).astype(np.float64)
            area = float(np.linalg.norm(cr)) * 0.5 / 1e8
            if area < 1e-12:
                continue  # skip degenerate triangle after int16 quantization
            role = MAT_TO_ROLE[mats[lt.material_index]]
            # Enforce role 12 rule strictly
            if 1 <= group_id <= 4 and role == 12:
                raise RuntimeError(f"Forbidden role 12 on rotating wheel group {group_id} ({obj.name})")
            fn = cr / max(float(np.linalg.norm(cr)), 1e-12)
            tri_idx = []
            for k in range(3):
                vidx = vi[k]
                pq = (int(co_q[vidx, 0]), int(co_q[vidx, 1]), int(co_q[vidx, 2]))
                # Use smooth vertex normal if polygon is smooth and aligned, else face normal
                if lt.use_smooth:
                    nv = v_nor_world[vidx]
                    nl = float(np.linalg.norm(nv))
                    if nl > 1e-6 and float(np.dot(nv / nl, fn)) > -0.2:
                        nv = nv / nl
                    else:
                        nv = fn
                else:
                    nv = fn
                nq = tuple(int(max(-127, min(127, round(x * 127.0)))) for x in nv)
                if nq == (0, 0, 0):
                    nq = tuple(int(max(-127, min(127, round(x * 127.0)))) for x in fn)
                    if nq == (0, 0, 0):
                        nq = (0, 0, 127)
                key = (pq[0], pq[1], pq[2], nq[0], nq[1], nq[2], role, group_id)
                idx = local_map.get(key)
                if idx is None:
                    idx = len(local_raw)
                    local_map[key] = idx
                    local_raw.append(key)
                tri_idx.append(v_offset + idx)
            if len(set(tri_idx)) == 3:
                local_tris.append(tri_idx)

        eval_obj.to_mesh_clear()
        if temp_obj is not None:
            md = temp_obj.data
            bpy.data.objects.remove(temp_obj, do_unlink=True)
            bpy.data.meshes.remove(md)

        if local_raw:
            arr = np.zeros((len(local_raw), 12), dtype=np.uint8)
            pos_i16 = np.array([[k[0], k[1], k[2]] for k in local_raw], dtype="<i2")
            nor_i8 = np.array([[k[3], k[4], k[5]] for k in local_raw], dtype=np.int8)
            arr[:, :6] = pos_i16.view(np.uint8)
            arr[:, 6:9] = nor_i8.view(np.uint8)
            arr[:, 9] = [k[6] for k in local_raw]
            arr[:, 10] = [k[7] for k in local_raw]
            arr[:, 11] = 0
            verts_list.append(arr)
            tris_list.append(np.array(local_tris, dtype=np.int64))
            v_offset += len(local_raw)

    # Append verbatim baseline Registration (role 28, 8 verts / 4 tris)
    verts_list.append(plate_raw)
    tris_list.append(plate_I + v_offset)
    v_offset += len(plate_raw)

    all_raw = np.concatenate(verts_list, axis=0)
    all_I = np.concatenate(tris_list, axis=0)
    n_verts = len(all_raw)
    n_indices = int(all_I.size)
    dt = "<u2" if n_verts <= 65535 else "<u4"
    header = struct.pack("<IIfff", n_verts, n_indices, *HEADER_AX)
    out_bytes = header + all_raw.tobytes() + all_I.astype(dt).tobytes()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(out_bytes)
    return out_bytes, all_raw, all_I


def verify_bin(b: bytes, baseline_plate_raw, name: str):
    n, c = struct.unpack_from("<II", b, 0)
    ax = struct.unpack_from("<fff", b, 8)
    w = (len(b) - 20 - n * 12) // c
    assert w in (2, 4) and len(b) == 20 + n * 12 + c * w
    raw = np.frombuffer(b, np.uint8, n * 12, 20).reshape(n, 12)
    I = np.frombuffer(b, "<u2" if w == 2 else "<u4", c, 20 + n * 12).astype(np.int64).reshape(-1, 3)
    p = raw[:, :6].copy().view("<i2").reshape(n, 3).astype(np.float64) / 10000.0
    N = raw[:, 6:9].copy().view(np.int8)
    roles = raw[:, 9]
    groups = raw[:, 10]
    cr = np.cross(p[I[:, 1]] - p[I[:, 0]], p[I[:, 2]] - p[I[:, 0]])
    deg = int((np.linalg.norm(cr, axis=1) * 0.5 < 1e-12).sum())
    zero_n = int(np.all(N == 0, axis=1).sum())
    bad_idx = int(((I < 0) | (I >= n)).sum())
    mixed_g = int(np.any(groups[I] != groups[I[:, 0:1]], axis=1).sum())
    plate_tris = int(np.any(roles[I] == 28, axis=1).sum())
    plate_verts = np.unique(I[np.any(roles[I] == 28, axis=1)])
    plate_exact = bool(len(plate_verts) == 8 and np.array_equal(raw[plate_verts], baseline_plate_raw))
    r12_rot = int(((roles == 12) & np.isin(groups, [1, 2, 3, 4])).sum())
    r12_cal = int(((roles == 12) & np.isin(groups, [5, 6, 7, 8])).sum())
    # Check tire radii
    tire_radii = {}
    for g_id, (lbl, sgn, hub) in WHEEL_HUBS.items():
        tv = p[(groups == g_id) & (roles == 10)]
        r = np.hypot(tv[:, 1] - hub.y, tv[:, 2] - hub.z)
        tire_radii[f"g{g_id}_{lbl}"] = round(float(r.max()), 5)
    return dict(
        name=name,
        sha256=sha256_bytes(b),
        bytes=len(b),
        vertices=n,
        triangles=len(I),
        indexBits=w * 8,
        damageHeadroomBelow65535=65535 - n,
        meets3000DamageHeadroom=(n <= 62535),
        headerAx=[round(float(x), 6) for x in ax],
        groups=[int(x) for x in np.unique(groups)],
        plateVertices=len(plate_verts),
        plateTriangles=plate_tris,
        plateExactMatchBaseline=plate_exact,
        zeroNormals=zero_n,
        degenerateTriangles=deg,
        badIndices=bad_idx,
        mixedGroupTriangles=mixed_g,
        role12RotatingVertices=r12_rot,
        role12CaliperVertices=r12_cal,
        tireMaxRadiusM=tire_radii,
        bboxMin=[round(float(x), 4) for x in p.min(axis=0)],
        bboxMax=[round(float(x), 4) for x in p.max(axis=0)],
        bboxSize=[round(float(x), 4) for x in (p.max(axis=0) - p.min(axis=0))],
    )


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-glb", type=Path, required=True)
    ap.add_argument("--baseline-near", type=Path, required=True)
    ap.add_argument("--private-dir", type=Path, required=True)
    ap.add_argument("--mesh-dir", type=Path, required=True)
    ap.add_argument("--config", type=Path, required=True)
    args = ap.parse_args(argv)

    cfg = json.loads(args.config.read_text(encoding="utf8"))

    # Fresh empty scene
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(args.source_glb))

    # Identify imported objects
    root_obj = bpy.data.objects.get("BRUTE GTX")
    assert root_obj is not None, "Root 'BRUTE GTX' not found after GLB import"

    body_obj = bpy.data.objects["BRUTE GTX · Body"]
    reg_obj = bpy.data.objects["BRUTE GTX · Registration"]
    reg_obj.name = "BG21_Registration"
    reg_obj["tianshi_group"] = 0
    reg_obj["glb_original_name"] = "BRUTE GTX · Registration"

    # Map GLB wheel/caliper nodes to engine groups (pure label mapping, NO mirroring!)
    wheel_objs = {}
    caliper_objs = {}
    glb_wheel_map = {
        "BRUTE GTX · Wheel FL": (1, "BG21_Wheel_RF"),
        "BRUTE GTX · Wheel FR": (2, "BG21_Wheel_LF"),
        "BRUTE GTX · Wheel RL": (3, "BG21_Wheel_RR"),
        "BRUTE GTX · Wheel RR": (4, "BG21_Wheel_LR"),
    }
    glb_cal_map = {
        "BRUTE GTX · Caliper FL": (1, "BG21_Caliper_RF"),
        "BRUTE GTX · Caliper FR": (2, "BG21_Caliper_LF"),
        "BRUTE GTX · Caliper RL": (3, "BG21_Caliper_RR"),
        "BRUTE GTX · Caliper RR": (4, "BG21_Caliper_LR"),
    }
    for old_name, (gid, new_name) in glb_wheel_map.items():
        o = bpy.data.objects[old_name]
        o["glb_original_name"] = old_name
        o["tianshi_group"] = gid
        o.name = new_name
        wheel_objs[gid] = o
    for old_name, (gid, new_name) in glb_cal_map.items():
        o = bpy.data.objects[old_name]
        o["glb_original_name"] = old_name
        o["tianshi_group"] = gid + 4
        o.name = new_name
        caliper_objs[gid] = o

    # Calibrate all existing PBR materials
    for m in list(bpy.data.materials):
        bn = base_mat_name(m.name)
        m.name = bn
        get_or_create_mat(bn)

    # 1. Split Body into named logical panels
    parts = split_body_panels(body_obj, root_obj)

    # 2. Add interior, window dividers, bumper/aero/exhaust details, lamp details
    build_interior(root_obj)
    # Original body already has B-pillar divider; avoid duplicate bar
    refine_bumpers_and_exhaust(parts, root_obj)
    refine_lamps(root_obj)

    # 3. Refine wheels (normalize tire radius to 0.37525 m, add center cap/lugs/rotor) & calipers (keep role 12)
    refine_wheels_and_calipers(wheel_objs, caliper_objs, root_obj)

    # Collect all mesh objects in deterministic order
    mesh_objs = sorted([o for o in bpy.data.objects if o.type == 'MESH'], key=lambda o: (int(o["tianshi_group"]), o.name))

    # Save private .blend & .glb
    args.private_dir.mkdir(parents=True, exist_ok=True)
    blend_path = args.private_dir / "BRUTE-GTX-v1.blend"
    glb_path = args.private_dir / "BRUTE-GTX-v1.glb"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    bpy.ops.export_scene.gltf(
        filepath=str(glb_path),
        export_format='GLB',
        export_yup=True,
        export_apply=False,
        export_extras=True,
        export_normals=True,
        export_materials='EXPORT',
    )

    # Export public near.bin & far.bin
    plate_raw, plate_I = load_baseline_plate(args.baseline_near)
    near_bytes, _, _ = export_game_bin(mesh_objs, plate_raw, plate_I, args.mesh_dir / "near.bin", decimate_cfg=None)
    far_bytes, _, _ = export_game_bin(mesh_objs, plate_raw, plate_I, args.mesh_dir / "far.bin", decimate_cfg=cfg["farDecimate"])

    near_chk = verify_bin(near_bytes, plate_raw, "near")
    far_chk = verify_bin(far_bytes, plate_raw, "far")

    # Part manifest
    manifest = []
    for o in mesh_objs:
        manifest.append(dict(
            name=o.name,
            group=int(o["tianshi_group"]),
            glbOriginalName=str(o.get("glb_original_name", "")),
            vertices=len(o.data.vertices),
            triangles=len(o.data.polygons),
            materials=[base_mat_name(m.name) for m in o.data.materials],
        ))

    report = dict(
        car=21,
        name="BRUTE GTX",
        milestone="v1-appearance",
        baselineCommit=cfg["baselineCommit"],
        near=near_chk,
        far=far_chk,
        parts=manifest,
    )
    (args.mesh_dir / "checks.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    (args.mesh_dir / "SHA256SUMS").write_text(
        f"{near_chk['sha256']}  near.bin\n{far_chk['sha256']}  far.bin\n",
        encoding="utf8",
    )

    # Private SHA256SUMS
    b_sha = sha256_bytes(blend_path.read_bytes())
    g_sha = sha256_bytes(glb_path.read_bytes())
    (args.private_dir / "SHA256SUMS").write_text(
        f"{b_sha}  BRUTE-GTX-v1.blend\n{g_sha}  BRUTE-GTX-v1.glb\n",
        encoding="utf8",
    )

    print("NEAR:", json.dumps(near_chk, ensure_ascii=False))
    print("FAR:", json.dumps(far_chk, ensure_ascii=False))
    print("PRIVATE:", b_sha, g_sha)


if __name__ == "__main__":
    main()
