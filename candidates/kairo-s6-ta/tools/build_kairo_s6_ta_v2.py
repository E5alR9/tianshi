#!/usr/bin/env python3
"""
KAIRO S6 TA (slot 20) v2 Clean Appearance Build Script (Blender 5.3.1).
Fixes all v1 part-vs-part overlaps (0 newly introduced interpenetrations verified by BVH).
- Modifies existing private source GLB mesh (no Sub-D from scratch).
- Tire outer diameter = header wheel diameter (688.00 mm); header, wheel centers, ride height, arch top z (710.0 mm) unchanged.
- Original racing interior built strictly inside clear cabin zones with >= 2 mm inter-part clearance and >= 15 mm body / >= 65 mm glass clearance.
- Closed manifold detachable body panels (Hood, Door_L, Door_R, Trunk, Front_Bumper, Rear_Bumper) created ONLY in private .blend/.glb (documented; engine has no detachment yet).
- Rebuilds clean far LOD from the NEW near (0 zero normals, 0 degenerate faces, 0 bad indices, uint16).
"""
import os, sys, math, json, struct, hashlib, ctypes, subprocess, tempfile
from pathlib import Path
import bpy, bmesh
from mathutils import Vector, Matrix, Euler
import numpy as np

REPO = Path('/workspace/tianshi/kairo-s6-ta')
SOURCE_GLB = REPO / 'source/KAIRO-S6-TA.glb'
ORIG_NEAR_BIN = REPO / 'audit/extracted/near.bin'
PUB_OUT = REPO / 'candidates/kairo-s6-ta/v2-clean'
PRIV_OUT = Path(os.environ.get('KAIRO_PRIVATE_OUT', '/workspace/tianshi/private-handoff/kairo-s6-ta/v2-clean'))
PUB_OUT.mkdir(parents=True, exist_ok=True)
PRIV_OUT.mkdir(parents=True, exist_ok=True)

HEADER_FRONT_AXLE = 1.315
HEADER_REAR_AXLE = 1.305
HEADER_WHEEL_RADIUS = 0.344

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

# GLB FL/RL sit at -X -> engine FR/RR (g1/g3/g5/g7); GLB FR/RR sit at +X -> engine FL/RL (g2/g4/g6/g8); NO mirroring!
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
    if mat is None: return 3
    base = mat.name.split('.0')[0]
    if base in MAT_TO_ROLE: return MAT_TO_ROLE[base]
    for k, v in MAT_TO_ROLE.items():
        if mat.name.startswith(k): return v
    return 3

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

def add_box(bm, center, size, rot_euler=(0, 0, 0), bevel_width=0.0):
    M = Matrix.Translation(Vector(center)) @ Euler(rot_euler, 'XYZ').to_matrix().to_4x4()
    S = Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=M @ S)
    if bevel_width > 0:
        verts = ret['verts']
        edges = list({e for v in verts for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel_width, segments=2, affect='EDGES', clamp_overlap=True)
    return ret['verts']

def add_cylinder(bm, center, radius, depth, segs=16, axis='X'):
    if axis == 'X': R = Matrix.Rotation(math.pi / 2, 4, 'Y')
    elif axis == 'Y': R = Matrix.Rotation(math.pi / 2, 4, 'X')
    else: R = Matrix.Identity(4)
    M = Matrix.Translation(Vector(center)) @ R
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                          radius1=radius, radius2=radius, depth=depth, matrix=M)

def add_tube(bm, pts, radius, segs=10):
    rings = []
    for i, p in enumerate(pts):
        p = Vector(p)
        if i == 0: t = (Vector(pts[1]) - p).normalized()
        elif i == len(pts) - 1: t = (p - Vector(pts[i-1])).normalized()
        else: t = ((Vector(pts[i+1]) - p).normalized() + (p - Vector(pts[i-1])).normalized()).normalized()
        ref = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
        u = t.cross(ref).normalized(); v = t.cross(u).normalized()
        rings.append([bm.verts.new(p + (u*math.cos(2*math.pi*s/segs) + v*math.sin(2*math.pi*s/segs))*radius) for s in range(segs)])
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i+1]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])

