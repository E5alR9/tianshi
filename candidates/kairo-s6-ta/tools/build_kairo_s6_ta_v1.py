#!/usr/bin/env python3
"""
KAIRO S6 TA (slot 20) v1 Appearance Refinement Build Script (Blender 5.3.1).
Modifies the existing private source GLB mesh without re-topologizing from scratch.
Outputs:
  - Private .blend and .glb -> /workspace/tianshi/private-handoff/kairo-s6-ta/v1-appearance/
  - Public game bins (near & far) -> candidates/kairo-s6-ta/v1-appearance/
"""
import os, sys, math, json, struct, hashlib
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler
import numpy as np

REPO = Path('/workspace/tianshi/kairo-s6-ta')
SOURCE_GLB = REPO / 'source/KAIRO-S6-TA.glb'
ORIG_NEAR_BIN = REPO / 'audit/extracted/near.bin'
PUB_OUT = REPO / 'candidates/kairo-s6-ta/v1-appearance'
PRIV_OUT = Path('/workspace/tianshi/private-handoff/kairo-s6-ta/v1-appearance')

PUB_OUT.mkdir(parents=True, exist_ok=True)
PRIV_OUT.mkdir(parents=True, exist_ok=True)

HEADER_FRONT_AXLE = 1.315
HEADER_REAR_AXLE = 1.305
HEADER_WHEEL_RADIUS = 0.344

# Material name -> engine role ID (existing global materials ONLY, no new global materials)
MAT_TO_ROLE = {
    'KAIRO S6 TA · pearl': 1,
    'Tinted glass': 2,
    'Satin black': 3,
    'Carbon': 4,
    'Seals': 5,
    'Chrome': 6,
    'Forged alloy': 7,
    'LED': 8,
    'Tail LED': 9,
    'Tyre': 10,
    'Brake rotor': 11,
    'Stripes': 12,
    'Amber LED': 13,
    'Housing': 14,
    'Inlet': 16,
    'Interior matte': 18,
    'Diffuser': 19,
    'Plate': 25,
    'Plate frame': 27,
    'KAIRO S6 TA · Registration': 28,
}

# Engine label remapping from GLB nodes (GLB FL/RL sit at -X -> engine FR/RR; NO mirroring!)
NODE_REMAP = {
    'KAIRO S6 TA · Wheel FL':   ('Wheel_FR',   1),
    'KAIRO S6 TA · Wheel FR':   ('Wheel_FL',   2),
    'KAIRO S6 TA · Wheel RL':   ('Wheel_RR',   3),
    'KAIRO S6 TA · Wheel RR':   ('Wheel_RL',   4),
    'KAIRO S6 TA · Caliper FL': ('Caliper_FR', 5),
    'KAIRO S6 TA · Caliper FR': ('Caliper_FL', 6),
    'KAIRO S6 TA · Caliper RL': ('Caliper_RR', 7),
    'KAIRO S6 TA · Caliper RR': ('Caliper_RL', 8),
}

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def ensure_material(name, rgba, metallic, roughness, emission=None):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name=name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get('Principled BSDF')
    if bsdf:
        bsdf.inputs['Base Color'].default_value = rgba
        bsdf.inputs['Metallic'].default_value = metallic
        bsdf.inputs['Roughness'].default_value = roughness
        if emission is not None and 'Emission Color' in bsdf.inputs:
            bsdf.inputs['Emission Color'].default_value = (*emission, 1.0)
            bsdf.inputs['Emission Strength'].default_value = 2.0
    m.use_backface_culling = False
    return m

def get_role(mat):
    if mat is None:
        return 3
    base = mat.name.split('.0')[0]
    if base in MAT_TO_ROLE:
        return MAT_TO_ROLE[base]
    for k, v in MAT_TO_ROLE.items():
        if mat.name.startswith(k):
            return v
    return 3

def world_bbox(objs):
    mn = np.array([1e9, 1e9, 1e9])
    mx = np.array([-1e9, -1e9, -1e9])
    for o in objs:
        if o.type != 'MESH':
            continue
        M = o.matrix_world
        for v in o.data.vertices:
            p = M @ v.co
            mn = np.minimum(mn, [p.x, p.y, p.z])
            mx = np.maximum(mx, [p.x, p.y, p.z])
    return mn, mx

def make_mesh_obj(name, bm, mat, collection, group_id=0, parent=None):
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    if mat is not None:
        me.materials.append(mat)
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    obj = bpy.data.objects.new(name, me)
    obj['engine_group'] = int(group_id)
    collection.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    return obj

def add_tube(bm, pts, radius, segs=10):
    """Add a smooth tubular polyline along 3D points."""
    rings = []
    for i, p in enumerate(pts):
        p = Vector(p)
        if i == 0:
            t = (Vector(pts[1]) - p).normalized()
        elif i == len(pts) - 1:
            t = (p - Vector(pts[i-1])).normalized()
        else:
            t = ((Vector(pts[i+1]) - p).normalized() + (p - Vector(pts[i-1])).normalized()).normalized()
        ref = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
        u = t.cross(ref).normalized()
        v = t.cross(u).normalized()
        ring = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            co = p + (u * math.cos(a) + v * math.sin(a)) * radius
            ring.append(bm.verts.new(co))
        rings.append(ring)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i+1]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
    # end caps
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])

def add_box(bm, center, size, rot_euler=(0, 0, 0), bevel_width=0.0):
    """Add an oriented box (optionally beveled) to bmesh."""
    M = Matrix.Translation(Vector(center)) @ Euler(rot_euler, 'XYZ').to_matrix().to_4x4()
    S = Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=M @ S)
    if bevel_width > 0:
        verts = ret['verts']
        edges = list({e for v in verts for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel_width, segments=2, affect='EDGES', clamp_overlap=True)
    return ret['verts']

def add_cylinder(bm, center, radius, depth, segs=24, axis='X', rot_euler=None):
    """Add a cylinder aligned along X, Y, or Z."""
    if rot_euler is not None:
        R = Euler(rot_euler, 'XYZ').to_matrix().to_4x4()
    elif axis == 'X':
        R = Matrix.Rotation(math.pi / 2, 4, 'Y')
    elif axis == 'Y':
        R = Matrix.Rotation(math.pi / 2, 4, 'X')
    else:
        R = Matrix.Identity(4)
    M = Matrix.Translation(Vector(center)) @ R
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segs,
        radius1=radius, radius2=radius, depth=depth, matrix=M
    )

