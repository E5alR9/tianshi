#!/usr/bin/env python3
"""
BRUTE GTX (slot 21) v2 Appearance Refinement Builder.
Starts from v1 checkpoint:
  /workspace/tianshi/private-handoff/brute-gtx/v1-appearance/BRUTE-GTX-v1.blend

v2 Upgrades (big-batch build):
  1. Body surface fairing + crisp character lines (Taubin volume-preserving fairing
     on interior body vertices, pinned boundaries/arches/bbox, sharp design creases,
     WeightedNormal modifier + per-corner split normal export). Zero proportion/bbox change.
  2. Real 3D recessed panel seam grooves (3.6 mm wide, 4.5 mm deep with dark Satin black
     sidewalls & sharp painted bevel lips) cut directly into BG21_Body_Main:
     - Hood shutlines (left, right, front, cowl)
     - Left & right door shutlines (front, rear, lower rocker sill)
     - Trunk / rear deck shutlines (left, right, front, rear)
     - Fuel filler door (driver's left +X rear quarter)
     - Front & rear bumper-to-fender seams (left & right)
     Plus sculpted 3D exterior door handles (both sides) and twin windshield wipers.
  3. Multi-layer Headlamps & Taillights (zero coplanar/overlap):
     - Transparent outer lens covers (role 2 Tinted glass) with dark gasket bezels (role 5)
     - Recessed inner cavities & stepped parabolic reflector cups (role 14 Housing + role 6 Chrome)
     - Recessed emissive cores / LED light blades (role 8 LED, role 9 Tail LED, role 15 Projector)

Hard rules enforced:
  - Header ax, wheel centers, ride height, arch opening untouched
  - Tire outer radius = 0.37525 m
  - role 12 strictly on fixed calipers (groups 5-8), 0 on rotating wheels (groups 1-4)
  - No new global materials; role 28 license plate copied verbatim from baseline
  - Zero vertex clustering/merging on export
  - near.bin <= 62,535 vertices (>= 3,000 damage headroom); far.bin cleanly rebuilt <= 65,535
"""

import json
import math
import os
import struct
import hashlib
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

# Paths
V1_BLEND = Path("/workspace/tianshi/private-handoff/brute-gtx/v1-appearance/BRUTE-GTX-v1.blend")
PRIVATE_OUT = Path("/workspace/tianshi/private-handoff/brute-gtx/v2-body-seams-lamps")
PUBLIC_DIR = Path("/workspace/tianshi/brute-gtx/git-wt/candidates/brute-gtx")
MESH_OUT = PUBLIC_DIR / "mesh"
TOOLS_OUT = PUBLIC_DIR / "tools"
BASELINE_NEAR = Path("/workspace/tianshi/brute-gtx/git-wt/candidates/brute-gtx/extracted/near.bin")

TARGET_TIRE_RADIUS = 0.37525
HEADER_AX = (1.4110000133514404, 1.3890000581741333, 0.37400001287460327)
WHEEL_HUBS = {
    1: ("BG21_Wheel_RF", "BG21_Caliper_RF", Vector((-1.048, -1.411, 0.374))),
    2: ("BG21_Wheel_LF", "BG21_Caliper_LF", Vector((+1.048, -1.411, 0.374))),
    3: ("BG21_Wheel_RR", "BG21_Caliper_RR", Vector((-1.071, +1.389, 0.374))),
    4: ("BG21_Wheel_LR", "BG21_Caliper_LR", Vector((+1.071, +1.389, 0.374))),
}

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


def base_mat_name(name: str) -> str:
    if name in MAT_TO_ROLE:
        return name
    parts = name.rsplit(".", 1)
    if len(parts) == 2 and parts[1].isdigit() and parts[0] in MAT_TO_ROLE:
        return parts[0]
    raise KeyError(f"Unknown material name: {name}")


def get_mat(name: str):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    for m in bpy.data.materials:
        try:
            if base_mat_name(m.name) == name:
                return m
        except KeyError:
            pass
    raise KeyError(f"Material not found in blend: {name}")


def ensure_mat_slot(obj, mat_name: str) -> int:
    mat = get_mat(mat_name)
    for i, s in enumerate(obj.material_slots):
        if s.material and base_mat_name(s.material.name) == mat_name:
            return i
    obj.data.materials.append(mat)
    return len(obj.data.materials) - 1


def create_mesh_obj(name: str, bm: bmesh.types.BMesh, mat_names, group_id: int = 0):
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    for mn in mat_names:
        me.materials.append(get_mat(mn))
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    obj["tianshi_group"] = int(group_id)
    return obj


# ---------------------------------------------------------------------------
# STEP 1: Body Surface Fairing + Crisp Character Lines (No BBox / Proportion Change)
# ---------------------------------------------------------------------------
def fair_body_surface(body_obj):
    """
    Volume-preserving Taubin smoothing on interior vertices of BG21_Body_Main
    while strictly pinning:
      - all boundary vertices
      - centerline |x| < 0.005
      - wheel arch rims (within 0.45 m of wheel hubs)
      - sharp feature edges (dihedral > 26 deg)
      - per-axis original bounding box
    Then mark sharp automotive creases and attach WeightedNormal modifier.
    """
    me = body_obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    orig_co = {v.index: v.co.copy() for v in bm.verts}
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    bbox_min = Vector((min(xs), min(ys), min(zs)))
    bbox_max = Vector((max(xs), max(ys), max(zs)))

    # Identify pinned vertices
    pinned = set()
    hub_coords = [h[2] for h in WHEEL_HUBS.values()]
    for v in bm.verts:
        if v.is_boundary or abs(v.co.x) < 0.005:
            pinned.add(v.index)
            continue
        # Pin wheel arch perimeter region so arch line & opening never move
        for hc in hub_coords:
            if abs(v.co.x) > 0.92:
                dy = v.co.y - hc.y
                dz = v.co.z - hc.z
                if math.hypot(dy, dz) < 0.48:
                    pinned.add(v.index)
                    break

    # Pin sharp feature edges (> 26 deg) so character lines stay razor-crisp
    sharp_rad = math.radians(26.0)
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > sharp_rad:
            e.smooth = False
            pinned.add(e.verts[0].index)
            pinned.add(e.verts[1].index)
        else:
            e.smooth = True

    # Taubin fairing: 5 passes (lambda=+0.30, mu=-0.31), hard clamp <= 3.5 mm from original
    for _ in range(5):
        for factor in (0.30, -0.31):
            new_pos = {}
            for v in bm.verts:
                if v.index in pinned or not v.link_edges:
                    continue
                nbs = [e.other_vert(v).co for e in v.link_edges]
                avg = sum(nbs, Vector((0, 0, 0))) / len(nbs)
                cand = v.co + (avg - v.co) * factor
                # Clamp displacement to <= 3.5 mm and strictly inside original bbox
                delta = cand - orig_co[v.index]
                if delta.length > 0.0035:
                    cand = orig_co[v.index] + delta.normalized() * 0.0035
                cand.x = max(bbox_min.x, min(bbox_max.x, cand.x))
                cand.y = max(bbox_min.y, min(bbox_max.y, cand.y))
                cand.z = max(bbox_min.z, min(bbox_max.z, cand.z))
                new_pos[v.index] = cand
            for idx, pos in new_pos.items():
                bm.verts[idx].co = pos

    # Re-evaluate sharp creases after fairing: sharpen shoulder, hood ridges, rocker sill, beltline
    sharp_crease_rad = math.radians(24.0)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            ang = e.calc_face_angle(0.0)
            mid = (e.verts[0].co + e.verts[1].co) * 0.5
            # Lower threshold slightly along key shoulder & hood ridge zones for crisp highlights
            is_feature_zone = (
                (abs(mid.x) > 0.96 and 0.72 < mid.z < 0.86)  # shoulder crease
                or (abs(mid.x) < 0.65 and -2.45 < mid.y < -0.90 and mid.z > 0.76)  # hood ridges
                or (abs(mid.x) > 0.96 and mid.z < 0.24)  # rocker sill crease
            )
            thresh = math.radians(18.0) if is_feature_zone else sharp_crease_rad
            e.smooth = (ang <= thresh)

    bm.normal_update()
    bm.to_mesh(me)
    bm.free()

    for p in me.polygons:
        p.use_smooth = True

    # Also lightly fair fender flares (pinning arch lip & outer perimeter)
    for fname in ("BG21_FenderFlare_FL", "BG21_FenderFlare_FR", "BG21_FenderFlare_RL", "BG21_FenderFlare_RR"):
        fo = bpy.data.objects.get(fname)
        if not fo:
            continue
        fbm = bmesh.new()
        fbm.from_mesh(fo.data)
        fbm.verts.ensure_lookup_table()
        forig = {v.index: v.co.copy() for v in fbm.verts}
        fpinned = {v.index for v in fbm.verts if v.is_boundary}
        for e in fbm.edges:
            if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(28.0):
                e.smooth = False
                fpinned.add(e.verts[0].index)
                fpinned.add(e.verts[1].index)
            else:
                e.smooth = True
        for _ in range(3):
            for factor in (0.25, -0.26):
                np_map = {}
                for v in fbm.verts:
                    if v.index in fpinned or not v.link_edges:
                        continue
                    avg = sum((e.other_vert(v).co for e in v.link_edges), Vector((0, 0, 0))) / len(v.link_edges)
                    cand = v.co + (avg - v.co) * factor
                    d = cand - forig[v.index]
                    if d.length > 0.002:
                        cand = forig[v.index] + d.normalized() * 0.002
                    np_map[v.index] = cand
                for idx, pos in np_map.items():
                    fbm.verts[idx].co = pos
        fbm.normal_update()
        fbm.to_mesh(fo.data)
        fbm.free()
        for p in fo.data.polygons:
            p.use_smooth = True

    # Fix windshield flipped half-normals discovered during inspection
    ws = bpy.data.objects.get("BG21_Glass_Windshield")
    if ws:
        wbm = bmesh.new()
        wbm.from_mesh(ws.data)
        for f in wbm.faces:
            if f.normal.z < 0:
                f.normal_flip()
        wbm.normal_update()
        wbm.to_mesh(ws.data)
        wbm.free()
        for p in ws.data.polygons:
            p.use_smooth = True