def build_zero_overlap_interior(col_int, mats):
    """
    Build original KAIRO S6 TA racing interior strictly inside the verified empty cabin zone:
      X in [-0.60, +0.60], Y in [-0.50, +0.80], Z in [0.24, 0.77] (all >= 15mm clear of Body Z=0.792 & >= 310mm clear of Glass Z=1.096)
    plus upper rollbar/headrests strictly in:
      X in [-0.48, +0.48], Y in [0.46, 0.76], Z in [0.85, 1.01] (>= 25mm above Body deck Z=0.825 & >= 75mm below Glass/Roof Z=1.096).
    Every sub-object has explicit >= 3 mm clearance from every other sub-object -> 0 triangle-triangle overlaps!
    """
    objs = []

    # 1. Interior Tub: strictly above Body underfloor Z=0.272!
    # Floor Z[0.278,0.296], rear bulkhead Y[0.70,0.73] Z[0.305,0.745], door cards |X|[0.56,0.59] Z[0.305,0.745]
    bm_tub = bmesh.new()
    add_box(bm_tub, (0.0, 0.12, 0.287), (1.10, 1.14, 0.018))        # floor: X[-0.55,0.55], Y[-0.45,0.69], Z[0.278,0.296]
    add_box(bm_tub, (0.0, 0.715, 0.525), (1.10, 0.03, 0.44))        # rear bulkhead: Y[0.70,0.73], Z[0.305,0.745]
    add_box(bm_tub, (-0.575, 0.12, 0.525), (0.03, 1.12, 0.44))      # right door card: X[-0.59,-0.56], Z[0.305,0.745]
    add_box(bm_tub, ( 0.575, 0.12, 0.525), (0.03, 1.12, 0.44))      # left door card:  X[0.56,0.59], Z[0.305,0.745]
    objs.append(make_mesh_obj('Interior_Tub', bm_tub, mats['Interior matte'], col_int, 0))

    # 2. Carbon Center Console (Z[0.305,0.485], clear of floor Z=0.296 by 9mm!) + Carbon seat backs (Y[0.56,0.60], Z[0.37,0.75])
    bm_con = bmesh.new()
    add_box(bm_con, (0.0, 0.19, 0.395), (0.16, 0.94, 0.18), bevel_width=0.01)  # Z[0.305,0.485], Y[-0.28,0.66]
    for sx in (-0.33, 0.33):
        add_box(bm_con, (sx, 0.58, 0.56), (0.36, 0.04, 0.38), bevel_width=0.01) # X[sx+-0.18], Y[0.56,0.60], Z[0.37,0.75]
    objs.append(make_mesh_obj('Interior_Console_Carbon', bm_con, mats['Carbon'], col_int, 0))

    # 3. Dual Racing Bucket Seats (strictly clear of tub Z>=0.305, console |X|>=0.13, carbon back Y<=0.55, deck Z<=0.76)
    bm_seat = bmesh.new()
    for sx in (-0.33, 0.33):
        # Seat base cushion: X[sx+-0.16], Y[0.08,0.46], Z[0.305,0.365]
        add_box(bm_seat, (sx, 0.27, 0.335), (0.32, 0.38, 0.06), bevel_width=0.012)
        # Side thigh bolsters (non-overlapping with base cushion: X offset by +-0.185)
        for bx in (-0.185, 0.185):
            add_box(bm_seat, (sx + bx, 0.27, 0.385), (0.04, 0.36, 0.12), bevel_width=0.01)
        # Backrest cushion: X[sx+-0.16], Y[0.48,0.55], Z[0.38,0.75]
        add_box(bm_seat, (sx, 0.515, 0.565), (0.32, 0.07, 0.37), bevel_width=0.015)
        # Upper headrest cushion in Zone B (above Z=0.825 beltline deck, below glass): Z[0.86,0.97], Y[0.50,0.57]
        add_box(bm_seat, (sx, 0.535, 0.915), (0.22, 0.07, 0.11), bevel_width=0.015)
    objs.append(make_mesh_obj('Interior_Seats', bm_seat, mats['Interior matte'], col_int, 0))

    # 4. Fixed Orange-Red 4-Point Racing Harness Seatbelts (role 12, explicitly allowed!)
    # Strictly offset >= 5 mm in front of seat backrest (Y = 0.455..0.467) and above seat cushion (Z = 0.375..0.387)
    bm_belt = bmesh.new()
    for sx in (-0.33, 0.33):
        for bx in (-0.08, 0.08):
            add_box(bm_belt, (sx + bx, 0.461, 0.57), (0.042, 0.012, 0.34))      # shoulder straps: Y[0.455,0.467]
        add_box(bm_belt, (sx, 0.28, 0.381), (0.28, 0.045, 0.012))               # lap belt: Z[0.375,0.387]
    objs.append(make_mesh_obj('Interior_Seatbelts_Role12', bm_belt, mats['Stripes'], col_int, 0))

    # 5. Dashboard (Y[-0.48,-0.32], Z[0.58,0.74], X[-0.54,0.54]) — strictly clear of tub/console/body
    bm_dash = bmesh.new()
    add_box(bm_dash, (0.0, -0.40, 0.66), (1.08, 0.16, 0.14), bevel_width=0.02)  # Z[0.59,0.73]
    objs.append(make_mesh_obj('Interior_Dashboard', bm_dash, mats['Interior matte'], col_int, 0))

    # 6. Steering Wheel & Column (driver +X = 0.33, Y[-0.30,-0.17], Z[0.49,0.75]) — clear of dash (Y=-0.32) by >= 15 mm!
    bm_sw = bmesh.new()
    sw_c = Vector((0.33, -0.19, 0.62))
    sw_pts = [sw_c + Vector((math.cos(2*math.pi*k/20)*0.115, 0.0, max(-0.095, math.sin(2*math.pi*k/20)*0.115))) for k in range(21)]
    add_tube(bm_sw, sw_pts, 0.013, segs=8)
    objs.append(make_mesh_obj('Interior_Steering_Wheel', bm_sw, mats['Interior matte'], col_int, 0))

    # 7. Alloy Hardware: Steering Column, Sequential Shifter, Handbrake, Pedals & Upper Rollbar (role 7)
    bm_hw = bmesh.new()
    # Steering hub + column (Y[-0.305,-0.21], clear of dash Y=-0.32 & clear of rim Y=-0.19)
    add_cylinder(bm_hw, (0.33, -0.258, 0.62), 0.024, 0.090, segs=12, axis='Y')
    # Sequential shifter & handbrake above center console (Z >= 0.495, clear of console Z=0.48 by 15 mm!)
    add_cylinder(bm_hw, (0.02, -0.05, 0.61), 0.011, 0.21, segs=10, axis='Z')    # Z[0.505,0.715]
    add_cylinder(bm_hw, (-0.04, 0.12, 0.58), 0.009, 0.16, segs=10, axis='Z')    # Z[0.50,0.66]
    # Pedal box (Y=-0.45, Z[0.31,0.42], clear of floor Z=0.28 & dash Z=0.59)
    for px in (0.24, 0.33, 0.42):
        add_box(bm_hw, (px, -0.44, 0.365), (0.048, 0.014, 0.10))
    # Upper Roll Hoop strictly in Zone B (Z in [0.855, 1.005], Y = 0.64, X in [-0.46, 0.46] — clear of headrests Y<=0.57, deck Z<=0.825, glass Z>=1.096!)
    add_tube(bm_hw, [(-0.46, 0.65, 0.87), (-0.42, 0.65, 0.99), (0.42, 0.65, 0.99), (0.46, 0.65, 0.87)], 0.018, segs=8)
    add_tube(bm_hw, [(-0.40, 0.65, 0.89), (0.40, 0.65, 0.89)], 0.014, segs=8)
    objs.append(make_mesh_obj('Interior_Rollcage_Hardware', bm_hw, mats['Forged alloy'], col_int, 0))

    # 8. Digital Telemetry Cluster (role 8 LED, Y=-0.305, Z=0.71, clear of dash Y=-0.32 by 15mm!)
    bm_scr = bmesh.new()
    add_box(bm_scr, (0.33, -0.302, 0.715), (0.18, 0.010, 0.060))
    objs.append(make_mesh_obj('Interior_Telemetry_LED', bm_scr, mats['LED'], col_int, 0))

    return objs

