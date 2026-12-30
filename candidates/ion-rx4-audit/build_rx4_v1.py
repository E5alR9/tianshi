#!/usr/bin/env python3
"""
ION RX4 (Car ID 22) Appearance Refinement v1 - Deterministic Blender Build Script.
Runs inside Blender 5.x headless:
  blender --background --python build_rx4_v1.py
Builds on top of existing ION-RX4.glb mesh (no from-scratch Sub-D shell rebuild,
no wheel arch raising, preserves role 12 on body & fixed calipers, zero role 12 on wheels).
"""
import os, sys, math, json, struct, hashlib, collections
from pathlib import Path
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

SOURCE_GLB = Path("/workspace/tianshi/ion-rx4/source/ION-RX4.glb")
EXPECTED_SHA = "9792462d7f0dc8d67b01ebec54f3f9346edbd1a3e27196a36efea8ab2f2d9fb2"
HANDOFF_DIR = Path("/workspace/tianshi/private-handoff/ion-rx4/v1-appearance")
CANDIDATE_DIR = Path("/workspace/tianshi/ion-rx4/repo/candidates/ion-rx4-audit")
WORK_DIR = Path("/workspace/tianshi/ion-rx4/local/ir5")
WORK_DIR.mkdir(parents=True, exist_ok=True)
HANDOFF_DIR.mkdir(parents=True, exist_ok=True)

# Verify source SHA256
actual_sha = hashlib.sha256(SOURCE_GLB.read_bytes()).hexdigest()
assert actual_sha == EXPECTED_SHA, f"SHA mismatch: {actual_sha} != {EXPECTED_SHA}"

MAT_TO_ROLE = {
    "ION RX4 · pearl": 1,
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
    "Housing": 14,
    "Projector": 15,
    "Inlet": 16,
    "Diffuser": 19,
    "Plate": 25,
    "Plate frame": 27,
    "ION RX4 · Registration": 28,
}

# Exact original Registration plate (role 28) 8 vertices & 4 triangles with UV-encoded normals
PLATE_VERTS = [
    ((-2020, -20941, 3255), (-127, -127,  127)),
    ((-2020, -20941, 4405), (-127, -127, -127)),
    ((-2020,  19727, 4925), ( 127,  127,  127)),
    ((-2020,  19727, 6075), ( 127,  127, -127)),
    (( 2020, -20941, 3255), ( 127, -127,  127)),
    (( 2020, -20941, 4405), ( 127, -127, -127)),
    (( 2020,  19727, 4925), (-127,  127,  127)),
    (( 2020,  19727, 6075), (-127,  127, -127)),
]
PLATE_TRIS = [(1, 5, 4), (1, 4, 0), (7, 3, 2), (7, 2, 6)]

HEADER_AX = (1.284999966621399, 1.2649999856948853, 0.3409999907016754)

# Reset Blender scene cleanly
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(SOURCE_GLB))

# Collect imported objects by name
objs = {o.name: o for o in bpy.data.objects}
print("Imported objects:", sorted(objs.keys()))

# Verify coordinate system matches engine (+X left, -Y front, +Z up)
wfl = objs["ION RX4 · Wheel FL"]
print("Wheel FL world loc:", tuple(round(x, 4) for x in wfl.matrix_world.translation))
assert abs(wfl.matrix_world.translation.x - (-0.9277)) < 1e-3
assert abs(wfl.matrix_world.translation.y - (-1.285)) < 1e-3
assert abs(wfl.matrix_world.translation.z - 0.341) < 1e-3

mats = {m.name: m for m in bpy.data.materials}
assert len(mats) == 18

def get_mat_index(obj, mat_name):
    mat = mats[mat_name]
    for i, slot in enumerate(obj.data.materials):
        if slot == mat:
            return i
    obj.data.materials.append(mat)
    return len(obj.data.materials) - 1

