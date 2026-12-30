#!/usr/bin/env python3
"""Build PULSE LM appearance-refinement milestone in Blender.

Starts from candidates/pulse-lm-qa/fixed/car8.bin and far8.bin (commit 838c862).
Preserves the exact wheel-arch line, tire outer envelope, header ax, and m28 plates.
Exports:
  - pulse_lm_near.blend (compressed)
  - pulse_lm_near.glb   (GLB with Principled BSDF PBR materials & named parts)
  - bin/car8.bin        (near game format)
  - bin/far8.bin        (far game format, uint16)
  - data/parts.json     (part inventory & metrics)
"""
import json
import math
import os
import struct
import sys
from collections import Counter, defaultdict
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


def add_cylinder_ring(bm, x0, x1, r_in, r_out, cy, cz, segs):
    """Add an annular cylinder along X with axis at (cy, cz)."""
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


def add_tube_segment(bm, p0, p1, radius, segs=10):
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

    # 1. Rim barrel (role 3 - satin dark forged barrel)
    bm_barrel = bmesh.new()
    x_in = sign * 0.778
    x_mid = sign * 0.985
    x_out = sign * 1.032
    lo0, hi0 = min(x_in, x_mid), max(x_in, x_mid)
    lo1, hi1 = min(x_mid, x_out), max(x_mid, x_out)
    add_cylinder_ring(bm_barrel, lo0, hi0, 0.244, 0.264, cy, cz, segs_barrel)
    add_cylinder_ring(bm_barrel, lo1, hi1, 0.248, 0.266, cy, cz, segs_barrel)
    # Center-lock hub core (role 3 - rotating hub stays role 3!)
    xh0, xh1 = min(sign * 0.990, sign * 1.034), max(sign * 0.990, sign * 1.034)
    add_cylinder_ring(bm_barrel, xh0, xh1, 0.012, 0.052, cy, cz, segs_hub)
    # Center-lock hex nut cap (role 3)
    xn0, xn1 = min(sign * 1.028, sign * 1.044), max(sign * 1.028, sign * 1.044)
    add_cylinder_ring(bm_barrel, xn0, xn1, 0.008, 0.032, cy, cz, 6)
    bm_to_obj(f"wheel_{wname}_barrel_hub_m3", bm_barrel, 3, g, mats, wheel_col, smooth=True)

    # 2. Machined outer lip ring & center-lock collar (role 6 - bright metal)
    bm_lip = bmesh.new()
    xl0, xl1 = min(sign * 1.030, sign * 1.040), max(sign * 1.030, sign * 1.040)
    add_cylinder_ring(bm_lip, xl0, xl1, 0.254, 0.268, cy, cz, segs_barrel)
    xc0, xc1 = min(sign * 1.024, sign * 1.036), max(sign * 1.024, sign * 1.036)
    add_cylinder_ring(bm_lip, xc0, xc1, 0.032, 0.044, cy, cz, segs_hub)
    # Rotor floating bobbins (10 pins on near, 6 on far)
    n_bob = 10 if detail == "near" else 6
    for k in range(n_bob):
        a = 2.0 * math.pi * k / n_bob
        by = cy + 0.132 * math.cos(a)
        bz = cz + 0.132 * math.sin(a)
        add_box(bm_lip, sign * 0.964, by, bz, 0.022, 0.012, 0.012,
                Matrix.Rotation(a, 4, 'X'))
    bm_to_obj(f"wheel_{wname}_lip_hardware_m6", bm_lip, 6, g, mats, wheel_col, smooth=True)

    # 3. Forged 5x2 Y-split endurance spokes (role 7 - forged alloy)
    bm_spokes = bmesh.new()
    # Inner spoke ring
    xs0, xs1 = min(sign * 1.005, sign * 1.026), max(sign * 1.005, sign * 1.026)
    add_cylinder_ring(bm_spokes, xs0, xs1, 0.048, 0.072, cy, cz, segs_hub)
    for k in range(5):
        base_a = 2.0 * math.pi * k / 5.0
        for side in (-1.0, 1.0):
            # Each Y-branch goes from hub (r=0.056) to rim (r=0.252) with slight dish
            a0 = base_a + side * 0.08
            a1 = base_a + side * 0.30
            p0 = (sign * 1.014, cy + 0.056 * math.cos(a0), cz + 0.056 * math.sin(a0))
            p1 = (sign * 1.028, cy + 0.252 * math.cos(a1), cz + 0.252 * math.sin(a1))
            mid = ((p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5, (p0[2] + p1[2]) * 0.5)
            dv = Vector(p1) - Vector(p0)
            length = dv.length
            ang = math.atan2(p1[2] - p0[2], p1[1] - p0[1])
            rot = Matrix.Rotation(ang, 4, 'X')
            # Tapered twin-spoke beam
            add_box(bm_spokes, mid[0], mid[1], mid[2], 0.018, length, 0.019, rot)
            if detail == "near":
                # Sculpted inner reinforcement web
                p_web = (sign * 1.008, cy + 0.140 * math.cos((a0 + a1) * 0.5), cz + 0.140 * math.sin((a0 + a1) * 0.5))
                add_box(bm_spokes, p_web[0], p_web[1], p_web[2], 0.014, 0.120, 0.012, rot)
    bm_to_obj(f"wheel_{wname}_forged_spokes_m7", bm_spokes, 7, g, mats, wheel_col, smooth=False)

    # 4. Two-piece ventilated brake rotor (role 11) + anodized hat (role 3)
    bm_disc = bmesh.new()
    xd0, xd1 = min(sign * 0.948, sign * 0.976), max(sign * 0.948, sign * 0.976)
    add_cylinder_ring(bm_disc, xd0, xd1, 0.130, 0.204, cy, cz, segs_disc)
    bm_to_obj(f"wheel_{wname}_brake_disc_m11", bm_disc, 11, g, mats, wheel_col, smooth=True)

    bm_hat = bmesh.new()
    xht0, xht1 = min(sign * 0.944, sign * 0.992), max(sign * 0.944, sign * 0.992)
    add_cylinder_ring(bm_hat, xht0, xht1, 0.050, 0.132, cy, cz, segs_hub)
    bm_to_obj(f"wheel_{wname}_rotor_hat_m3", bm_hat, 3, g, mats, wheel_col, smooth=True)

    # 5. Sculpted 6-piston monoblock brake caliper (groups 5-8, FIXED, role 12!)
    # Placed at rear side of hub (+Y relative to hub), straddling rotor at x in [0.934, 0.994]
    cg = g + 4
    bm_cal = bmesh.new()
    n_arc = 7 if detail == "near" else 4
    ang_min, ang_max = math.radians(-38.0), math.radians(38.0)
    r_in, r_out = 0.146, 0.220
    # Outer caliper body (outboard of rotor) + inner caliper body + bridge over rotor
    xc_in0, xc_in1 = sign * 0.928, sign * 0.946
    xc_out0, xc_out1 = sign * 0.978, sign * 0.998
    xc_br0, xc_br1 = sign * 0.930, sign * 0.996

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

    # Outboard & inboard piston housings
    add_arc_block(bm_cal, xc_out0, xc_out1, r_in, r_out, ang_min, ang_max, n_arc)
    add_arc_block(bm_cal, xc_in0, xc_in1, r_in, r_out, ang_min, ang_max, n_arc)
    # Outer monoblock bridge straddling the rotor top edge
    add_arc_block(bm_cal, xc_br0, xc_br1, 0.207, 0.224, ang_min * 0.92, ang_max * 0.92, n_arc)
    if detail == "near":
        # 3 sculpted piston boss ribs on outboard face
        for deg in (-24.0, 0.0, 24.0):
            a = math.radians(deg)
            add_arc_block(bm_cal, sign * 0.996, sign * 1.003, 0.156, 0.210, a - 0.11, a + 0.11, 2)
    bm_to_obj(f"caliper_{wname}_monoblock_m12", bm_cal, 12, cg, mats, cal_col, smooth=False)

    # Caliper bridge bolts & pad backing hardware (role 6, fixed group 5-8)
    bm_cb = bmesh.new()
    for deg in (-22.0, 0.0, 22.0):
        a = math.radians(deg)
        py = cy + 0.218 * math.cos(a)
        pz = cz + 0.218 * math.sin(a)
        add_box(bm_cb, sign * 0.963, py, pz, 0.072, 0.011, 0.011, Matrix.Rotation(a, 4, 'X'))
    bm_to_obj(f"caliper_{wname}_hardware_m6", bm_cb, 6, cg, mats, cal_col, smooth=False)


def build_interior(mats, int_col, detail="near"):
    """Build LMH endurance cockpit interior strictly inside canopy glass envelope."""
    # Canopy glass: x in [-0.55, 0.55], y in [-1.22, 0.71], z in [0.51, 1.10]
    # Keep all interior geometry well inside x in [-0.42, 0.42], y in [-0.85, 0.48], z in [0.24, 0.96]

    # 1. Carbon monocoque tub & rear bulkhead (role 16)
    bm_tub = bmesh.new()
    add_box(bm_tub, 0.0, -0.18, 0.25, 0.78, 1.24, 0.04)          # floor
    add_box(bm_tub, 0.0, 0.44, 0.58, 0.78, 0.04, 0.64)           # rear bulkhead
    add_box(bm_tub, -0.38, -0.18, 0.42, 0.04, 1.24, 0.34)        # right sill
    add_box(bm_tub, 0.38, -0.18, 0.42, 0.04, 1.24, 0.34)         # left sill
    bm_to_obj("interior_monocoque_tub_m16", bm_tub, 16, 0, mats, int_col, smooth=False)

    # 2. Endurance racing bucket seat on driver's left (+X side, x=+0.15) + right electronics console
    bm_seat = bmesh.new()
    sx = 0.15  # +X = driver's left
    # Seat cushion
    add_box(bm_seat, sx, -0.02, 0.33, 0.34, 0.44, 0.08, Matrix.Rotation(math.radians(-10), 4, 'X'))
    # Recline backrest
    add_box(bm_seat, sx, 0.24, 0.58, 0.34, 0.09, 0.50, Matrix.Rotation(math.radians(-24), 4, 'X'))
    # Side bolsters
    for s in (-1.0, 1.0):
        add_box(bm_seat, sx + s * 0.16, 0.14, 0.52, 0.06, 0.24, 0.38, Matrix.Rotation(math.radians(-20), 4, 'X'))
        add_box(bm_seat, sx + s * 0.16, -0.04, 0.38, 0.06, 0.38, 0.12)
    # Headrest with HANS side wings
    add_box(bm_seat, sx, 0.35, 0.82, 0.24, 0.09, 0.16, Matrix.Rotation(math.radians(-12), 4, 'X'))
    for s in (-1.0, 1.0):
        add_box(bm_seat, sx + s * 0.13, 0.31, 0.82, 0.04, 0.14, 0.15)
    bm_to_obj("interior_bucket_seat_m5", bm_seat, 5, 0, mats, int_col, smooth=False)

    # 3. Carbon dashboard cowling + right-side FIA electronics bay (role 4)
    bm_dash = bmesh.new()
    add_box(bm_dash, 0.0, -0.66, 0.58, 0.74, 0.34, 0.12, Matrix.Rotation(math.radians(12), 4, 'X'))
    add_box(bm_dash, sx, -0.58, 0.67, 0.26, 0.18, 0.09)          # instrument binnacle
    add_box(bm_dash, -0.18, -0.05, 0.42, 0.26, 0.78, 0.22)       # right electronics bay
    # Center switch console
    add_box(bm_dash, -0.06, -0.40, 0.50, 0.10, 0.36, 0.14, Matrix.Rotation(math.radians(18), 4, 'X'))
    bm_to_obj("interior_dashboard_console_m4", bm_dash, 4, 0, mats, int_col, smooth=False)

    # 4. LMH butterfly steering wheel & column (role 3 + role 6 hardware)
    bm_st = bmesh.new()
    add_tube_segment(bm_st, (sx, -0.62, 0.60), (sx, -0.38, 0.63), 0.022, 8)
    # Butterfly wheel core & side grips
    add_box(bm_st, sx, -0.37, 0.63, 0.26, 0.028, 0.12, Matrix.Rotation(math.radians(-10), 4, 'X'))
    for s in (-1.0, 1.0):
        add_box(bm_st, sx + s * 0.125, -0.365, 0.63, 0.032, 0.038, 0.16, Matrix.Rotation(math.radians(-10), 4, 'X'))
    bm_to_obj("interior_steering_wheel_m3", bm_st, 3, 0, mats, int_col, smooth=False)

    if detail == "near":
        # 5. Tubular roll-cage / A-pillar & roof structural hoop (role 7 brushed alloy)
        bm_cage = bmesh.new()
        r_tube = 0.017
        for s in (-1.0, 1.0):
            # A-pillar bar following inside of canopy
            add_tube_segment(bm_cage, (s * 0.36, -0.78, 0.56), (s * 0.34, -0.30, 0.94), r_tube, 8)
            # Roof rail
            add_tube_segment(bm_cage, (s * 0.34, -0.30, 0.94), (s * 0.36, 0.36, 0.93), r_tube, 8)
            # Rear B-pillar hoop leg
            add_tube_segment(bm_cage, (s * 0.36, 0.36, 0.93), (s * 0.36, 0.40, 0.34), r_tube, 8)
        # Front & rear header crossbars
        add_tube_segment(bm_cage, (-0.34, -0.30, 0.94), (0.34, -0.30, 0.94), r_tube, 8)
        add_tube_segment(bm_cage, (-0.36, 0.36, 0.93), (0.36, 0.36, 0.93), r_tube, 8)
        # Diagonal rear brace
        add_tube_segment(bm_cage, (-0.34, 0.38, 0.91), (0.34, 0.39, 0.38), r_tube * 0.85, 8)
        bm_to_obj("interior_rollcage_m7", bm_cage, 7, 0, mats, int_col, smooth=True)


def build_body_refinements(M, mats, ref_col, detail="near"):
    """Add crisp canopy window frame, panel seams, aero strakes, exhaust tips, and FIA rain light.
    NEVER touches or raises any wheel-arch opening."""
    # 1. Clean side-window lower frame / seal (role 4 carbon) to mask sawtooth glass/paint seam
    bm_frame = bmesh.new()
    # Profile points along lower edge of role 2 canopy glass (verified from car8.bin glass bounds)
    side_pts = [
        (-1.12, 0.45, 0.545),
        (-0.85, 0.505, 0.560),
        (-0.55, 0.538, 0.590),
        (-0.20, 0.550, 0.655),
        (0.15,  0.546, 0.720),
        (0.45,  0.538, 0.760),
        (0.66,  0.515, 0.780),
    ]
    r_trim = 0.014
    segs = 8 if detail == "near" else 6
    for s in (-1.0, 1.0):
        for i in range(len(side_pts) - 1):
            y0, x0, z0 = side_pts[i]
            y1, x1, z1 = side_pts[i + 1]
            add_tube_segment(bm_frame, (s * x0, y0, z0), (s * x1, y1, z1), r_trim, segs)
    # Windshield base cowl strip
    add_tube_segment(bm_frame, (-0.43, -1.14, 0.540), (0.43, -1.14, 0.540), 0.015, segs)
    bm_to_obj("body_canopy_window_frame_m4", bm_frame, 4, 0, mats, ref_col, smooth=True)

    # 2. Rear diffuser vertical aero strakes (role 4 carbon, strictly behind rear wheels y in [2.16, 2.37])
    bm_aero = bmesh.new()
    for sx in (-0.64, -0.42, -0.18, 0.18, 0.42, 0.64):
        add_box(bm_aero, sx, 2.27, 0.105, 0.014, 0.20, 0.11)
    # Front splitter vertical endplate winglets (strictly ahead of front wheels y in [-2.52, -2.30])
    for s in (-1.0, 1.0):
        add_box(bm_aero, s * 1.08, -2.41, 0.105, 0.016, 0.20, 0.11)
    # FIA rain light carbon bezel at rear center (x=0, y=2.378, z=0.32)
    add_box(bm_aero, 0.0, 2.374, 0.315, 0.076, 0.022, 0.095)
    bm_to_obj("body_aero_diffuser_endplates_m4", bm_aero, 4, 0, mats, ref_col, smooth=False)

    # 3. Central FIA endurance rear rain light (role 9 LED)
    bm_rain = bmesh.new()
    add_box(bm_rain, 0.0, 2.382, 0.315, 0.052, 0.012, 0.072)
    bm_to_obj("lights_fia_rain_light_m9", bm_rain, 9, 0, mats, ref_col, smooth=False)

    # 4. Twin machined metallic exhaust tips flanking rear plate (role 6 bright metal + role 16 dark bore)
    bm_ex = bmesh.new()
    bm_bore = bmesh.new()
    ex_segs = 20 if detail == "near" else 12
    for s in (-1.0, 1.0):
        ex_x = s * 0.345
        ex_y0, ex_y1 = 2.335, 2.384
        ex_z = 0.455
        # Build cylinder along Y
        ring0_i, ring0_o, ring1_i, ring1_o = [], [], [], []
        for i in range(ex_segs):
            a = 2.0 * math.pi * i / ex_segs
            ca, sa = math.cos(a), math.sin(a)
            ring0_i.append(bm_ex.verts.new((ex_x + 0.044 * ca, ex_y0, ex_z + 0.044 * sa)))
            ring0_o.append(bm_ex.verts.new((ex_x + 0.054 * ca, ex_y0, ex_z + 0.054 * sa)))
            ring1_i.append(bm_ex.verts.new((ex_x + 0.044 * ca, ex_y1, ex_z + 0.044 * sa)))
            ring1_o.append(bm_ex.verts.new((ex_x + 0.054 * ca, ex_y1, ex_z + 0.054 * sa)))
        for i in range(ex_segs):
            j = (i + 1) % ex_segs
            bm_ex.faces.new((ring0_o[i], ring0_o[j], ring1_o[j], ring1_o[i]))
            bm_ex.faces.new((ring0_i[j], ring0_i[i], ring1_i[i], ring1_i[j]))
            bm_ex.faces.new((ring1_i[i], ring1_o[i], ring1_o[j], ring1_i[j]))
        # Dark inner bore disc
        add_box(bm_bore, ex_x, ex_y0 + 0.008, ex_z, 0.082, 0.012, 0.082)
    bm_to_obj("body_exhaust_tips_m6", bm_ex, 6, 0, mats, ref_col, smooth=True)
    bm_to_obj("body_exhaust_bore_m16", bm_bore, 16, 0, mats, ref_col, smooth=False)

    if detail == "near":
        # 5. Subtle recessed panel split lines (door & engine cover shutlines, strictly outside wheel arches)
        bm_seam = bmesh.new()
        for s in (-1.0, 1.0):
            # Vertical door rear shutline along sidepod (y = +0.58, well ahead of rear arch)
            add_tube_segment(bm_seam, (s * 0.94, 0.58, 0.24), (s * 0.88, 0.58, 0.62), 0.0045, 6)
            # Front door / fender shutline (y = -0.82, well behind front arch)
            add_tube_segment(bm_seam, (s * 0.93, -0.82, 0.24), (s * 0.88, -0.82, 0.60), 0.0045, 6)
        bm_to_obj("body_panel_shutlines_m5", bm_seam, 5, 0, mats, ref_col, smooth=True)


def build_scene(src_bin, detail="near"):
    clear_scene()
    M = parse(src_bin)
    mats = make_materials()

    col_body = ensure_collection("Body")
    col_ref = ensure_collection("Body_Refinements")
    col_int = ensure_collection("Interior")
    col_wheels = ensure_collection("Wheels")
    col_cals = ensure_collection("Calipers")

    v = M["v"]
    I = M["idx"].astype(int)
    g0 = v["group"][I[:, 0]]
    r0 = v["role"][I[:, 0]]

    # Import body parts split cleanly by role (preserving exact wheel-arch line!)
    for r in sorted(np.unique(r0[g0 == 0])):
        r = int(r)
        mask = (g0 == 0) & (r0 == r)
        name = BODY_ROLE_NAMES.get(r, f"body_part_m{r}")
        import_subset_from_bin(M, mask, f"{name}_m{r}", r, 0, mats, col_body)

    # Import tire tread (role 10) and tire sidewall (role 5) intact for all 4 wheels
    for g in range(1, 5):
        wname = WHEEL_NAMES[g]
        for r, label in ((10, "tire_tread"), (5, "tire_sidewall")):
            mask = (g0 == g) & (r0 == r)
            import_subset_from_bin(M, mask, f"wheel_{wname}_{label}_m{r}", r, g, mats, col_wheels)

    # Build upgraded forged wheels, two-piece brake rotors, and sculpted 6-piston orange calipers
    for g in range(1, 5):
        build_wheel_and_caliper(g, M["ax"], mats, col_wheels, col_cals, detail=detail)

    # Build cockpit interior and body appearance refinements
    build_interior(mats, col_int, detail=detail)
    build_body_refinements(M, mats, col_ref, detail=detail)

    return M


def export_game_bin(src_M, out_path, is_far=False):
    """Export current Blender scene to game .bin format.
    Preserves m28 license plate vertices/normals byte-exact from src_M."""
    deps = bpy.context.evaluated_depsgraph_get()

    out_verts = []
    out_idx = []
    vmap = {}

    # 1. Keep m28 license plate byte-exact from source mesh (since plate normals encode UVs!)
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

    # 2. Export all other Blender mesh objects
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

            # Check quantized triangle area (must not be degenerate after int16 quantization!)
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


def main():
    (MODEL_DIR / "bin").mkdir(parents=True, exist_ok=True)
    (MODEL_DIR / "data").mkdir(parents=True, exist_ok=True)

    # 1. Build NEAR model, save .blend, .glb, and bin/car8.bin
    near_src = build_scene(FIXED_DIR / "car8.bin", detail="near")
    blend_path = MODEL_DIR / "pulse_lm_near.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path), compress=True)

    glb_path = MODEL_DIR / "pulse_lm_near.glb"
    bpy.ops.export_scene.gltf(
        filepath=str(glb_path),
        export_format="GLB",
        export_materials="EXPORT",
        export_normals=True,
        export_apply=True,
    )
    near_info = export_game_bin(near_src, MODEL_DIR / "bin" / "car8.bin", is_far=False)

    # 2. Build FAR model and export bin/far8.bin (must stay <=65,535 uint16)
    far_src = build_scene(FIXED_DIR / "far8.bin", detail="far")
    far_info = export_game_bin(far_src, MODEL_DIR / "bin" / "far8.bin", is_far=True)

    summary = dict(
        model="PULSE LM",
        sourceCommit="838c86229172f190d3126ad916d078ece1d4f618",
        blendFile=blend_path.name,
        glbFile=glb_path.name,
        near=near_info,
        far=far_info,
    )
    (MODEL_DIR / "data" / "parts.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    print(f"NEAR: verts={near_info['vertices']} tris={near_info['triangles']} idx={near_info['indexType']}")
    print(f"FAR:  verts={far_info['vertices']} tris={far_info['triangles']} idx={far_info['indexType']}")
    print(f"Wrote {blend_path.name} ({blend_path.stat().st_size} B) and {glb_path.name} ({glb_path.stat().st_size} B)")


if __name__ == "__main__":
    main()