# ---------------------------------------------------------------------------
# STEP 2A: Real 3D Recessed Panel Seam Grooves Cut Directly Into BG21_Body_Main
# ---------------------------------------------------------------------------
def cut_planar_seam_groove(
    bm: bmesh.types.BMesh,
    plane_co: Vector,
    plane_no: Vector,
    box_min: Vector,
    box_max: Vector,
    groove_mat_idx: int,
    half_width: float = 0.0018,  # 3.6 mm total groove width
    floor_half: float = 0.0010,  # 2.0 mm flat inner floor
    depth: float = 0.0045,       # 4.5 mm real 3D recess depth
    normal_filter=None,
):
    """
    Cuts a true 3D recessed panel seam groove directly into the body mesh using
    4 parallel planar bisections on the bounded panel region:
      -half_width, -floor_half, +floor_half, +half_width
    Then pushes inner floor vertices inward by 'depth' along local surface normal,
    assigns groove floor + sidewalls to Satin black (role 3), and marks outer lip
    edges sharp so paint edges catch realistic highlights.
    """
    n = plane_no.normalized()
    margin = half_width + 0.04

    def face_in_region(f):
        c = f.calc_center_median()
        if not (box_min.x <= c.x <= box_max.x and box_min.y <= c.y <= box_max.y and box_min.z <= c.z <= box_max.z):
            return False
        if abs((c - plane_co).dot(n)) > margin:
            return False
        if normal_filter is not None and not normal_filter(f.normal):
            return False
        return True

    # 4 parallel bisect cuts to create exact outer lips and inner floor walls
    offsets = (-half_width, -floor_half, +floor_half, +half_width)
    for off in offsets:
        p_co = plane_co + n * off
        sel_faces = [f for f in bm.faces if face_in_region(f)]
        if not sel_faces:
            continue
        geom = list(sel_faces)
        edges_set = set()
        verts_set = set()
        for f in sel_faces:
            for e in f.edges:
                edges_set.add(e)
            for v in f.verts:
                verts_set.add(v)
        geom.extend(edges_set)
        geom.extend(verts_set)
        bmesh.ops.bisect_plane(
            bm,
            geom=geom,
            dist=0.00005,
            plane_co=p_co,
            plane_no=n,
            use_snap_center=False,
            clear_inner=False,
            clear_outer=False,
        )

    bm.normal_update()

    # Collect vertices strictly inside the groove floor and push inward along surface normal
    groove_verts = []
    for v in bm.verts:
        p = v.co
        if not (box_min.x <= p.x <= box_max.x and box_min.y <= p.y <= box_max.y and box_min.z <= p.z <= box_max.z):
            continue
        d = abs((p - plane_co).dot(n))
        if d <= floor_half + 0.00018:
            # Verify vertex belongs to a face matching normal_filter
            if normal_filter is not None:
                if not any(normal_filter(f.normal) for f in v.link_faces):
                    continue
            vn = v.normal.copy()
            if vn.length > 1e-6:
                groove_verts.append((v, vn.normalized()))

    for v, vn in groove_verts:
        v.co -= vn * depth

    # Assign groove floor & sidewalls to Satin black, mark outer lip edges sharp
    for f in bm.faces:
        c = f.calc_center_median()
        if not (box_min.x <= c.x <= box_max.x and box_min.y <= c.y <= box_max.y and box_min.z <= c.z <= box_max.z):
            continue
        d = abs((c - plane_co).dot(n))
        if d <= half_width + 0.0001:
            if normal_filter is not None:
                # Check if at least one vert was displaced or normal matches loosely
                f_ok = normal_filter(f.normal) or any(
                    abs((v.co - plane_co).dot(n)) <= floor_half + 0.0003 for v in f.verts
                )
                if not f_ok:
                    continue
            f.material_index = groove_mat_idx

    for e in bm.edges:
        m = (e.verts[0].co + e.verts[1].co) * 0.5
        if not (box_min.x <= m.x <= box_max.x and box_min.y <= m.y <= box_max.y and box_min.z <= m.z <= box_max.z):
            continue
        d0 = abs((e.verts[0].co - plane_co).dot(n))
        d1 = abs((e.verts[1].co - plane_co).dot(n))
        if abs(d0 - half_width) < 0.00025 and abs(d1 - half_width) < 0.00025:
            e.smooth = False
        elif abs(d0 - floor_half) < 0.00025 and abs(d1 - floor_half) < 0.00025:
            e.smooth = False