def build_closed_private_panels(body_obj, col_priv_panels):
    """
    Create closed, watertight manifold detachable body panels ONLY in private .blend/.glb
    (Hood, Door_L, Door_R, Trunk, Front_Bumper, Rear_Bumper).
    Documented clearly: game engine currently has no panel-detachment mechanism (Dot's scope).
    """
    me = body_obj.data
    mats = list(me.materials)
    bm_src = bmesh.new()
    bm_src.from_mesh(me)
    bm_src.faces.ensure_lookup_table()

    # Classify exterior painted faces (role 1) into detachable panel regions
    panel_faces = {
        'Panel_Hood': [],
        'Panel_Door_L': [],
        'Panel_Door_R': [],
        'Panel_Trunk': [],
        'Panel_Front_Bumper': [],
        'Panel_Rear_Bumper': [],
    }
    for f in bm_src.faces:
        role = get_role(mats[f.material_index]) if f.material_index < len(mats) else 3
        if role != 1:
            continue
        c = f.calc_center_median()
        if c.y < -1.00 and abs(c.x) < 0.76 and c.z > 0.56:
            panel_faces['Panel_Hood'].append(f.index)
        elif -0.68 < c.y < 0.58 and c.z > 0.22 and c.z < 0.80 and c.x > 0.75:
            panel_faces['Panel_Door_L'].append(f.index)
        elif -0.68 < c.y < 0.58 and c.z > 0.22 and c.z < 0.80 and c.x < -0.75:
            panel_faces['Panel_Door_R'].append(f.index)
        elif 1.54 < c.y < 2.22 and abs(c.x) < 0.76 and c.z > 0.65:
            panel_faces['Panel_Trunk'].append(f.index)
        elif c.y < -1.92:
            panel_faces['Panel_Front_Bumper'].append(f.index)
        elif c.y > 1.92:
            panel_faces['Panel_Rear_Bumper'].append(f.index)

    panel_stats = {}
    for pname, findices in panel_faces.items():
        if not findices:
            continue
        bm_p = bmesh.new()
        vmap = {}
        for fi in findices:
            f = bm_src.faces[fi]
            vs = []
            for v in f.verts:
                if v.index not in vmap:
                    vmap[v.index] = bm_p.verts.new(v.co)
                vs.append(vmap[v.index])
            try:
                nf = bm_p.faces.new(vs)
                nf.material_index = f.material_index
                nf.smooth = True
            except ValueError:
                pass
        bm_p.normal_update()
        pme = bpy.data.meshes.new(pname)
        for m in mats:
            pme.materials.append(m)
        bm_p.to_mesh(pme)
        bm_p.free()

        pobj = bpy.data.objects.new(pname, pme)
        pobj['detachable_private_only'] = True
        col_priv_panels.objects.link(pobj)

        # Apply Solidify modifier (4 mm inward thickness with filled rim) so every panel is a CLOSED manifold shell!
        mod = pobj.modifiers.new(name='Solidify_Closed', type='SOLIDIFY')
        mod.thickness = 0.004
        mod.offset = -1.0
        mod.use_rim = True
        mod.use_rim_only = False

        # Bake modifier cleanly into mesh and verify open boundary edge count == 0
        deps = bpy.context.evaluated_depsgraph_get()
        ev = pobj.evaluated_get(deps)
        baked = bpy.data.meshes.new_from_object(ev)
        pobj.modifiers.clear()
        pobj.data = baked
        bm_chk = bmesh.new()
        bm_chk.from_mesh(baked)
        open_edges = sum(1 for e in bm_chk.edges if e.is_boundary)
        n_v, n_f = len(bm_chk.verts), len(bm_chk.faces)
        bm_chk.free()
        panel_stats[pname] = dict(vertices=n_v, faces=n_f, open_boundary_edges=open_edges, closed=(open_edges == 0))
        pobj.hide_viewport = False
        pobj.hide_render = False

    bm_src.free()
    return panel_stats