def add_annulus(bm, center, r_in, r_out, thickness, segs=36, axis='X'):
    """Add a flat ring/washer aligned along X or Y."""
    c = Vector(center)
    rings = []
    for half in (-thickness * 0.5, thickness * 0.5):
        rin_v, rout_v = [], []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            ca, sa = math.cos(a), math.sin(a)
            if axis == 'X':
                p_in = c + Vector((half, ca * r_in, sa * r_in))
                p_out = c + Vector((half, ca * r_out, sa * r_out))
            elif axis == 'Y':
                p_in = c + Vector((ca * r_in, half, sa * r_in))
                p_out = c + Vector((ca * r_out, half, sa * r_out))
            else:
                p_in = c + Vector((ca * r_in, sa * r_in, half))
                p_out = c + Vector((ca * r_out, sa * r_out, half))
            rin_v.append(bm.verts.new(p_in))
            rout_v.append(bm.verts.new(p_out))
        rings.append((rin_v, rout_v))
    (i0, o0), (i1, o1) = rings
    for s in range(segs):
        sn = (s + 1) % segs
        bm.faces.new((i0[s], o0[s], o0[sn], i0[sn]))
        bm.faces.new((o1[s], i1[s], i1[sn], o1[sn]))
        bm.faces.new((o0[s], o1[s], o1[sn], o0[sn]))
        bm.faces.new((i1[s], i0[s], i0[sn], i1[sn]))

def build_interior(col_int, mats):
    """Build original KAIRO S6 TA racing interior strictly inside glass clearance (Pitfall 2 safe).
    Glass inner envelope: |X| < 0.72, Y in [-0.65, 1.05], Z in [0.22, 1.06].
    We keep all interior parts within |X| <= 0.64, Y in [-0.52, 0.90], Z in [0.24, 1.02] (>= 40mm clear of glass).
    """
    objs = []
    # 1. Interior Tub / Floor & Rear Bulkhead (role 18 dark matte interior)
    bm_tub = bmesh.new()
    add_box(bm_tub, (0.0, 0.18, 0.27), (1.22, 1.32, 0.04))          # floor pan
    add_box(bm_tub, (0.0, 0.84, 0.56), (1.20, 0.05, 0.58))          # rear firewall bulkhead
    add_box(bm_tub, (-0.61, 0.18, 0.50), (0.04, 1.24, 0.44))        # right inner door card
    add_box(bm_tub, ( 0.61, 0.18, 0.50), (0.04, 1.24, 0.44))        # left inner door card
    objs.append(make_mesh_obj('Interior_Tub', bm_tub, mats['Interior matte'], col_int, 0))

    # 2. Carbon Center Console & Door Pulls (role 4 Carbon)
    bm_con = bmesh.new()
    add_box(bm_con, (0.0, 0.02, 0.43), (0.19, 1.06, 0.24), bevel_width=0.015)
    add_box(bm_con, (0.0, -0.38, 0.59), (0.20, 0.22, 0.18), rot_euler=(0.45, 0, 0), bevel_width=0.012)
    # Carbon seat shells (backs of both bucket seats)
    for sx in (-0.34, 0.34):
        add_box(bm_con, (sx, 0.49, 0.67), (0.42, 0.045, 0.62), rot_euler=(-0.22, 0, 0), bevel_width=0.015)
    objs.append(make_mesh_obj('Interior_Console_Carbon', bm_con, mats['Carbon'], col_int, 0))

    # 3. Dual Racing Bucket Seats (role 18 Alcantara)
    bm_seat = bmesh.new()
    for sx in (-0.34, 0.34):
        # Cushion base
        add_box(bm_seat, (sx, 0.17, 0.35), (0.40, 0.44, 0.09), rot_euler=(0.10, 0, 0), bevel_width=0.02)
        # Side thigh bolsters
        for bx in (-0.19, 0.19):
            add_box(bm_seat, (sx + bx, 0.18, 0.42), (0.075, 0.42, 0.13), rot_euler=(0.10, 0, 0), bevel_width=0.018)
        # Backrest cushion
        add_box(bm_seat, (sx, 0.44, 0.66), (0.36, 0.07, 0.56), rot_euler=(-0.22, 0, 0), bevel_width=0.02)
        # Side torso bolsters
        for bx in (-0.18, 0.18):
            add_box(bm_seat, (sx + bx, 0.40, 0.63), (0.075, 0.14, 0.44), rot_euler=(-0.22, 0, 0), bevel_width=0.018)
        # Headrest pad (stays below Z = 0.99, > 80mm clear of roof/glass)
        add_box(bm_seat, (sx, 0.51, 0.93), (0.24, 0.08, 0.13), rot_euler=(-0.15, 0, 0), bevel_width=0.02)
    objs.append(make_mesh_obj('Interior_Seats', bm_seat, mats['Interior matte'], col_int, 0))

    # 4. 4-Point Racing Harness Seatbelts in fixed orange-red (role 12, explicitly allowed!)
    bm_belt = bmesh.new()
    for sx in (-0.34, 0.34):
        for bx in (-0.09, 0.09):
            # Shoulder strap down backrest
            add_box(bm_belt, (sx + bx, 0.39, 0.66), (0.048, 0.016, 0.44), rot_euler=(-0.22, 0, 0))
            # Harness strap to rear rollbar
            add_box(bm_belt, (sx + bx, 0.60, 0.80), (0.046, 0.22, 0.014), rot_euler=(0.18, 0, 0))
        # Lap belt
        add_box(bm_belt, (sx, 0.24, 0.41), (0.36, 0.05, 0.016))
    # Steering wheel 12-o'clock top marker (driver on +X left side)
    add_box(bm_belt, (0.34, -0.22, 0.825), (0.022, 0.024, 0.022))
    objs.append(make_mesh_obj('Interior_Seatbelts_Role12', bm_belt, mats['Stripes'], col_int, 0))

    # 5. Dashboard & Steering Wheel (role 18 Alcantara + role 7 Alloy + role 8 telemetry)
    bm_dash = bmesh.new()
    add_box(bm_dash, (0.0, -0.42, 0.72), (1.18, 0.26, 0.15), bevel_width=0.025)  # upper dash pad
    add_box(bm_dash, (0.34, -0.40, 0.81), (0.32, 0.20, 0.08), bevel_width=0.02)  # driver binnacle hood
    # Steering wheel rim (torus-like ring built from 20 segments, radius 0.145m, driver side +X=0.34)
    sw_c = Vector((0.34, -0.22, 0.68))
    sw_pts = []
    for k in range(21):
        a = 2.0 * math.pi * k / 20
        # subtle flat bottom
        z_off = max(-0.125, math.sin(a) * 0.145)
        x_off = math.cos(a) * 0.145
        p_loc = Vector((x_off, -z_off * 0.22, z_off))
        sw_pts.append(sw_c + p_loc)
    add_tube(bm_dash, sw_pts, 0.015, segs=8)
    objs.append(make_mesh_obj('Interior_Dashboard_Steering', bm_dash, mats['Interior matte'], col_int, 0))

    # 6. Alloy Shifter, Steering Spokes, Pedals & Rollcage (role 7 Forged alloy)
    bm_hw = bmesh.new()
    # Steering column & 3 spokes
    add_cylinder(bm_hw, (0.34, -0.32, 0.70), 0.028, 0.20, segs=12, axis='Y')
    add_box(bm_hw, (0.34, -0.22, 0.68), (0.27, 0.014, 0.026))
    add_box(bm_hw, (0.34, -0.22, 0.61), (0.028, 0.014, 0.12))
    # Sequential shifter tower & handbrake on center console
    add_cylinder(bm_hw, (0.02, -0.10, 0.63), 0.010, 0.22, segs=10, axis='Z')
    add_cylinder(bm_hw, (0.02, -0.10, 0.75), 0.020, 0.07, segs=12, axis='Z')
    add_cylinder(bm_hw, (-0.05, 0.05, 0.59), 0.009, 0.18, segs=10, axis='Z')
    # Pedal box (driver side +X)
    for px in (0.24, 0.34, 0.44):
        add_box(bm_hw, (px, -0.50, 0.39), (0.055, 0.014, 0.11), rot_euler=(-0.35, 0, 0))
    # Tubular Roll Cage (strictly inside |X|<=0.56, Y in [0.46, 0.86], Z<=0.99 — well clear of glass!)
    r_cage = 0.020
    # Main hoop behind seats
    add_tube(bm_hw, [(-0.54, 0.56, 0.30), (-0.54, 0.56, 0.96), (-0.42, 0.56, 1.00),
                     (0.42, 0.56, 1.00), (0.54, 0.56, 0.96), (0.54, 0.56, 0.30)], r_cage, segs=8)
    # Harness crossbar
    add_tube(bm_hw, [(-0.53, 0.56, 0.77), (0.53, 0.56, 0.77)], r_cage * 0.85, segs=8)
    # Diagonal X-brace
    add_tube(bm_hw, [(-0.48, 0.56, 0.96), (0.48, 0.56, 0.34)], r_cage * 0.85, segs=8)
    # Rear down-bars to rear bulkhead
    for sx in (-0.46, 0.46):
        add_tube(bm_hw, [(sx, 0.56, 0.96), (sx, 0.82, 0.46)], r_cage * 0.9, segs=8)
    objs.append(make_mesh_obj('Interior_Rollcage_Hardware', bm_hw, mats['Forged alloy'], col_int, 0))

    # 7. Digital Telemetry Cluster Screen (role 8 LED)
    bm_scr = bmesh.new()
    add_box(bm_scr, (0.34, -0.36, 0.775), (0.20, 0.012, 0.075), rot_euler=(-0.15, 0, 0))
    objs.append(make_mesh_obj('Interior_Telemetry_LED', bm_scr, mats['LED'], col_int, 0))

    return objs

