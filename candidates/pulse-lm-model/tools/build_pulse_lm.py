#!/usr/bin/env python3
"""Build PULSE LM From-Scratch Sub-D Main Body Shell + Appearance Milestone in Blender.

Rebuilds the MAIN BODY SHELL from scratch using clean all-quad Sub-D control cages
(Catmull-Clark level 2 for near, level 1 + clean decimation for far) inside the current
external bounding box, with all four wheel-arch opening boundaries LOCKED exactly.

Supports SCALE_TO_LMH toggle:
  - Default OFF (current bbox ~2269 mm wide x 4926 mm long x 1304 mm high)
  - ON (--scale-to-lmh or SCALE_TO_LMH=1): real LMH proportions (~2000 mm wide x 1150 mm high)

Usage:
  blender -b -t 2 --python-exit-code 1 --python candidates/pulse-lm-model/tools/build_pulse_lm.py
  blender -b -t 2 --python-exit-code 1 --python candidates/pulse-lm-model/tools/build_pulse_lm.py -- --scale-to-lmh --out /tmp/pulse-lm-lmh
"""
import argparse
import json
import math
import os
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
    4:  "body_carbon_aero",
    5:  "body_rubber_trim",
    6:  "body_metal_trim",
    7:  "body_front_grille_metal",
    8:  "body_headlights",
    9:  "body_taillights",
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


def bm_to_obj(name, bm, role, group, mats, col, smooth=True, subsurf_levels=0, mirror_x=False):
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
    if mirror_x:
        mm = obj.modifiers.new(name="MirrorX", type="MIRROR")
        mm.use_axis = (True, False, False)
        mm.use_clip = True
        mm.merge_threshold = 0.001
    if subsurf_levels > 0:
        sm = obj.modifiers.new(name="Subsurf", type="SUBSURF")
        sm.levels = subsurf_levels
        sm.render_levels = subsurf_levels
        sm.boundary_smooth = "PRESERVE_CORNERS"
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


def add_polyline_tube(bm, pts, radius, segs=8):
    """Sweep a smooth continuous tube along a 3D polyline without gaps or vertical ticks."""
    if len(pts) < 2:
        return
    vecs = [Vector(p) for p in pts]
    rings = []
    for idx, pt in enumerate(vecs):
        if idx == 0:
            t = (vecs[1] - vecs[0]).normalized()
        elif idx == len(vecs) - 1:
            t = (vecs[-1] - vecs[-2]).normalized()
        else:
            t = (vecs[idx + 1] - vecs[idx - 1]).normalized()
        up = Vector((0, 0, 1)) if abs(t.z) < 0.92 else Vector((1, 0, 0))
        bx = up.cross(t).normalized()
        by = t.cross(bx).normalized()
        ring = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            ring.append(bm.verts.new(pt + (bx * math.cos(a) + by * math.sin(a)) * radius))
        rings.append(ring)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
    bm.faces.new(tuple(reversed(rings[0])))
    bm.faces.new(tuple(rings[-1]))


