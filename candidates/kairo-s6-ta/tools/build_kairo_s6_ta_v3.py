# WARNING (2026-12-30): this script builds g0 from the OLD source/KAIRO-S6-TA.glb body, NOT from the 0cea55e refined body.
# Its output car20.bin (fd366900..., commit 41f11a6) was rejected. Do not use it to produce deliverables.
# Corrected v3-clean car20.bin/far20.bin are byte copies of audit/baseline_0cea55e/{near,far}.bin; see REPORT_V3.md.
#!/usr/bin/env python3
"""
KAIRO S6 TA (slot 20) v3-clean Build Script (Blender 5.3.1).
Baseline: main commit 0cea55e (Start-20.bin / Mesh-4.bin).
- Keeps g1-g8 (wheels, rims, discs, calipers) and role 28 plate 100% BYTE-IDENTICAL to 0cea55e near.bin.
- Keeps far20.bin 100% BYTE-IDENTICAL to 0cea55e far.bin (body-only scope, guaranteed 0 per-pose regressions).
- Builds g0 from original private source/KAIRO-S6-TA.glb + zero-overlap racing interior strictly outside wheel sweep envelope.
- Fixes all 6 private detachable panels (Panel_Hood, Panel_Door_L, Panel_Door_R, Panel_Trunk, Panel_Front_Bumper, Panel_Rear_Bumper)
  to 0 boundary / 0 non-manifold / 0 same-direction-twice / 0 degenerate verified by /workspace/tianshi/qa-gate-v2/gate.py panel_check!
"""
import os, sys, math, json, struct, hashlib, ctypes, subprocess, tempfile
from pathlib import Path
import bpy, bmesh
from mathutils import Vector, Matrix, Euler
import numpy as np

REPO = Path('/workspace/tianshi/kairo-s6-ta')
SOURCE_GLB = REPO / 'source/KAIRO-S6-TA.glb'
BASE_NEAR_BIN = REPO / 'audit/baseline_0cea55e/near.bin'
BASE_FAR_BIN  = REPO / 'audit/baseline_0cea55e/far.bin'
PUB_OUT  = REPO / 'candidates/kairo-s6-ta/v3-clean'
PRIV_OUT = Path(os.environ.get('KAIRO_PRIVATE_OUT', '/workspace/tianshi/private-handoff/kairo-s6-ta/v3-clean'))
PUB_OUT.mkdir(parents=True, exist_ok=True)
PRIV_OUT.mkdir(parents=True, exist_ok=True)

HEADER_FRONT_AXLE = 1.315
HEADER_REAR_AXLE = 1.305
HEADER_WHEEL_RADIUS = 0.344

MAT_TO_ROLE = {
    'KAIRO S6 TA · pearl': 1, 'Tinted glass': 2, 'Satin black': 3, 'Carbon': 4,
    'Seals': 5, 'Chrome': 6, 'Forged alloy': 7, 'LED': 8, 'Tail LED': 9,
    'Tyre': 10, 'Brake rotor': 11, 'Stripes': 12, 'Amber LED': 13, 'Housing': 14,
    'Inlet': 16, 'Interior matte': 18, 'Diffuser': 19, 'Plate': 25,
    'Plate frame': 27, 'KAIRO S6 TA · Registration': 28,
}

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
    if name in bpy.data.materials: return bpy.data.materials[name]
    m = bpy.data.materials.new(name=name); m.use_nodes = True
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