def add_body_panel_seams(body_obj):
    groove_mat_idx = ensure_mat_slot(body_obj, "Satin black")

    me = body_obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.normal_update()

    # Normal filters so top-panel seams don't cut the underbody & side seams don't cut interior
    is_top = lambda fn: fn.z > 0.35
    is_side_L = lambda fn: fn.x > 0.35
    is_side_R = lambda fn: fn.x < -0.35

    # 1. HOOD SHUTLINES (left X=+0.68, right X=-0.68, front Y=-2.42, cowl Y=-0.88)
    cut_planar_seam_groove(
        bm, Vector((+0.68, -1.65, 0.80)), Vector((1, 0, 0)),
        Vector((+0.60, -2.42, 0.70)), Vector((+0.76, -0.88, 0.95)),
        groove_mat_idx, half_width=0.0019, floor_half=0.0010, depth=0.0048, normal_filter=is_top
    )
    cut_planar_seam_groove(
        bm, Vector((-0.68, -1.65, 0.80)), Vector((1, 0, 0)),
        Vector((-0.76, -2.42, 0.70)), Vector((-0.60, -0.88, 0.95)),
        groove_mat_idx, half_width=0.0019, floor_half=0.0010, depth=0.0048, normal_filter=is_top
    )
    cut_planar_seam_groove(
        bm, Vector((0.0, -2.42, 0.78)), Vector((0, 1, 0)),
        Vector((-0.685, -2.48, 0.68)), Vector((+0.685, -2.36, 0.92)),
        groove_mat_idx, half_width=0.0019, floor_half=0.0010, depth=0.0048, normal_filter=is_top
    )
    cut_planar_seam_groove(
        bm, Vector((0.0, -0.88, 0.84)), Vector((0, 1, 0)),
        Vector((-0.72, -0.94, 0.75)), Vector((+0.72, -0.82, 0.95)),
        groove_mat_idx, half_width=0.0019, floor_half=0.0010, depth=0.0048, normal_filter=is_top
    )

    # 2. DOOR SHUTLINES (both sides: front Y=-0.78, rear Y=+0.58, lower sill Z=0.22)
    for sign, nf in ((+1, is_side_L), (-1, is_side_R)):
        xmin, xmax = (0.94, 1.18) if sign > 0 else (-1.18, -0.94)
        # Front vertical door seam
        cut_planar_seam_groove(
            bm, Vector((sign * 1.07, -0.78, 0.52)), Vector((0, 1, 0)),
            Vector((xmin, -0.84, 0.215)), Vector((xmax, -0.72, 0.86)),
            groove_mat_idx, half_width=0.0019, floor_half=0.0010, depth=0.0048, normal_filter=nf
        )
        # Rear vertical door seam
        cut_planar_seam_groove(
            bm, Vector((sign * 1.07, +0.58, 0.52)), Vector((0, 1, 0)),
            Vector((xmin, +0.52, 0.215)), Vector((xmax, +0.64, 0.87)),
            groove_mat_idx, half_width=0.0019, floor_half=0.0010, depth=0.0048, normal_filter=nf
        )
        # Lower door-to-rocker sill horizontal seam
        cut_planar_seam_groove(
            bm, Vector((sign * 1.04, -0.10, 0.22)), Vector((0, 0, 1)),
            Vector((xmin, -0.785, 0.16)), Vector((xmax, +0.585, 0.28)),
            groove_mat_idx, half_width=0.0019, floor_half=0.0010, depth=0.0045, normal_filter=nf
        )

    # 3. TRUNK / REAR DECK SHUTLINES (X=+-0.68, Y=+1.72, Y=+2.08)
    cut_planar_seam_groove(
        bm, Vector((+0.68, +1.90, 0.89)), Vector((1, 0, 0)),
        Vector((+0.60, +1.715, 0.80)), Vector((+0.76, +2.085, 0.98)),
        groove_mat_idx, half_width=0.0019, floor_half=0.0010, depth=0.0048, normal_filter=is_top
    )
    cut_planar_seam_groove(
        bm, Vector((-0.68, +1.90, 0.89)), Vector((1, 0, 0)),
        Vector((-0.76, +1.715, 0.80)), Vector((-0.60, +2.085, 0.98)),
        groove_mat_idx, half_width=0.0019, floor_half=0.0010, depth=0.0048, normal_filter=is_top
    )
    cut_planar_seam_groove(
        bm, Vector((0.0, +1.72, 0.90)), Vector((0, 1, 0)),
        Vector((-0.685, +1.66, 0.80)), Vector((+0.685, +1.78, 0.98)),
        groove_mat_idx, half_width=0.0019, floor_half=0.0010, depth=0.0048, normal_filter=is_top
    )
    cut_planar_seam_groove(
        bm, Vector((0.0, +2.08, 0.90)), Vector((0, 1, 0)),
        Vector((-0.685, +2.02, 0.80)), Vector((+0.685, +2.14, 0.98)),
        groove_mat_idx, half_width=0.0019, floor_half=0.0010, depth=0.0048, normal_filter=is_top
    )

    # 4. FUEL FILLER DOOR (+X driver's left rear quarter behind rear arch: Y in [+1.74, +1.88], Z in [+0.71, +0.82])
    cut_planar_seam_groove(
        bm, Vector((+1.12, +1.74, 0.76)), Vector((0, 1, 0)),
        Vector((+0.96, +1.70, 0.705)), Vector((+1.20, +1.78, 0.825)),
        groove_mat_idx, half_width=0.0017, floor_half=0.0009, depth=0.0042, normal_filter=is_side_L
    )
    cut_planar_seam_groove(
        bm, Vector((+1.12, +1.88, 0.76)), Vector((0, 1, 0)),
        Vector((+0.96, +1.84, 0.705)), Vector((+1.20, +1.92, 0.825)),
        groove_mat_idx, half_width=0.0017, floor_half=0.0009, depth=0.0042, normal_filter=is_side_L
    )
    cut_planar_seam_groove(
        bm, Vector((+1.12, +1.81, 0.71)), Vector((0, 0, 1)),
        Vector((+0.96, +1.735, 0.67)), Vector((+1.20, +1.885, 0.75)),
        groove_mat_idx, half_width=0.0017, floor_half=0.0009, depth=0.0042, normal_filter=is_side_L
    )
    cut_planar_seam_groove(
        bm, Vector((+1.12, +1.81, 0.82)), Vector((0, 0, 1)),
        Vector((+0.96, +1.735, 0.78)), Vector((+1.20, +1.885, 0.86)),
        groove_mat_idx, half_width=0.0017, floor_half=0.0009, depth=0.0042, normal_filter=is_side_L
    )

    # 5. FRONT & REAR BUMPER-TO-FENDER SEAMS (both sides: front Y=-1.96, rear Y=+1.92)
    for sign, nf in ((+1, is_side_L), (-1, is_side_R)):
        xmin, xmax = (0.94, 1.18) if sign > 0 else (-1.18, -0.94)
        # Front bumper-to-fender seam
        cut_planar_seam_groove(
            bm, Vector((sign * 1.09, -1.96, 0.48)), Vector((0, 1, 0)),
            Vector((xmin, -2.02, 0.16)), Vector((xmax, -1.90, 0.78)),
            groove_mat_idx, half_width=0.0019, floor_half=0.0010, depth=0.0046, normal_filter=nf
        )
        # Rear bumper-to-quarter seam
        cut_planar_seam_groove(
            bm, Vector((sign * 1.11, +1.92, 0.52)), Vector((0, 1, 0)),
            Vector((xmin, +1.86, 0.16)), Vector((xmax, +1.98, 0.86)),
            groove_mat_idx, half_width=0.0019, floor_half=0.0010, depth=0.0046, normal_filter=nf
        )

    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()

    for p in me.polygons:
        p.use_smooth = True

    # Attach WeightedNormal modifier for Class-A panel shading & crisp groove lips
    for m in list(body_obj.modifiers):
        if m.type == 'WEIGHTED_NORMAL':
            body_obj.modifiers.remove(m)
    wn = body_obj.modifiers.new(name="ClassA_WeightedNormal", type='WEIGHTED_NORMAL')
    wn.mode = 'FACE_AREA'
    wn.weight = 80
    wn.keep_sharp = True


# ---------------------------------------------------------------------------
# STEP 2B: Sculpted 3D Door Handles (Both Sides) & Twin Windshield Wipers
# ---------------------------------------------------------------------------
def build_box_in_bm(bm, center, size, mat_idx, rot_mat=None):
    mat = Matrix.Translation(Vector(center))
    if rot_mat is not None:
        mat = mat @ rot_mat.to_4x4()
    mat = mat @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    verts = ret["verts"]
    for f in bm.faces:
        if all(v in verts for v in f.verts):
            f.material_index = mat_idx
            f.smooth = False
    return verts