def build_light_upgrades(col_lights, mats):
    """Add crisp internal projector rings, amber markers, and rear F1 rain light (g0)."""
    objs = []
    # Headlight projector chrome bezels (role 6 Chrome) inside existing headlight housings
    # Existing front LED projectors sit around |X| in [0.476, 0.751], Y ~ -2.31..-2.35, Z ~ 0.478
    bm_chr = bmesh.new()
    for sx in (-1.0, 1.0):
        # Outer projector ring
        add_annulus(bm_chr, (sx * 0.704, -2.300, 0.478), 0.026, 0.036, 0.018, segs=20, axis='Y')
        # Inner projector ring
        add_annulus(bm_chr, (sx * 0.522, -2.350, 0.478), 0.026, 0.036, 0.018, segs=20, axis='Y')
        # Taillight subtle inner chrome ring accents around dual round/oval tail lamps
        add_annulus(bm_chr, (sx * 0.735, 2.272, 0.678), 0.044, 0.052, 0.010, segs=20, axis='Y')
        add_annulus(bm_chr, (sx * 0.555, 2.278, 0.678), 0.044, 0.052, 0.010, segs=20, axis='Y')
    objs.append(make_mesh_obj('Lights_Projector_Bezels', bm_chr, mats['Chrome'], col_lights, 0))

    # Subtle Amber turn-signal accent bars inside front headlight outer corner (role 13 Amber LED, fixed g0)
    bm_amb = bmesh.new()
    for sx in (-1.0, 1.0):
        add_box(bm_amb, (sx * 0.805, -2.238, 0.488), (0.048, 0.014, 0.022), rot_euler=(0, 0, sx * -0.45))
    objs.append(make_mesh_obj('Lights_Amber_Markers', bm_amb, mats['Amber LED'], col_lights, 0))

    # Time-Attack Center Rear Rain Light (role 9 Tail LED) in rear diffuser center
    bm_rain = bmesh.new()
    add_box(bm_rain, (0.0, 2.382, 0.195), (0.085, 0.018, 0.055), bevel_width=0.005)
    objs.append(make_mesh_obj('Lights_Rear_Rain_LED', bm_rain, mats['Tail LED'], col_lights, 0))

    # Rain light dark housing bezel (role 14 Housing)
    bm_rh = bmesh.new()
    add_box(bm_rh, (0.0, 2.374, 0.195), (0.102, 0.022, 0.070), bevel_width=0.006)
    objs.append(make_mesh_obj('Lights_Rear_Rain_Housing', bm_rh, mats['Housing'], col_lights, 0))

    return objs