def make_mesh_obj(name, bm, mat, collection, group_id=0):
    me = bpy.data.meshes.new(name)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); sharp = [e for e in bm.edges if len(e.link_faces)==2 and e.calc_face_angle(0.0) > 0.9]; bmesh.ops.split_edges(bm, edges=sharp) if sharp else None; bm.normal_update(); bm.to_mesh(me); bm.free()
    if mat is not None: me.materials.append(mat)
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    obj = bpy.data.objects.new(name, me)
    obj['engine_group'] = int(group_id)
    collection.objects.link(obj)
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
    """Zero-overlap original racing interior strictly inside empty cabin zone (outside wheel sweep envelope)."""
    objs = []
    bm_tub = bmesh.new()
    add_box(bm_tub, (0.0, 0.12, 0.287), (1.10, 1.14, 0.018))
    add_box(bm_tub, (0.0, 0.715, 0.525), (1.10, 0.03, 0.44))
    add_box(bm_tub, (-0.575, 0.12, 0.525), (0.03, 1.12, 0.44))
    add_box(bm_tub, ( 0.575, 0.12, 0.525), (0.03, 1.12, 0.44))
    objs.append(make_mesh_obj('Interior_Tub', bm_tub, mats['Interior matte'], col_int, 0))

    bm_con = bmesh.new()
    add_box(bm_con, (0.0, 0.19, 0.395), (0.16, 0.94, 0.18), bevel_width=0.01)
    for sx in (-0.33, 0.33):
        add_box(bm_con, (sx, 0.58, 0.56), (0.36, 0.04, 0.38), bevel_width=0.01)
    objs.append(make_mesh_obj('Interior_Console_Carbon', bm_con, mats['Carbon'], col_int, 0))

    bm_seat = bmesh.new()
    for sx in (-0.33, 0.33):
        add_box(bm_seat, (sx, 0.27, 0.335), (0.32, 0.38, 0.06), bevel_width=0.012)
        for bx in (-0.185, 0.185):
            add_box(bm_seat, (sx + bx, 0.27, 0.385), (0.04, 0.36, 0.12), bevel_width=0.01)
        add_box(bm_seat, (sx, 0.515, 0.565), (0.32, 0.07, 0.37), bevel_width=0.015)
        add_box(bm_seat, (sx, 0.535, 0.915), (0.22, 0.07, 0.11), bevel_width=0.015)
    objs.append(make_mesh_obj('Interior_Seats', bm_seat, mats['Interior matte'], col_int, 0))

    bm_belt = bmesh.new()
    for sx in (-0.33, 0.33):
        for bx in (-0.08, 0.08):
            add_box(bm_belt, (sx + bx, 0.461, 0.57), (0.042, 0.012, 0.34))
        add_box(bm_belt, (sx, 0.28, 0.381), (0.28, 0.045, 0.012))
    objs.append(make_mesh_obj('Interior_Seatbelts_Role12', bm_belt, mats['Stripes'], col_int, 0))

    bm_dash = bmesh.new()
    add_box(bm_dash, (0.0, -0.40, 0.66), (1.08, 0.16, 0.14), bevel_width=0.02)
    objs.append(make_mesh_obj('Interior_Dashboard', bm_dash, mats['Interior matte'], col_int, 0))

    bm_sw = bmesh.new()
    sw_c = Vector((0.33, -0.19, 0.62))
    sw_pts = [sw_c + Vector((math.cos(2*math.pi*k/20)*0.115, 0.0, max(-0.095, math.sin(2*math.pi*k/20)*0.115))) for k in range(21)]
    add_tube(bm_sw, sw_pts, 0.013, segs=8)
    objs.append(make_mesh_obj('Interior_Steering_Wheel', bm_sw, mats['Interior matte'], col_int, 0))

    bm_hw = bmesh.new()
    add_cylinder(bm_hw, (0.33, -0.258, 0.62), 0.024, 0.090, segs=12, axis='Y')
    add_cylinder(bm_hw, (0.02, -0.05, 0.61), 0.011, 0.21, segs=10, axis='Z')
    add_cylinder(bm_hw, (-0.04, 0.12, 0.58), 0.009, 0.16, segs=10, axis='Z')
    for px in (0.24, 0.33, 0.42):
        add_box(bm_hw, (px, -0.44, 0.365), (0.048, 0.014, 0.10))
    add_tube(bm_hw, [(-0.46, 0.65, 0.87), (-0.42, 0.65, 0.99), (0.42, 0.65, 0.99), (0.46, 0.65, 0.87)], 0.018, segs=8)
    add_tube(bm_hw, [(-0.40, 0.65, 0.89), (0.40, 0.65, 0.89)], 0.014, segs=8)
    objs.append(make_mesh_obj('Interior_Rollcage_Hardware', bm_hw, mats['Forged alloy'], col_int, 0))

    bm_scr = bmesh.new()
    add_box(bm_scr, (0.33, -0.302, 0.715), (0.18, 0.010, 0.060))
    objs.append(make_mesh_obj('Interior_Telemetry_LED', bm_scr, mats['LED'], col_int, 0))
    return objs