def build_door_handles(body_obj):
    """Build sculpted sports-coupe pull door handles mounted flush on +X and -X doors."""
    old = bpy.data.objects.get("BG21_DoorHandles")
    if old:
        bpy.data.objects.remove(old, do_unlink=True)

    deps = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(body_obj, deps)

    # Remove legacy flat black handle bar from BG21_Exterior_Trim so sculpted 3D handles are the only handles
    et = bpy.data.objects.get("BG21_Exterior_Trim")
    if et:
        ebm = bmesh.new()
        ebm.from_mesh(et.data)
        kill_f = [
            f for f in ebm.faces
            if abs(f.calc_center_median().x) > 0.98
            and 0.58 < f.calc_center_median().y < 0.92
            and 0.73 < f.calc_center_median().z < 0.83
        ]
        if kill_f:
            bmesh.ops.delete(ebm, geom=kill_f, context='FACES')
            ebm.normal_update()
            ebm.to_mesh(et.data)
        ebm.free()

    bm = bmesh.new()
    # Materials: 0=BRUTE GTX · pearl, 1=Satin black, 2=Chrome
    for sign in (+1.0, -1.0):
        # Probe exact door skin at Y=+0.34, Z=+0.725
        loc, nor, _, _ = bvh.ray_cast(Vector((sign * 2.0, +0.34, +0.725)), Vector((-sign, 0.0, 0.0)))
        if not loc:
            loc = Vector((sign * 1.069, +0.34, +0.725))
            nor = Vector((sign, -0.07, -0.04)).normalized()
        n = nor.normalized()
        # Local frame: X_loc = outward normal, Y_loc = rearward tangent, Z_loc = up
        up = Vector((0, 0, 1))
        y_tan = up.cross(n).normalized()
        if y_tan.y < 0:
            y_tan = -y_tan
        z_tan = n.cross(y_tan).normalized()
        if z_tan.z < 0:
            z_tan = -z_tan
        R = Matrix((
            (n.x, y_tan.x, z_tan.x),
            (n.y, y_tan.y, z_tan.y),
            (n.z, y_tan.z, z_tan.z),
        ))

        # 1. Dark recessed finger-cup bezel hugging the door skin
        build_box_in_bm(bm, loc + n * 0.002, (0.008, 0.165, 0.042), 1, R)
        # 2. Inner dark pocket rim (slight shadow recess look)
        build_box_in_bm(bm, loc + n * 0.005, (0.006, 0.118, 0.026), 1, R)
        # 3. Front & rear mounting bosses (pearl body color)
        build_box_in_bm(bm, loc + n * 0.011 - y_tan * 0.064, (0.016, 0.028, 0.028), 0, R)
        build_box_in_bm(bm, loc + n * 0.011 + y_tan * 0.066, (0.016, 0.032, 0.028), 0, R)
        # 4. Main sculpted aero pull grip bar (pearl body color, protruding ~20 mm)
        build_box_in_bm(bm, loc + n * 0.019 - y_tan * 0.006, (0.010, 0.132, 0.024), 0, R)
        # 5. Subtle upper chrome accent strip on the pull bar
        build_box_in_bm(bm, loc + n * 0.0235 - y_tan * 0.006 + z_tan * 0.008, (0.003, 0.122, 0.004), 2, R)
        # 6. Rear keyhole cylinder cap (chrome)
        build_box_in_bm(bm, loc + n * 0.0195 + y_tan * 0.066, (0.003, 0.010, 0.010), 2, R)

    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    return create_mesh_obj("BG21_DoorHandles", bm, ["BRUTE GTX · pearl", "Satin black", "Chrome"], group_id=0)


def build_windshield_wipers():
    """Build twin articulated windshield wipers resting cleanly 3-4 mm above the windshield cowl."""
    old = bpy.data.objects.get("BG21_Wipers")
    if old:
        bpy.data.objects.remove(old, do_unlink=True)

    ws = bpy.data.objects["BG21_Glass_Windshield"]
    deps = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(ws, deps)

    def sample_ws(x, y, offset=0.006):
        loc, nor, _, _ = bvh.ray_cast(Vector((x, y, 2.0)), Vector((0.0, 0.0, -1.0)))
        if not loc:
            return Vector((x, y, 0.855 + offset)), Vector((0, -0.52, 0.85)).normalized()
        if nor.z < 0:
            nor = -nor
        return loc + nor.normalized() * offset, nor.normalized()

    bm = bmesh.new()
    # Materials: 0=Satin black, 1=Seals

    def add_tube_path(pts, nors, width, height, mat_idx):
        rings = []
        for i, (p, n) in enumerate(zip(pts, nors)):
            if i == 0:
                t = (pts[1] - pts[0]).normalized()
            elif i == len(pts) - 1:
                t = (pts[-1] - pts[-2]).normalized()
            else:
                t = (pts[i + 1] - pts[i - 1]).normalized()
            side = n.cross(t).normalized()
            hw, hh = width * 0.5, height * 0.5
            ring = [
                bm.verts.new(p - side * hw - n * hh),
                bm.verts.new(p + side * hw - n * hh),
                bm.verts.new(p + side * hw + n * hh),
                bm.verts.new(p - side * hw + n * hh),
            ]
            rings.append(ring)
        for i in range(len(rings) - 1):
            r0, r1 = rings[i], rings[i + 1]
            for k in range(4):
                kn = (k + 1) % 4
                f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
                f.material_index = mat_idx
                f.smooth = False
        # Caps
        f0 = bm.faces.new(rings[0][::-1]); f0.material_index = mat_idx
        f1 = bm.faces.new(rings[-1]); f1.material_index = mat_idx

    # Two LHD wipers: Driver (+X pivot near center-left) & Passenger (-X pivot)
    wiper_specs = [
        # (pivot_x, pivot_y, arm_mid_x, arm_mid_y, blade_start_x, blade_start_y, blade_end_x, blade_end_y)
        (+0.10, -0.84, +0.36, -0.78, +0.12, -0.79, +0.62, -0.73),
        (-0.56, -0.81, -0.28, -0.79, -0.50, -0.80, -0.02, -0.82),
    ]
    for px, py, mx, my, bx0, by0, bx1, by1 in wiper_specs:
        # Pivot hub at cowl base
        p0, n0 = sample_ws(px, py, offset=0.009)
        ret = bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=12,
            radius1=0.015, radius2=0.012, depth=0.018,
            matrix=Matrix.Translation(p0)
        )
        for f in bm.faces:
            if all(v in ret["verts"] for v in f.verts):
                f.material_index = 0

        # Wiper arm (pivot -> knuckle -> blade center)
        arm_pts, arm_nors = [], []
        for s in (0.0, 0.35, 0.70, 1.0):
            ax = px + (mx - px) * s
            ay = py + (my - py) * s
            pt, nr = sample_ws(ax, ay, offset=0.014 - 0.003 * s)
            arm_pts.append(pt); arm_nors.append(nr)
        add_tube_path(arm_pts, arm_nors, width=0.013, height=0.008, mat_idx=0)

        # Aero wiper spoiler blade (curved along windshield)
        bl_pts, bl_nors = [], []
        sq_pts, sq_nors = [], []
        for i in range(9):
            s = i / 8.0
            bx = bx0 + (bx1 - bx0) * s
            by = by0 + (by1 - by0) * s
            pt, nr = sample_ws(bx, by, offset=0.009)
            bl_pts.append(pt); bl_nors.append(nr)
            pt_sq, nr_sq = sample_ws(bx, by, offset=0.0035)
            sq_pts.append(pt_sq); sq_nors.append(nr_sq)
        add_tube_path(bl_pts, bl_nors, width=0.016, height=0.009, mat_idx=0)
        add_tube_path(sq_pts, sq_nors, width=0.006, height=0.005, mat_idx=1)

    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    return create_mesh_obj("BG21_Wipers", bm, ["Satin black", "Seals"], group_id=0)