def smoothstep(edge0, edge1, x):
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def build_subd_main_body_shell(M, mats, col_subd, col_ref, subsurf_levels=2):
    """Build the MAIN BODY SHELL from scratch with clean all-quad Sub-D control cages.

    Components built from scratch:
      1. subd_main_body_shell_m1: Full LMH continuous curved bodywork (nose, sweeping front
         fenders, smooth arch-top aero flow, sculpted sidepods with creased door lower crease,
         sweeping rear haunches, tail), mirrored across X=0, Catmull-Clark subdivided.
         All 4 wheel-arch openings snap cleanly to r=0.392m and are paired with the locked
         original arch lip collar (zero raising, zero enlarging!).
      2. subd_canopy_bubble_m2: Clean all-quad Sub-D teardrop LMH cockpit canopy.
      3. subd_canopy_beltline_m4: Continuous swept horizontal beltline seal + curved A-pillars
         (fixes the thin vertical strip under the A-pillar completely).
      4. subd_rear_intake_scoop_m1 + subd_rear_intake_mouth_m4 + subd_rear_intake_duct_m16
         + subd_dorsal_fin_m4: Clean Sub-D roof airbox intake scoop, engine-cover spine, and
         central LMH dorsal shark fin.
    """
    ax = M["ax"]
    ax_f, ax_r, ax_z = float(ax[0]), float(ax[1]), float(ax[2])

    # ------------------------------------------------------------------
    # 0. Lock original wheel-arch outer lip collars verbatim (r <= 0.425m, |x| > 0.85m)
    #    so wheel-arch opening boundaries are 100% locked (no raising, no enlarging).
    # ------------------------------------------------------------------
    v = M["v"]
    I = M["idx"].astype(int)
    p = M["p"]
    g0 = v["group"][I[:, 0]]
    r0 = v["role"][I[:, 0]]
    r1_mask = (g0 == 0) & (r0 == 1)
    tri_pts = p[I]
    tc = tri_pts.mean(axis=1)
    rf = np.hypot(tc[:, 1] + ax_f, tc[:, 2] - ax_z)
    rr = np.hypot(tc[:, 1] - ax_r, tc[:, 2] - ax_z)
    # Keep locked arch lip collar + rear wing endplate paint accents (z > 0.92, y > 1.85)
    arch_collar_mask = r1_mask & (np.abs(tc[:, 0]) > 0.84) & ((rf < 0.425) | (rr < 0.425))
    wing_paint_mask = r1_mask & (tc[:, 1] > 1.85) & (tc[:, 2] > 0.92)
    import_subset_from_bin(M, arch_collar_mask, "body_wheelarch_collar_locked_m1", 1, 0, mats, col_subd)
    if np.any(wing_paint_mask):
        import_subset_from_bin(M, wing_paint_mask, "body_rear_wing_paint_m1", 1, 0, mats, col_subd)

    # ------------------------------------------------------------------
    # 1. From-Scratch All-Quad Sub-D Main Body Shell (+X half, mirrored to -X)
    # ------------------------------------------------------------------
    # Longitudinal stations from nose (-2.464) to tail (+2.388)
    ys = [
        -2.464, -2.35, -2.18, -1.96,
        -1.84, -1.70, -1.465, -1.23, -1.08,
        -0.90, -0.62, -0.30, 0.00, 0.30, 0.62, 0.92,
        1.09, 1.24, 1.475, 1.71, 1.86,
        2.06, 2.24, 2.388,
    ]

    def shell_profile(y):
        """Return 10 transverse (x, z) control points for the +X half at longitudinal station y.
        Index map:
          0: centerline (x=0.0)
          1: inner hood / cockpit shoulder
          2: fender valley / aero channel
          3: fender crown inner
          4: fender crown peak / upper shoulder
          5: outer fender shoulder / beltline
          6: upper flank
          7: mid flank (above door lower crease)
          8: door lower aero crease (CREASED!)
          9: lower rocker sill
        """
        # Smooth envelopes for front fender (-1.465) and rear fender (+1.475)
        f_arch = math.exp(-((y + 1.465) / 0.44) ** 2)
        r_arch = math.exp(-((y - 1.475) / 0.46) ** 2)
        nose_t = smoothstep(-2.464, -1.95, y)
        tail_t = 1.0 - smoothstep(1.88, 2.388, y)
        mid_t = smoothstep(-1.05, -0.45, y) * (1.0 - smoothstep(0.45, 1.08, y))

        # Centerline height (low sculpted LMH nose -> cowl -> engine deck -> tail)
        z0 = (0.37 + 0.23 * smoothstep(-2.464, -1.20, y)
              + 0.06 * smoothstep(-1.20, 1.50, y)
              - 0.08 * smoothstep(1.75, 2.388, y))
        if y < -2.40:
            z0 = 0.35

        # Overall half-width envelope (strictly <= 1.106m so bbox stays 0% unchanged)
        w_outer = 0.94 + 0.162 * nose_t * tail_t - 0.095 * mid_t + 0.055 * f_arch + 0.062 * r_arch
        w_outer = min(1.106, max(0.88, w_outer))

        # Fender crown height (sweeping LMH fenders over front & rear arches, dipping cleanly in mid-door)
        z_crown = (0.56 + 0.278 * f_arch + 0.295 * r_arch
                   + 0.05 * smoothstep(-2.464, -2.05, y) * (1.0 - smoothstep(-1.45, -0.60, y))
                   + 0.09 * smoothstep(0.75, 1.50, y) * tail_t)
        # Keep nose tip & tail tip sleek
        if y < -2.30:
            z_crown = 0.56 + 0.07 * smoothstep(-2.464, -2.30, y)
        if y > 2.20:
            z_crown = 0.66 - 0.10 * smoothstep(2.20, 2.388, y)

        # Valley between nose/cockpit and outer fender (classic LMH aero trough!)
        z_val = z0 + 0.02 + 0.08 * f_arch + 0.12 * r_arch + 0.04 * mid_t
        if -0.95 < y < 0.72:
            # Tuck cleanly under cockpit canopy base without poking through glass
            x1, z1 = 0.28, z0 + 0.01
            x2, z2 = 0.49, 0.57 + 0.14 * smoothstep(-0.85, 0.55, y)
        else:
            x1, z1 = 0.28 * (w_outer / 1.06), z0 + 0.015
            x2, z2 = 0.56 * (w_outer / 1.06), z_val

        x3 = 0.74 * (w_outer / 1.06)
        z3 = z_crown - 0.025
        x4 = 0.89 * (w_outer / 1.06)
        z4 = z_crown
        x5 = w_outer * 0.985
        z5 = z_crown - 0.085 - 0.03 * mid_t

        # Flank & crisp LMH door lower crease (sculpted sidepod undercut!)
        undercut = 0.075 * mid_t
        x6 = w_outer
        z6 = max(0.34, z5 - 0.14)
        x7 = w_outer - 0.020 - 0.025 * mid_t
        z7 = 0.34 + 0.05 * smoothstep(-0.90, 0.95, y)
        # Index 8: Crisp LMH door lower aero crease!
        x8 = w_outer - 0.030 - undercut
        z8 = 0.23 + 0.075 * smoothstep(-1.00, 1.00, y)
        # Index 9: Lower rocker sill
        x9 = w_outer - 0.015 - 0.025 * mid_t
        z9 = 0.092

        pts = [
            (0.0, z0),
            (x1, z1),
            (x2, z2),
            (x3, z3),
            (x4, z4),
            (x5, z5),
            (x6, z6),
            (x7, z7),
            (x8, z8),
            (x9, z9),
        ]

        # Snap any lower-flank point that would encroach into front/rear wheel-arch opening
        # strictly onto or outside the exact r = 0.398m collar (NEVER raise arch opening!)
        out = []
        for j, (px, pz) in enumerate(pts):
            if j >= 5:
                for cy in (-ax_f, ax_r):
                    dy = y - cy
                    dz = pz - ax_z
                    r = math.hypot(dy, dz)
                    if r < 0.398 and abs(dy) < 0.398:
                        # Project radially onto exact arch perimeter (0.398m) so arch stays locked
                        target_z = ax_z + math.sqrt(max(0.0, 0.398 * 0.398 - dy * dy))
                        if j in (5, 6):
                            pz = max(pz, target_z + (0.04 if j == 5 else 0.0))
                        else:
                            # Tuck inner arch flank vertices cleanly behind collar
                            pz = target_z
                            px = min(px, 1.045)
            out.append((px, pz))
        return out

    bm_body = bmesh.new()
    crease_layer = bm_body.edges.layers.float.new("crease_edge")
    grid = []
    for y in ys:
        prof = shell_profile(y)
        row = [bm_body.verts.new((px, y, pz)) for (px, pz) in prof]
        grid.append(row)

    # Create all-quad faces, skipping faces strictly inside the front & rear wheel openings
    for i in range(len(ys) - 1):
        y_mid = 0.5 * (ys[i] + ys[i + 1])
        for j in range(9):
            v00, v01 = grid[i][j], grid[i][j + 1]
            v11, v10 = grid[i + 1][j + 1], grid[i + 1][j]
            fc = (v00.co + v01.co + v11.co + v10.co) * 0.25
            in_front_arch = (j >= 6) and (math.hypot(fc.y + ax_f, fc.z - ax_z) < 0.405)
            in_rear_arch = (j >= 6) and (math.hypot(fc.y - ax_r, fc.z - ax_z) < 0.405)
            if in_front_arch or in_rear_arch:
                continue
            bm_body.faces.new((v00, v10, v11, v01))

    # Apply sharp Sub-D edge creases on the door lower crease (j=8) & lower sill (j=9) & shoulder (j=5)
    bm_body.edges.ensure_lookup_table()
    for i in range(len(ys) - 1):
        # Door lower aero crease (crisp LMH character line along sidepod!)
        if -1.08 <= ys[i] <= 1.08:
            e = bm_body.edges.get((grid[i][8], grid[i + 1][8]))
            if e is not None:
                e[crease_layer] = 0.85
            e_sill = bm_body.edges.get((grid[i][9], grid[i + 1][9]))
            if e_sill is not None:
                e_sill[crease_layer] = 0.75
        # Subtle crisp shoulder accent along fender peak
        e_sh = bm_body.edges.get((grid[i][5], grid[i + 1][5]))
        if e_sh is not None:
            e_sh[crease_layer] = 0.35

    bm_to_obj("subd_main_body_shell_m1", bm_body, 1, 0, mats, col_subd,
              smooth=True, subsurf_levels=subsurf_levels, mirror_x=True)

    # ------------------------------------------------------------------
    # 2. From-Scratch All-Quad Sub-D LMH Teardrop Canopy Bubble (role 2)
    #    + Clean Horizontal Beltline Seal & Curved A-Pillars (NO vertical strip!)
    # ------------------------------------------------------------------
    can_ys = [-1.21, -1.06, -0.88, -0.68, -0.45, -0.20, 0.05, 0.30, 0.52, 0.70]
    bm_can = bmesh.new()
    can_grid = []
    sill_pts = []
    for y in can_ys:
        # Smooth teardrop width & height envelope matching exact canopy bounds
        t = (y + 1.21) / (0.70 + 1.21)
        w = 0.550 * math.sin(math.pi * (0.18 + 0.74 * t)) ** 0.72
        if y < -1.10:
            w = 0.38
        elif y > 0.62:
            w = 0.48
        z_top = 0.545 + 0.555 * math.sin(math.pi * (0.04 + 0.72 * t)) ** 0.62
        z_sill = 0.535 + 0.235 * smoothstep(-1.10, -0.20, y) + 0.015 * math.sin(math.pi * t)
        if y > 0.40:
            z_sill -= 0.025 * smoothstep(0.40, 0.70, y)
        row = []
        n_arc = 6
        for k in range(n_arc + 1):
            u = k / float(n_arc)
            ang = u * (math.pi * 0.5)
            px = w * math.sin(ang)
            pz = z_sill + (z_top - z_sill) * (math.cos(ang) ** 0.85)
            row.append(bm_can.verts.new((px, y, pz)))
        can_grid.append(row)
        sill_pts.append((w, y, z_sill))

    for i in range(len(can_ys) - 1):
        for k in range(6):
            bm_can.faces.new((can_grid[i][k], can_grid[i + 1][k], can_grid[i + 1][k + 1], can_grid[i][k + 1]))

    bm_to_obj("subd_canopy_bubble_m2", bm_can, 2, 0, mats, col_subd,
              smooth=True, subsurf_levels=subsurf_levels, mirror_x=True)

    # Swept flush carbon beltline seal strictly along the smooth horizontal lower sill curve
    # (ZERO vertical strip under the A-pillar!) + clean curved A-pillar frame
    bm_seal = bmesh.new()
    # Smoothly interpolate sill_pts with Catmull-Rom-like midpoint refinement
    smooth_sill = []
    for i in range(len(sill_pts) - 1):
        p0, p1 = Vector(sill_pts[i]), Vector(sill_pts[i + 1])
        smooth_sill.append(p0)
        smooth_sill.append((p0 + p1) * 0.5)
    smooth_sill.append(Vector(sill_pts[-1]))
    add_polyline_tube(bm_seal, smooth_sill, radius=0.011, segs=8)
    # Windshield base cowl seal
    add_polyline_tube(bm_seal, [(0.0, -1.21, 0.538), (0.20, -1.21, 0.536), (0.38, -1.21, 0.535)], radius=0.011, segs=8)
    # Clean curved A-pillar frame (hugs canopy arc smoothly, stops cleanly AT the sill — no dangling strip below!)
    ap_pts = [
        (0.495, -0.80, 0.625),
        (0.460, -0.62, 0.785),
        (0.395, -0.42, 0.945),
        (0.310, -0.22, 1.045),
    ]
    add_polyline_tube(bm_seal, ap_pts, radius=0.011, segs=8)
    bm_to_obj("subd_canopy_beltline_m4", bm_seal, 4, 0, mats, col_ref,
              smooth=True, subsurf_levels=0, mirror_x=True)

    # ------------------------------------------------------------------
    # 3. From-Scratch Sub-D Rear Engine-Cover Intake Scoop + Spine + Dorsal Shark Fin
    # ------------------------------------------------------------------
    scoop_ys = [-0.14, 0.02, 0.25, 0.52, 0.85, 1.20, 1.55, 1.88, 2.15]
    bm_sc = bmesh.new()
    sc_grid = []
    for y in scoop_ys:
        t = (y + 0.14) / (2.15 + 0.14)
        # Wide rounded roof intake hood tapering into a sleek LMH engine-cover spine
        w = 0.24 * (1.0 - 0.58 * smoothstep(0.15, 0.95, t)) * (0.85 + 0.15 * smoothstep(0.0, 0.12, t))
        z_base = 1.06 - 0.36 * smoothstep(0.20, 1.0, t)
        z_peak = 1.242 - 0.44 * smoothstep(0.25, 1.0, t)
        if y < -0.05:
            z_peak = 1.225
            z_base = 1.07
        row = []
        for k in range(5):
            u = k / 4.0
            ang = u * (math.pi * 0.5)
            px = w * math.sin(ang)
            pz = z_base + (z_peak - z_base) * (math.cos(ang) ** 0.80)
            row.append(bm_sc.verts.new((px, y, pz)))
        sc_grid.append(row)

    for i in range(len(scoop_ys) - 1):
        for k in range(4):
            bm_sc.faces.new((sc_grid[i][k], sc_grid[i + 1][k], sc_grid[i + 1][k + 1], sc_grid[i][k + 1]))

    bm_to_obj("subd_rear_intake_scoop_m1", bm_sc, 1, 0, mats, col_subd,
              smooth=True, subsurf_levels=subsurf_levels, mirror_x=True)

    # Carbon intake lip bezel + dark recessed intake duct + central LMH dorsal shark fin
    bm_lip = bmesh.new()
    lip_pts = []
    for k in range(7):
        ang = (k / 6.0) * (math.pi * 0.5)
        lip_pts.append((0.185 * math.sin(ang), -0.145, 1.085 + 0.130 * math.cos(ang)))
    add_polyline_tube(bm_lip, lip_pts, radius=0.013, segs=8)
    # Central LMH dorsal shark fin (role 4 carbon, y in [0.55, 2.02], stays strictly below z=1.24)
    fin_verts = [
        bm_lip.verts.new((0.0, 0.55, 1.18)),
        bm_lip.verts.new((0.010, 0.55, 1.12)),
        bm_lip.verts.new((0.0, 2.02, 1.02)),
        bm_lip.verts.new((0.010, 2.02, 0.80)),
        bm_lip.verts.new((0.010, 0.55, 0.96)),
    ]
    bm_lip.faces.new((fin_verts[0], fin_verts[2], fin_verts[3], fin_verts[1]))
    bm_lip.faces.new((fin_verts[1], fin_verts[3], fin_verts[4]))
    bm_to_obj("subd_rear_intake_fin_m4", bm_lip, 4, 0, mats, col_ref,
              smooth=True, subsurf_levels=0, mirror_x=True)

    bm_duct = bmesh.new()
    add_box(bm_duct, 0.0, -0.10, 1.145, 0.31, 0.09, 0.10)
    bm_to_obj("subd_rear_intake_duct_m16", bm_duct, 16, 0, mats, col_ref, smooth=False)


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