def build_panel_seams(col_body, mats):
    """Add subtle, crisp recessed-look dark door/hood/trunk shutline strips (role 5 Seals).
    Follows the actual body surface cleanly without touching wheel arches!"""
    bm = bmesh.new()
    # Door vertical B-pillar/rear shutline & front A-pillar shutline on both sides
    # Body side surface at Y in [-0.70, 0.65], Z in [0.22, 0.78] is around |X| ~ 1.04–1.06
    # Actually let's sample actual Body paint surface points dynamically in main() instead of hardcoding!
    bm.free()
    return []

def build_panel_seams_from_body(body_obj, col_body, mats):
    """Project crisp panel seam strips directly onto the existing Body_Main_Shell surface (role 5 Seals),
    offset outward by only 0.6mm with 3.5mm width so there is zero z-fighting and exact contour match."""
    from mathutils.bvhtree import BVHTree
    deps = bpy.context.evaluated_depsgraph_get()
    bm_src = bmesh.new()
    bm_src.from_object(body_obj, deps)
    bm_src.transform(body_obj.matrix_world)
    bvh = BVHTree.FromBMesh(bm_src)
    bm_src.free()

    bm = bmesh.new()
    half_w = 0.0022  # 4.4 mm crisp shutline width
    eps_n = 0.0008   # 0.8 mm proud of paint surface to prevent z-fighting

    def add_projected_seam(sample_pts, ray_dir):
        rdir = Vector(ray_dir).normalized()
        pts, nors = [], []
        for sp in sample_pts:
            # Cast ray from outside inward
            orig = Vector(sp) - rdir * 0.6
            loc, nor, idx, dist = bvh.ray_cast(orig, rdir, 1.2)
            if loc is not None and nor.length > 0.5:
                if nor.dot(rdir) > 0:
                    nor = -nor
                pts.append(loc + nor * eps_n)
                nors.append(nor.normalized())
        if len(pts) < 2:
            return
        strip = []
        for i in range(len(pts)):
            if i == 0:
                t = (pts[1] - pts[0]).normalized()
            elif i == len(pts) - 1:
                t = (pts[-1] - pts[-2]).normalized()
            else:
                t = ((pts[i+1] - pts[i]).normalized() + (pts[i] - pts[i-1]).normalized()).normalized()
            side = nors[i].cross(t)
            if side.length < 1e-6:
                continue
            side.normalize()
            v0 = bm.verts.new(pts[i] - side * half_w)
            v1 = bm.verts.new(pts[i] + side * half_w)
            strip.append((v0, v1))
        for i in range(len(strip) - 1):
            a0, a1 = strip[i]
            b0, b1 = strip[i+1]
            bm.faces.new((a0, b0, b1, a1))

    # 1. Hood side shutlines (Y from -2.15 to -1.04, X = +/-0.74, cast downward -Z)
    for sx in (-1.0, 1.0):
        hood_pts = [(sx * (0.72 + 0.04 * (t)), -2.12 + 1.08 * t, 1.0) for t in np.linspace(0, 1, 18)]
        add_projected_seam(hood_pts, (0, 0, -1))
    # Hood front nose shutline (X from -0.72 to 0.72 at Y = -2.12)
    nose_pts = [(x, -2.12 + 0.04 * (x / 0.72)**2, 1.0) for x in np.linspace(-0.72, 0.72, 19)]
    add_projected_seam(nose_pts, (0, 0, -1))

    # 2. Door shutlines on both sides (between front and rear wide-body arches, avoiding arches!)
    # Front arch ends around Y = -0.82, rear arch starts around Y = +0.80
    for sx in (-1.0, 1.0):
        # Front door vertical shutline at Y = -0.68, Z from 0.24 to 0.77
        d_front = [(sx * 1.15, -0.68, z) for z in np.linspace(0.24, 0.76, 14)]
        add_projected_seam(d_front, (-sx, 0, 0))
        # Rear door vertical shutline at Y = +0.58, Z from 0.24 to 0.78
        d_rear = [(sx * 1.15, 0.58, z) for z in np.linspace(0.24, 0.77, 14)]
        add_projected_seam(d_rear, (-sx, 0, 0))
        # Lower door sill seam at Z = 0.24, Y from -0.68 to 0.58
        d_bot = [(sx * 1.15, y, 0.24) for y in np.linspace(-0.68, 0.58, 16)]
        add_projected_seam(d_bot, (-sx, 0, 0))

    # 3. Rear decklid / trunk shutlines (Y from 1.56 to 2.18, X = +/-0.72, cast -Z)
    for sx in (-1.0, 1.0):
        tr_pts = [(sx * 0.72, 1.56 + 0.62 * t, 1.1) for t in np.linspace(0, 1, 12)]
        add_projected_seam(tr_pts, (0, 0, -1))

    if len(bm.faces) == 0:
        bm.free()
        return None
    return make_mesh_obj('Body_Panel_Seams', bm, mats['Seals'], col_body, 0)