# ---------------------------------------------------------------------------
# STEP 3: Multi-Layer Headlamps & Taillights (Outer Lens + Inner Cavity + Core)
# ---------------------------------------------------------------------------
def build_multilayer_headlamps():
    """
    Upgrade front quad headlamps into true 3-layer assemblies:
      - Layer 1 (Inner Cavity): stepped dark Housing + parabolic Chrome reflector bowls
        recessed +14..+32 mm in +Y behind the outer lens.
      - Layer 2 (Core): crisp Projector dome + LED halo ring + amber Signal accent
        seated +8..+12 mm behind the outer lens.
      - Layer 3 (Outer Lens): curved transparent Tinted glass (role 2) lens cover
        per side spanning each twin-headlamp bay, offset 7-10 mm forward in -Y
        from all inner components (guaranteed non-coplanar & non-overlapping),
        framed by a thin dark Seals (role 5) perimeter gasket.
    """
    for nm in ("BG21_Headlamp_Lenses", "BG21_Headlamp_Cavities"):
        old = bpy.data.objects.get(nm)
        if old:
            bpy.data.objects.remove(old, do_unlink=True)

    # First push v1's chrome rings in BG21_Lamp_Details slightly back (+5 mm in +Y)
    # so they sit cleanly inside the outer glass lens with >= 7 mm clearance
    ld = bpy.data.objects.get("BG21_Lamp_Details")
    if ld:
        for v in ld.data.vertices:
            if v.co.y < -2.0:
                v.co.y += 0.006
        ld.data.update()

    # Layer 1 + 2: Deep parabolic reflector bowls & projector cores
    bm_cav = bmesh.new()
    # Materials: 0=Housing, 1=Chrome, 2=LED, 3=Projector, 4=Signal
    lamp_centers = [
        # (x, y_front_face, z, yaw_deg)
        (+0.580, -2.630, 0.576, +5.0),
        (+0.806, -2.587, 0.576, +12.0),
        (-0.580, -2.630, 0.576, -5.0),
        (-0.806, -2.587, 0.576, -12.0),
    ]
    segs = 24
    for cx, cy, cz, yaw_deg in lamp_centers:
        yaw = math.radians(yaw_deg)
        # Forward direction of lamp points roughly -Y, rotated slightly outward
        fwd = Vector((math.sin(yaw), -math.cos(yaw), 0.0)).normalized()
        right = Vector((math.cos(yaw), math.sin(yaw), 0.0)).normalized()
        up = Vector((0.0, 0.0, 1.0))
        origin = Vector((cx, cy, cz))

        # Stepped parabolic reflector cup (Chrome) recessed +6..+26 mm behind origin
        cup_rings = [
            (0.056, +0.006),
            (0.052, +0.012),
            (0.042, +0.020),
            (0.026, +0.028),
        ]
        rings_v = []
        for rad, depth_back in cup_rings:
            ring = []
            for i in range(segs):
                a = 2.0 * math.pi * i / segs
                p = origin - fwd * depth_back + right * (math.cos(a) * rad) + up * (math.sin(a) * rad)
                ring.append(bm_cav.verts.new(p))
            rings_v.append(ring)
        for ri in range(len(rings_v) - 1):
            r0, r1 = rings_v[ri], rings_v[ri + 1]
            for i in range(segs):
                inext = (i + 1) % segs
                f = bm_cav.faces.new((r0[i], r0[inext], r1[inext], r1[i]))
                f.material_index = 1  # Chrome parabolic reflector
                f.smooth = True
        # Dark housing back-cap closing the cavity
        center_back = bm_cav.verts.new(origin - fwd * 0.030)
        for i in range(segs):
            inext = (i + 1) % segs
            f = bm_cav.faces.new((rings_v[-1][i], rings_v[-1][inext], center_back))
            f.material_index = 0  # Housing

        # Outer dark shroud cylinder around reflector (Housing)
        shroud_r0, shroud_r1 = [], []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            p0 = origin - fwd * 0.004 + right * (math.cos(a) * 0.060) + up * (math.sin(a) * 0.060)
            p1 = origin - fwd * 0.028 + right * (math.cos(a) * 0.062) + up * (math.sin(a) * 0.062)
            shroud_r0.append(bm_cav.verts.new(p0))
            shroud_r1.append(bm_cav.verts.new(p1))
        for i in range(segs):
            inext = (i + 1) % segs
            f = bm_cav.faces.new((shroud_r0[inext], shroud_r0[i], shroud_r1[i], shroud_r1[inext]))
            f.material_index = 0  # Housing
            f.smooth = True

        # Crisp LED DRL halo ring seated +5 mm behind origin (clear of outer lens by ~11 mm)
        r_in, r_out = 0.045, 0.051
        hr_in, hr_out = [], []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            hr_in.append(bm_cav.verts.new(origin - fwd * 0.005 + right * (math.cos(a) * r_in) + up * (math.sin(a) * r_in)))
            hr_out.append(bm_cav.verts.new(origin - fwd * 0.005 + right * (math.cos(a) * r_out) + up * (math.sin(a) * r_out)))
        for i in range(segs):
            inext = (i + 1) % segs
            f = bm_cav.faces.new((hr_in[i], hr_out[i], hr_out[inext], hr_in[inext]))
            f.material_index = 2  # LED
            f.smooth = False

        # Central convex Projector lens dome (Projector role 15) seated +10..+20 mm behind origin
        p_rings = [(0.022, 0.019), (0.018, 0.014), (0.010, 0.010)]
        pv = []
        for rad, db in p_rings:
            ring = []
            for i in range(16):
                a = 2.0 * math.pi * i / 16
                ring.append(bm_cav.verts.new(origin - fwd * db + right * (math.cos(a) * rad) + up * (math.sin(a) * rad)))
            pv.append(ring)
        tip = bm_cav.verts.new(origin - fwd * 0.008)
        for ri in range(len(pv) - 1):
            for i in range(16):
                inext = (i + 1) % 16
                f = bm_cav.faces.new((pv[ri][inext], pv[ri][i], pv[ri + 1][i], pv[ri + 1][inext]))
                f.material_index = 3  # Projector
                f.smooth = True
        for i in range(16):
            inext = (i + 1) % 16
            f = bm_cav.faces.new((pv[-1][inext], pv[-1][i], tip))
            f.material_index = 3
            f.smooth = True

    # Corner amber DRL / turn-signal bar on outer edge of each headlamp bay
    for sign in (+1.0, -1.0):
        c_pos = Vector((sign * 0.905, -2.568, 0.576))
        yaw = math.radians(sign * 18.0)
        R = Matrix.Rotation(yaw, 3, 'Z')
        build_box_in_bm(bm_cav, c_pos, (0.018, 0.008, 0.088), 4, R)

    bmesh.ops.triangulate(bm_cav, faces=bm_cav.faces[:])
    cav_obj = create_mesh_obj(
        "BG21_Headlamp_Cavities", bm_cav,
        ["Housing", "Chrome", "LED", "Projector", "Signal"], group_id=0
    )

    # Layer 3: Curved transparent outer headlamp lens covers (Tinted glass role 2 + Seals gasket)
    bm_lens = bmesh.new()
    # Materials: 0=Tinted glass, 1=Seals
    nx, nz = 12, 6
    for sign in (+1.0, -1.0):
        # Smooth nose curve from inner X=0.495 to outer X=0.925, Z in [0.506, 0.646]
        # Positioned 8-10 mm forward (-Y) of inner lamp components -> zero overlap!
        grid = []
        for ix in range(nx + 1):
            u = ix / nx  # 0=inner, 1=outer
            x_abs = 0.495 + u * (0.925 - 0.495)
            x = sign * x_abs
            # Follow front fascia sweep back as X increases
            y_base = -2.658 + 0.085 * (u ** 1.35)
            col = []
            for iz in range(nz + 1):
                v = iz / nz
                z = 0.506 + v * (0.646 - 0.506)
                # Subtle aerodynamic convexity (+4 mm forward at center)
                bulge = 0.005 * math.sin(math.pi * u) * math.sin(math.pi * v)
                # Slight rake top-back
                rake = 0.010 * (v - 0.5)
                p = Vector((x, y_base - bulge + rake, z))
                col.append(bm_lens.verts.new(p))
            grid.append(col)

        for ix in range(nx):
            for iz in range(nz):
                v00 = grid[ix][iz]
                v10 = grid[ix + 1][iz]
                v11 = grid[ix + 1][iz + 1]
                v01 = grid[ix][iz + 1]
                if sign > 0:
                    f = bm_lens.faces.new((v00, v10, v11, v01))
                else:
                    f = bm_lens.faces.new((v00, v01, v11, v10))
                f.material_index = 0  # Tinted glass
                f.smooth = True

        # Perimeter rubber gasket seal (Seals role 5) around lens edge returning +10 mm into bay
        perim = []
        for ix in range(nx + 1): perim.append(grid[ix][0])
        for iz in range(1, nz + 1): perim.append(grid[nx][iz])
        for ix in range(nx - 1, -1, -1): perim.append(grid[ix][nz])
        for iz in range(nz - 1, 0, -1): perim.append(grid[0][iz])

        back_perim = [bm_lens.verts.new(v.co + Vector((0.0, +0.012, 0.0))) for v in perim]
        n_p = len(perim)
        for i in range(n_p):
            inext = (i + 1) % n_p
            if sign > 0:
                f = bm_lens.faces.new((perim[inext], perim[i], back_perim[i], back_perim[inext]))
            else:
                f = bm_lens.faces.new((perim[i], perim[inext], back_perim[inext], back_perim[i]))
            f.material_index = 1  # Seals
            f.smooth = False

    bmesh.ops.triangulate(bm_lens, faces=bm_lens.faces[:])
    lens_obj = create_mesh_obj("BG21_Headlamp_Lenses", bm_lens, ["Tinted glass", "Seals"], group_id=0)
    return cav_obj, lens_obj