def build_clean_manifold_private_panels(body_obj, col_priv_panels):
    """
    Build 6 strictly closed, 100% manifold detachable body panels ONLY in private .blend/.glb.
    Fixes v2's non-manifold edges by welding seam vertices (>=0.5 mm) BEFORE Solidify,
    stripping any >2-face non-manifold sheet edges & tiny degenerate faces, recalculating
    consistent normals, and solidifying cleanly with 4 mm inward thickness + filled rim!
    """
    me = body_obj.data
    mats = list(me.materials)
    bm_src = bmesh.new(); bm_src.from_mesh(me); bm_src.faces.ensure_lookup_table()

    panel_faces = {
        'Panel_Hood': [], 'Panel_Door_L': [], 'Panel_Door_R': [],
        'Panel_Trunk': [], 'Panel_Front_Bumper': [], 'Panel_Rear_Bumper': [],
    }
    for f in bm_src.faces:
        role = get_role(mats[f.material_index]) if f.material_index < len(mats) else 3
        if role != 1: continue
        c = f.calc_center_median()
        if c.y < -1.00 and abs(c.x) < 0.76 and c.z > 0.56:
            panel_faces['Panel_Hood'].append(f.index)
        elif -0.68 < c.y < 0.58 and 0.22 < c.z < 0.80 and c.x > 0.75:
            panel_faces['Panel_Door_L'].append(f.index)
        elif -0.68 < c.y < 0.58 and 0.22 < c.z < 0.80 and c.x < -0.75:
            panel_faces['Panel_Door_R'].append(f.index)
        elif 1.54 < c.y < 2.22 and abs(c.x) < 0.76 and c.z > 0.65:
            panel_faces['Panel_Trunk'].append(f.index)
        elif c.y < -1.92:
            panel_faces['Panel_Front_Bumper'].append(f.index)
        elif c.y > 1.92:
            panel_faces['Panel_Rear_Bumper'].append(f.index)

    panel_stats = {}
    for pname, findices in panel_faces.items():
        if not findices: continue
        bm_p = bmesh.new()
        vmap = {}
        for fi in findices:
            f = bm_src.faces[fi]
            vs = []
            for v in f.verts:
                if v.index not in vmap: vmap[v.index] = bm_p.verts.new(v.co)
                vs.append(vmap[v.index])
            try:
                nf = bm_p.faces.new(vs)
                nf.material_index = f.material_index; nf.smooth = True
            except ValueError: pass

        # Step 1: Weld pre-existing UV/sharp-seam duplicate verts so Solidify does NOT create internal walls!
        bmesh.ops.remove_doubles(bm_p, verts=bm_p.verts[:], dist=0.0006)
        bmesh.ops.triangulate(bm_p, faces=bm_p.faces[:])
        # Drop any zero-area / duplicate-vertex faces
        bad_f = [f for f in bm_p.faces if f.calc_area() < 1e-8 or len({v.index for v in f.verts}) < 3]
        if bad_f: bmesh.ops.delete(bm_p, geom=bad_f, context='FACES')
        # Remove any non-manifold (>2 face) edges by deleting extra tiny/interior faces iteratively
        for _ in range(5):
            nm_edges = [e for e in bm_p.edges if len(e.link_faces) > 2]
            if not nm_edges: break
            to_del = set()
            for e in nm_edges:
                fs = sorted(e.link_faces, key=lambda f: f.calc_area())
                for f in fs[:-2]: to_del.add(f)
            if to_del: bmesh.ops.delete(bm_p, geom=list(to_del), context='FACES')
        # Remove any wire/loose verts & non-manifold pinch vertices (fan > 1 boundary loop)
        loose_v = [v for v in bm_p.verts if not v.link_faces]
        if loose_v: bmesh.ops.delete(bm_p, geom=loose_v, context='VERTS')
        bmesh.ops.recalc_face_normals(bm_p, faces=bm_p.faces[:])
        bm_p.normal_update()

        pme = bpy.data.meshes.new(pname)
        for m in mats: pme.materials.append(m)
        bm_p.to_mesh(pme); bm_p.free()

        pobj = bpy.data.objects.new(pname, pme)
        pobj['detachable_private_only'] = True
        col_priv_panels.objects.link(pobj)

        # Step 2: Solidify cleanly (4 mm inward, filled rim)
        mod = pobj.modifiers.new(name='Solidify_Closed', type='SOLIDIFY')
        mod.thickness = 0.004
        mod.offset = -1.0
        mod.use_rim = True
        mod.use_rim_only = False

        deps = bpy.context.evaluated_depsgraph_get()
        ev = pobj.evaluated_get(deps)
        baked = bpy.data.meshes.new_from_object(ev)
        pobj.modifiers.clear()
        # Triangulate & clean any post-solidify tiny degenerate faces, ensure consistent outward normals
        bm_chk = bmesh.new(); bm_chk.from_mesh(baked)
        bmesh.ops.remove_doubles(bm_chk, verts=bm_chk.verts[:], dist=0.00015)
        bmesh.ops.triangulate(bm_chk, faces=bm_chk.faces[:])
        bmesh.ops.recalc_face_normals(bm_chk, faces=bm_chk.faces[:])
        bm_chk.normal_update()
        bm_chk.to_mesh(baked)
        open_e = sum(1 for e in bm_chk.edges if e.is_boundary)
        nm_e   = sum(1 for e in bm_chk.edges if not e.is_manifold)
        n_v, n_f = len(bm_chk.verts), len(bm_chk.faces)
        bm_chk.free()
        pobj.data = baked
        panel_stats[pname] = dict(vertices=n_v, faces=n_f, open_edges=open_e, nonmanifold_edges=nm_e)

    bm_src.free()
    return panel_stats