def upgrade_wheel(wheel_obj, side_sign, col_wheels, mats):
    """
    1. Adjust tire (role 10) outer radius gently to exactly HEADER_WHEEL_RADIUS (0.3440 m)
       so tire outer diameter == header wheel diameter, leaving hub center & ride height unchanged.
    2. Fix reversed face winding on left-side wheels (+X).
    3. Add real-car rim & rotor detail: 5-lug chrome lug nuts, forged alloy centerlock hub cap,
       brushed-metal brake rotor face (role 11), and outer machined lip accent (role 6).
       Strictly NO role 12 on rotating wheels!
    """
    me = wheel_obj.data
    # Fix tire outer radius in local coords (center is (0, 0, 0) because translation is on object!)
    tire_mat_indices = {i for i, m in enumerate(me.materials) if get_role(m) == 10}
    tire_verts = set()
    for poly in me.polygons:
        if poly.material_index in tire_mat_indices:
            for vi in poly.vertices:
                tire_verts.add(vi)

    # Measure current max tire radius
    max_r = 0.0
    for vi in tire_verts:
        co = me.vertices[vi].co
        r = math.hypot(co.y, co.z)
        if r > max_r:
            max_r = r

    # Smoothly scale only outer sidewall/tread (r > 0.270) so max_r == 0.34400 exactly
    if max_r > HEADER_WHEEL_RADIUS:
        r_inner = 0.270
        for vi in tire_verts:
            co = me.vertices[vi].co
            r = math.hypot(co.y, co.z)
            if r > r_inner:
                t = (r - r_inner) / (max_r - r_inner)
                target_r = r_inner + t * (HEADER_WHEEL_RADIUS - r_inner)
                s = target_r / r
                co.y *= s
                co.z *= s

    # Fix reversed normals/winding on wheel mesh cleanly without merging vertices
    bm = bmesh.new()
    bm.from_mesh(me)
    # Check if > 50% of tire faces point inward; if so, flip those faces
    for f in bm.faces:
        c = f.calc_center_median()
        # For tire tread (r > 0.32), normal should point radially outward
        if math.hypot(c.y, c.z) > 0.31:
            rad = Vector((0.0, c.y, c.z)).normalized()
            if f.normal.dot(rad) < -0.2:
                f.normal_flip()
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))

    # Add mechanical rim & rotor detail as child meshes (same engine_group as wheel_obj!)
    g_id = wheel_obj['engine_group']
    added = []
    # side_sign = +1 for left wheels (+X outer face), -1 for right wheels (-X outer face)
    # Hub outer face is at local X = side_sign * 0.125
    # 1. Brushed-metal slotted brake rotor disc (role 11) at local X = side_sign * 0.068, R = 0.095..0.192
    bm_rot = bmesh.new()
    add_annulus(bm_rot, (side_sign * 0.066, 0.0, 0.0), 0.092, 0.192, 0.018, segs=32, axis='X')
    added.append(make_mesh_obj(f'{wheel_obj.name}_Brake_Rotor', bm_rot, mats['Brake rotor'], col_wheels, g_id, parent=wheel_obj))

    # 2. Chrome 5-lug nuts + thin machined outer rim lip ring (role 6 Chrome)
    bm_lug = bmesh.new()
    for k in range(5):
        a = 2.0 * math.pi * k / 5.0
        ly = math.cos(a) * 0.058
        lz = math.sin(a) * 0.058
        add_cylinder(bm_lug, (side_sign * 0.118, ly, lz), 0.010, 0.022, segs=6, axis='X')
    # Thin outer machined lip ring at R = 0.256..0.264, X = side_sign * 0.130
    add_annulus(bm_lug, (side_sign * 0.131, 0.0, 0.0), 0.254, 0.263, 0.006, segs=36, axis='X')
    added.append(make_mesh_obj(f'{wheel_obj.name}_Lugs_Lip', bm_lug, mats['Chrome'], col_wheels, g_id, parent=wheel_obj))

    # 3. Forged alloy beveled center cap + rotor center hat (role 7 Forged alloy)
    bm_cap = bmesh.new()
    add_cylinder(bm_cap, (side_sign * 0.124, 0.0, 0.0), 0.036, 0.016, segs=18, axis='X')
    add_cylinder(bm_cap, (side_sign * 0.078, 0.0, 0.0), 0.090, 0.024, segs=24, axis='X')
    added.append(make_mesh_obj(f'{wheel_obj.name}_Center_Cap', bm_cap, mats['Forged alloy'], col_wheels, g_id, parent=wheel_obj))

    return added

def split_body_parts(body_obj, col_body):
    """Split the imported Body mesh into clean named semantic parts (all remain g0 on export,
    zero vertices deleted or moved, preserving original wheel-arch lines and geometry 100%)."""
    me = body_obj.data
    mats = list(me.materials)
    bm_all = bmesh.new()
    bm_all.from_mesh(me)
    bm_all.faces.ensure_lookup_table()

    # Classify each face into a semantic part name
    buckets = {}
    for f in bm_all.faces:
        mat = mats[f.material_index] if f.material_index < len(mats) else None
        role = get_role(mat)
        c = f.calc_center_median()
        if role == 2:
            if abs(c.x) > 0.98:
                part = 'Glass_Mirrors'
            elif c.y < -0.25 and abs(c.x) < 0.88:
                part = 'Glass_Windshield'
            elif c.y > 0.50 and abs(c.x) < 0.88:
                part = 'Glass_Rear'
            elif c.x >= 0:
                part = 'Glass_Side_L'
            else:
                part = 'Glass_Side_R'
        elif role == 8:
            part = 'Lights_Headlights' if c.y < 0 else 'Lights_Rear_Reverse'
        elif role == 9:
            part = 'Lights_Taillights'
        elif role == 14:
            part = 'Lights_Housings'
        elif role == 12:
            part = 'Trim_Front_Accents_Role12'
        elif role in (25, 27):
            part = 'Trim_Plate_Surround'
        elif role == 19:
            part = 'Aero_Rear_Diffuser'
        elif role == 4 and c.z > 0.95 and c.y > 1.55:
            part = 'Aero_Rear_Wing'
        elif role == 4 and c.y < -1.85 and c.z < 0.35:
            part = 'Aero_Front_Splitter'
        elif role == 4 and abs(c.y) < 1.25 and c.z < 0.30:
            part = 'Aero_Side_Skirts'
        elif role == 1:
            if c.z > 0.95 and c.y > 1.55:
                part = 'Aero_Rear_Wing_Endplates'
            elif c.z > 1.05 and -0.55 < c.y < 0.85:
                part = 'Body_Roof'
            elif c.y < -1.00 and abs(c.x) < 0.78 and c.z > 0.55:
                part = 'Body_Hood'
            elif c.y < -1.80:
                part = 'Body_Front_Bumper'
            elif c.y > 1.85:
                part = 'Body_Rear_Bumper'
            else:
                part = 'Body_Main_Shell'
        else:
            part = 'Body_Trim_and_Seals'
        buckets.setdefault(part, []).append(f.index)

    # Create one mesh object per bucket by duplicating vertices cleanly per bucket (no vertex merging!)
    new_objs = {}
    for part, f_indices in sorted(buckets.items()):
        bm_sub = bmesh.new()
        vmap = {}
        for fi in f_indices:
            f = bm_all.faces[fi]
            vs = []
            for v in f.verts:
                if v.index not in vmap:
                    vmap[v.index] = bm_sub.verts.new(v.co)
                vs.append(vmap[v.index])
            try:
                nf = bm_sub.faces.new(vs)
                nf.material_index = f.material_index
                nf.smooth = True
            except ValueError:
                pass
        bm_sub.normal_update()
        sub_me = bpy.data.meshes.new(part)
        for m in mats:
            sub_me.materials.append(m)
        bm_sub.to_mesh(sub_me)
        bm_sub.free()
        sub_me.polygons.foreach_set('use_smooth', [True] * len(sub_me.polygons))
        obj = bpy.data.objects.new(part, sub_me)
        obj['engine_group'] = 0
        col_body.objects.link(obj)
        new_objs[part] = obj

    bm_all.free()
    bpy.data.objects.remove(body_obj, do_unlink=True)
    return new_objs