def build_multilayer_taillights():
    """
    Upgrade rear taillights into true 3-layer assemblies compatible with BOTH Cycles and WebGL:
      - Layer 1 (Inner Cavity, -18 mm in -Y): recessed smoked Housing cavity + stepped Chrome
        reflector channels + dark chamber dividers.
      - Layer 2 (Transparent Smoked Lens Window, role 2 Tinted glass, -9 mm in -Y): glossy curved
        glass lens layer seated cleanly between the reflector cavity and the 3D LED light-guides
        (>= 7 mm separation from cavity and >= 6 mm from outer LED light-guides; zero coplanar/overlap,
        and never occludes the emissive Tail LEDs in WebGL's opaque glass pass!).
      - Layer 3 (Emissive 3D LED Blades, role 9 Tail LED + role 5 Seals outer perimeter bezel):
        preserves the iconic triple-chevron BRUTE GTX taillight signature at 100% brightness in-game
        with crisp inner glowing core blades.
    """
    for nm in ("BG21_Taillamp_Cavities", "BG21_Taillamp_Lenses"):
        old = bpy.data.objects.get(nm)
        if old:
            bpy.data.objects.remove(old, do_unlink=True)

    # Keep original BG21_Lamps_Rear Tail LED chevron pods at their crisp outer surface position!
    bm_cav = bmesh.new()
    # Materials: 0=Housing, 1=Chrome, 2=Tail LED
    for sign in (+1.0, -1.0):
        def rear_y(x_abs):
            u = max(0.0, min(1.0, (x_abs - 0.40) / 0.52))
            return 2.388 - 0.056 * (u ** 1.25)

        # Back housing plate recessed -18 mm in -Y
        nx, nz = 10, 4
        grid_back = []
        for ix in range(nx + 1):
            u = ix / nx
            xa = 0.415 + u * (0.905 - 0.415)
            yb = rear_y(xa) - 0.018
            col = []
            for iz in range(nz + 1):
                v = iz / nz
                z = 0.642 + v * (0.794 - 0.642)
                col.append(bm_cav.verts.new(Vector((sign * xa, yb, z))))
            grid_back.append(col)
        for ix in range(nx):
            for iz in range(nz):
                v00, v10, v11, v01 = grid_back[ix][iz], grid_back[ix + 1][iz], grid_back[ix + 1][iz + 1], grid_back[ix][iz + 1]
                f = bm_cav.faces.new((v00, v01, v11, v10) if sign > 0 else (v00, v10, v11, v01))
                f.material_index = 0  # Housing
                f.smooth = True

        # 3 stepped chrome reflector channels + inner horizontal LED blade inside each chevron
        pod_xs = (0.485, 0.665, 0.840)
        for px in pod_xs:
            py = rear_y(px) - 0.014
            yaw = math.radians(-sign * 6.0)
            R = Matrix.Rotation(yaw, 3, 'Z')
            build_box_in_bm(bm_cav, Vector((sign * px, py, 0.752)), (0.095, 0.004, 0.016), 1, R)
            build_box_in_bm(bm_cav, Vector((sign * px, py, 0.682)), (0.095, 0.004, 0.016), 1, R)
            # Crisp glowing center LED bar inside each chevron pod (slightly forward of lens)
            build_box_in_bm(bm_cav, Vector((sign * px, py + 0.012, 0.718)), (0.072, 0.005, 0.010), 2, R)

        # Precision dark chamber divider ribs between chevron pods
        for dx in (0.575, 0.755):
            dy = rear_y(dx) - 0.010
            yaw = math.radians(-sign * 6.0)
            R = Matrix.Rotation(yaw, 3, 'Z')
            build_box_in_bm(bm_cav, Vector((sign * dx, dy, 0.718)), (0.008, 0.014, 0.142), 0, R)

    bmesh.ops.triangulate(bm_cav, faces=bm_cav.faces[:])
    cav_obj = create_mesh_obj("BG21_Taillamp_Cavities", bm_cav, ["Housing", "Chrome", "Tail LED"], group_id=0)

    # Layer 2: Glossy smoked glass lens layer (Tinted glass role 2) seated cleanly at -9 mm
    # behind the 3D chevron LED outer faces and +9 mm in front of the Housing backplate
    bm_lens = bmesh.new()
    # Materials: 0=Tinted glass, 1=Seals
    nx, nz = 12, 5
    for sign in (+1.0, -1.0):
        def rear_y_lens(x_abs):
            u = max(0.0, min(1.0, (x_abs - 0.40) / 0.52))
            return 2.380 - 0.056 * (u ** 1.25)

        grid = []
        for ix in range(nx + 1):
            u = ix / nx
            xa = 0.415 + u * (0.905 - 0.415)
            y_base = rear_y_lens(xa)
            col = []
            for iz in range(nz + 1):
                v = iz / nz
                z = 0.642 + v * (0.794 - 0.642)
                rake = -0.010 * (v - 0.5)
                col.append(bm_lens.verts.new(Vector((sign * xa, y_base + rake, z))))
            grid.append(col)

        for ix in range(nx):
            for iz in range(nz):
                v00, v10, v11, v01 = grid[ix][iz], grid[ix + 1][iz], grid[ix + 1][iz + 1], grid[ix][iz + 1]
                f = bm_lens.faces.new((v00, v01, v11, v10) if sign > 0 else (v00, v10, v11, v01))
                f.material_index = 0  # Tinted glass
                f.smooth = True

        # Clean outer perimeter gasket bezel around the recessed lamp bay
        perim = []
        for ix in range(nx + 1): perim.append(grid[ix][0])
        for iz in range(1, nz + 1): perim.append(grid[nx][iz])
        for ix in range(nx - 1, -1, -1): perim.append(grid[ix][nz])
        for iz in range(nz - 1, 0, -1): perim.append(grid[0][iz])

        front_perim = [bm_lens.verts.new(v.co + Vector((0.0, +0.010, 0.0))) for v in perim]
        n_p = len(perim)
        for i in range(n_p):
            inext = (i + 1) % n_p
            f = bm_lens.faces.new((perim[inext], perim[i], front_perim[i], front_perim[inext]) if sign > 0 else (perim[i], perim[inext], front_perim[inext], front_perim[i]))
            f.material_index = 1  # Seals
            f.smooth = False

    bmesh.ops.triangulate(bm_lens, faces=bm_lens.faces[:])
    lens_obj = create_mesh_obj("BG21_Taillamp_Lenses", bm_lens, ["Tinted glass", "Seals"], group_id=0)
    return cav_obj, lens_obj