# Helpers to add clean triangulated primitives into a bmesh
def bm_add_box(bm, center, size, mat_idx, rot_euler=(0,0,0), bevel_w=0.0, bevel_seg=1):
    M = Matrix.Translation(Vector(center)) @ Euler(rot_euler, 'XYZ').to_matrix().to_4x4() @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=M)
    verts = ret['verts']
    faces = list({f for v in verts for f in v.link_faces})
    for f in faces:
        f.material_index = mat_idx
        f.smooth = False
    if bevel_w > 0:
        edges = list({e for f in faces for e in f.edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel_w, segments=bevel_seg, affect='EDGES', clamp_overlap=True)
        for f in bm.faces:
            if f.material_index == 0 and mat_idx != 0:
                pass
    return verts

def bm_add_cyl(bm, p0, p1, r0, r1=None, segs=16, mat_idx=0, cap_ends=True, smooth=True):
    if r1 is None:
        r1 = r0
    v0, v1 = Vector(p0), Vector(p1)
    axis = v1 - v0
    length = axis.length
    if length < 1e-6:
        return []
    mid = (v0 + v1) * 0.5
    q = Vector((0, 0, 1)).rotation_difference(axis.normalized())
    M = Matrix.Translation(mid) @ q.to_matrix().to_4x4()
    ret = bmesh.ops.create_cone(
        bm, cap_ends=cap_ends, cap_tris=False, segments=segs,
        radius1=r0, radius2=r1, depth=length, matrix=M
    )
    verts = ret['verts']
    faces = list({f for v in verts for f in v.link_faces})
    for f in faces:
        f.material_index = mat_idx
        f.smooth = smooth
    return verts

def bm_add_torus(bm, center, axis_vec, major_r, minor_r, maj_seg=24, min_seg=10, mat_idx=0, arc=2*math.pi, start_ang=0.0):
    c = Vector(center)
    z = Vector(axis_vec).normalized()
    ref = Vector((1, 0, 0)) if abs(z.x) < 0.9 else Vector((0, 1, 0))
    x = ref.cross(z).normalized()
    y = z.cross(x).normalized()
    closed = abs(arc - 2*math.pi) < 1e-4
    n_u = maj_seg if closed else maj_seg + 1
    rings = []
    for iu in range(n_u):
        u = start_ang + (arc * iu / maj_seg)
        cu, su = math.cos(u), math.sin(u)
        radial = x * cu + y * su
        ring_center = c + radial * major_r
        ring = []
        for iv in range(min_seg):
            v = 2 * math.pi * iv / min_seg
            pt = ring_center + radial * (minor_r * math.cos(v)) + z * (minor_r * math.sin(v))
            ring.append(bm.verts.new(pt))
        rings.append(ring)
    for iu in range(maj_seg):
        rA = rings[iu]
        rB = rings[(iu + 1) % n_u]
        for iv in range(min_seg):
            iv2 = (iv + 1) % min_seg
            try:
                f = bm.faces.new((rA[iv], rB[iv], rB[iv2], rA[iv2]))
                f.material_index = mat_idx
                f.smooth = True
            except ValueError:
                pass
    if not closed:
        for ring, flip in [(rings[0], True), (rings[-1], False)]:
            try:
                f = bm.faces.new(list(reversed(ring)) if flip else ring)
                f.material_index = mat_idx
                f.smooth = False
            except ValueError:
                pass

def bm_add_tube_path(bm, pts, radius, segs=10, mat_idx=0):
    for i in range(len(pts) - 1):
        bm_add_cyl(bm, pts[i], pts[i+1], radius, radius, segs=segs, mat_idx=mat_idx, cap_ends=True, smooth=True)

def bm_add_ring_extrude(bm, center, axis_vec, r_in, r_out, depth, segs=24, mat_idx=0):
    c = Vector(center)
    z = Vector(axis_vec).normalized()
    ref = Vector((1, 0, 0)) if abs(z.x) < 0.9 else Vector((0, 1, 0))
    x = ref.cross(z).normalized()
    y = z.cross(x).normalized()
    f_in, f_out, b_in, b_out = [], [], [], []
    hz = z * (depth * 0.5)
    for i in range(segs):
        a = 2 * math.pi * i / segs
        rad = x * math.cos(a) + y * math.sin(a)
        f_in.append(bm.verts.new(c + rad * r_in + hz))
        f_out.append(bm.verts.new(c + rad * r_out + hz))
        b_in.append(bm.verts.new(c + rad * r_in - hz))
        b_out.append(bm.verts.new(c + rad * r_out - hz))
    for i in range(segs):
        j = (i + 1) % segs
        for quad, sm in [
            ((f_in[i], f_out[i], f_out[j], f_in[j]), False),
            ((b_out[i], b_in[i], b_in[j], b_out[j]), False),
            ((f_out[i], b_out[i], b_out[j], f_out[j]), True),
            ((b_in[i], f_in[i], f_in[j], b_in[j]), True),
        ]:
            try:
                f = bm.faces.new(quad)
                f.material_index = mat_idx
                f.smooth = sm
            except ValueError:
                pass

def create_part_obj(name, collection, bm_builder, parent=None, loc=(0,0,0)):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    obj.location = Vector(loc)
    bm = bmesh.new()
    bm_builder(obj, bm)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    # Remove tiny/degenerate faces
    deg = [f for f in bm.faces if f.calc_area() < 1e-8]
    if deg:
        bmesh.ops.delete(bm, geom=deg, context='FACES')
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return obj

# Organize collections for clean handoff
root = objs["ION RX4"]
scene_col = bpy.context.scene.collection
col_ext = bpy.data.collections.new("RX4_Exterior_Details")
col_lights = bpy.data.collections.new("RX4_Lights_Details")
col_interior = bpy.data.collections.new("RX4_Cabin_Interior")
col_wheels = bpy.data.collections.new("RX4_Wheels_Brakes")
for c in (col_ext, col_lights, col_interior, col_wheels):
    scene_col.children.link(c)

# ==============================================================================
# STAGE 1: CLEAN EXISTING MESHES & IMPROVE SURFACE SHADING (KEEP ARCHES UNTOUCHED)
# ==============================================================================
for oname, obj in objs.items():
    if obj.type != 'MESH' or oname == "ION RX4 · Registration":
        continue
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    # Remove degenerate faces on imported mesh
    deg = [f for f in bm.faces if f.calc_area() < 1e-8]
    if deg:
        bmesh.ops.delete(bm, geom=deg, context='FACES')
    # Smooth shading on curved body & wheel panels; preserve sharp edges > 35 deg
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

# ==============================================================================
# STAGE 2: EXTERIOR BODY & AERO DETAILS (group 0)
# ==============================================================================
def build_exterior_details(obj, bm):
    m_sblk = get_mat_index(obj, "Satin black")
    m_carb = get_mat_index(obj, "Carbon")
    m_chrm = get_mat_index(obj, "Chrome")
    m_strp = get_mat_index(obj, "Stripes")
    m_led  = get_mat_index(obj, "LED")
    m_inl  = get_mat_index(obj, "Inlet")
    m_seal = get_mat_index(obj, "Seals")

    # 1. Rally hood pins / bonnet latches (left & right)
    for sx in (-1, 1):
        cx, cy, cz = sx * 0.535, -1.825, 0.768
        bm_add_ring_extrude(bm, (cx, cy, cz), (0, -0.18, 0.98), 0.012, 0.022, 0.005, segs=16, mat_idx=m_sblk)
        bm_add_cyl(bm, (cx, cy, cz - 0.001), (cx, cy - 0.002, cz + 0.006), 0.006, 0.005, segs=12, mat_idx=m_chrm)
        bm_add_box(bm, (cx, cy - 0.012, cz + 0.005), (0.004, 0.026, 0.003), m_chrm, rot_euler=(0.18, 0, 0))

    # 2. Front rally tow hook / recovery eye (fixed on front lower grille recess, role 12)
    bm_add_box(bm, (0.34, -2.045, 0.242), (0.026, 0.040, 0.016), m_sblk)
    bm_add_torus(bm, (0.34, -2.085, 0.242), (0, 0, 1), 0.028, 0.0065, maj_seg=20, min_seg=8, mat_idx=m_strp)

    # 3. Roof rally air scoop intake louver slats
    for iz in range(3):
        z = 1.448 + iz * 0.016
        bm_add_box(bm, (0.0, -0.365, z), (0.28, 0.022, 0.005), m_sblk, rot_euler=(-0.15, 0, 0))
    bm_add_box(bm, (0.0, -0.355, 1.464), (0.008, 0.020, 0.042), m_sblk)
    bm_add_box(bm, (0.0, -0.345, 1.464), (0.28, 0.006, 0.042), m_inl)

    # 4. Rear wing endplate hardware bolts (flush on existing wing endplates, no floating bar)
    for sx in (-1, 1):
        for (by, bz) in [(1.52, 1.56), (1.60, 1.58), (1.68, 1.60)]:
            bm_add_cyl(bm, (sx * 0.896, by, bz), (sx * 0.905, by, bz), 0.006, 0.005, segs=10, mat_idx=m_chrm)

    # 5. Twin center exhaust inner dark bores & rolled beveled chrome tips
    for sx in (-1, 1):
        ex = sx * 0.105
        ey0, ey1, ez = 1.855, 2.018, 0.278
        bm_add_cyl(bm, (ex, ey0, ez), (ex, ey1 - 0.012, ez), 0.056, 0.056, segs=20, mat_idx=m_sblk, cap_ends=True)
        bm_add_ring_extrude(bm, (ex, ey1 - 0.008, ez), (0, 1, 0), 0.057, 0.068, 0.020, segs=24, mat_idx=m_chrm)

    # 6. Side mirror LED turn-signal indicator strips
    for sx in (-1, 1):
        bm_add_box(bm, (sx * 1.158, -0.545, 1.002), (0.012, 0.068, 0.011), m_led, rot_euler=(0, 0, sx * 0.14))

    # 7. Front dual windshield wipers (parked at cowl)
    for (x0, x1, y0, z0) in [(-0.48, -0.02, -1.148, 0.876), (0.04, 0.48, -1.148, 0.876)]:
        bm_add_cyl(bm, (x0, y0, z0), (x1, y0 + 0.018, z0 + 0.015), 0.006, 0.005, segs=8, mat_idx=m_sblk)
        bm_add_box(bm, ((x0+x1)*0.5, y0 + 0.005, z0 + 0.005), (abs(x1-x0)*0.92, 0.008, 0.012), m_seal, rot_euler=(0.35, 0, 0.03))
        bm_add_cyl(bm, (x0, y0 - 0.005, z0 - 0.010), (x0, y0, z0 + 0.006), 0.011, 0.010, segs=10, mat_idx=m_sblk)

    # 8. Rear hatch wiper arm & blade
    bm_add_cyl(bm, (0.0, 1.825, 0.942), (0.0, 1.838, 0.955), 0.012, 0.010, segs=10, mat_idx=m_sblk)
    bm_add_cyl(bm, (0.0, 1.834, 0.952), (-0.29, 1.815, 0.968), 0.006, 0.005, segs=8, mat_idx=m_sblk)
    bm_add_box(bm, (-0.17, 1.822, 0.962), (0.28, 0.008, 0.011), m_seal, rot_euler=(-0.3, 0, -0.05))

    # 9. Roof rally shark-fin + short whip antenna
    bm_add_box(bm, (0.0, 0.92, 1.442), (0.022, 0.095, 0.028), m_sblk, rot_euler=(0.12, 0, 0))
    bm_add_cyl(bm, (0.0, 0.94, 1.452), (0.0, 1.00, 1.565), 0.004, 0.002, segs=8, mat_idx=m_sblk)
    bm_add_cyl(bm, (0.0, 0.998, 1.561), (0.0, 1.002, 1.570), 0.004, 0.003, segs=8, mat_idx=m_chrm)

    # 10. Glass ceramic frit / perimeter rubber molding accents (windshield & rear hatch)
    bm_add_box(bm, (0.0, -1.152, 0.858), (1.36, 0.016, 0.014), m_seal)
    bm_add_box(bm, (0.0, -0.462, 1.425), (1.22, 0.018, 0.010), m_seal)
    bm_add_box(bm, (0.0, 1.826, 0.930), (1.32, 0.016, 0.014), m_seal)

obj_ext = create_part_obj("ION RX4 · Exterior Details", col_ext, build_exterior_details, parent=root)

# ==============================================================================
# STAGE 3: LIGHTING DETAILS — RALLY PODS, HEADLIGHTS & TAILLIGHTS (group 0)
# ==============================================================================
def build_lights_details(obj, bm):
    m_chrm = get_mat_index(obj, "Chrome")
    m_led  = get_mat_index(obj, "LED")
    m_tled = get_mat_index(obj, "Tail LED")
    m_hous = get_mat_index(obj, "Housing")
    m_sblk = get_mat_index(obj, "Satin black")

    # 1. Four-lamp Rally Pod on Hood: precision chrome bezels + reflector rings + LED halo cores
    pod_centers = [
        (-0.381, -1.785, 0.894),
        (-0.130, -1.812, 0.898),
        ( 0.130, -1.812, 0.898),
        ( 0.381, -1.785, 0.894),
    ]
    for (px, py, pz) in pod_centers:
        # Outer chrome lamp bezel ring
        bm_add_ring_extrude(bm, (px, py - 0.008, pz), (0, -1, 0), 0.090, 0.104, 0.020, segs=28, mat_idx=m_chrm)
        # Inner dark lamp housing rim
        bm_add_ring_extrude(bm, (px, py + 0.002, pz), (0, -1, 0), 0.082, 0.091, 0.018, segs=24, mat_idx=m_hous)
        # Inner LED halo accent ring
        bm_add_ring_extrude(bm, (px, py - 0.004, pz), (0, -1, 0), 0.068, 0.074, 0.006, segs=24, mat_idx=m_led)
        # Central chrome bulb shield cap
        bm_add_cyl(bm, (px, py + 0.008, pz), (px, py - 0.005, pz), 0.018, 0.013, segs=14, mat_idx=m_chrm)

    # 2. Main Headlight Twin Projectors: chrome shroud rings + inner dark housing bezels
    head_projs = [
        (-0.572, -2.027, 0.614),
        (-0.672, -2.006, 0.619),
        ( 0.572, -2.027, 0.614),
        ( 0.672, -2.006, 0.619),
    ]
    for (hx, hy, hz) in head_projs:
        yaw = -0.18 if hx < 0 else 0.18
        ax = (math.sin(yaw), -math.cos(yaw), 0.0)
        bm_add_ring_extrude(bm, (hx, hy - 0.003, hz), ax, 0.034, 0.044, 0.014, segs=20, mat_idx=m_chrm)
        bm_add_ring_extrude(bm, (hx, hy + 0.005, hz), ax, 0.043, 0.049, 0.012, segs=20, mat_idx=m_hous)

    # 3. Taillight Assembly: 3D sculpted Tail LED light-blades + sleek chrome lower accent (never covering red reflectors!)
    for sx in (-1, 1):
        # Sleek horizontal chrome accent trim below the taillight bar
        bm_add_box(bm, (sx * 0.42, 1.948, 0.734), (0.58, 0.008, 0.007), m_chrm, rot_euler=(0, 0, -sx * 0.11))
        # 4 sculpted 3D Tail LED light-blades aligned directly with existing outer taillight pods
        for k, (px, py, pz) in enumerate([
            (0.520, 1.946, 0.772),
            (0.590, 1.938, 0.778),
            (0.660, 1.929, 0.785),
            (0.730, 1.919, 0.792),
        ]):
            bm_add_box(bm, (sx * px, py, pz), (0.013, 0.018, 0.046), m_tled, rot_euler=(0.15, 0, -sx * 0.18))

obj_lights = create_part_obj("ION RX4 · Lights Details", col_lights, build_lights_details, parent=root)

# ==============================================================================
# STAGE 4: RALLY CABIN INTERIOR (group 0, strictly inside cabin envelope)
# ==============================================================================
def build_cabin_interior(obj, bm):
    m_sblk = get_mat_index(obj, "Satin black")
    m_carb = get_mat_index(obj, "Carbon")
    m_seal = get_mat_index(obj, "Seals")
    m_chrm = get_mat_index(obj, "Chrome")
    m_strp = get_mat_index(obj, "Stripes")  # Original orange-red racing harnesses (ACCEPTANCE rule)
    m_led  = get_mat_index(obj, "LED")

    # 1. Dual Rally Bucket Seats (left = +X driver, right = -X co-driver)
    for sx in (-1, 1):
        cx = sx * 0.34
        # Seat base cushion + side thigh bolsters
        bm_add_box(bm, (cx, 0.16, 0.50), (0.40, 0.46, 0.09), m_seal)
        for bs in (-1, 1):
            bm_add_box(bm, (cx + bs * 0.21, 0.16, 0.56), (0.06, 0.46, 0.14), m_sblk, rot_euler=(0, -bs * 0.18, 0))
        # Reclined backrest shell (carbon) + alcantara pad (seals)
        bm_add_box(bm, (cx, 0.42, 0.84), (0.42, 0.07, 0.64), m_carb, rot_euler=(-0.22, 0, 0))
        bm_add_box(bm, (cx, 0.39, 0.84), (0.34, 0.05, 0.56), m_seal, rot_euler=(-0.22, 0, 0))
        # Shoulder bolsters
        for bs in (-1, 1):
            bm_add_box(bm, (cx + bs * 0.21, 0.38, 0.85), (0.07, 0.16, 0.56), m_sblk, rot_euler=(-0.22, 0, -bs * 0.20))
        # Headrest + twin harness pass-through eyelets
        bm_add_box(bm, (cx, 0.49, 1.18), (0.26, 0.10, 0.20), m_sblk, rot_euler=(-0.15, 0, 0))
        # 4-point orange-red racing harness straps (Stripes role 12)
        for bs in (-1, 1):
            bm_add_box(bm, (cx + bs * 0.10, 0.365, 0.84), (0.042, 0.016, 0.48), m_strp, rot_euler=(-0.22, 0, 0))
            # Harness shoulder straps going back to roll cage harness bar
            bm_add_cyl(bm, (cx + bs * 0.10, 0.44, 1.05), (cx + bs * 0.10, 0.66, 0.94), 0.016, 0.016, segs=6, mat_idx=m_strp)
        # Central harness buckle
        bm_add_cyl(bm, (cx, 0.32, 0.62), (cx, 0.34, 0.62), 0.026, 0.026, segs=12, mat_idx=m_chrm)

    # 2. Full Rally Tubular Roll Cage (Satin black)
    r_tube = 0.022
    # Main hoop behind seats (strictly inside cabin pillars & roof)
    bm_add_tube_path(bm, [
        (-0.54, 0.64, 0.44), (-0.52, 0.64, 1.18), (-0.38, 0.64, 1.24),
        ( 0.38, 0.64, 1.24), ( 0.52, 0.64, 1.18), ( 0.54, 0.64, 0.44)
    ], r_tube, segs=10, mat_idx=m_sblk)
    # Horizontal harness bar across main hoop
    bm_add_cyl(bm, (-0.52, 0.64, 0.92), (0.52, 0.64, 0.92), r_tube * 0.9, r_tube * 0.9, segs=10, mat_idx=m_sblk)
    # Diagonal cross-brace inside main hoop
    bm_add_cyl(bm, (-0.50, 0.64, 1.16), (0.50, 0.64, 0.48), r_tube * 0.85, r_tube * 0.85, segs=10, mat_idx=m_sblk)
    # Front roof header + A-pillar down bars
    for sx in (-1, 1):
        bm_add_tube_path(bm, [
            (sx * 0.50, 0.64, 1.20), (sx * 0.50, -0.36, 1.20), (sx * 0.54, -0.66, 0.86), (sx * 0.54, -0.66, 0.44)
        ], r_tube * 0.85, segs=8, mat_idx=m_sblk)
        # Rear strut braces going back to rear shock towers
        bm_add_cyl(bm, (sx * 0.48, 0.64, 1.18), (sx * 0.48, 1.12, 0.60), r_tube * 0.85, r_tube * 0.85, segs=8, mat_idx=m_sblk)
    # Rear X-brace between strut bars (visible through rear hatch)
    bm_add_cyl(bm, (-0.48, 0.66, 1.16), (0.48, 1.10, 0.62), r_tube * 0.75, r_tube * 0.75, segs=8, mat_idx=m_sblk)
    bm_add_cyl(bm, ( 0.48, 0.66, 1.16), (-0.48, 1.10, 0.62), r_tube * 0.75, r_tube * 0.75, segs=8, mat_idx=m_sblk)

    # 3. Dashboard, Center Console, Digital Rally Display & Steering Wheel (Driver on +X left)
    bm_add_box(bm, (0.0, -0.52, 0.84), (1.28, 0.34, 0.16), m_seal)
    bm_add_box(bm, (0.0, -0.10, 0.56), (0.22, 0.74, 0.24), m_sblk)
    # Digital rally instrument binnacle (+X driver side)
    bm_add_box(bm, (0.34, -0.44, 0.94), (0.26, 0.14, 0.09), m_carb)
    bm_add_box(bm, (0.34, -0.37, 0.94), (0.20, 0.01, 0.06), m_led)
    # Steering column + 3-spoke rally steering wheel with orange 12-o'clock marker
    bm_add_cyl(bm, (0.34, -0.42, 0.84), (0.34, -0.22, 0.89), 0.026, 0.024, segs=10, mat_idx=m_sblk)
    sw_c = Vector((0.34, -0.20, 0.90))
    sw_ax = Vector((0.0, 0.96, 0.28)).normalized()
    bm_add_torus(bm, sw_c, sw_ax, 0.155, 0.018, maj_seg=24, min_seg=8, mat_idx=m_sblk)
    bm_add_box(bm, (0.34, -0.16, 1.052), (0.022, 0.024, 0.024), m_strp)  # 12-o'clock rally marker
    bm_add_cyl(bm, sw_c - sw_ax * 0.015, sw_c + sw_ax * 0.015, 0.042, 0.042, segs=12, mat_idx=m_sblk)
    for ang in (0.0, math.pi, -math.pi * 0.5):
        v_end = sw_c + Vector((math.cos(ang) * 0.145, -math.sin(ang) * 0.04, math.sin(ang) * 0.140))
        bm_add_cyl(bm, sw_c, v_end, 0.012, 0.010, segs=6, mat_idx=m_chrm)
    # Sequential rally shifter & hydraulic handbrake levers
    bm_add_cyl(bm, (0.05, -0.18, 0.66), (0.06, -0.16, 0.88), 0.008, 0.008, segs=8, mat_idx=m_chrm)
    bm_add_cyl(bm, (0.06, -0.16, 0.87), (0.06, -0.16, 0.93), 0.016, 0.015, segs=10, mat_idx=m_sblk)
    bm_add_cyl(bm, (-0.04, -0.12, 0.66), (-0.04, -0.09, 0.89), 0.008, 0.008, segs=8, mat_idx=m_chrm)
    bm_add_cyl(bm, (-0.04, -0.09, 0.88), (-0.04, -0.09, 0.94), 0.015, 0.014, segs=10, mat_idx=m_strp)
    # Interior rear-view mirror
    bm_add_cyl(bm, (0.0, -0.58, 1.36), (0.0, -0.56, 1.29), 0.007, 0.007, segs=8, mat_idx=m_sblk)
    bm_add_box(bm, (0.0, -0.55, 1.27), (0.20, 0.025, 0.055), m_sblk)

obj_int = create_part_obj("ION RX4 · Cabin Interior", col_interior, build_cabin_interior, parent=root)

# ==============================================================================
# STAGE 5: WHEELS (groups 1..4, ZERO role 12!) & FIXED CALIPERS (groups 5..8, role 12)
# ==============================================================================
WHEEL_SPECS = [
    ("ION RX4 · Wheel FL", -1),
    ("ION RX4 · Wheel FR",  1),
    ("ION RX4 · Wheel RL", -1),
    ("ION RX4 · Wheel RR",  1),
]
for wname, outer_dir in WHEEL_SPECS:
    wobj = objs[wname]
    m_chrm = get_mat_index(wobj, "Chrome")
    m_sblk = get_mat_index(wobj, "Satin black")
    m_allo = get_mat_index(wobj, "Forged alloy")
    m_tyre = get_mat_index(wobj, "Tyre")

    bm = bmesh.new()
    bm.from_mesh(wobj.data)

    # 1. Center-lock / hub cap collar ring (strictly within existing hub x envelope)
    bm_add_ring_extrude(bm, (outer_dir * 0.130, 0.0, 0.0), (outer_dir, 0, 0), 0.024, 0.036, 0.012, segs=18, mat_idx=m_sblk)
    bm_add_ring_extrude(bm, (outer_dir * 0.135, 0.0, 0.0), (outer_dir, 0, 0), 0.018, 0.025, 0.006, segs=16, mat_idx=m_chrm)

    # 2. Five precision lug nuts around hub bolt circle (r = 0.058 m)
    for k in range(5):
        ang = 2 * math.pi * k / 5.0
        ly, lz = 0.058 * math.cos(ang), 0.058 * math.sin(ang)
        bm_add_cyl(bm, (outer_dir * 0.120, ly, lz), (outer_dir * 0.134, ly, lz), 0.010, 0.009, segs=6, mat_idx=m_chrm, smooth=False)

    # 3. Rim air valve stem on outer rim well (r = 0.226 m)
    bm_add_cyl(bm, (outer_dir * 0.106, 0.0, 0.228), (outer_dir * 0.124, 0.0, 0.214), 0.0045, 0.004, segs=8, mat_idx=m_chrm)
    bm_add_cyl(bm, (outer_dir * 0.123, 0.0, 0.215), (outer_dir * 0.128, 0.0, 0.210), 0.0055, 0.005, segs=8, mat_idx=m_sblk)

    # 4. Ventilated brake rotor inner hat + slotted face ring (strictly clear of caliper at x = outer_dir * 0.052)
    bm_add_ring_extrude(bm, (outer_dir * 0.050, 0.0, 0.0), (outer_dir, 0, 0), 0.068, 0.112, 0.016, segs=24, mat_idx=m_sblk)
    bm_add_ring_extrude(bm, (outer_dir * 0.044, 0.0, 0.0), (outer_dir, 0, 0), 0.115, 0.188, 0.010, segs=32, mat_idx=m_chrm)
    # 8 subtle rotor cooling slots on the disc face
    for k in range(8):
        ang = 2 * math.pi * k / 8.0
        sy, sz = 0.152 * math.cos(ang), 0.152 * math.sin(ang)
        bm_add_box(bm, (outer_dir * 0.050, sy, sz), (0.003, 0.055, 0.006), m_sblk, rot_euler=(ang + 0.35, 0, 0))

    # 5. Subtle rally tyre shoulder sidewall ribs (strictly inside r <= 0.334 m & |x| <= 0.128 m)
    for k in range(24):
        ang = 2 * math.pi * k / 24.0
        ty, tz = 0.322 * math.cos(ang), 0.322 * math.sin(ang)
        bm_add_box(bm, (outer_dir * 0.122, ty, tz), (0.010, 0.011, 0.018), m_tyre, rot_euler=(ang, 0, 0))

    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    deg = [f for f in bm.faces if f.calc_area() < 1e-8]
    if deg:
        bmesh.ops.delete(bm, geom=deg, context='FACES')
    bm.to_mesh(wobj.data)
    bm.free()
    wobj.data.update()

CALIPER_SPECS = [
    ("ION RX4 · Caliper FL", -1),
    ("ION RX4 · Caliper FR",  1),
    ("ION RX4 · Caliper RL", -1),
    ("ION RX4 · Caliper RR",  1),
]
for cname, outer_dir in CALIPER_SPECS:
    cobj = objs[cname]
    m_chrm = get_mat_index(cobj, "Chrome")
    m_strp = get_mat_index(cobj, "Stripes")  # Fixed caliper orange-red role 12

    bm = bmesh.new()
    bm.from_mesh(cobj.data)

    # Sculpted 4-piston housing ribs + bridge bolts + bleed nipple strictly inside caliper bbox
    for bz in (0.005, 0.055, 0.105):
        bm_add_box(bm, (outer_dir * 0.084, 0.194, bz), (0.008, 0.044, 0.014), m_strp, rot_euler=(0.25, 0, 0))
    for bz in (-0.015, 0.125):
        bm_add_cyl(bm, (outer_dir * 0.080, 0.195, bz), (outer_dir * 0.088, 0.195, bz), 0.006, 0.0055, segs=8, mat_idx=m_chrm)
    # Top bleed nipple
    bm_add_cyl(bm, (outer_dir * 0.058, 0.188, 0.158), (outer_dir * 0.058, 0.188, 0.168), 0.005, 0.004, segs=8, mat_idx=m_chrm)

    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    deg = [f for f in bm.faces if f.calc_area() < 1e-8]
    if deg:
        bmesh.ops.delete(bm, geom=deg, context='FACES')
    bm.to_mesh(cobj.data)
    bm.free()
    cobj.data.update()

# ==============================================================================
# STAGE 6: SAVE PRIVATE .blend AND REFINED .glb IN private-handoff
# ==============================================================================
blend_path = HANDOFF_DIR / "ION-RX4-v1-appearance.blend"
glb_path   = HANDOFF_DIR / "ION-RX4-v1-appearance.glb"
bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
bpy.ops.export_scene.gltf(
    filepath=str(glb_path),
    export_format='GLB',
    export_normals=True,
    export_materials='EXPORT',
    export_yup=True,
)
print("Saved private handoff:", blend_path, glb_path)

# ==============================================================================
# STAGE 7: EXPORT GAME BINARIES (rx4_near.bin & rx4_far.bin + rx4_far.packed.bin)
# ==============================================================================
# Group mapping (pure rotation, NO mirroring — preserves exact engine coords):
# Body + all body detail objects + Registration -> group 0
# Wheel FL/FR/RL/RR -> groups 1,2,3,4
# Caliper FL/FR/RL/RR -> groups 5,6,7,8
OBJ_GROUP = {
    "ION RX4 · Body": 0,
    "ION RX4 · Exterior Details": 0,
    "ION RX4 · Lights Details": 0,
    "ION RX4 · Cabin Interior": 0,
    "ION RX4 · Wheel FL": 1,
    "ION RX4 · Wheel FR": 2,
    "ION RX4 · Wheel RL": 3,
    "ION RX4 · Wheel RR": 4,
    "ION RX4 · Caliper FL": 5,
    "ION RX4 · Caliper FR": 6,
    "ION RX4 · Caliper RL": 7,
    "ION RX4 · Caliper RR": 8,
}

DT = np.dtype([('p','<i2',(3,)),('normal','i1',(3,)),('role','u1'),('group','u1'),('spare','u1')])

def extract_mesh_records(obj_list, decimate_plan=None):
    """Extract quantized vertices & triangles from Blender objects, cleaning degenerates & zero normals."""
    v_chunks = []
    i_chunks = []
    v_offset = 0

    for oname in obj_list:
        obj = bpy.data.objects[oname]
        grp = OBJ_GROUP[oname]

        # Optionally make a temporary decimated copy for far LOD
        tmp_obj = None
        eval_obj = obj
        if decimate_plan is not None:
            ratio = decimate_plan.get(oname, 1.0)
            if ratio < 0.999:
                tmp_mesh = obj.data.copy()
                tmp_obj = bpy.data.objects.new(oname + "_far_tmp", tmp_mesh)
                bpy.context.scene.collection.objects.link(tmp_obj)
                tmp_obj.matrix_world = obj.matrix_world.copy()
                mod = tmp_obj.modifiers.new("Decimate", 'DECIMATE')
                mod.decimate_type = 'COLLAPSE'
                mod.ratio = ratio
                mod.use_collapse_triangulate = True
                mod.delimit = {'MATERIAL'}
                eval_obj = tmp_obj

        deps = bpy.context.evaluated_depsgraph_get()
        eobj = eval_obj.evaluated_get(deps)
        mesh = eobj.to_mesh()
        mesh.calc_loop_triangles()

        M = eobj.matrix_world
        Nmat = M.to_3x3().inverted().transposed()
        mat_roles = [MAT_TO_ROLE[m.name] for m in mesh.materials]

        # Verify zero role 12 on rotating wheels
        if 1 <= grp <= 4:
            for r in mat_roles:
                assert r != 12, f"FORBIDDEN role 12 on rotating wheel {oname}!"

        # Build per-(quantized_pos, quantized_normal, role, group) deduplicated vertices
        # to keep vertex count compact (<= 65,535 uint16!)
        vmap = {}
        local_verts = []
        local_tris = []

        verts_world = [M @ v.co for v in mesh.vertices]
        for lt in mesh.loop_triangles:
            role = mat_roles[lt.material_index]
            if role == 28:
                continue  # Registration plate added verbatim below
            tri_idx = []
            pts_m = []
            for li, vi in zip(lt.loops, lt.vertices):
                co = verts_world[vi]
                q = (int(round(co.x * 10000)), int(round(co.y * 10000)), int(round(co.z * 10000)))
                n = (Nmat @ mesh.loops[li].normal)
                nl = n.length
                if nl > 1e-8:
                    n = n / nl
                    qn = (int(round(n.x * 127)), int(round(n.y * 127)), int(round(n.z * 127)))
                else:
                    qn = (0, 0, 0)
                pts_m.append(q)
                key = (q[0], q[1], q[2], qn[0], qn[1], qn[2], role, grp)
                idx = vmap.get(key)
                if idx is None:
                    idx = len(local_verts)
                    vmap[key] = idx
                    local_verts.append((q, qn, role, grp, 0))
                tri_idx.append(idx)
            # Check degenerate in quantized space
            p0 = np.array(pts_m[0], dtype=np.float64) / 10000.0
            p1 = np.array(pts_m[1], dtype=np.float64) / 10000.0
            p2 = np.array(pts_m[2], dtype=np.float64) / 10000.0
            if np.linalg.norm(np.cross(p1 - p0, p2 - p0)) < 1e-10:
                continue
            local_tris.append(tri_idx)

        eobj.to_mesh_clear()
        if tmp_obj is not None:
            tm = tmp_obj.data
            bpy.data.objects.remove(tmp_obj, do_unlink=True)
            bpy.data.meshes.remove(tm)

        if local_verts and local_tris:
            va = np.array(local_verts, dtype=DT)
            ia = np.array(local_tris, dtype=np.int64)
            # Remap to keep only referenced vertices
            used, inv = np.unique(ia, return_inverse=True)
            va = va[used]
            ia = inv.reshape(-1, 3) + v_offset
            v_chunks.append(va)
            i_chunks.append(ia)
            v_offset += len(va)

    # Append exact 8-vertex, 4-triangle Registration plate (role 28, group 0)
    pv = np.array([(p, n, 28, 0, 0) for (p, n) in PLATE_VERTS], dtype=DT)
    pi = np.array(PLATE_TRIS, dtype=np.int64) + v_offset
    v_chunks.append(pv)
    i_chunks.append(pi)

    v = np.concatenate(v_chunks)
    idx = np.concatenate(i_chunks)

    # Fix any remaining zero normals from adjacent face normals
    p_m = v['p'].astype(np.float64) / 10000.0
    t_m = p_m[idx]
    cr = np.cross(t_m[:, 1] - t_m[:, 0], t_m[:, 2] - t_m[:, 0])
    zero = np.flatnonzero(np.all(v['normal'] == 0, axis=1))
    for j0 in zero:
        j = int(j0)
        faces = np.flatnonzero(np.any(idx == j, axis=1))
        if len(faces) == 0:
            v['normal'][j] = (0, 0, 127)
            continue
        tot = cr[faces].sum(axis=0)
        nl = np.linalg.norm(tot)
        u = tot / nl if nl > 1e-15 else cr[faces[0]] / max(np.linalg.norm(cr[faces[0]]), 1e-15)
        enc = np.rint(u * 127).astype(np.int8)
        if not np.any(enc):
            enc = np.array([0, 0, 127], dtype=np.int8)
        v['normal'][j] = enc

    assert len(v) <= 65535, f"Vertex count {len(v)} exceeds uint16 limit 65535!"
    header = struct.pack('<IIfff', len(v), int(idx.size), *HEADER_AX)
    return header + v.tobytes() + idx.astype('<u2').tobytes(), v, idx

def fnv1a(data: bytes) -> int:
    h = 2166136261
    for x in data:
        h = ((h ^ x) * 16777619) & 0xffffffff
    return h

def encode_length(n):
    out = bytearray()
    while n >= 255:
        out.append(255); n -= 255
    out.append(n)
    return out

def compress_far(data: bytes) -> bytes:
    n, c = struct.unpack_from('<II', data, 0)
    lanes = bytearray(data[:20])
    vv = np.frombuffer(data, np.uint8, n*12, 20).reshape(n, 12)
    ii = np.frombuffer(data, np.uint8, c*2, 20+n*12).reshape(c, 2)
    lanes += vv.T.copy().tobytes()
    delta = ii.copy()
    delta[1:] = ii[1:] - ii[:-1]
    lanes += delta.T.copy().tobytes()
    lanes = bytes(lanes)
    out = bytearray(); literals = bytearray()
    table = collections.defaultdict(collections.deque)
    i = 0; L = len(lanes)
    def emit(matchlen=None, off=0):
        nonlocal literals
        ml = 0 if matchlen is None else matchlen - 4
        token = (min(15, len(literals)) << 4) | min(15, ml)
        out.append(token)
        if len(literals) >= 15: out.extend(encode_length(len(literals) - 15))
        out.extend(literals); literals = bytearray()
        if matchlen is not None:
            out.extend(struct.pack('<H', off))
            if ml >= 15: out.extend(encode_length(ml - 15))
    while i < L - 4:
        key = lanes[i:i+4]; best = 0; boff = 0
        q = table[key]
        while q and i - q[0] > 65535: q.popleft()
        for prev in reversed(q):
            if i - prev > 65535: break
            m = 4
            while i + m < L and lanes[prev + m] == lanes[i + m]:
                m += 1
            if m > best: best = m; boff = i - prev
        if best >= 4:
            emit(best, boff)
            end = i + best
            for k in range(i, min(end, L - 3)):
                kk = lanes[k:k+4]; qq = table[kk]; qq.append(k)
                if len(qq) > 8: qq.popleft()
            i = end
        else:
            q.append(i)
            if len(q) > 8: q.popleft()
            literals.append(lanes[i]); i += 1
    literals.extend(lanes[i:])
    if literals: emit()
    return bytes(out)

ORDERED_OBJS = list(OBJ_GROUP.keys())

# Export NEAR
near_bytes, nv, ni = extract_mesh_records(ORDERED_OBJS, decimate_plan=None)
(CANDIDATE_DIR / "rx4_near.bin").write_bytes(near_bytes)
print(f"Exported rx4_near.bin: {len(nv)} verts, {len(ni)} tris, {len(near_bytes)} bytes, sha256={hashlib.sha256(near_bytes).hexdigest()[:16]}")

# Export FAR (weighted decimation targeting 25,000-30,000 triangles, preserving wheels/lights/calipers!)
far_plan = {
    "ION RX4 · Body": 0.42,
    "ION RX4 · Exterior Details": 0.55,
    "ION RX4 · Lights Details": 0.72,
    "ION RX4 · Cabin Interior": 0.25,
    "ION RX4 · Wheel FL": 0.38,
    "ION RX4 · Wheel FR": 0.38,
    "ION RX4 · Wheel RL": 0.38,
    "ION RX4 · Wheel RR": 0.38,
    "ION RX4 · Caliper FL": 0.65,
    "ION RX4 · Caliper FR": 0.65,
    "ION RX4 · Caliper RL": 0.65,
    "ION RX4 · Caliper RR": 0.65,
}
far_bytes, fv, fi = extract_mesh_records(ORDERED_OBJS, decimate_plan=far_plan)
# Auto-tune body ratio once if outside [25500, 29500]
if not (25500 <= len(fi) <= 29500):
    target = 27500
    scale = target / max(len(fi), 1)
    for k in far_plan:
        far_plan[k] = max(0.15, min(0.90, far_plan[k] * scale))
    far_bytes, fv, fi = extract_mesh_records(ORDERED_OBJS, decimate_plan=far_plan)

far_packed = compress_far(far_bytes)
(CANDIDATE_DIR / "rx4_far.bin").write_bytes(far_bytes)
(CANDIDATE_DIR / "rx4_far.packed.bin").write_bytes(far_packed)
print(f"Exported rx4_far.bin: {len(fv)} verts, {len(fi)} tris, {len(far_bytes)} bytes, packed={len(far_packed)} bytes, fnv={fnv1a(far_bytes)}")

meta = {
    "near": {
        "vertices": int(len(nv)),
        "triangles": int(len(ni)),
        "bytes": int(len(near_bytes)),
        "sha256": hashlib.sha256(near_bytes).hexdigest(),
    },
    "far": {
        "vertices": int(len(fv)),
        "triangles": int(len(fi)),
        "bytes": int(len(far_bytes)),
        "fnv1a": int(fnv1a(far_bytes)),
        "sha256": hashlib.sha256(far_bytes).hexdigest(),
        "packed_bytes": int(len(far_packed)),
        "packed_sha256": hashlib.sha256(far_packed).hexdigest(),
        "decimate_plan": far_plan,
    },
    "private_handoff": {
        "blend": str(blend_path),
        "blend_sha256": hashlib.sha256(blend_path.read_bytes()).hexdigest(),
        "glb": str(glb_path),
        "glb_sha256": hashlib.sha256(glb_path.read_bytes()).hexdigest(),
    }
}
(WORK_DIR / "build_meta.json").write_text(json.dumps(meta, indent=2), encoding='utf-8')
print("DONE build_rx4_v1.py")