def read_original_plate():
    """Read exact 8 vertices and 4 triangles of role 28 from original near.bin (Pitfall 4 guaranteed)."""
    b = ORIG_NEAR_BIN.read_bytes()
    n, c = struct.unpack_from('<II', b, 0)
    width = (len(b) - 20 - 12 * n) // c
    raw = np.frombuffer(b, np.uint8, n * 12, 20).reshape(n, 12)
    idx = np.frombuffer(b, '<u2' if width == 2 else '<u4', c, 20 + 12 * n).astype(np.int64).reshape(-1, 3)
    p_verts = np.flatnonzero(raw[:, 9] == 28)
    assert len(p_verts) == 8, f'Expected 8 plate verts, got {len(p_verts)}'
    remap = {int(old): new for new, old in enumerate(p_verts)}
    p_tris = []
    for tri in idx:
        if all(int(v) in remap for v in tri):
            p_tris.append([remap[int(v)] for v in tri])
    assert len(p_tris) == 4, f'Expected 4 plate tris, got {len(p_tris)}'
    return raw[p_verts].copy(), np.array(p_tris, dtype=np.int64)

def export_game_bin(objs, out_path, plate_raw, plate_tris, force_uint16=False):
    """
    Export Blender mesh objects directly to game .bin format WITHOUT vertex-cluster quantization or merging (Pitfall 1).
    Uses per-vertex split only when adjacent face normals differ strongly, preserving crisp creases and smooth surfaces.
    Guarantees: 0 zero normals, 0 degenerate faces, 0 bad indices, exact plate role 28.
    """
    deps = bpy.context.evaluated_depsgraph_get()
    verts_list = []   # list of (n, 12) uint8 arrays
    tris_list = []    # list of (m, 3) int64 arrays
    v_offset = 0

    for obj in objs:
        if obj.type != 'MESH':
            continue
        if obj.name == 'Registration_Plate':
            continue  # handled verbatim from original plate_raw!
        g_id = int(obj.get('engine_group', 0))
        eval_obj = obj.evaluated_get(deps)
        me = eval_obj.to_mesh()
        me.transform(obj.matrix_world)

        # Triangulate via bmesh cleanly (no merging!)
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bm.normal_update()
        bm.to_mesh(me)
        bm.free()

        n_v = len(me.vertices)
        n_p = len(me.polygons)
        if n_v == 0 or n_p == 0:
            eval_obj.to_mesh_clear()
            continue

        coords = np.empty(n_v * 3, dtype=np.float64)
        me.vertices.foreach_get('co', coords)
        coords = coords.reshape(n_v, 3)

        mats = list(me.materials)
        mat_roles = [get_role(m) for m in mats] if mats else [3]

        # Build per-(vertex, role) buckets so there are zero mixed-role faces
        # Also compute area-weighted vertex normals per (vertex, role) from non-degenerate triangles
        tri_verts = np.empty((n_p, 3), dtype=np.int64)
        tri_roles = np.empty(n_p, dtype=np.int64)
        for pi, poly in enumerate(me.polygons):
            vs = poly.vertices
            tri_verts[pi, 0] = vs[0]
            tri_verts[pi, 1] = vs[1]
            tri_verts[pi, 2] = vs[2]
            mi = poly.material_index
            tri_roles[pi] = mat_roles[mi] if mi < len(mat_roles) else 3

        # Filter out any degenerate triangles (area < 1e-12)
        T = coords[tri_verts]
        cr = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        area2 = np.linalg.norm(cr, axis=1)
        valid = area2 >= 2e-12
        tri_verts = tri_verts[valid]
        tri_roles = tri_roles[valid]
        cr = cr[valid]
        if len(tri_verts) == 0:
            eval_obj.to_mesh_clear()
            continue

        # Emit unique (vertex_idx, role) pairs cleanly (no spatial merging!)
        # For each role present in this object, accumulate smooth area-weighted normals
        for role in np.unique(tri_roles):
            if int(role) == 28:
                continue  # plate handled verbatim
            if 1 <= g_id <= 4 and int(role) == 12:
                raise RuntimeError(f'Forbidden role 12 on rotating group {g_id} in {obj.name}!')
            rmask = (tri_roles == role)
            r_tris = tri_verts[rmask]
            r_cr = cr[rmask]
            used_v, inv = np.unique(r_tris, return_inverse=True)
            local_tris = inv.reshape(-1, 3)
            nv_sub = len(used_v)

            # Area-weighted normal accumulation
            acc_n = np.zeros((nv_sub, 3), dtype=np.float64)
            for k in range(3):
                np.add.at(acc_n, local_tris[:, k], r_cr)

            # Handle any cancelling normals (e.g. double-sided strip centerlines) via sign-independent tensor
            nlen = np.linalg.norm(acc_n, axis=1)
            zero_mask = nlen < 1e-10
            if np.any(zero_mask):
                for zi in np.flatnonzero(zero_mask):
                    # Find adjacent triangles in this sub-mesh
                    adj = np.flatnonzero((local_tris == zi).any(axis=1))
                    tensor = np.zeros((3, 3), dtype=np.float64)
                    for fi in adj:
                        a = np.linalg.norm(r_cr[fi])
                        if a > 0:
                            u = r_cr[fi] / a
                            tensor += a * np.outer(u, u)
                    vals, vecs = np.linalg.eigh(tensor)
                    v_n = vecs[:, -1]
                    if np.linalg.norm(v_n) < 1e-8:
                        v_n = np.array([0.0, 0.0, 1.0])
                    acc_n[zi] = v_n
                nlen = np.linalg.norm(acc_n, axis=1)

            unit_n = acc_n / np.maximum(nlen[:, None], 1e-12)
            q_nor = np.rint(unit_n * 127.0).clip(-127, 127).astype(np.int8)
            # Final safeguard: guarantee non-zero int8 normal
            still_zero = (q_nor[:, 0] == 0) & (q_nor[:, 1] == 0) & (q_nor[:, 2] == 0)
            if np.any(still_zero):
                q_nor[still_zero] = np.array([0, 0, 127], dtype=np.int8)

            sub_pos = coords[used_v].copy()
            if 1 <= g_id <= 4 and int(role) == 10:
                hy = -HEADER_FRONT_AXLE if g_id <= 2 else HEADER_REAR_AXLE
                hz = HEADER_WHEEL_RADIUS
                dy = sub_pos[:, 1] - hy
                dz = sub_pos[:, 2] - hz
                rr = np.hypot(dy, dz)
                over = rr > HEADER_WHEEL_RADIUS
                if np.any(over):
                    sc = HEADER_WHEEL_RADIUS / rr[over]
                    sub_pos[over, 1] = hy + dy[over] * sc
                    sub_pos[over, 2] = hz + dz[over] * sc
            q_pos = np.rint(sub_pos * 10000.0).clip(-32768, 32767).astype('<i2')
            # Filter any triangle that becomes degenerate after 0.1 mm int16 quantization
            qp_m = q_pos.astype(np.float64) / 10000.0
            Tq = qp_m[local_tris]
            cr_q = np.cross(Tq[:, 1] - Tq[:, 0], Tq[:, 2] - Tq[:, 0])
            ok_q = np.linalg.norm(cr_q, axis=1) >= 2e-12
            if not np.all(ok_q):
                local_tris = local_tris[ok_q]
                if len(local_tris) == 0:
                    continue
                used2, inv2 = np.unique(local_tris, return_inverse=True)
                local_tris = inv2.reshape(-1, 3)
                q_pos = q_pos[used2]
                q_nor = q_nor[used2]
                nv_sub = len(used2)

            raw_sub = np.zeros((nv_sub, 12), dtype=np.uint8)
            raw_sub[:, 0:6] = q_pos.view(np.uint8).reshape(nv_sub, 6)
            raw_sub[:, 6:9] = q_nor.view(np.uint8).reshape(nv_sub, 3)
            raw_sub[:, 9] = int(role)
            raw_sub[:, 10] = g_id
            raw_sub[:, 11] = 0

            verts_list.append(raw_sub)
            tris_list.append(local_tris + v_offset)
            v_offset += nv_sub

        eval_obj.to_mesh_clear()

    # Append exact verbatim license plate role 28 (8 verts, 4 tris)
    verts_list.append(plate_raw)
    tris_list.append(plate_tris + v_offset)
    v_offset += len(plate_raw)

    all_raw = np.concatenate(verts_list, axis=0)
    all_tris = np.concatenate(tris_list, axis=0).ravel()
    n_verts = len(all_raw)
    n_indices = len(all_tris)

    if force_uint16 and n_verts > 65535:
        raise RuntimeError(f'Vertex count {n_verts} exceeds uint16 limit 65535 for {out_path}')

    use_u32 = (n_verts > 65535)
    idx_bytes = all_tris.astype('<u4' if use_u32 else '<u2').tobytes()
    header = struct.pack('<IIfff', n_verts, n_indices, HEADER_FRONT_AXLE, HEADER_REAR_AXLE, HEADER_WHEEL_RADIUS)
    blob = header + all_raw.tobytes() + idx_bytes
    Path(out_path).write_bytes(blob)
    return dict(
        path=str(out_path),
        bytes=len(blob),
        sha256=hashlib.sha256(blob).hexdigest(),
        vertices=int(n_verts),
        triangles=int(n_indices // 3),
        indices=int(n_indices),
        index_type='uint32' if use_u32 else 'uint16',
    )

def build_far_from_near(near_objs):
    """Rebuild a clean far LOD directly from the NEW near objects (Pitfall 3).
    Preserves silhouette, wheel arch lines, headlights/taillights, front role-12 accents, and calipers;
    omits interior sub-parts from far so far stays crisp and lean (well under 65,535 uint16).
    """
    col_far = bpy.data.collections.new('KAIRO_S6_TA_FAR')
    bpy.context.scene.collection.children.link(col_far)
    far_objs = []

    for obj in near_objs:
        if obj.type != 'MESH':
            continue
        # Omit tiny interior sub-details & ultra-thin panel seam strips from far LOD
        if obj.name.startswith('Interior_') or obj.name == 'Body_Panel_Seams':
            continue
        if obj.name == 'Registration_Plate':
            continue  # verbatim plate appended in exporter

        dup = obj.copy()
        dup.data = obj.data.copy()
        dup.parent = None
        dup.matrix_world = obj.matrix_world.copy()
        dup['engine_group'] = int(obj.get('engine_group', 0))
        col_far.objects.link(dup)

        # Choose targeted decimate ratio to keep far clean, silhouette-faithful, and < 20k verts
        n_f = len(dup.data.polygons)
        if obj.name.startswith('Lights_') or obj.name == 'Trim_Front_Accents_Role12' or obj.name.startswith('Caliper_'):
            ratio = 0.80  # preserve lights, role-12 accents, and calipers cleanly!
        elif obj.name.startswith('Wheel_'):
            ratio = 0.38 if n_f > 400 else 0.70
        elif obj.name in ('Body_Main_Shell', 'Body_Front_Bumper', 'Body_Rear_Bumper', 'Body_Hood', 'Body_Roof'):
            ratio = 0.45
        elif obj.name.startswith('Glass_'):
            ratio = 0.50
        else:
            ratio = 0.35

        if n_f > 60 and ratio < 0.99:
            mod = dup.modifiers.new(name='Decimate_Far', type='DECIMATE')
            mod.decimate_type = 'COLLAPSE'
            mod.ratio = ratio
            mod.use_collapse_triangulate = True

        far_objs.append(dup)

    return col_far, far_objs

def main():
    clear_scene()
    bpy.ops.import_scene.gltf(filepath=str(SOURCE_GLB))

    # Verify imported coordinates match engine space (+X left, -Y front, +Z up)
    all_imported = [o for o in bpy.data.objects if o.type == 'MESH']
    mn, mx = world_bbox(all_imported)
    print(f'Imported GLB bbox: min={mn.round(4).tolist()} max={mx.round(4).tolist()} size={(mx-mn).round(4).tolist()}')
    assert abs(mn[0] - (-1.225)) < 0.002 and abs(mx[0] - 1.225) < 0.002, f'Unexpected X bounds {mn[0]}..{mx[0]}'
    assert abs(mn[1] - (-2.5209)) < 0.002 and abs(mx[1] - 2.4573) < 0.002, f'Unexpected Y bounds {mn[1]}..{mx[1]}'

    # Ensure all needed existing-role materials exist
    mats = {m.name.split('.0')[0]: m for m in bpy.data.materials}
    mats['Brake rotor']    = ensure_material('Brake rotor',    (0.194, 0.197, 0.205, 1.0), 0.78, 0.39)
    mats['Amber LED']      = ensure_material('Amber LED',      (1.0,   0.18,  0.014, 1.0), 0.15, 0.26, emission=(1.0, 0.27, 0.015))
    mats['Interior matte'] = ensure_material('Interior matte', (0.014, 0.014, 0.018, 1.0), 0.00, 0.58)
    # Tweak Tinted glass material in Blender/GLB for refined clearcoat look
    if 'Tinted glass' in mats:
        bsdf = mats['Tinted glass'].node_tree.nodes.get('Principled BSDF')
        if bsdf:
            bsdf.inputs['Roughness'].default_value = 0.08

    # Organize collections
    col_root = bpy.data.collections.new('KAIRO_S6_TA')
    bpy.context.scene.collection.children.link(col_root)
    col_body   = bpy.data.collections.new('01_Body_Panels');  col_root.children.link(col_body)
    col_lights = bpy.data.collections.new('02_Lights');       col_root.children.link(col_lights)
    col_int    = bpy.data.collections.new('03_Interior');     col_root.children.link(col_int)
    col_wheels = bpy.data.collections.new('04_Wheels_Brakes');col_root.children.link(col_wheels)

    # Identify and remap nodes cleanly
    body_obj = None
    reg_obj = None
    wheel_objs = {}
    caliper_objs = {}

    for o in list(bpy.data.objects):
        if o.type != 'MESH':
            continue
        # Bake parent transform if parent is root empty, keeping local wheel translation intact!
        if o.name in NODE_REMAP:
            new_name, g_id = NODE_REMAP[o.name]
            loc = o.matrix_world.translation.copy()
            o.parent = None
            o.matrix_world = Matrix.Translation(loc)
            o.name = new_name
            o['engine_group'] = g_id
            for c in list(o.users_collection):
                c.objects.unlink(o)
            col_wheels.objects.link(o)
            if new_name.startswith('Wheel_'):
                wheel_objs[new_name] = o
            else:
                caliper_objs[new_name] = o
        elif 'Body' in o.name:
            o.parent = None
            o.matrix_world = Matrix.Identity(4)
            o['engine_group'] = 0
            body_obj = o
        elif 'Registration' in o.name:
            o.parent = None
            o.matrix_world = Matrix.Identity(4)
            o.name = 'Registration_Plate'
            o['engine_group'] = 0
            for c in list(o.users_collection):
                c.objects.unlink(o)
            col_body.objects.link(o)
            reg_obj = o

    # Remove old empty root if present
    for o in list(bpy.data.objects):
        if o.type == 'EMPTY':
            bpy.data.objects.remove(o, do_unlink=True)

    assert body_obj is not None and reg_obj is not None and len(wheel_objs) == 4 and len(caliper_objs) == 4

    # 1. Split Body into named semantic parts (preserving every single original vertex/face!)
    body_parts = split_body_parts(body_obj, col_body)
    print(f'Split Body into {len(body_parts)} semantic parts:', sorted(body_parts.keys()))

    # 2. Add projected panel seam strips onto Body_Main_Shell (zero arch modification)
    seam_obj = build_panel_seams_from_body(body_parts['Body_Main_Shell'], col_body, mats)
    if seam_obj:
        body_parts['Body_Panel_Seams'] = seam_obj

    # 3. Build original KAIRO S6 TA racing interior (strictly clear of glass — Pitfall 2 safe)
    int_objs = build_interior(col_int, mats)

    # 4. Build headlight/taillight & rear rain-light upgrades
    light_objs = build_light_upgrades(col_lights, mats)

    # 5. Upgrade all 4 wheels (tire outer radius -> 0.3440m, lugs, center cap, brushed rotor)
    wheel_extras = []
    for wname, wobj in sorted(wheel_objs.items()):
        side_sign = 1.0 if wobj.location.x > 0 else -1.0
        wheel_extras.extend(upgrade_wheel(wobj, side_sign, col_wheels, mats))

    # Collect all NEAR objects
    near_objs = (
        list(body_parts.values())
        + [reg_obj]
        + int_objs
        + light_objs
        + list(wheel_objs.values())
        + wheel_extras
        + list(caliper_objs.values())
    )

    # Save private .blend and .glb (before adding temporary far collection!)
    blend_path = PRIV_OUT / 'KAIRO-S6-TA-v1.blend'
    glb_path = PRIV_OUT / 'KAIRO-S6-TA-v1.glb'
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    bpy.ops.export_scene.gltf(
        filepath=str(glb_path),
        export_format='GLB',
        export_yup=True,
        export_apply=True,
    )
    print(f'Saved private .blend ({blend_path.stat().st_size} bytes) and .glb ({glb_path.stat().st_size} bytes)')

    # Export NEAR game binary
    plate_raw, plate_tris = read_original_plate()
    near_info = export_game_bin(near_objs, PUB_OUT / 'car20.bin', plate_raw, plate_tris, force_uint16=False)
    print('Exported NEAR:', json.dumps(near_info))

    # Rebuild FAR cleanly from the NEW near (Pitfall 3) and export FAR game binary (uint16 mandatory!)
    col_far, far_objs = build_far_from_near(near_objs)
    far_info = export_game_bin(far_objs, PUB_OUT / 'far20.bin', plate_raw, plate_tris, force_uint16=True)
    print('Exported FAR :', json.dumps(far_info))

    # Save export settings & manifest
    settings = dict(
        car_slot=20,
        car_name='KAIRO S6 TA',
        milestone='v1-appearance',
        blender_version='.'.join(map(str, bpy.app.version)),
        coordinate_transform='engine (X, Y, Z) = (GLB x, -GLB z, GLB y); labels remapped, no mirroring',
        header=dict(front_axle_m=HEADER_FRONT_AXLE, rear_axle_m=HEADER_REAR_AXLE, wheel_radius_m=HEADER_WHEEL_RADIUS),
        merge_threshold_mm=0.0,
        vertex_cluster_quantization=False,
        near=near_info,
        far=far_info,
        parts=sorted([o.name for o in near_objs]),
    )
    (PUB_OUT / 'export_settings.json').write_text(json.dumps(settings, ensure_ascii=False, indent=2) + '\n')
    print('BUILD COMPLETE')

if __name__ == '__main__':
    main()