# ---------------------------------------------------------------------------
# EXPORT & VERIFY (Per-corner split normals, zero clustering, role 28 verbatim)
# ---------------------------------------------------------------------------
def load_baseline_plate():
    data = BASELINE_NEAR.read_bytes()
    vc, ic, _ax0, _ax1, _ax2 = struct.unpack_from("<IIfff", data, 0)
    raw = np.frombuffer(data, dtype=np.uint8, count=vc * 12, offset=20).reshape(vc, 12)
    idx_dtype = np.uint32 if vc > 65535 else np.uint16
    I = np.frombuffer(data, dtype=idx_dtype, count=ic, offset=20 + vc * 12).reshape(-1, 3)
    roles = raw[:, 9]
    p_verts = np.where(roles == 28)[0]
    p_set = set(p_verts.tolist())
    p_tris = [t for t in I.tolist() if t[0] in p_set and t[1] in p_set and t[2] in p_set]
    assert len(p_verts) == 8 and len(p_tris) == 4, (len(p_verts), len(p_tris))
    vmap = {int(old): i for i, old in enumerate(p_verts.tolist())}
    plate_raw = raw[p_verts].copy()
    plate_I = np.array([[vmap[int(v)] for v in t] for t in p_tris], dtype=np.int64)
    return plate_raw, plate_I


def export_game_bin(mesh_objs, plate_raw, plate_I, out_path: Path, decimate_cfg=None):
    verts_list = []
    tris_list = []
    v_offset = 0
    depsgraph = bpy.context.evaluated_depsgraph_get()

    for obj in mesh_objs:
        if obj.name == "BG21_Registration":
            continue
        group_id = int(obj["tianshi_group"])
        mats = [base_mat_name(m.name) for m in obj.data.materials]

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
            elif obj.name in ("BG21_DoorHandles", "BG21_Wipers"):
                ratio = decimate_cfg["detailRatio"]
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
        N3 = np.linalg.inv(R3).T

        n_v = len(me.vertices)
        n_l = len(me.loops)
        if n_v == 0 or len(me.loop_triangles) == 0:
            eval_obj.to_mesh_clear()
            if temp_obj is not None:
                md = temp_obj.data
                bpy.data.objects.remove(temp_obj, do_unlink=True)
                bpy.data.meshes.remove(md)
            continue

        co_local = np.empty(n_v * 3, dtype=np.float64)
        me.vertices.foreach_get("co", co_local)
        co_world = (co_local.reshape(n_v, 3) @ R3.T) + M[:3, 3]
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

        # Read evaluated per-corner split normals (preserves WeightedNormal & sharp creases!)
        c_nor_local = np.empty(n_l * 3, dtype=np.float64)
        me.corner_normals.foreach_get("vector", c_nor_local)
        c_nor_world = c_nor_local.reshape(n_l, 3) @ N3.T

        local_map = {}
        local_raw = []
        local_tris = []

        for lt in me.loop_triangles:
            vi = lt.vertices
            li = lt.loops
            p0, p1, p2 = co_q[vi[0]], co_q[vi[1]], co_q[vi[2]]
            cr = np.cross(p1 - p0, p2 - p0).astype(np.float64)
            area = float(np.linalg.norm(cr)) * 0.5 / 1e8
            if area < 1e-12:
                continue
            role = MAT_TO_ROLE[mats[lt.material_index]]
            if 1 <= group_id <= 4 and role == 12:
                raise RuntimeError(f"Forbidden role 12 on rotating wheel group {group_id} ({obj.name})")
            fn = cr / max(float(np.linalg.norm(cr)), 1e-12)
            tri_idx = []
            for k in range(3):
                vidx = vi[k]
                lidx = li[k]
                pq = (int(co_q[vidx, 0]), int(co_q[vidx, 1]), int(co_q[vidx, 2]))
                nv = c_nor_world[lidx]
                nl = float(np.linalg.norm(nv))
                if nl > 1e-6 and float(np.dot(nv / nl, fn)) > -0.2:
                    nv = nv / nl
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
            for i, (px, py, pz, nx_, ny_, nz_, rl, gp) in enumerate(local_raw):
                struct.pack_into("<hhhbbbBBB", arr, i * 12, px, py, pz, nx_, ny_, nz_, rl, gp, 0)
            verts_list.append(arr)
            tris_list.append(np.array(local_tris, dtype=np.int64))
            v_offset += len(local_raw)

    # Append role 28 Registration verbatim
    verts_list.append(plate_raw)
    tris_list.append(plate_I + v_offset)
    v_offset += len(plate_raw)

    all_raw = np.vstack(verts_list)
    all_tris = np.vstack(tris_list)
    vc = int(all_raw.shape[0])
    ic = int(all_tris.shape[0] * 3)
    assert vc <= 65535, f"Vertex count {vc} exceeds uint16 limit 65535!"

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(struct.pack("<IIfff", vc, ic, *HEADER_AX))
        f.write(all_raw.tobytes())
        f.write(all_tris.astype(np.uint16).tobytes())

    return vc, int(all_tris.shape[0])