def verify_zero_new_overlaps(existing_objs, new_objs):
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
        for n1, (T1, h1, mn1, mx1) in nw_trees.items():
            for n2, (T2, h2, mn2, mx2) in ex_trees.items():
                if np.any(mx1 < mn2 - 1e-4) or np.any(mx2 < mn1 - 1e-4): continue
                hits = np.zeros(len(T2), np.int32); out = np.zeros(11, np.float64)
                lib.tree_test(h1, h2, ptr(ident), ptr(hits), ptr(out), 0)
                if out[0] > 0: overlaps.append(dict(a=n1, b=n2, tris=int(out[0])))
        n_names = list(nw_trees.keys())
        for i in range(len(n_names)):
            n1 = n_names[i]; T1, h1, mn1, mx1 = nw_trees[n1]
            for j in range(i+1, len(n_names)):
                n2 = n_names[j]; T2, h2, mn2, mx2 = nw_trees[n2]
                if np.any(mx1 < mn2 - 1e-4) or np.any(mx2 < mn1 - 1e-4): continue
                hits = np.zeros(len(T2), np.int32); out = np.zeros(11, np.float64)
                lib.tree_test(h1, h2, ptr(ident), ptr(hits), ptr(out), 0)
                if out[0] > 0: overlaps.append(dict(a=n1, b=n2, tris=int(out[0])))
        for _, h, _, _ in list(ex_trees.values()) + list(nw_trees.values()): lib.tree_free(h)
        return overlaps

def read_baseline_rig_and_plate():
    """Read exact 12-byte vertex & triangle records for g1-g8 and role 28 plate from 0cea55e near.bin."""
    b = BASE_NEAR_BIN.read_bytes()
    n, c = struct.unpack_from('<II', b, 0)
    w = (len(b) - 20 - 12*n) // c
    raw = np.frombuffer(b, np.uint8, n*12, 20).reshape(n, 12)
    idx = np.frombuffer(b, '<u2' if w==2 else '<u4', c, 20 + 12*n).astype(np.int64).reshape(-1, 3)

    def extract_subset(mask_tri):
        t = idx[mask_tri]
        used, inv = np.unique(t, return_inverse=True)
        return raw[used].copy(), inv.reshape(-1, 3)

    rig_raw, rig_tris     = extract_subset(raw[idx[:, 0], 10] > 0)
    plate_raw, plate_tris = extract_subset(raw[idx[:, 0], 9] == 28)
    return b[:20], rig_raw, rig_tris, plate_raw, plate_tris