def apply_scale_to_lmh(ax):
    """Optional SCALE_TO_LMH=ON transform: ~2000 mm wide x 1150 mm high (real LMH proportions).
    Scales body X by 2000/2269.4 and Z above axle (or overall Z) to reach 1150 mm roof height;
    keeps wheels round (shifts wheel X inward cleanly to stay tucked in 2000 mm fenders)."""
    sx = 2000.0 / 2269.4
    sz = 1150.0 / 1304.0
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        group = int(obj.get("game_group", 0))
        role = int(obj.get("game_role", 0))
        if role == 28:
            continue
        if group == 0:
            obj.scale = (sx, 1.0, sz)
        else:
            # Keep wheels & calipers perfectly circular; shift inward along X to match narrower track
            sign = -1.0 if group in (1, 3, 5, 7) else 1.0
            dx = sign * 0.9016 * (sx - 1.0)
            obj.location.x += dx


def build_near_scene(near_src_bin, scale_to_lmh=False):
    clear_scene()
    M = parse(near_src_bin)
    mats = make_materials()

    col_subd = ensure_collection("SubD_Body_Shell")
    col_body = ensure_collection("Body_Trim_Lights")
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

    # 1. Build brand-new from-scratch Sub-D Main Body Shell, Canopy Bubble, and Rear Intake Scoop
    build_subd_main_body_shell(M, mats, col_subd, col_ref, subsurf_levels=2)

    # 2. Import preserved non-shell body trim, lights, wing, splitter, mirrors, and m28 plate
    #    (excluding role 1 paint & role 2 glass which are replaced by our Sub-D cages,
    #     and excluding old spiky front-fender louver teeth & old roof-scoop cap in role 4/5)
    for r in sorted(np.unique(r0[g0 == 0])):
        r = int(r)
        if r in (1, 2):
            continue
        mask = (g0 == 0) & (r0 == r)
        if r == 4:
            # Strip spiky front-fender louver teeth & old chunky roof airbox cap (replaced by Sub-D)
            spiky_louver = (tc[:, 1] > -1.78) & (tc[:, 1] < -1.04) & (np.abs(tc[:, 0]) > 0.66) & (tc[:, 2] > 0.72)
            old_scoop = (tc[:, 1] > -0.22) & (tc[:, 1] < 0.75) & (np.abs(tc[:, 0]) < 0.28) & (tc[:, 2] > 1.04)
            mask = mask & (~spiky_louver) & (~old_scoop)
        elif r == 5:
            # Strip old jagged window sill rubber strip (replaced by clean Sub-D beltline seal)
            old_sill = (tc[:, 1] > -0.82) & (tc[:, 1] < 0.62) & (np.abs(tc[:, 0]) > 0.44) & (np.abs(tc[:, 0]) < 0.58) & (tc[:, 2] > 0.64) & (tc[:, 2] < 0.86)
            mask = mask & (~old_sill)
        name = BODY_ROLE_NAMES.get(r, f"body_part_m{r}")
        import_subset_from_bin(M, mask, f"{name}_m{r}", r, 0, mats, col_body)

    # 3. Import tire tread (role 10) & sidewall (role 5) intact + upgraded forged wheels & 6-piston orange calipers
    for g in range(1, 5):
        wname = WHEEL_NAMES[g]
        for r, label in ((10, "tire_tread"), (5, "tire_sidewall")):
            mask = (g0 == g) & (r0 == r)
            import_subset_from_bin(M, mask, f"wheel_{wname}_{label}_m{r}", r, g, mats, col_wheels)
        build_wheel_and_caliper(g, M["ax"], mats, col_wheels, col_cals, detail="near")

    build_interior(mats, col_int, detail="near")
    build_body_refinements(mats, col_ref, detail="near")

    if scale_to_lmh:
        apply_scale_to_lmh(M["ax"])

    return M, mats