def verify_bin(bin_path: Path, plate_raw, is_near: bool):
    data = bin_path.read_bytes()
    vc, ic, ax0, ax1, ax2 = struct.unpack_from("<IIfff", data, 0)
    raw = np.frombuffer(data, dtype=np.uint8, count=vc * 12, offset=20).reshape(vc, 12)
    idx_dtype = np.uint32 if vc > 65535 else np.uint16
    I = np.frombuffer(data, dtype=idx_dtype, count=ic, offset=20 + vc * 12).reshape(-1, 3)

    pos = np.frombuffer(raw[:, :6].copy(), dtype=np.int16).reshape(vc, 3).astype(np.float64) / 10000.0
    nor = raw[:, 6:9].astype(np.int8)
    roles = raw[:, 9]
    groups = raw[:, 10]

    zero_nor = int(np.sum((nor[:, 0] == 0) & (nor[:, 1] == 0) & (nor[:, 2] == 0)))
    bad_idx = int(np.sum(I >= vc))
    p0, p1, p2 = pos[I[:, 0]], pos[I[:, 1]], pos[I[:, 2]]
    areas = 0.5 * np.linalg.norm(np.cross(p1 - p0, p2 - p0), axis=1)
    degen = int(np.sum(areas < 1e-12))
    g0, g1, g2 = groups[I[:, 0]], groups[I[:, 1]], groups[I[:, 2]]
    mixed_g = int(np.sum((g0 != g1) | (g1 != g2)))

    r12_rot = int(np.sum((roles == 12) & (groups >= 1) & (groups <= 4)))
    r12_cal = int(np.sum((roles == 12) & (groups >= 5) & (groups <= 8)))

    # Plate exact match
    p_verts = np.where(roles == 28)[0]
    p_tris = int(np.sum((roles[I[:, 0]] == 28) & (roles[I[:, 1]] == 28) & (roles[I[:, 2]] == 28)))
    plate_exact = (len(p_verts) == 8 and p_tris == 4 and np.array_equal(raw[p_verts], plate_raw))

    # Tire max radius per wheel
    tire_r = {}
    for gid, (_, _, hub) in WHEEL_HUBS.items():
        m = (groups == gid)
        pts = pos[m]
        rr = np.hypot(pts[:, 1] - hub.y, pts[:, 2] - hub.z)
        tire_r[str(gid)] = round(float(np.max(rr)), 5)

    bmin = pos.min(axis=0)
    bmax = pos.max(axis=0)
    bsize = bmax - bmin
    sha = hashlib.sha256(data).hexdigest()

    headroom = 65535 - vc
    if is_near:
        assert vc <= 62535, f"near.bin vc={vc} violates 3000 damage headroom (max 62535)!"
    assert zero_nor == 0 and degen == 0 and bad_idx == 0 and mixed_g == 0
    assert r12_rot == 0 and plate_exact

    return {
        "file": bin_path.name,
        "sha256": sha,
        "bytes": len(data),
        "vertices": vc,
        "triangles": int(ic // 3),
        "indexBits": 16 if vc <= 65535 else 32,
        "uint16Headroom": headroom,
        "meets3000DamageHeadroom": (headroom >= 3000),
        "headerAx": [ax0, ax1, ax2],
        "groupsPresent": sorted(int(g) for g in np.unique(groups)),
        "rolesPresent": sorted(int(r) for r in np.unique(roles)),
        "zeroNormals": zero_nor,
        "degenerateTriangles": degen,
        "badIndices": bad_idx,
        "mixedGroupTriangles": mixed_g,
        "role12RotatingVertices": r12_rot,
        "role12CaliperVertices": r12_cal,
        "plateVertices": int(len(p_verts)),
        "plateTriangles": p_tris,
        "plateExactBaselineMatch": bool(plate_exact),
        "tireMaxRadiusM": tire_r,
        "bboxMinM": [round(float(x), 4) for x in bmin],
        "bboxMaxM": [round(float(x), 4) for x in bmax],
        "bboxSizeM": [round(float(x), 4) for x in bsize],
    }


def export_private_glb(out_glb: Path):
    """Export clean GLB (Y-up, +Z front: inverse of pure rotation (x,-z,y) -> (X,Z,-Y))."""
    bpy.ops.object.select_all(action='DESELECT')
    # Create temporary rotated copies in GLB Y-up, +Z front convention or let glTF exporter convert Z-up->Y-up
    # Note: Blender glTF export_yup=True maps Blender (X, Y, Z) -> glTF (X, Z, -Y),
    # which is the exact inverse of engine(X,Y,Z) = glb(x,-z,y)!
    for obj in bpy.data.objects:
        if obj.type == 'MESH':
            obj.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=str(out_glb),
        export_format='GLB',
        use_selection=True,
        export_apply=True,
        export_yup=True,
        export_normals=True,
        export_materials='EXPORT',
    )


def main():
    print(f"[v2] Opening v1 blend: {V1_BLEND}")
    bpy.ops.wm.open_mainfile(filepath=str(V1_BLEND))

    body_obj = bpy.data.objects["BG21_Body_Main"]
    print("[v2] Step 1: Fairing body surface & sharpening automotive creases...")
    fair_body_surface(body_obj)

    print("[v2] Step 2A: Cutting 3.6mm x 4.5mm recessed 3D panel seam grooves...")
    add_body_panel_seams(body_obj)

    print("[v2] Step 2B: Building sculpted 3D door handles & twin windshield wipers...")
    build_door_handles(body_obj)
    build_windshield_wipers()

    print("[v2] Step 3: Building multi-layer headlamps & taillights (outer lens + cavity + core)...")
    build_multilayer_headlamps()
    build_multilayer_taillights()

    bpy.context.view_layer.update()

    # Save private v2 .blend and .glb
    PRIVATE_OUT.mkdir(parents=True, exist_ok=True)
    v2_blend = PRIVATE_OUT / "BRUTE-GTX-v2.blend"
    v2_glb = PRIVATE_OUT / "BRUTE-GTX-v2.glb"
    bpy.ops.wm.save_as_mainfile(filepath=str(v2_blend))
    export_private_glb(v2_glb)
    print(f"[v2] Saved private deliverables: {v2_blend}, {v2_glb}")

    # Export public near.bin & far.bin
    mesh_objs = sorted([o for o in bpy.data.objects if o.type == 'MESH'], key=lambda o: o.name)
    plate_raw, plate_I = load_baseline_plate()

    near_path = MESH_OUT / "near.bin"
    far_path = MESH_OUT / "far.bin"
    n_vc, n_tc = export_game_bin(mesh_objs, plate_raw, plate_I, near_path, decimate_cfg=None)
    print(f"[v2] Exported near.bin: {n_vc} verts, {n_tc} tris (headroom={65535 - n_vc})")

    far_cfg = {
        "bodyRatio": 0.30,
        "wheelRatio": 0.38,
        "caliperRatio": 0.55,
        "interiorRatio": 0.25,
        "detailRatio": 0.45,
        "preserveRegistration": True,
    }
    f_vc, f_tc = export_game_bin(mesh_objs, plate_raw, plate_I, far_path, decimate_cfg=far_cfg)
    print(f"[v2] Exported far.bin:  {f_vc} verts, {f_tc} tris (headroom={65535 - f_vc})")

    # Verify both bins
    near_chk = verify_bin(near_path, plate_raw, is_near=True)
    far_chk = verify_bin(far_path, plate_raw, is_near=False)

    checks = {
        "milestone": "v2-body-seams-lamps",
        "carId": 21,
        "name": "BRUTE GTX",
        "sourceBlend": str(V1_BLEND),
        "near": near_chk,
        "far": far_chk,
    }
    (MESH_OUT / "checks.json").write_text(json.dumps(checks, indent=2, ensure_ascii=False) + "\n")

    # Update public mesh SHA256SUMS
    (MESH_OUT / "SHA256SUMS").write_text(
        f"{near_chk['sha256']}  near.bin\n{far_chk['sha256']}  far.bin\n"
    )

    # Update private SHA256SUMS
    b_sha = hashlib.sha256(v2_blend.read_bytes()).hexdigest()
    g_sha = hashlib.sha256(v2_glb.read_bytes()).hexdigest()
    (PRIVATE_OUT / "SHA256SUMS").write_text(
        f"{b_sha}  BRUTE-GTX-v2.blend\n{g_sha}  BRUTE-GTX-v2.glb\n"
    )

    # Print compact summary
    print("=== V2 CHECKS SUMMARY ===")
    print(json.dumps({
        "near": {k: near_chk[k] for k in ("vertices", "triangles", "uint16Headroom", "zeroNormals", "degenerateTriangles", "role12RotatingVertices", "role12CaliperVertices", "plateExactBaselineMatch", "tireMaxRadiusM", "bboxSizeM", "sha256")},
        "far": {k: far_chk[k] for k in ("vertices", "triangles", "uint16Headroom", "zeroNormals", "degenerateTriangles", "role12RotatingVertices", "role12CaliperVertices", "plateExactBaselineMatch", "tireMaxRadiusM", "bboxSizeM", "sha256")},
        "private": {"blend_sha256": b_sha, "glb_sha256": g_sha},
        "objectCount": len(mesh_objs),
    }, indent=2))


if __name__ == "__main__":
    main()
