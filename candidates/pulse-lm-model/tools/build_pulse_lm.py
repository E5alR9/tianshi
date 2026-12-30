#!/usr/bin/env python3
"""Build PULSE LM Main Body Shell Rebuild + Appearance Milestone in Blender.

Starts from candidates/pulse-lm-qa/fixed/car8.bin (commit 838c862).
Rebuilds the MAIN BODY SHELL for both near and far LODs:
  - Preserves exact external bounding box (0% change) and exact wheel-arch opening line
    (wheel-arch vertices strictly pinned; arch opening never raised or enlarged).
  - Welds & fairs body_shell_paint_m1 with volume-preserving Taubin curvature smoothing
    on front fender arch-top aero flow, shoulders, sidepods, and rear haunches, plus
    clean crease-aware weighted normals.
  - Smoothes jagged front-fender crown spikes into a sleek, continuous LMH aero flow.
  - Rebuilds body_canopy_glass_m2 with Catmull-Clark subdivision into a continuous LMH
    teardrop cockpit bubble, pulls overlapping grazing paint behind the glass inward,
    and sweeps a flush carbon beltline seal along the exact smooth glass boundary to
    eliminate the jagged side-window lower edge.
  - Derives far8.bin body directly from the rebuilt near body via per-material clean
    decimation + smooth weighted normals (eliminating faceted sides and material bleed,
    staying well below 65,535 uint16).
  - Retains upgraded forged center-lock wheels (hub role 3), two-piece brake discs,
    6-piston fixed orange monoblock calipers (role 12 in groups 5-8), LMH cockpit
    interior, rear diffuser strakes, and FIA rain light.
  - Preserves m28 license plates bit-identical.
"""
import argparse
import json
import os
import math
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector
import numpy as np

HERE = Path(__file__).resolve().parent
MODEL_DIR = HERE.parent
REPO = MODEL_DIR.parent.parent
QA_DIR = REPO / "candidates" / "pulse-lm-qa"
FIXED_DIR = QA_DIR / "fixed"

sys.dont_write_bytecode = True
sys.path.insert(0, str(QA_DIR / "tools"))
from meshcodec import parse, write, VD

# PBR material table calibrated to coach.frag filmProps()
MAT_DEFS = {
    1:  ("m1_paint",          (0.95, 0.09, 0.44, 1.0), 0.58, 0.22, 0.70, (0.0, 0.0, 0.0), 0.0, 1.0),
    2:  ("m2_canopy_glass",   (0.015, 0.028, 0.055, 1.0), 0.15, 0.08, 0.80, (0.0, 0.0, 0.0), 0.0, 0.68),
    3:  ("m3_hub_satin",      (0.045, 0.050, 0.058, 1.0), 0.55, 0.30, 0.20, (0.0, 0.0, 0.0), 0.0, 1.0),
    4:  ("m4_carbon_trim",    (0.032, 0.036, 0.048, 1.0), 0.50, 0.26, 0.36, (0.0, 0.0, 0.0), 0.0, 1.0),
    5:  ("m5_matte_rubber",   (0.018, 0.018, 0.022, 1.0), 0.00, 0.62, 0.00, (0.0, 0.0, 0.0), 0.0, 1.0),
    6:  ("m6_bright_metal",   (0.76, 0.81, 0.87, 1.0), 0.98, 0.14, 0.00, (0.0, 0.0, 0.0), 0.0, 1.0),
    7:  ("m7_forged_alloy",   (0.42, 0.44, 0.47, 1.0), 0.92, 0.22, 0.30, (0.0, 0.0, 0.0), 0.0, 1.0),
    8:  ("m8_headlight_led",  (0.75, 0.90, 1.00, 1.0), 0.14, 0.11, 0.00, (0.68, 0.88, 1.0), 3.2, 1.0),
    9:  ("m9_taillight_led",  (1.00, 0.04, 0.02, 1.0), 0.23, 0.18, 0.40, (1.00, 0.03, 0.01), 2.2, 1.0),
    10: ("m10_tire_tread",    (0.025, 0.026, 0.030, 1.0), 0.00, 0.78, 0.00, (0.0, 0.0, 0.0), 0.0, 1.0),
    11: ("m11_brake_disc",    (0.24, 0.25, 0.26, 1.0), 0.80, 0.38, 0.00, (0.0, 0.0, 0.0), 0.0, 1.0),
    12: ("m12_caliper_orange",(0.95, 0.11, 0.02, 1.0), 0.45, 0.19, 0.60, (0.0, 0.0, 0.0), 0.0, 1.0),
    16: ("m16_black_liner",   (0.010, 0.012, 0.016, 1.0), 0.15, 0.60, 0.00, (0.0, 0.0, 0.0), 0.0, 1.0),
    19: ("m19_rear_trim",     (0.030, 0.032, 0.036, 1.0), 0.12, 0.56, 0.00, (0.0, 0.0, 0.0), 0.0, 1.0),
    25: ("m25_plate_base",    (0.015, 0.018, 0.024, 1.0), 0.28, 0.44, 0.00, (0.0, 0.0, 0.0), 0.0, 1.0),
    26: ("m26_white_trim",    (0.84, 0.86, 0.88, 1.0), 0.08, 0.35, 0.00, (0.84, 0.86, 0.88), 0.25, 1.0),
    27: ("m27_plate_metal",   (0.38, 0.41, 0.44, 1.0), 0.76, 0.27, 0.00, (0.0, 0.0, 0.0), 0.0, 1.0),
    28: ("m28_license_plate", (0.88, 0.88, 0.90, 1.0), 0.10, 0.40, 0.00, (0.0, 0.0, 0.0), 0.0, 1.0),
}

BODY_ROLE_NAMES = {
    1: "body_shell_paint",
    2: "body_canopy_glass",
    4: "body_carbon_aero",
    5: "body_rubber_trim",
    6: "body_metal_trim",
    7: "body_front_grille_metal",
    8: "body_headlights",
    9: "body_taillights",
    16: "body_wheelwell_liner",
    19: "body_rear_diffuser_trim",
    25: "body_plate_frame",
    26: "body_livery_white",
    27: "body_plate_bezel",
    28: "body_license_plate",
}

WHEEL_NAMES = {1: "FR", 2: "FL", 3: "RR", 4: "RL"}


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_materials():
    mats = {}
    for role, (name, base, metal, rough, coat, emit, emit_str, alpha) in MAT_DEFS.items():
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = base
        bsdf.inputs["Metallic"].default_value = metal
        bsdf.inputs["Roughness"].default_value = rough
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = coat
        if emit_str > 0 and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (*emit, 1.0)
            bsdf.inputs["Emission Strength"].default_value = emit_str
        if alpha < 1.0:
            bsdf.inputs["Alpha"].default_value = alpha
            if hasattr(mat, "blend_method"):
                mat.blend_method = "BLEND"
        mat["game_role"] = int(role)
        mats[role] = mat
    return mats