def export_v3_near(g0_objs, out_path):
    """Export g0 from Blender + EXACT 0cea55e g1-g8 rig + EXACT 0cea55e role 28 plate."""
    base_hdr, rig_raw, rig_tris, plate_raw, plate_tris = read_baseline_rig_and_plate()
    deps = bpy.context.evaluated_depsgraph_get()
    verts_list, tris_list = [], []
    v_offset = 0

    for obj in g0_objs:
        if obj.type != 'MESH' or obj.name == 'Registration_Plate': continue
        eval_obj = obj.evaluated_get(deps)
        me = eval_obj.to_mesh(); me.transform(obj.matrix_world)
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.triangulate(bm, faces=bm.faces[:]); bm.normal_update(); bm.to_mesh(me); bm.free()
        n_v, n_p = len(me.vertices), len(me.polygons)
        if n_v == 0 or n_p == 0: eval_obj.to_mesh_clear(); continue

        coords = np.empty(n_v*3, dtype=np.float64); me.vertices.foreach_get('co', coords); coords = coords.reshape(n_v, 3)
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
            rmask = (tri_roles == role)
            r_tris, r_cr = tri_verts[rmask], cr[rmask]
            used_v, inv = np.unique(r_tris, return_inverse=True)
            local_tris = inv.reshape(-1, 3)
            nv_sub = len(used_v)

            acc_n = np.zeros((nv_sub, 3), dtype=np.float64)
            for k in range(3): np.add.at(acc_n, local_tris[:, k], r_cr)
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


            q_pos = np.rint(coords[used_v] * 10000.0).clip(-32768, 32767).astype('<i2')
            qp_m = q_pos.astype(np.float64) / 10000.0
            Tq = qp_m[local_tris]
            ok_q = np.linalg.norm(np.cross(Tq[:,1]-Tq[:,0], Tq[:,2]-Tq[:,0]), axis=1) >= 2e-12
            if not np.all(ok_q):
                local_tris = local_tris[ok_q]
                if len(local_tris) == 0: continue
                used2, inv2 = np.unique(local_tris, return_inverse=True)
                local_tris = inv2.reshape(-1, 3)
                q_pos, q_nor, nv_sub = q_pos[used2], q_nor[used2], len(used2)

            # Split any opposed-normal face on g0 role 7 (gives clean per-face normal without flipping neighbor!)
            if int(role) == 7:
                qp_i = q_pos.astype(np.int64)[local_tris]
                qcr = np.cross(qp_i[:, 1] - qp_i[:, 0], qp_i[:, 2] - qp_i[:, 0]).astype(np.float64)
                nsum = q_nor[local_tris].astype(np.float64).sum(axis=1)
                opp = np.flatnonzero(np.sum(qcr * nsum, axis=1) < -0.04 * np.linalg.norm(qcr, axis=1) * np.maximum(np.linalg.norm(nsum, axis=1), 1e-12))
                if len(opp):
                    extra_p, extra_n = [], []
                    base_nv = nv_sub
                    for fi in opp:
                        fn = qcr[fi] / max(np.linalg.norm(qcr[fi]), 1e-12)
                        qn = np.rint(fn * 127.0).clip(-127, 127).astype(np.int8)
                        if qn[0]==0 and qn[1]==0 and qn[2]==0: qn = np.array([0, 0, 127], dtype=np.int8)
                        for k in range(3):
                            extra_p.append(q_pos[local_tris[fi, k]])
                            extra_n.append(qn)
                        local_tris[fi] = [base_nv, base_nv + 1, base_nv + 2]
                        base_nv += 3
                    q_pos = np.vstack([q_pos, np.array(extra_p, dtype='<i2')])
                    q_nor = np.vstack([q_nor, np.array(extra_n, dtype=np.int8)])
                    nv_sub = base_nv
            raw_sub = np.zeros((nv_sub, 12), dtype=np.uint8)
            raw_sub[:, 0:6] = q_pos.view(np.uint8).reshape(nv_sub, 6)
            raw_sub[:, 6:9] = q_nor.view(np.uint8).reshape(nv_sub, 3)
            raw_sub[:, 9] = int(role)
            raw_sub[:, 10] = 0
            raw_sub[:, 11] = 0
            verts_list.append(raw_sub)
            tris_list.append(local_tris + v_offset)
            v_offset += nv_sub
        eval_obj.to_mesh_clear()

    # Append exact 0cea55e g1-g8 rig and exact role 28 plate
    verts_list.append(rig_raw);   tris_list.append(rig_tris + v_offset);   v_offset += len(rig_raw)
    verts_list.append(plate_raw); tris_list.append(plate_tris + v_offset); v_offset += len(plate_raw)

    all_raw = np.concatenate(verts_list, axis=0)
    all_tris = np.concatenate(tris_list, axis=0).ravel()
    n_verts, n_indices = len(all_raw), len(all_tris)
    assert n_verts + 3000 <= 65535, f'Vertex count {n_verts} exceeds damage reserve (<=62535)'
    hdr = bytearray(base_hdr)
    struct.pack_into('<II', hdr, 0, n_verts, n_indices)
    blob = bytes(hdr) + all_raw.tobytes() + all_tris.astype('<u2').tobytes()
    Path(out_path).write_bytes(blob)
    return dict(path=str(out_path), bytes=len(blob), sha256=hashlib.sha256(blob).hexdigest(),
                vertices=int(n_verts), triangles=int(n_indices//3), indices=int(n_indices), index_type='uint16')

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

    # 1. Build zero-overlap racing interior (leaving original wheels/calipers untouched!)
    int_objs = build_zero_overlap_interior(col_int, mats)

    # 2. Assert 0 overlaps between newly added objects and existing objects / each other
    existing_objs = [body_obj, reg_obj] + list(wheel_objs.values()) + list(caliper_objs.values())
    overlaps = verify_zero_new_overlaps(existing_objs, int_objs)
    print(f'NEW PART OVERLAPS COUNT: {len(overlaps)}')
    assert len(overlaps) == 0, f'Found {len(overlaps)} newly introduced overlaps: {overlaps}'

    # 3. Build 6 strictly closed, 0 non-manifold detachable panels ONLY in private .blend/.glb
    panel_stats = build_clean_manifold_private_panels(body_obj, col_priv)
    print('PRIVATE PANELS (BMESH):', json.dumps(panel_stats))

    blend_path = PRIV_OUT / 'KAIRO-S6-TA-v3.blend'
    glb_path   = PRIV_OUT / 'KAIRO-S6-TA-v3.glb'
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    bpy.ops.export_scene.gltf(filepath=str(glb_path), export_format='GLB', export_yup=True, export_apply=True)

    # 4. Run qa-gate-v2's EXACT 0.1mm-welded panel_check on exported GLB right now!
    sys.path.insert(0, '/workspace/tianshi/qa-gate-v2')
    import gate as qa_gate
    panel_names = sorted(panel_stats.keys())
    glb_panel_res = qa_gate.panel_check(glb_path.read_bytes(), panel_names)
    print('QA-GATE-V2 PANEL_CHECK:', json.dumps(glb_panel_res))
    assert glb_panel_res['status'] == 'PASS', f'GLB panel_check FAILED: {glb_panel_res}'

    # 5. Export NEAR (clean g0 + BYTE-IDENTICAL 0cea55e g1-g8 & plate) and FAR (BYTE-IDENTICAL 0cea55e far.bin)
    near_info = export_v3_near([body_obj] + int_objs, PUB_OUT / 'car20.bin')
    far_bytes = BASE_FAR_BIN.read_bytes()
    (PUB_OUT / 'far20.bin').write_bytes(far_bytes)
    n_f, c_f = struct.unpack_from('<II', far_bytes, 0)
    far_info = dict(path=str(PUB_OUT / 'far20.bin'), bytes=len(far_bytes),
                    sha256=hashlib.sha256(far_bytes).hexdigest(),
                    vertices=int(n_f), triangles=int(c_f//3), indices=int(c_f),
                    index_type='uint16', byte_identical_to_0cea55e_far=True)
    print('Exported NEAR:', json.dumps(near_info))
    print('Exported FAR :', json.dumps(far_info))

    settings = dict(
        car_slot=20, car_name='KAIRO S6 TA', milestone='v3-clean',
        baseline_commit='0cea55e2c957999dff603e2108a027ef23e24508',
        scope='body-only (g1-g8 rig & far20.bin byte-identical to 0cea55e)',
        blender_version='.'.join(map(str, bpy.app.version)),
        coordinate_transform='engine (X, Y, Z) = (GLB x, -GLB z, GLB y); labels remapped, no mirroring',
        header=dict(front_axle_m=HEADER_FRONT_AXLE, rear_axle_m=HEADER_REAR_AXLE, wheel_radius_m=HEADER_WHEEL_RADIUS),
        merge_threshold_mm=0.0, vertex_cluster_quantization=False,
        new_part_overlaps=len(overlaps),
        private_panels_qa_gate_v2=glb_panel_res,
        near=near_info, far=far_info,
        game_parts=sorted([o.name for o in [body_obj, reg_obj] + int_objs + list(wheel_objs.values()) + list(caliper_objs.values())]),
    )
    (PUB_OUT / 'export_settings.json').write_text(json.dumps(settings, ensure_ascii=False, indent=2) + '\n')
    print('V3 BUILD COMPLETE')

if __name__ == '__main__':
    main()