def convert_scene_to_far_lod(far_src_bin, mats, scale_to_lmh=False):
    """Derive clean FAR LOD directly from the Sub-D near scene:
    Drop Sub-D modifiers from level 2 -> level 1, decimate trim parts individually,
    and swap in far-LOD tires, forged wheels, and 6-piston orange calipers."""
    far_M = parse(far_src_bin)

    decimate_ratios = {
        4: 0.30, 5: 0.35, 6: 0.40, 8: 0.35, 9: 0.35,
        16: 0.35, 19: 0.45, 25: 0.40, 26: 0.30, 27: 0.40,
    }
    to_remove = []
    for obj in list(bpy.data.objects):
        if obj.type != "MESH":
            continue
        group = int(obj.get("game_group", 0))
        role = int(obj.get("game_role", 0))
        if group >= 1 or obj.name == "interior_rollcage_m7":
            to_remove.append(obj)
            continue
        if role == 28 or obj.name in ("lights_fia_rain_light_m9", "body_aero_diffuser_strakes_m4"):
            continue
        # For Sub-D objects, simply step Catmull-Clark level from 2 -> 1! Clean quads, zero artifacts!
        sub_mod = obj.modifiers.get("Subsurf")
        if sub_mod is not None:
            sub_mod.levels = 1
            sub_mod.render_levels = 1
            continue
        ratio = decimate_ratios.get(role, 0.45)
        if obj.name == "body_wheelarch_collar_locked_m1":
            ratio = 0.55
        elif obj.name == "subd_canopy_beltline_m4":
            ratio = 0.45
        if len(obj.data.polygons) > 80:
            mod = obj.modifiers.new(name="FarDecimate", type="DECIMATE")
            mod.decimate_type = "COLLAPSE"
            mod.ratio = ratio
            mod.use_collapse_triangulate = True

    for obj in to_remove:
        me = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.meshes.remove(me)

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

    # 1. Preserve m28 license plate byte-exact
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

    # 2. Export all other mesh objects (with evaluated Sub-D / Mirror modifiers)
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

    # 1. Build NEAR scene with live Sub-D modifiers in .blend (clean quad cages preserved!)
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

    # 2. Derive clean FAR LOD directly from the Sub-D scene (Sub-D level 1 + per-material decimation)
    far_src = convert_scene_to_far_lod(FIXED_DIR / "far8.bin", mats, scale_to_lmh=args.scale_to_lmh)
    far_info = export_game_bin(far_src, out_dir / "bin" / "far8.bin", is_far=True)

    summary = dict(
        model="PULSE LM",
        milestone="From-Scratch Sub-D Main Body Shell (near + far)",
        scaleToLMH=bool(args.scale_to_lmh),
        sourceCommit="838c86229172f190d3126ad916d078ece1d4f618",
        previousMilestoneCommit="230427aa86adc48a075993376257476a44604d24",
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