def ensure_collection(name, parent=None):
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col


def add_mesh_obj(name, verts, faces, role, group, mats, col, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update(calc_edges=True)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    obj = bpy.data.objects.new(name, me)
    obj.data.materials.append(mats[role])
    obj["game_role"] = int(role)
    obj["game_group"] = int(group)
    col.objects.link(obj)
    return obj


def bm_to_obj(name, bm, role, group, mats, col, smooth=True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.update(calc_edges=True)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    obj = bpy.data.objects.new(name, me)
    obj.data.materials.append(mats[role])
    obj["game_role"] = int(role)
    obj["game_group"] = int(group)
    col.objects.link(obj)
    return obj


def import_subset_from_bin(M, mask, name, role, group, mats, col):
    I = M["idx"].astype(int)[mask]
    if len(I) == 0:
        return None
    u, inv = np.unique(I.ravel(), return_inverse=True)
    pts = M["p"][u]
    tris = inv.reshape(-1, 3)
    verts = [tuple(map(float, pt)) for pt in pts]
    faces = [tuple(map(int, t)) for t in tris]
    return add_mesh_obj(name, verts, faces, role, group, mats, col, smooth=True)


def is_wheel_arch_vertex(co, ax):
    """Strictly identify wheel-arch perimeter vertices that must NEVER be raised or enlarged."""
    ax_f, ax_r, ax_z = float(ax[0]), float(ax[1]), float(ax[2])
    if abs(co.x) < 0.68:
        return False
    rf = math.hypot(co.y + ax_f, co.z - ax_z)
    rr = math.hypot(co.y - ax_r, co.z - ax_z)
    return (rf < 0.445) or (rr < 0.445)


def taubin_fair_bmesh(bm, pinned_set, iterations=12, lam=0.45, mu=-0.47, clamp_bbox=None):
    """Volume-preserving Taubin curvature fairing on free interior vertices."""
    bm.verts.ensure_lookup_table()
    # Precompute neighbor lists once
    neighbors = {}
    for v in bm.verts:
        if v.index in pinned_set:
            continue
        nbrs = [e.other_vert(v) for e in v.link_edges]
        if len(nbrs) >= 2:
            neighbors[v.index] = nbrs

    def step(factor):
        deltas = {}
        for vi, nbrs in neighbors.items():
            v = bm.verts[vi]
            avg = Vector((0.0, 0.0, 0.0))
            for nv in nbrs:
                avg += nv.co
            avg /= float(len(nbrs))
            deltas[vi] = (avg - v.co) * factor
        for vi, d in deltas.items():
            co = bm.verts[vi].co + d
            if clamp_bbox is not None:
                lo, hi = clamp_bbox
                co.x = max(lo[0], min(hi[0], co.x))
                co.y = max(lo[1], min(hi[1], co.y))
                co.z = max(lo[2], min(hi[2], co.z))
            bm.verts[vi].co = co

    for _ in range(iterations):
        step(lam)
        step(mu)


def bm_to_subd_obj(name, bm, role, group, mats, col, smooth=True, subsurf_levels=2, mirror_x=True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.update(calc_edges=True)
    for p in me.polygons:
        p.use_smooth = smooth
    obj = bpy.data.objects.new(name, me)
    obj.data.materials.append(mats[role])
    obj["game_role"] = int(role)
    obj["game_group"] = int(group)
    col.objects.link(obj)
    if mirror_x:
        m = obj.modifiers.new(name="Mirror", type="MIRROR")
        m.use_axis = (True, False, False)
        m.use_clip = True
        m.merge_threshold = 0.0005
    if subsurf_levels > 0:
        sub = obj.modifiers.new(name="Subsurf", type="SUBSURF")
        sub.subdivision_type = "CATMULL_CLARK"
        sub.levels = subsurf_levels
        sub.render_levels = subsurf_levels
        sub.use_creases = True
    return obj


def build_subd_roof_airbox_scoop(mats, ref_col, subsurf_levels=2):
    """From-scratch all-quad Sub-D LMH roof airbox intake scoop + carbon inlet bezel + dark duct.
    Replaces ONLY the lumpy black mushroom knob & bumpy oval on top of the louvred roof grille
    (preserving 100% of the iconic louvred carbon roof slats in front of it!)."""
    def smoothstep(a, b, x):
        t = max(0.0, min(1.0, (x - a) / (b - a)))
        return t * t * (3.0 - 2.0 * t)

    ys = [0.16, 0.28, 0.44, 0.62, 0.80, 0.98, 1.14]
    bm = bmesh.new()
    crease = bm.edges.layers.float.new("crease_edge")
    grid = []
    for y in ys:
        t = (y - 0.16) / (1.14 - 0.16)
        w = 0.162 * (1.0 - 0.42 * smoothstep(0.18, 1.0, t))
        if y < 0.22:
            w = 0.152
        z_base = 1.072 - 0.175 * smoothstep(0.35, 1.0, t)
        z_peak = 1.234 - 0.235 * smoothstep(0.25, 1.0, t)
        if y < 0.22:
            z_peak = 1.225
        row = []
        for k in range(5):
            u = k / 4.0
            ang = u * (math.pi * 0.5)
            px = w * math.sin(ang)
            pz = z_base + (z_peak - z_base) * (math.cos(ang) ** 0.80)
            row.append(bm.verts.new((px, y, pz)))
        grid.append(row)

    for i in range(len(ys) - 1):
        for k in range(4):
            bm.faces.new((grid[i][k], grid[i + 1][k], grid[i + 1][k + 1], grid[i][k + 1]))

    bm.edges.ensure_lookup_table()
    for i in range(len(ys) - 1):
        e_sh = bm.edges.get((grid[i][2], grid[i + 1][2]))
        if e_sh is not None:
            e_sh[crease] = 0.65

    bm_to_subd_obj("subd_roof_airbox_scoop_m1", bm, 1, 0, mats, ref_col,
                   smooth=True, subsurf_levels=subsurf_levels, mirror_x=True)

    # Flush sculpted carbon airbox inlet bezel lip (role 4)
    bm_lip = bmesh.new()
    lip_pts = [(0.142 * math.sin((k / 6.0) * math.pi * 0.5), 0.158, 1.094 + 0.126 * math.cos((k / 6.0) * math.pi * 0.5))
               for k in range(7)]
    for i in range(len(lip_pts) - 1):
        add_tube_segment(bm_lip, lip_pts[i], lip_pts[i + 1], 0.011, segs=8)
    bezel = bm_to_subd_obj("subd_roof_airbox_bezel_m4", bm_lip, 4, 0, mats, ref_col,
                   smooth=True, subsurf_levels=0, mirror_x=True)
    # Tuck the inlet lip down so its left edge no longer sticks out as a black shard.
    if bezel is not None:
        bezel.location.z -= 0.020

    # Deep recessed dark carbon airbox intake cavity (role 16)
    bm_duct = bmesh.new()
    add_box(bm_duct, 0.0, 0.20, 1.155, 0.23, 0.075, 0.095)
    duct = bm_to_obj("subd_roof_airbox_duct_m16", bm_duct, 16, 0, mats, ref_col, smooth=False)
    # Narrow the cavity so its right side no longer pokes out of the scoop mouth,
    # while the front still fills the intake (moving it backward opens a pink hole).
    if duct is not None:
        duct.scale.x *= 0.75


def rebuild_main_body_shell(body_obj, glass_obj, carbon_obj, rubber_obj, ax, bbox_lo, bbox_hi, mats, ref_col):
    """Hybrid Class-A upgrade on 230427a base:
      - Preserves 100% of original LMH silhouette, hood louvres/vent grilles, black hood stripe + white V,
        full-length sidepod intake slats, louvred roof canopy intake, dark rear-deck panels, integrated lights/wing,
        and exact locked wheel arches (r=0.3920m).
      - Re-fairs painted body shell (20-iter Taubin + crisp door lower crease + smooth vertex normals >42 deg).
      - Rebuilds rear roof airbox scoop from scratch with all-quad Sub-D (eliminating mushroom knob & lumpy oval).
      - Eliminates thin vertical strip under A-pillar & dark sill rectangle, adding silky Sub-D canopy + flush beltline seal.
    """
    # 1. Main Painted Body Shell (body_shell_paint_m1)
    bm = bmesh.new()
    bm.from_mesh(body_obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.00025)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()

    # Pull any grazing paint right behind the side-window sill slightly inward so zero sawtooth poke-through
    for v in bm.verts:
        ax_x = abs(v.co.x)
        if 0.43 <= ax_x <= 0.565 and -0.85 <= v.co.y <= 0.65 and 0.72 <= v.co.z <= 0.90:
            sgn = 1.0 if v.co.x >= 0 else -1.0
            v.co.x -= sgn * 0.005

    pinned = set()
    for v in bm.verts:
        co = v.co
        if is_wheel_arch_vertex(co, ax):
            pinned.add(v.index)
            continue
        if any(e.is_boundary for e in v.link_edges):
            pinned.add(v.index)
            continue
        if (abs(co.x) < 0.004 or abs(co.x - bbox_lo[0]) < 0.005 or abs(co.x - bbox_hi[0]) < 0.005
                or abs(co.y - bbox_lo[1]) < 0.008 or abs(co.y - bbox_hi[1]) < 0.008
                or abs(co.z - bbox_lo[2]) < 0.005 or abs(co.z - bbox_hi[2]) < 0.005):
            pinned.add(v.index)
            continue
        # Pin sharp LMH character creases (> 42 deg) including the crisp door lower aero crease
        sharp = False
        for e in v.link_edges:
            if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(42.0):
                sharp = True
                break
        if sharp:
            pinned.add(v.index)

    taubin_fair_bmesh(bm, pinned, iterations=20, lam=0.45, mu=-0.47, clamp_bbox=(bbox_lo, bbox_hi))

    # Split normals ONLY at true intended creases (> 42 deg) so curved body panels have silky smooth vertex normals
    sharp_edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(42.0)]
    if sharp_edges:
        bmesh.ops.split_edges(bm, edges=sharp_edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(body_obj.data)
    bm.free()
    body_obj.data.update(calc_edges=True)
    for p in body_obj.data.polygons:
        p.use_smooth = True

    # 2. Front Fender Arch-Top Aero Flow (body_carbon_aero_m4): smooth spiky fender louver tips flush
    bm4 = bmesh.new()
    bm4.from_mesh(carbon_obj.data)
    bmesh.ops.remove_doubles(bm4, verts=bm4.verts, dist=0.00025)
    bm4.verts.ensure_lookup_table()
    louver_verts = []
    for v in bm4.verts:
        co = v.co
        if -1.75 <= co.y <= -1.06 and 0.68 <= abs(co.x) <= 1.07 and co.z > 0.768:
            dy = (co.y + 1.43) / 0.34
            crown_z = 0.818 - 0.048 * (dy * dy)
            if co.z > crown_z:
                co.z = crown_z
            louver_verts.append(v.index)
    if louver_verts:
        lset = set(louver_verts)
        pinned4 = set(v.index for v in bm4.verts if v.index not in lset or is_wheel_arch_vertex(v.co, ax))
        taubin_fair_bmesh(bm4, pinned4, iterations=6, lam=0.40, mu=-0.42, clamp_bbox=(bbox_lo, bbox_hi))
    sharp4 = [e for e in bm4.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(40.0)]
    if sharp4:
        bmesh.ops.split_edges(bm4, edges=sharp4)
    bmesh.ops.recalc_face_normals(bm4, faces=bm4.faces)
    bm4.to_mesh(carbon_obj.data)
    bm4.free()
    carbon_obj.data.update(calc_edges=True)
    for p in carbon_obj.data.polygons:
        p.use_smooth = True

    # 3. Full-Size Sub-D LMH Teardrop Canopy Bubble (body_canopy_glass_m2) + Flush Horizontal Beltline Seal
    bm2 = bmesh.new()
    bm2.from_mesh(glass_obj.data)
    bmesh.ops.remove_doubles(bm2, verts=bm2.verts, dist=0.00025)
    bmesh.ops.recalc_face_normals(bm2, faces=bm2.faces)
    bm2.to_mesh(glass_obj.data)
    bm2.free()
    glass_obj.data.update(calc_edges=True)

    mod = glass_obj.modifiers.new(name="CanopySubsurf", type="SUBSURF")
    mod.levels = 1
    mod.render_levels = 1
    mod.boundary_smooth = "PRESERVE_CORNERS"
    deps = bpy.context.evaluated_depsgraph_get()
    ev = glass_obj.evaluated_get(deps)
    new_me = bpy.data.meshes.new_from_object(ev)
    glass_obj.modifiers.remove(mod)
    old_me = glass_obj.data
    glass_obj.data = new_me
    glass_obj.data.materials.append(mats[2])
    bpy.data.meshes.remove(old_me)

    bm2 = bmesh.new()
    bm2.from_mesh(glass_obj.data)
    bm2.verts.ensure_lookup_table()
    bm2.edges.ensure_lookup_table()
    for v in bm2.verts:
        if abs(v.co.x) > 0.40 and v.co.z > 0.72:
            sgn = 1.0 if v.co.x >= 0 else -1.0
            v.co.x += sgn * 0.0025
    pinned2 = set(v.index for v in bm2.verts if any(e.is_boundary for e in v.link_edges) or abs(v.co.x) < 0.004)
    taubin_fair_bmesh(bm2, pinned2, iterations=8, lam=0.40, mu=-0.42, clamp_bbox=(bbox_lo, bbox_hi))

    # Sweep clean horizontal flush beltline seal along exact lower window boundary (ZERO vertical strip!)
    bm_seal = bmesh.new()
    for e in bm2.edges:
        if not e.is_boundary:
            continue
        p0, p1 = e.verts[0].co, e.verts[1].co
        mid = (p0 + p1) * 0.5
        # Only horizontal/gently-sloped lower sill edges (skip steep vertical edges so no thin vertical strip!)
        dz = abs(p1.z - p0.z)
        dxy = math.hypot(p1.x - p0.x, p1.y - p0.y)
        if abs(mid.x) > 0.36 and -0.95 <= mid.y <= 0.72 and 0.51 <= mid.z <= 0.84 and (dz <= dxy * 1.15):
            add_tube_segment(bm_seal, p0 - Vector((0, 0, 0.004)), p1 - Vector((0, 0, 0.004)), 0.0115, segs=8)
    bm_to_obj("body_canopy_beltline_seal_m4", bm_seal, 4, 0, mats, ref_col, smooth=True)

    bmesh.ops.recalc_face_normals(bm2, faces=bm2.faces)
    bm2.to_mesh(glass_obj.data)
    bm2.free()
    glass_obj.data.update(calc_edges=True)
    for p in glass_obj.data.polygons:
        p.use_smooth = True

    if rubber_obj is not None:
        bm5 = bmesh.new()
        bm5.from_mesh(rubber_obj.data)
        bmesh.ops.remove_doubles(bm5, verts=bm5.verts, dist=0.00025)
        bm5.verts.ensure_lookup_table()
        for v in bm5.verts:
            if 0.44 <= abs(v.co.x) <= 0.57 and -0.80 <= v.co.y <= 0.60 and 0.68 <= v.co.z <= 0.84:
                sgn = 1.0 if v.co.x >= 0 else -1.0
                v.co.x -= sgn * 0.006
        bmesh.ops.recalc_face_normals(bm5, faces=bm5.faces)
        bm5.to_mesh(rubber_obj.data)
        bm5.free()
        rubber_obj.data.update(calc_edges=True)
        for p in rubber_obj.data.polygons:
            p.use_smooth = True

    # 4. Seat brand-new from-scratch Sub-D LMH Roof Airbox Intake Scoop cleanly behind the louvred roof grille
    build_subd_roof_airbox_scoop(mats, ref_col, subsurf_levels=2)


def add_cylinder_ring(bm, x0, x1, r_in, r_out, cy, cz, segs):
    v_in0, v_out0, v_in1, v_out1 = [], [], [], []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        ca, sa = math.cos(a), math.sin(a)
        v_in0.append(bm.verts.new((x0, cy + r_in * ca, cz + r_in * sa)))
        v_out0.append(bm.verts.new((x0, cy + r_out * ca, cz + r_out * sa)))
        v_in1.append(bm.verts.new((x1, cy + r_in * ca, cz + r_in * sa)))
        v_out1.append(bm.verts.new((x1, cy + r_out * ca, cz + r_out * sa)))
    for i in range(segs):
        j = (i + 1) % segs
        bm.faces.new((v_out0[i], v_out0[j], v_out1[j], v_out1[i]))
        bm.faces.new((v_in0[j], v_in0[i], v_in1[i], v_in1[j]))
        bm.faces.new((v_in0[i], v_out0[i], v_out0[j], v_in0[j]))
        bm.faces.new((v_out1[i], v_in1[i], v_in1[j], v_out1[j]))


def add_box(bm, cx, cy, cz, sx, sy, sz, rot=None):
    mat = Matrix.Translation((cx, cy, cz))
    if rot is not None:
        mat = mat @ rot
    mat = mat @ Matrix.Diagonal((sx, sy, sz, 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=mat)


def add_tube_segment(bm, p0, p1, radius, segs=8):
    v0 = Vector(p0)
    v1 = Vector(p1)
    d = v1 - v0
    length = d.length
    if length < 1e-6:
        return
    z_axis = d.normalized()
    up = Vector((0, 0, 1)) if abs(z_axis.z) < 0.95 else Vector((1, 0, 0))
    x_axis = up.cross(z_axis).normalized()
    y_axis = z_axis.cross(x_axis).normalized()
    ring0, ring1 = [], []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        off = (x_axis * math.cos(a) + y_axis * math.sin(a)) * radius
        ring0.append(bm.verts.new(v0 + off))
        ring1.append(bm.verts.new(v1 + off))
    for i in range(segs):
        j = (i + 1) % segs
        bm.faces.new((ring0[i], ring0[j], ring1[j], ring1[i]))
    bm.faces.new(tuple(reversed(ring0)))
    bm.faces.new(tuple(ring1))


def build_wheel_and_caliper(g, ax, mats, wheel_col, cal_col, detail="near"):
    """Build forged center-lock LMH wheel (groups 1-4) and 6-piston orange caliper (groups 5-8)."""
    wname = WHEEL_NAMES[g]
    sign = -1.0 if g in (1, 3) else 1.0
    cy = -float(ax[0]) if g <= 2 else float(ax[1])
    cz = float(ax[2])

    segs_barrel = 40 if detail == "near" else 20
    segs_hub = 24 if detail == "near" else 12
    segs_disc = 36 if detail == "near" else 18

    # 1. Rim barrel & center-lock hub (role 3 - rotating hub stays role 3)
    bm_barrel = bmesh.new()
    x_in, x_mid, x_out = sign * 0.778, sign * 0.985, sign * 1.032
    add_cylinder_ring(bm_barrel, min(x_in, x_mid), max(x_in, x_mid), 0.244, 0.264, cy, cz, segs_barrel)
    add_cylinder_ring(bm_barrel, min(x_mid, x_out), max(x_mid, x_out), 0.248, 0.266, cy, cz, segs_barrel)
    add_cylinder_ring(bm_barrel, min(sign * 0.990, sign * 1.034), max(sign * 0.990, sign * 1.034), 0.012, 0.052, cy, cz, segs_hub)
    add_cylinder_ring(bm_barrel, min(sign * 1.028, sign * 1.044), max(sign * 1.028, sign * 1.044), 0.008, 0.032, cy, cz, 6)
    bm_to_obj(f"wheel_{wname}_barrel_hub_m3", bm_barrel, 3, g, mats, wheel_col, smooth=True)

    # 2. Machined outer lip ring & floating bobbins (role 6)
    bm_lip = bmesh.new()
    add_cylinder_ring(bm_lip, min(sign * 1.030, sign * 1.040), max(sign * 1.030, sign * 1.040), 0.254, 0.268, cy, cz, segs_barrel)
    add_cylinder_ring(bm_lip, min(sign * 1.024, sign * 1.036), max(sign * 1.024, sign * 1.036), 0.032, 0.044, cy, cz, segs_hub)
    n_bob = 10 if detail == "near" else 6
    for k in range(n_bob):
        a = 2.0 * math.pi * k / n_bob
        add_box(bm_lip, sign * 0.964, cy + 0.132 * math.cos(a), cz + 0.132 * math.sin(a),
                0.022, 0.012, 0.012, Matrix.Rotation(a, 4, 'X'))
    bm_to_obj(f"wheel_{wname}_lip_hardware_m6", bm_lip, 6, g, mats, wheel_col, smooth=True)

    # 3. Forged 5x2 Y-split endurance spokes (role 7)
    bm_spokes = bmesh.new()
    add_cylinder_ring(bm_spokes, min(sign * 1.005, sign * 1.026), max(sign * 1.005, sign * 1.026), 0.048, 0.072, cy, cz, segs_hub)
    for k in range(5):
        base_a = 2.0 * math.pi * k / 5.0
        for side in (-1.0, 1.0):
            a0 = base_a + side * 0.08
            a1 = base_a + side * 0.30
            p0 = (sign * 1.014, cy + 0.056 * math.cos(a0), cz + 0.056 * math.sin(a0))
            p1 = (sign * 1.028, cy + 0.252 * math.cos(a1), cz + 0.252 * math.sin(a1))
            mid = ((p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5, (p0[2] + p1[2]) * 0.5)
            length = (Vector(p1) - Vector(p0)).length
            rot = Matrix.Rotation(math.atan2(p1[2] - p0[2], p1[1] - p0[1]), 4, 'X')
            add_box(bm_spokes, mid[0], mid[1], mid[2], 0.018, length, 0.019, rot)
            if detail == "near":
                add_box(bm_spokes, sign * 1.008, cy + 0.140 * math.cos((a0 + a1) * 0.5),
                        cz + 0.140 * math.sin((a0 + a1) * 0.5), 0.014, 0.120, 0.012, rot)
    bm_to_obj(f"wheel_{wname}_forged_spokes_m7", bm_spokes, 7, g, mats, wheel_col, smooth=False)

    # 4. Two-piece ventilated brake rotor (role 11) + anodized hat (role 3)
    bm_disc = bmesh.new()
    add_cylinder_ring(bm_disc, min(sign * 0.948, sign * 0.976), max(sign * 0.948, sign * 0.976), 0.130, 0.204, cy, cz, segs_disc)
    bm_to_obj(f"wheel_{wname}_brake_disc_m11", bm_disc, 11, g, mats, wheel_col, smooth=False)

    bm_hat = bmesh.new()
    add_cylinder_ring(bm_hat, min(sign * 0.944, sign * 0.992), max(sign * 0.944, sign * 0.992), 0.050, 0.132, cy, cz, segs_hub)
    bm_to_obj(f"wheel_{wname}_rotor_hat_m3", bm_hat, 3, g, mats, wheel_col, smooth=False)

    # 5. Sculpted 6-piston monoblock brake caliper (groups 5-8, FIXED, role 12!)
    cg = g + 4
    bm_cal = bmesh.new()
    n_arc = 7 if detail == "near" else 4
    ang_min, ang_max = math.radians(-38.0), math.radians(38.0)

    def add_arc_block(bm_t, xa, xb, ra, rb, a0, a1, steps):
        xlo, xhi = min(xa, xb), max(xa, xb)
        ring = []
        for s in range(steps + 1):
            a = a0 + (a1 - a0) * s / steps
            ca, sa = math.cos(a), math.sin(a)
            ring.append((
                bm_t.verts.new((xlo, cy + ra * ca, cz + ra * sa)),
                bm_t.verts.new((xlo, cy + rb * ca, cz + rb * sa)),
                bm_t.verts.new((xhi, cy + rb * ca, cz + rb * sa)),
                bm_t.verts.new((xhi, cy + ra * ca, cz + ra * sa)),
            ))
        for s in range(steps):
            A, B = ring[s], ring[s + 1]
            bm_t.faces.new((A[0], A[1], B[1], B[0]))
            bm_t.faces.new((A[1], A[2], B[2], B[1]))
            bm_t.faces.new((A[2], A[3], B[3], B[2]))
            bm_t.faces.new((A[3], A[0], B[0], B[3]))
        bm_t.faces.new((ring[0][3], ring[0][2], ring[0][1], ring[0][0]))
        bm_t.faces.new((ring[-1][0], ring[-1][1], ring[-1][2], ring[-1][3]))

    add_arc_block(bm_cal, sign * 0.978, sign * 0.998, 0.146, 0.220, ang_min, ang_max, n_arc)
    add_arc_block(bm_cal, sign * 0.928, sign * 0.946, 0.146, 0.220, ang_min, ang_max, n_arc)
    add_arc_block(bm_cal, sign * 0.930, sign * 0.996, 0.207, 0.224, ang_min * 0.92, ang_max * 0.92, n_arc)
    if detail == "near":
        for deg in (-24.0, 0.0, 24.0):
            a = math.radians(deg)
            add_arc_block(bm_cal, sign * 0.996, sign * 1.003, 0.156, 0.210, a - 0.11, a + 0.11, 2)
    bm_to_obj(f"caliper_{wname}_monoblock_m12", bm_cal, 12, cg, mats, cal_col, smooth=False)

    bm_cb = bmesh.new()
    for deg in (-22.0, 0.0, 22.0):
        a = math.radians(deg)
        add_box(bm_cb, sign * 0.963, cy + 0.218 * math.cos(a), cz + 0.218 * math.sin(a),
                0.072, 0.011, 0.011, Matrix.Rotation(a, 4, 'X'))
    bm_to_obj(f"caliper_{wname}_hardware_m6", bm_cb, 6, cg, mats, cal_col, smooth=False)


def build_interior(mats, int_col, detail="near"):
    """Build LMH endurance cockpit interior strictly inside canopy glass envelope."""
    bm_tub = bmesh.new()
    add_box(bm_tub, 0.0, -0.18, 0.25, 0.78, 1.24, 0.04)
    add_box(bm_tub, 0.0, 0.44, 0.58, 0.78, 0.04, 0.64)
    add_box(bm_tub, -0.38, -0.18, 0.42, 0.04, 1.24, 0.34)
    add_box(bm_tub, 0.38, -0.18, 0.42, 0.04, 1.24, 0.34)
    bm_to_obj("interior_monocoque_tub_m16", bm_tub, 16, 0, mats, int_col, smooth=False)

    bm_seat = bmesh.new()
    sx = 0.15
    add_box(bm_seat, sx, -0.02, 0.33, 0.34, 0.44, 0.08, Matrix.Rotation(math.radians(-10), 4, 'X'))
    add_box(bm_seat, sx, 0.24, 0.58, 0.34, 0.09, 0.50, Matrix.Rotation(math.radians(-24), 4, 'X'))
    for s in (-1.0, 1.0):
        add_box(bm_seat, sx + s * 0.16, 0.14, 0.52, 0.06, 0.24, 0.38, Matrix.Rotation(math.radians(-20), 4, 'X'))
        add_box(bm_seat, sx + s * 0.16, -0.04, 0.38, 0.06, 0.38, 0.12)
    add_box(bm_seat, sx, 0.35, 0.82, 0.24, 0.09, 0.16, Matrix.Rotation(math.radians(-12), 4, 'X'))
    for s in (-1.0, 1.0):
        add_box(bm_seat, sx + s * 0.13, 0.31, 0.82, 0.04, 0.14, 0.15)
    bm_to_obj("interior_bucket_seat_m5", bm_seat, 5, 0, mats, int_col, smooth=False)

    bm_dash = bmesh.new()
    add_box(bm_dash, 0.0, -0.66, 0.58, 0.74, 0.34, 0.12, Matrix.Rotation(math.radians(12), 4, 'X'))
    add_box(bm_dash, sx, -0.58, 0.67, 0.26, 0.18, 0.09)
    add_box(bm_dash, -0.18, -0.05, 0.42, 0.26, 0.78, 0.22)
    add_box(bm_dash, -0.06, -0.40, 0.50, 0.10, 0.36, 0.14, Matrix.Rotation(math.radians(18), 4, 'X'))
    bm_to_obj("interior_dashboard_console_m4", bm_dash, 4, 0, mats, int_col, smooth=False)

    bm_st = bmesh.new()
    add_tube_segment(bm_st, (sx, -0.62, 0.60), (sx, -0.38, 0.63), 0.022, 8)
    add_box(bm_st, sx, -0.37, 0.63, 0.26, 0.028, 0.12, Matrix.Rotation(math.radians(-10), 4, 'X'))
    for s in (-1.0, 1.0):
        add_box(bm_st, sx + s * 0.125, -0.365, 0.63, 0.032, 0.038, 0.16, Matrix.Rotation(math.radians(-10), 4, 'X'))
    bm_to_obj("interior_steering_wheel_m3", bm_st, 3, 0, mats, int_col, smooth=False)

    if detail == "near":
        bm_cage = bmesh.new()
        r_tube = 0.017
        for s in (-1.0, 1.0):
            add_tube_segment(bm_cage, (s * 0.36, -0.78, 0.56), (s * 0.34, -0.30, 0.94), r_tube, 8)
            add_tube_segment(bm_cage, (s * 0.34, -0.30, 0.94), (s * 0.36, 0.36, 0.93), r_tube, 8)
            add_tube_segment(bm_cage, (s * 0.36, 0.36, 0.93), (s * 0.36, 0.40, 0.34), r_tube, 8)
        add_tube_segment(bm_cage, (-0.34, -0.30, 0.94), (0.34, -0.30, 0.94), r_tube, 8)
        add_tube_segment(bm_cage, (-0.36, 0.36, 0.93), (0.36, 0.36, 0.93), r_tube, 8)
        add_tube_segment(bm_cage, (-0.34, 0.38, 0.91), (0.34, 0.39, 0.38), r_tube * 0.85, 8)
        bm_to_obj("interior_rollcage_m7", bm_cage, 7, 0, mats, int_col, smooth=True)


def build_body_refinements(mats, ref_col, detail="near"):
    bm_aero = bmesh.new()
    for sx in (-0.62, -0.40, -0.18, 0.18, 0.40, 0.62):
        add_box(bm_aero, sx, 2.27, 0.105, 0.012, 0.18, 0.105)
    add_box(bm_aero, 0.0, 2.374, 0.315, 0.072, 0.020, 0.090)
    bm_to_obj("body_aero_diffuser_strakes_m4", bm_aero, 4, 0, mats, ref_col, smooth=False)

    bm_rain = bmesh.new()
    add_box(bm_rain, 0.0, 2.382, 0.315, 0.048, 0.010, 0.068)
    bm_to_obj("lights_fia_rain_light_m9", bm_rain, 9, 0, mats, ref_col, smooth=False)

    if detail == "near":
        bm_seam = bmesh.new()
        for s in (-1.0, 1.0):
            add_tube_segment(bm_seam, (s * 0.94, 0.58, 0.24), (s * 0.88, 0.58, 0.62), 0.004, 6)
            add_tube_segment(bm_seam, (s * 0.93, -0.82, 0.24), (s * 0.88, -0.82, 0.60), 0.004, 6)
        bm_to_obj("body_panel_shutlines_m5", bm_seam, 5, 0, mats, ref_col, smooth=True)


def apply_scale_to_lmh(ax):
    """Parametric proportion toggle (SCALE_TO_LMH=ON): ~2000mm wide x 4926mm long x 1150mm high.
    NOTE: Changes car width/collision footprint; must be validated by Dot before shipping."""
    sx = 2000.0 / 2269.4
    sz = 1150.0 / 1304.0
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        role = int(obj.get("game_role", 0))
        group = int(obj.get("game_group", 0))
        if role == 28:
            continue
        if group == 0:
            obj.scale.x *= sx
            obj.scale.z *= sz
        else:
            sign = -1.0 if group in (1, 3, 5, 7) else 1.0
            obj.location.x += sign * 0.9016 * (sx - 1.0)



def old_scoop_skirt_mask(I, p, tc, role1_mask):
    """Triangles of the source role-1 island that is the old roof scoop (about 408 tris)."""
    sel = np.where(role1_mask)[0]
    q = np.round(p * 100000.0).astype(np.int64)
    parent = {}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    keys = {}

    def kid(i):
        t = (int(q[i, 0]), int(q[i, 1]), int(q[i, 2]))
        if t not in keys:
            keys[t] = len(keys)
            parent[keys[t]] = keys[t]
        return keys[t]

    for ti in sel:
        ids = [kid(v) for v in I[ti]]
        union(ids[0], ids[1])
        union(ids[1], ids[2])

    comps = {}
    for ti in sel:
        comps.setdefault(find(kid(I[ti, 0])), []).append(int(ti))

    drop = np.zeros(len(I), dtype=bool)
    for tris in comps.values():
        if not (350 <= len(tris) <= 460):
            continue
        pts = p[I[np.array(tris)]].reshape(-1, 3)
        lo, hi = pts.min(0), pts.max(0)
        if (lo[0] > -0.20 and hi[0] < 0.20 and lo[1] > 0.08 and hi[1] < 1.12
                and lo[2] > 0.90 and hi[2] < 1.28 and hi[2] > 1.20):
            drop[np.array(tris)] = True
            print(f"old scoop island removed: {len(tris)} tris bbox {lo} .. {hi}")
    if not drop.any():
        raise RuntimeError("old scoop island not found")
    return drop


def build_near_scene(near_src_bin, scale_to_lmh=False):
    clear_scene()
    M = parse(near_src_bin)
    mats = make_materials()

    col_body = ensure_collection("Body")
    col_ref = ensure_collection("Body_Refinements")
    col_int = ensure_collection("Interior")
    col_wheels = ensure_collection("Wheels")
    col_cals = ensure_collection("Calipers")

    v = M["v"]
    I = M["idx"].astype(int)
    p = M["p"]
    g0 = v["group"][I[:, 0]]
    r0 = v["role"][I[:, 0]]
    tc = p[I].mean(axis=1)
    bbox_lo = p.min(0)
    bbox_hi = p.max(0)

    body_objs = {}
    for r in sorted(np.unique(r0[g0 == 0])):
        r = int(r)
        mask = (g0 == 0) & (r0 == r)
        if r == 16:
            # Surgically remove ONLY the lumpy black roof mushroom knob (replaced by Sub-D airbox scoop)
            knob = (tc[:, 1] > 0.06) & (tc[:, 1] < 0.46) & (np.abs(tc[:, 0]) < 0.16) & (tc[:, 2] > 1.10)
            mask = mask & (~knob)
        elif r == 1:
            # Surgically remove ONLY the bumpy oval lump behind the roof knob (replaced by Sub-D airbox scoop)
            lump = (tc[:, 1] > 0.18) & (tc[:, 1] < 1.02) & (np.abs(tc[:, 0]) < 0.16) & (tc[:, 2] > 1.11)
            mask = mask & (~lump)
            # Also drop the leftover lower skirt of that same old-scoop island.
            # It is the thin black arc and pale shard beside the new Sub-D scoop.
            mask = mask & (~old_scoop_skirt_mask(I, p, tc, (g0 == 0) & (r0 == 1)))
        elif r == 4:
            # Keep the 230427a side-window sill bar so the sill edge stays continuous.
            pass
        elif r == 5:
            # Surgically remove ONLY the thin vertical strip under the A-pillar & jagged lower window sill teeth
            ap_strip = (tc[:, 1] > -0.78) & (tc[:, 1] < 0.72) & (np.abs(tc[:, 0]) > 0.45) & (np.abs(tc[:, 0]) < 0.58) & (tc[:, 2] > 0.64) & (tc[:, 2] < 0.79)
            mask = mask & (~ap_strip)
        name = BODY_ROLE_NAMES.get(r, f"body_part_m{r}")
        body_objs[r] = import_subset_from_bin(M, mask, f"{name}_m{r}", r, 0, mats, col_body)

    # Rebuild the main body shell, fender-top aero flow, cockpit bubble, and side-window beltline!
    rebuild_main_body_shell(
        body_objs[1], body_objs[2], body_objs[4], body_objs.get(5),
        M["ax"], bbox_lo, bbox_hi, mats, col_ref
    )

    # Import tire tread (role 10) and tire sidewall (role 5) intact for all 4 wheels
    for g in range(1, 5):
        wname = WHEEL_NAMES[g]
        for r, label in ((10, "tire_tread"), (5, "tire_sidewall")):
            mask = (g0 == g) & (r0 == r)
            import_subset_from_bin(M, mask, f"wheel_{wname}_{label}_m{r}", r, g, mats, col_wheels)

    for g in range(1, 5):
        build_wheel_and_caliper(g, M["ax"], mats, col_wheels, col_cals, detail="near")

    build_interior(mats, col_int, detail="near")
    build_body_refinements(mats, col_ref, detail="near")
    if scale_to_lmh:
        apply_scale_to_lmh(M["ax"])
    return M, mats


def convert_scene_to_far_lod(near_M, far_src_bin, mats, scale_to_lmh=False):
    """Derive a clean, smooth-shaded FAR LOD directly from the rebuilt near body!
    Decimates each body material part separately so material boundaries never bleed
    and curved side panels stay smooth (no crumpled facets). Uses low-poly far wheels/calipers."""
    far_M = parse(far_src_bin)

    # 1. Decimate body objects individually (preserving m28 plate and sharp material boundaries)
    decimate_ratios = {
        1: 0.30,   # body_shell_paint: ~9k tris smooth curved shell
        2: 0.25,   # body_canopy_glass: clean smooth bubble (~1.5k tris)
        4: 0.32,   # body_carbon_aero
        5: 0.38,
        6: 0.45,
        8: 0.35,
        9: 0.35,
        16: 0.35,
        19: 0.50,
        25: 0.40,
        26: 0.30,
        27: 0.40,
    }
    to_remove = []
    for obj in list(bpy.data.objects):
        if obj.type != "MESH":
            continue
        group = int(obj.get("game_group", 0))
        role = int(obj.get("game_role", 0))
        # Replace wheels, calipers, and heavy rollcage/shutlines with clean far LOD versions
        if group >= 1 or obj.name in ("interior_rollcage_m7", "body_panel_shutlines_m5"):
            to_remove.append(obj)
            continue
        if role == 28 or obj.name in ("lights_fia_rain_light_m9", "body_aero_diffuser_strakes_m4"):
            continue
        sub_mod = obj.modifiers.get("Subsurf")
        if sub_mod is not None:
            sub_mod.levels = 1
            sub_mod.render_levels = 1
            continue
        ratio = decimate_ratios.get(role, 0.45)
        if obj.name == "body_canopy_beltline_seal_m4":
            ratio = 0.40
        if len(obj.data.polygons) > 80:
            mod = obj.modifiers.new(name="FarDecimate", type="DECIMATE")
            mod.decimate_type = "COLLAPSE"
            mod.ratio = ratio
            mod.use_collapse_triangulate = True
            deps = bpy.context.evaluated_depsgraph_get()
            ev = obj.evaluated_get(deps)
            new_me = bpy.data.meshes.new_from_object(ev)
            obj.modifiers.remove(mod)
            old_me = obj.data
            obj.data = new_me
            obj.data.materials.append(mats[role])
            bpy.data.meshes.remove(old_me)
            # Re-apply smooth shading across curved faces
            for p in obj.data.polygons:
                p.use_smooth = True

    for obj in to_remove:
        me = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.meshes.remove(me)

    # 2. Rebuild far-LOD tires (from far_M), forged wheels, brake discs, and 6-piston orange calipers
    col_wheels = bpy.data.collections.get("Wheels") or ensure_collection("Wheels")
    col_cals = bpy.data.collections.get("Calipers") or ensure_collection("Calipers")
    fv = far_M["v"]
    fI = far_M["idx"].astype(int)
    fg0 = fv["group"][fI[:, 0]]
    fr0 = fv["role"][fI[:, 0]]
    for g in range(1, 5):
        wname = WHEEL_NAMES[g]
        for r, label in ((10, "tire_tread"), (5, "tire_sidewall")):
            mask = (fg0 == g) & (fr0 == r)
            import_subset_from_bin(far_M, mask, f"wheel_{wname}_{label}_m{r}", r, g, mats, col_wheels)
        build_wheel_and_caliper(g, far_M["ax"], mats, col_wheels, col_cals, detail="far")

    if scale_to_lmh:
        sx = 2000.0 / 2269.4
        for obj in bpy.data.objects:
            if obj.type == "MESH" and int(obj.get("game_group", 0)) >= 1:
                g = int(obj.get("game_group", 0))
                sign = -1.0 if g in (1, 3, 5, 7) else 1.0
                obj.location.x += sign * 0.9016 * (sx - 1.0)
    return far_M


def export_game_bin(src_M, out_path, is_far=False):
    deps = bpy.context.evaluated_depsgraph_get()
    out_verts = []
    out_idx = []
    vmap = {}

    # 1. Preserve m28 license plate byte-exact from source mesh
    sv = src_M["v"]
    sI = src_M["idx"].astype(int)
    sg = sv["group"][sI[:, 0]]
    sr = sv["role"][sI[:, 0]]
    plate_mask = (sg == 0) & (sr == 28)
    plate_remap = {}
    for tri in sI[plate_mask]:
        for vi in tri:
            vi = int(vi)
            if vi not in plate_remap:
                plate_remap[vi] = len(out_verts)
                out_verts.append(sv[vi].copy())
            out_idx.append(plate_remap[vi])

    # 2. Export all other mesh objects
    part_stats = []
    for obj in sorted(bpy.data.objects, key=lambda o: o.name):
        if obj.type != "MESH":
            continue
        role = int(obj.get("game_role", 0))
        group = int(obj.get("game_group", 0))
        if role == 28:
            part_stats.append(dict(name=obj.name, role=role, group=group,
                                   triangles=int(plate_mask.sum()), preservedFromBaseline=True))
            continue

        ev = obj.evaluated_get(deps)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        mw = obj.matrix_world
        nm3 = mw.to_3x3().inverted().transposed()
        cn = me.corner_normals

        obj_tris = 0
        for lt in me.loop_triangles:
            p0 = mw @ me.vertices[lt.vertices[0]].co
            p1 = mw @ me.vertices[lt.vertices[1]].co
            p2 = mw @ me.vertices[lt.vertices[2]].co
            face_cr = (p1 - p0).cross(p2 - p0)
            if face_cr.length <= 1e-10:
                continue
            face_n = face_cr.normalized()

            t_ids = []
            for k in range(3):
                vi = lt.vertices[k]
                li = lt.loops[k]
                p = mw @ me.vertices[vi].co
                q = (
                    max(-32767, min(32767, int(round(p.x * 10000.0)))),
                    max(-32767, min(32767, int(round(p.y * 10000.0)))),
                    max(-32767, min(32767, int(round(p.z * 10000.0)))),
                )
                nw = nm3 @ Vector(cn[li].vector)
                if nw.length < 1e-6:
                    nw = face_n
                else:
                    nw.normalize()
                nq = (
                    max(-127, min(127, int(round(nw.x * 127.0)))),
                    max(-127, min(127, int(round(nw.y * 127.0)))),
                    max(-127, min(127, int(round(nw.z * 127.0)))),
                )
                if nq == (0, 0, 0):
                    nq = (
                        max(-127, min(127, int(round(face_n.x * 127.0)))),
                        max(-127, min(127, int(round(face_n.y * 127.0)))),
                        max(-127, min(127, int(round(face_n.z * 127.0)))),
                    )
                key = (q, nq, role, group)
                idx = vmap.get(key)
                if idx is None:
                    idx = len(out_verts)
                    vmap[key] = idx
                    rec = np.zeros(1, dtype=VD)[0]
                    rec["pos"] = q
                    rec["nor"] = nq
                    rec["role"] = role
                    rec["group"] = group
                    rec["extra"] = 0
                    out_verts.append(rec)
                t_ids.append(idx)

            qp = [np.array(out_verts[t]["pos"], dtype=np.float64) / 10000.0 for t in t_ids]
            qarea = float(np.linalg.norm(np.cross(qp[1] - qp[0], qp[2] - qp[0]))) * 0.5
            if t_ids[0] == t_ids[1] or t_ids[1] == t_ids[2] or t_ids[0] == t_ids[2] or qarea <= 5e-11:
                continue
            out_idx.extend(t_ids)
            obj_tris += 1

        ev.to_mesh_clear()
        part_stats.append(dict(name=obj.name, role=role, group=group, triangles=obj_tris))

    v_arr = np.array(out_verts, dtype=VD)
    i_arr = np.array(out_idx, dtype=np.uint32).reshape(-1, 3)
    if is_far and len(v_arr) > 65535:
        raise RuntimeError(f"far mesh exceeds uint16 vertex limit: {len(v_arr)}")
    dt = "<u2" if len(v_arr) <= 65535 else "<u4"

    M_out = dict(
        header=src_M["header"],
        ax=src_M["ax"],
        v=v_arr,
        idx=i_arr.astype(dt),
        index_dtype=dt,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    write(out_path, M_out)
    return dict(
        file=out_path.name,
        vertices=int(len(v_arr)),
        triangles=int(len(i_arr)),
        indexType="uint16" if dt == "<u2" else "uint32",
        parts=part_stats,
    )


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--scale-to-lmh", action="store_true",
                    default=os.environ.get("SCALE_TO_LMH", "0") in ("1", "true", "True", "ON", "on"),
                    help="Scale body to real LMH proportions (~2000mm wide x 1150mm high)")
    ap.add_argument("--out", type=Path, default=MODEL_DIR, help="Output directory")
    return ap.parse_args(argv)


def main():
    args = parse_args()
    out_dir = args.out.resolve()
    (out_dir / "bin").mkdir(parents=True, exist_ok=True)
    (out_dir / "data").mkdir(parents=True, exist_ok=True)

    near_src, mats = build_near_scene(FIXED_DIR / "car8.bin", scale_to_lmh=args.scale_to_lmh)
    blend_path = out_dir / "pulse_lm_near.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path), compress=True)

    glb_path = out_dir / "pulse_lm_near.glb"
    bpy.ops.export_scene.gltf(
        filepath=str(glb_path),
        export_format="GLB",
        export_materials="EXPORT",
        export_normals=True,
        export_apply=True,
    )
    near_info = export_game_bin(near_src, out_dir / "bin" / "car8.bin", is_far=False)

    far_src = convert_scene_to_far_lod(near_src, FIXED_DIR / "far8.bin", mats, scale_to_lmh=args.scale_to_lmh)
    far_info = export_game_bin(far_src, out_dir / "bin" / "far8.bin", is_far=True)

    summary = dict(
        model="PULSE LM",
        milestone="Hybrid Class-A Body Fairing + Sub-D Weak-Spot Rebuild (near + far)",
        scaleToLmh=bool(args.scale_to_lmh),
        sourceCommit="838c86229172f190d3126ad916d078ece1d4f618",
        previousMilestoneCommit="230427a",
        blendFile=blend_path.name,
        glbFile=glb_path.name,
        near=near_info,
        far=far_info,
    )
    (out_dir / "data" / "parts.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    print(f"SCALE_TO_LMH={args.scale_to_lmh}")
    print(f"NEAR: verts={near_info['vertices']} tris={near_info['triangles']} idx={near_info['indexType']}")
    print(f"FAR:  verts={far_info['vertices']} tris={far_info['triangles']} idx={far_info['indexType']}")
    print(f"Wrote {blend_path.name} ({blend_path.stat().st_size} B) and {glb_path.name} ({glb_path.stat().st_size} B)")


if __name__ == "__main__":
    main()