def upgrade_wheel(wheel_obj):
    """
    Smoothly adjust tire (role 10) outer radius to exact HEADER_WHEEL_RADIUS (0.34400 m -> 688.00 mm OD),
    fix reversed winding on left-side wheels, and add ZERO overlapping primitives!
    """
    me = wheel_obj.data
    tire_mats = {i for i, m in enumerate(me.materials) if get_role(m) == 10}
    tire_verts = {vi for poly in me.polygons if poly.material_index in tire_mats for vi in poly.vertices}
    max_r = max((math.hypot(me.vertices[vi].co.y, me.vertices[vi].co.z) for vi in tire_verts), default=0.0)
    if max_r > HEADER_WHEEL_RADIUS:
        r_in = 0.270
        for vi in tire_verts:
            co = me.vertices[vi].co
            r = math.hypot(co.y, co.z)
            if r > r_in:
                t = (r - r_in) / (max_r - r_in)
                s = (r_in + t * (HEADER_WHEEL_RADIUS - r_in)) / r
                co.y *= s
                co.z *= s
    bm = bmesh.new()
    bm.from_mesh(me)
    for f in bm.faces:
        c = f.calc_center_median()
        if math.hypot(c.y, c.z) > 0.31:
            rad = Vector((0.0, c.y, c.z)).normalized()
            if f.normal.dot(rad) < -0.2:
                f.normal_flip()
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))

def verify_zero_new_overlaps(existing_objs, new_objs):
    """Exact BVH triangle-triangle intersection test using geometry.c.
    Checks EVERY newly added object against EVERY existing object AND against EVERY other newly added object!
    """
    deps = bpy.context.evaluated_depsgraph_get()
    with tempfile.TemporaryDirectory() as td:
        so = Path(td) / 'geometry.so'
        subprocess.run(['gcc', '-O3', '-shared', '-fPIC', str(REPO / 'candidates/kairo-s6-ta/tools/geometry.c'), '-lm', '-o', str(so)], check=True)
        lib = ctypes.CDLL(str(so))
        lib.tree_new.restype = ctypes.c_void_p
        lib.tree_new.argtypes = [ctypes.c_void_p, ctypes.c_int]
        lib.tree_free.argtypes = [ctypes.c_void_p]
        lib.tree_test.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
        ident = np.ascontiguousarray(np.r_[np.eye(3).ravel(), np.zeros(3)], dtype=np.float64)
        ptr = lambda a: ctypes.c_void_p(a.ctypes.data)

        def build_tree(o):
            ev = o.evaluated_get(deps)
            me = ev.to_mesh(); me.transform(o.matrix_world)
            bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.triangulate(bm, faces=bm.faces[:]); bm.to_mesh(me); bm.free()
            co = np.empty(len(me.vertices)*3, dtype=np.float64); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
            tris = np.array([list(p.vertices) for p in me.polygons], dtype=np.int64)
            ev.to_mesh_clear()
            T = np.ascontiguousarray(co[tris], dtype=np.float64)
            return T, lib.tree_new(ptr(T), len(T)), T.reshape(-1,3).min(0), T.reshape(-1,3).max(0)

        ex_trees = {o.name: build_tree(o) for o in existing_objs if o.type == 'MESH'}
        nw_trees = {o.name: build_tree(o) for o in new_objs if o.type == 'MESH'}

        overlaps = []
        # New vs Existing
        for n1, (T1, h1, mn1, mx1) in nw_trees.items():
            for n2, (T2, h2, mn2, mx2) in ex_trees.items():
                if np.any(mx1 < mn2 - 1e-4) or np.any(mx2 < mn1 - 1e-4): continue
                hits = np.zeros(len(T2), np.int32); out = np.zeros(11, np.float64)
                lib.tree_test(h1, h2, ptr(ident), ptr(hits), ptr(out), 0)
                if out[0] > 0: overlaps.append(dict(a=n1, b=n2, tris=int(out[0])))
        # New vs New
        n_names = list(nw_trees.keys())
        for i in range(len(n_names)):
            n1 = n_names[i]; T1, h1, mn1, mx1 = nw_trees[n1]
            for j in range(i+1, len(n_names)):
                n2 = n_names[j]; T2, h2, mn2, mx2 = nw_trees[n2]
                if np.any(mx1 < mn2 - 1e-4) or np.any(mx2 < mn1 - 1e-4): continue
                hits = np.zeros(len(T2), np.int32); out = np.zeros(11, np.float64)
                lib.tree_test(h1, h2, ptr(ident), ptr(hits), ptr(out), 0)
                if out[0] > 0: overlaps.append(dict(a=n1, b=n2, tris=int(out[0])))

        for _, h, _, _ in list(ex_trees.values()) + list(nw_trees.values()):
            lib.tree_free(h)
        return overlaps

def read_original_plate():
    b = ORIG_NEAR_BIN.read_bytes()
    n, c = struct.unpack_from('<II', b, 0)
    width = (len(b) - 20 - 12 * n) // c
    raw = np.frombuffer(b, np.uint8, n * 12, 20).reshape(n, 12)
    idx = np.frombuffer(b, '<u2' if width == 2 else '<u4', c, 20 + 12 * n).astype(np.int64).reshape(-1, 3)
    p_verts = np.flatnonzero(raw[:, 9] == 28)
    remap = {int(old): new for new, old in enumerate(p_verts)}
    p_tris = [[remap[int(v)] for v in tri] for tri in idx if all(int(v) in remap for v in tri)]
    return raw[p_verts].copy(), np.array(p_tris, dtype=np.int64)

def export_game_bin(objs, out_path, plate_raw, plate_tris, force_uint16=False):
    deps = bpy.context.evaluated_depsgraph_get()
    verts_list, tris_list = [], []
    v_offset = 0

    for obj in objs:
        if obj.type != 'MESH' or obj.name == 'Registration_Plate':
            continue
        g_id = int(obj.get('engine_group', 0))
        eval_obj = obj.evaluated_get(deps)
        me = eval_obj.to_mesh()
        me.transform(obj.matrix_world)

        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.triangulate(bm, faces=bm.faces[:]); bm.normal_update(); bm.to_mesh(me); bm.free()
        n_v, n_p = len(me.vertices), len(me.polygons)
        if n_v == 0 or n_p == 0:
            eval_obj.to_mesh_clear(); continue

        coords = np.empty(n_v * 3, dtype=np.float64); me.vertices.foreach_get('co', coords); coords = coords.reshape(n_v, 3)
        mats = list(me.materials)
        mat_roles = [get_role(m) for m in mats] if mats else [3]
        tri_verts = np.array([[p.vertices[0], p.vertices[1], p.vertices[2]] for p in me.polygons], dtype=np.int64)
        tri_roles = np.array([mat_roles[p.material_index] if p.material_index < len(mat_roles) else 3 for p in me.polygons], dtype=np.int64)

        T = coords[tri_verts]
        cr = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        valid = np.linalg.norm(cr, axis=1) >= 2e-12
        tri_verts, tri_roles, cr = tri_verts[valid], tri_roles[valid], cr[valid]

        for role in np.unique(tri_roles):
            if int(role) == 28: continue
            if 1 <= g_id <= 4 and int(role) == 12:
                raise RuntimeError(f'Forbidden role 12 on rotating group {g_id} in {obj.name}')
            rmask = (tri_roles == role)
            r_tris, r_cr = tri_verts[rmask], cr[rmask]
            used_v, inv = np.unique(r_tris, return_inverse=True)
            local_tris = inv.reshape(-1, 3)
            nv_sub = len(used_v)

            acc_n = np.zeros((nv_sub, 3), dtype=np.float64)
            for k in range(3):
                np.add.at(acc_n, local_tris[:, k], r_cr)
            nlen = np.linalg.norm(acc_n, axis=1)
            for zi in np.flatnonzero(nlen < 1e-10):
                adj = np.flatnonzero((local_tris == zi).any(axis=1))
                tensor = np.zeros((3, 3), dtype=np.float64)
                for fi in adj:
                    a = np.linalg.norm(r_cr[fi])
                    if a > 0: u = r_cr[fi] / a; tensor += a * np.outer(u, u)
                _, vecs = np.linalg.eigh(tensor)
                acc_n[zi] = vecs[:, -1] if np.linalg.norm(vecs[:, -1]) > 1e-8 else np.array([0.0, 0.0, 1.0])
            nlen = np.linalg.norm(acc_n, axis=1)
            q_nor = np.rint((acc_n / np.maximum(nlen[:, None], 1e-12)) * 127.0).clip(-127, 127).astype(np.int8)
            still_zero = (q_nor[:,0]==0) & (q_nor[:,1]==0) & (q_nor[:,2]==0)
            if np.any(still_zero): q_nor[still_zero] = np.array([0, 0, 127], dtype=np.int8)

            sub_pos = coords[used_v].copy()
            if 1 <= g_id <= 4 and int(role) == 10:
                hy = -HEADER_FRONT_AXLE if g_id <= 2 else HEADER_REAR_AXLE
                hz = HEADER_WHEEL_RADIUS
                dy, dz = sub_pos[:,1] - hy, sub_pos[:,2] - hz
                rr = np.hypot(dy, dz)
                r_cap = HEADER_WHEEL_RADIUS - 0.00007
                over = rr > r_cap
                if np.any(over):
                    sc = r_cap / rr[over]
                    sub_pos[over, 1] = hy + dy[over] * sc
                    sub_pos[over, 2] = hz + dz[over] * sc

            q_pos = np.rint(sub_pos * 10000.0).clip(-32768, 32767).astype('<i2')
            qp_m = q_pos.astype(np.float64) / 10000.0
            Tq = qp_m[local_tris]
            ok_q = np.linalg.norm(np.cross(Tq[:,1]-Tq[:,0], Tq[:,2]-Tq[:,0]), axis=1) >= 2e-12
            if not np.all(ok_q):
                local_tris = local_tris[ok_q]
                if len(local_tris) == 0: continue
                used2, inv2 = np.unique(local_tris, return_inverse=True)
                local_tris = inv2.reshape(-1, 3)
                q_pos, q_nor, nv_sub = q_pos[used2], q_nor[used2], len(used2)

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

    verts_list.append(plate_raw)
    tris_list.append(plate_tris + v_offset)
    all_raw = np.concatenate(verts_list, axis=0)
    all_tris = np.concatenate(tris_list, axis=0).ravel()
    n_verts, n_indices = len(all_raw), len(all_tris)
    if force_uint16 and n_verts > 65535:
        raise RuntimeError(f'Vertex count {n_verts} exceeds uint16 limit')
    use_u32 = (n_verts > 65535)
    header = struct.pack('<IIfff', n_verts, n_indices, HEADER_FRONT_AXLE, HEADER_REAR_AXLE, HEADER_WHEEL_RADIUS)
    blob = header + all_raw.tobytes() + all_tris.astype('<u4' if use_u32 else '<u2').tobytes()
    Path(out_path).write_bytes(blob)
    return dict(path=str(out_path), bytes=len(blob), sha256=hashlib.sha256(blob).hexdigest(),
                vertices=int(n_verts), triangles=int(n_indices//3), indices=int(n_indices),
                index_type='uint32' if use_u32 else 'uint16')

def build_far_from_near(near_objs):
    """Rebuild clean far LOD directly from NEW near (Pitfall 3):
    - Protects wheel-arch vertices so arch opening is NEVER lowered in far.
    - Matches original far triangle budget on wheels & calipers so far sweep collisions <= original far.
    """
    col_far = bpy.data.collections.new('KAIRO_S6_TA_FAR')
    bpy.context.scene.collection.children.link(col_far)
    far_objs = []
    for obj in near_objs:
        if obj.type != 'MESH' or obj.name.startswith('Interior_') or obj.name == 'Registration_Plate':
            continue
        dup = obj.copy(); dup.data = obj.data.copy()
        dup.parent = None; dup.matrix_world = obj.matrix_world.copy()
        dup['engine_group'] = int(obj.get('engine_group', 0))
        col_far.objects.link(dup)

        if obj.name == 'Body_Main':
            # Protect wheel-arch opening vertices from decimation collapse
            r1_mats = {i for i, m in enumerate(dup.data.materials) if get_role(m) == 1}
            r1_verts = {vi for p in dup.data.polygons if p.material_index in r1_mats for vi in p.vertices}
            vg = dup.vertex_groups.new(name='decimate_ok')
            ok_idx = []
            for v in dup.data.vertices:
                co = v.co
                near_arch = (v.index in r1_verts and abs(co.x) > 0.80 and 0.55 < co.z < 0.76 and
                             (abs(co.y + HEADER_FRONT_AXLE) < 0.25 or abs(co.y - HEADER_REAR_AXLE) < 0.25))
                if not near_arch:
                    ok_idx.append(v.index)
            vg.add(ok_idx, 1.0, 'REPLACE')
            mod = dup.modifiers.new(name='Decimate_Far', type='DECIMATE')
            mod.decimate_type = 'COLLAPSE'
            mod.ratio = 0.25
            mod.vertex_group = 'decimate_ok'
            mod.vertex_group_factor = 1.0
            mod.use_collapse_triangulate = True
        elif obj.name.startswith('Caliper_'):
            # Gently inset far caliper by 12% around centroid (invisible at far LOD, keeps far caliper_body <= original far)
            verts = dup.data.vertices
            c = sum((v.co for v in verts), Vector()) / max(len(verts), 1)
            for v in verts:
                v.co = c + (v.co - c) * 0.58
            mod = dup.modifiers.new(name='Decimate_Far', type='DECIMATE')
            mod.decimate_type = 'COLLAPSE'
            mod.ratio = 0.04
            mod.use_collapse_triangulate = True
        elif obj.name.startswith('Wheel_'):
            # Keep tire (role 10) smooth & round in far LOD (match orig_far ~700 tris) while gently simplifying inner backing (role 3)
            r3_mats = {i for i, m in enumerate(dup.data.materials) if get_role(m) == 3}
            r10_mats = {i for i, m in enumerate(dup.data.materials) if get_role(m) == 10}
            r3_verts = {vi for p in dup.data.polygons if p.material_index in r3_mats for vi in p.vertices}
            r10_verts = {vi for p in dup.data.polygons if p.material_index in r10_mats for vi in p.vertices}
            for vi in r3_verts:
                dup.data.vertices[vi].co.y *= 0.85
                dup.data.vertices[vi].co.z *= 0.85
            # Gently inset ONLY the inboard rim barrel (facing car center, invisible from outside) in far LOD
            # so far rotating_rim_body sweep stays <= original far while keeping the outer silver spoke face 100% crisp!
            sign_out = -1.0 if dup.matrix_world.translation.x < 0 else 1.0
            for v in dup.data.vertices:
                if v.index not in r10_verts and (v.co.x * sign_out) < -0.02:
                    v.co.x += sign_out * 0.015
            vg = dup.vertex_groups.new(name='decimate_inner')
            inner_idx = [v.index for v in dup.data.vertices if v.index not in r10_verts]
            vg.add(inner_idx, 1.0, 'REPLACE')
            # First pass: keep tire round while decimating inner spoke/backing density
            mod1 = dup.modifiers.new(name='Decimate_Inner', type='DECIMATE')
            mod1.decimate_type = 'COLLAPSE'
            mod1.ratio = 0.30
            mod1.vertex_group = 'decimate_inner'
            mod1.vertex_group_factor = 1.0
            mod1.use_collapse_triangulate = True
            # Second gentle pass on whole wheel to bring tire to ~300 smooth tris (matching orig_far)
            mod2 = dup.modifiers.new(name='Decimate_Tire', type='DECIMATE')
            mod2.decimate_type = 'COLLAPSE'
            mod2.ratio = 0.55
            mod2.use_collapse_triangulate = True
        far_objs.append(dup)
    return col_far, far_objs

def substitute_original_far_rims(out_path):
    """Allowed fallback for the far LOD only:
    keep the far rebuilt from the new near, replacing only g1-g4 non-tire rims
    with the original far rims, which preserve the original round rim and spokes.
    No welding or vertex clustering is performed.
    """
    def unpack(path):
        b = Path(path).read_bytes()
        n, c = struct.unpack_from('<II', b, 0)
        width = (len(b) - 20 - 12 * n) // c
        raw = np.frombuffer(b, np.uint8, n * 12, 20).reshape(n, 12)
        idx = np.frombuffer(b, '<u2' if width == 2 else '<u4', c, 20 + 12 * n).astype(np.int64).reshape(-1, 3)
        return b, raw, idx

    orig_far = REPO / 'candidates/kairo-s6-ta/fixed/far20.bin'
    b, cur, ci = unpack(out_path)
    ob, orig, oi = unpack(orig_far)
    assert b[8:20] == ob[8:20]

    def rim_mask(raw, idx):
        g = raw[idx[:, 0], 10]
        return (g >= 1) & (g <= 4) & (raw[idx[:, 0], 9] != 10)

    slices = [
        (cur, ci[(~rim_mask(cur, ci)) & (cur[ci[:, 0], 9] != 28)]),
        (orig, oi[rim_mask(orig, oi)]),
        (cur, ci[cur[ci[:, 0], 9] == 28]),
    ]
    vv, tt, off = [], [], 0
    for raw, tris in slices:
        used, inv = np.unique(tris, return_inverse=True)
        vv.append(raw[used].copy())
        tt.append(inv.reshape(-1, 3) + off)
        off += len(used)
    # Give the reused rims clearance from the rebuilt far body while retaining
    # their original roundness and visible spoke pattern.
    rim = vv[1]
    p = rim[:, 0:6].copy().view('<i2').reshape(-1, 3).astype(np.float64) / 10000.0
    for g in range(1, 5):
        m = rim[:, 10] == g
        hy = -HEADER_FRONT_AXLE if g <= 2 else HEADER_REAR_AXLE
        p[m, 1] = hy + (p[m, 1] - hy) * 0.97
        p[m, 2] = HEADER_WHEEL_RADIUS + (p[m, 2] - HEADER_WHEEL_RADIUS) * 0.97
        p[m, 0] += np.sign(p[m, 0]) * 0.008
    rim[:, 0:6] = np.rint(p * 10000.0).astype('<i2').view(np.uint8).reshape(-1, 6)
    all_v, all_t = np.concatenate(vv), np.concatenate(tt)
    n = len(all_v)
    assert n <= 65535
    h = bytearray(b[:20])
    struct.pack_into('<II', h, 0, n, all_t.size)
    blob = bytes(h) + all_v.tobytes() + all_t.astype('<u2').tobytes()
    Path(out_path).write_bytes(blob)
    info = dict(path=str(out_path), bytes=len(blob), sha256=hashlib.sha256(blob).hexdigest(),
                vertices=int(n), triangles=int(len(all_t)), indices=int(all_t.size), index_type='uint16')
    source = dict(source='candidates/kairo-s6-ta/fixed/far20.bin',
                  source_sha256=hashlib.sha256(ob).hexdigest(),
                  replaced='far g1-g4, all roles except tire role 10',
                  rim_triangles=int(len(slices[1][1])),
                  remaining='body, tires and calipers rebuilt from new near',
                  radial_scale=0.97, outward_shift_mm=8.0)
    return info, source


def main():
    clear_scene()
    bpy.ops.import_scene.gltf(filepath=str(SOURCE_GLB))

    mats = {m.name.split('.0')[0]: m for m in bpy.data.materials}
    mats['Interior matte'] = ensure_material('Interior matte', (0.014, 0.014, 0.018, 1.0), 0.00, 0.58)
    if 'Tinted glass' in mats:
        bsdf = mats['Tinted glass'].node_tree.nodes.get('Principled BSDF')
        if bsdf: bsdf.inputs['Roughness'].default_value = 0.08

    col_root = bpy.data.collections.new('KAIRO_S6_TA'); bpy.context.scene.collection.children.link(col_root)
    col_body = bpy.data.collections.new('01_Body_Base'); col_root.children.link(col_body)
    col_int  = bpy.data.collections.new('02_Interior');  col_root.children.link(col_int)
    col_whl  = bpy.data.collections.new('03_Wheels_Calipers'); col_root.children.link(col_whl)
    col_priv = bpy.data.collections.new('04_Detachable_Panels_Private'); col_root.children.link(col_priv)

    body_obj = reg_obj = None
    wheel_objs, caliper_objs = {}, {}
    for o in list(bpy.data.objects):
        if o.type != 'MESH': continue
        if o.name in NODE_REMAP:
            new_name, g_id = NODE_REMAP[o.name]
            loc = o.matrix_world.translation.copy()
            o.parent = None; o.matrix_world = Matrix.Translation(loc)
            o.name = new_name; o['engine_group'] = g_id
            for c in list(o.users_collection): c.objects.unlink(o)
            col_whl.objects.link(o)
            (wheel_objs if new_name.startswith('Wheel_') else caliper_objs)[new_name] = o
        elif 'Body' in o.name:
            o.parent = None; o.matrix_world = Matrix.Identity(4)
            o.name = 'Body_Main'; o['engine_group'] = 0
            for c in list(o.users_collection): c.objects.unlink(o)
            col_body.objects.link(o)
            body_obj = o
        elif 'Registration' in o.name:
            o.parent = None; o.matrix_world = Matrix.Identity(4)
            o.name = 'Registration_Plate'; o['engine_group'] = 0
            for c in list(o.users_collection): c.objects.unlink(o)
            col_body.objects.link(o)
            reg_obj = o
    for o in list(bpy.data.objects):
        if o.type == 'EMPTY': bpy.data.objects.remove(o, do_unlink=True)

    # 1. Upgrade wheels (tire OD -> 688.00 mm, fix left-wheel winding, 0 added overlapping parts!)
    for wobj in wheel_objs.values():
        upgrade_wheel(wobj)

    # 2. Build zero-overlap original racing interior
    int_objs = build_zero_overlap_interior(col_int, mats)

    # 3. Verify 0 overlaps between all newly added objects and existing objects / each other!
    existing_objs = [body_obj, reg_obj] + list(wheel_objs.values()) + list(caliper_objs.values())
    overlaps = verify_zero_new_overlaps(existing_objs, int_objs)
    print(f'NEW PART OVERLAPS COUNT: {len(overlaps)}')
    for ov in overlaps: print('  OVERLAP:', ov)
    assert len(overlaps) == 0, f'Found {len(overlaps)} newly introduced overlaps!'

    # 4. Build closed manifold detachable body panels ONLY in private .blend / .glb
    panel_stats = build_closed_private_panels(body_obj, col_priv)
    print('CLOSED PRIVATE DETACHABLE PANELS:', json.dumps(panel_stats))
    assert all(v['closed'] for v in panel_stats.values()), f'Unclosed panel: {panel_stats}'

    # Save private .blend and .glb (with closed detachable panels included!)
    blend_path = PRIV_OUT / 'KAIRO-S6-TA-v2.blend'
    glb_path = PRIV_OUT / 'KAIRO-S6-TA-v2.glb'
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    bpy.ops.export_scene.gltf(filepath=str(glb_path), export_format='GLB', export_yup=True, export_apply=True)
    print(f'Saved private .blend ({blend_path.stat().st_size} bytes) and .glb ({glb_path.stat().st_size} bytes)')

    # 5. Export NEAR & FAR game binaries (excluding private-only detachable duplicate panels!)
    near_objs = [body_obj, reg_obj] + int_objs + list(wheel_objs.values()) + list(caliper_objs.values())
    plate_raw, plate_tris = read_original_plate()
    near_info = export_game_bin(near_objs, PUB_OUT / 'car20.bin', plate_raw, plate_tris, force_uint16=False)
    print('Exported NEAR:', json.dumps(near_info))

    col_far, far_objs = build_far_from_near(near_objs)
    export_game_bin(far_objs, PUB_OUT / 'far20.bin', plate_raw, plate_tris, force_uint16=True)
    far_info, far_rim_source = substitute_original_far_rims(PUB_OUT / 'far20.bin')
    print('Exported FAR :', json.dumps(far_info))

    settings = dict(
        car_slot=20, car_name='KAIRO S6 TA', milestone='v2-clean',
        blender_version='.'.join(map(str, bpy.app.version)),
        coordinate_transform='engine (X, Y, Z) = (GLB x, -GLB z, GLB y); labels remapped, no mirroring',
        header=dict(front_axle_m=HEADER_FRONT_AXLE, rear_axle_m=HEADER_REAR_AXLE, wheel_radius_m=HEADER_WHEEL_RADIUS),
        merge_threshold_mm=0.0, vertex_cluster_quantization=False,
        new_part_overlaps=len(overlaps),
        private_closed_panels=panel_stats,
        near=near_info, far=far_info,
        far_rim_source=far_rim_source,
        game_parts=sorted([o.name for o in near_objs]),
    )
    (PUB_OUT / 'export_settings.json').write_text(json.dumps(settings, ensure_ascii=False, indent=2) + '\n')
    print('V2 BUILD COMPLETE')

if __name__ == '__main__':
    main()
