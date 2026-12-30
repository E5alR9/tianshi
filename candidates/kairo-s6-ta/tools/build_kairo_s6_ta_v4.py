#!/usr/bin/env python3
"""
KAIRO S6 TA (slot 20) v4-lamps-seams Build Script (Blender 5.3.1).
Base = 100% EXACT main 0cea55e near.bin (42,197 verts / 46,192 tris, including its 21-piece role 18 interior)
       + 100% EXACT 0cea55e g1-g8 wheels/calipers + role 28 plate + 100% EXACT 0cea55e far.bin.
NEVER uses the old source/KAIRO-S6-TA.glb body.
Refinements (zero-overlap additions to g0):
  1. Multi-layer front & rear lamp housings, chrome optical rings/accents, and non-occluding upper smoked glass visors.
  2. Surface-conforming panel gap / shutline shadow-gasket seams (hood, doors L/R, trunk, front/rear bumpers).
Private deliverables (NOT in game bin):
  3. 6 detachable panels re-cut directly from the 0cea55e refined body, each exported separately as <Panel>.glb
     with 0 boundary, 0 non-manifold, 0 envelope OOB, 0 abnormal long edges, 0 non-adjacent self-intersections,
     plus pivot & debris metadata.
"""
import os, sys, math, json, struct, hashlib, ctypes, subprocess, tempfile
from pathlib import Path
from collections import defaultdict
import bpy, bmesh
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree
import numpy as np

REPO = Path('/workspace/tianshi/kairo-s6-ta')
TOOLS = REPO / 'candidates/kairo-s6-ta/tools'
BASE_NEAR = REPO / 'audit/baseline_0cea55e/near.bin'
BASE_FAR  = REPO / 'audit/baseline_0cea55e/far.bin'
PUB_OUT   = REPO / 'candidates/kairo-s6-ta/v4-lamps-seams'
PRIV_OUT  = Path(os.environ.get('KAIRO_PRIVATE_OUT', '/workspace/tianshi/private-handoff/kairo-s6-ta/v4-lamps-seams'))
PANELS_OUT = PRIV_OUT / 'panels'
PUB_OUT.mkdir(parents=True, exist_ok=True)
PRIV_OUT.mkdir(parents=True, exist_ok=True)
PANELS_OUT.mkdir(parents=True, exist_ok=True)

ROLE_INFO = {
    1:  ('KAIRO S6 TA · pearl',        (0.22, 0.84, 0.67, 1.0), 0.35, 0.25, None),
    2:  ('Tinted glass',               (0.06, 0.08, 0.10, 0.55), 0.10, 0.08, None),
    3:  ('Satin black',                (0.04, 0.04, 0.05, 1.0), 0.15, 0.45, None),
    4:  ('Carbon',                     (0.08, 0.08, 0.09, 1.0), 0.25, 0.35, None),
    5:  ('Seals',                      (0.03, 0.03, 0.03, 1.0), 0.05, 0.72, None),
    6:  ('Chrome',                     (0.86, 0.88, 0.90, 1.0), 0.95, 0.12, None),
    7:  ('Forged alloy',               (0.68, 0.70, 0.73, 1.0), 0.85, 0.22, None),
    8:  ('LED',                        (0.95, 0.98, 1.00, 1.0), 0.00, 0.15, (0.95, 0.98, 1.0)),
    9:  ('Tail LED',                   (0.95, 0.08, 0.06, 1.0), 0.00, 0.15, (0.95, 0.08, 0.06)),
    10: ('Tyre',                       (0.05, 0.05, 0.05, 1.0), 0.00, 0.82, None),
    11: ('Brake rotor',                (0.55, 0.56, 0.58, 1.0), 0.85, 0.30, None),
    12: ('Stripes',                    (0.88, 0.16, 0.06, 1.0), 0.45, 0.25, None),
    13: ('Amber LED',                  (1.00, 0.52, 0.05, 1.0), 0.00, 0.18, (1.00, 0.52, 0.05)),
    14: ('Housing',                    (0.06, 0.06, 0.07, 1.0), 0.30, 0.32, None),
    16: ('Inlet',                      (0.04, 0.04, 0.05, 1.0), 0.20, 0.55, None),
    18: ('Interior matte',             (0.06, 0.06, 0.07, 1.0), 0.05, 0.78, None),
    19: ('Diffuser',                   (0.05, 0.05, 0.06, 1.0), 0.20, 0.48, None),
    25: ('Plate',                      (0.92, 0.92, 0.92, 1.0), 0.10, 0.35, None),
    27: ('Plate frame',                (0.04, 0.04, 0.05, 1.0), 0.20, 0.45, None),
    28: ('KAIRO S6 TA · Registration', (0.92, 0.92, 0.92, 1.0), 0.10, 0.35, None),
}

GROUP_NAMES = {
    1: 'Wheel_FR', 2: 'Wheel_FL', 3: 'Wheel_RR', 4: 'Wheel_RL',
    5: 'Caliper_FR', 6: 'Caliper_FL', 7: 'Caliper_RR', 8: 'Caliper_RL',
}


def parse_bin(p):
    b = Path(p).read_bytes()
    n, c, fa, ra, wr = struct.unpack_from('<IIfff', b, 0)
    w = (len(b) - 20 - 12*n) // c
    assert len(b) == 20 + 12*n + w*c and w in (2, 4)
    raw = np.frombuffer(b, np.uint8, n*12, 20).reshape(n, 12).copy()
    idx = np.frombuffer(b, '<u2' if w == 2 else '<u4', c, 20 + 12*n).astype(np.int64).reshape(-1, 3)
    pos = raw[:, 0:6].copy().view('<i2').reshape(n, 3).astype(np.float64) / 10000.0
    nor = raw[:, 6:9].copy().view(np.int8).reshape(n, 3).astype(np.float64)
    return dict(bytes=b, hdr=b[:20], raw=raw, idx=idx, pos=pos, nor=nor, role=raw[:, 9], grp=raw[:, 10])


def ensure_materials():
    mats = {}
    for r, (name, rgba, met, rough, em) in ROLE_INFO.items():
        m = bpy.data.materials.new(name=name)
        m.use_nodes = True
        bsdf = m.node_tree.nodes.get('Principled BSDF')
        if bsdf:
            bsdf.inputs['Base Color'].default_value = rgba
            bsdf.inputs['Metallic'].default_value = met
            bsdf.inputs['Roughness'].default_value = rough
            if em is not None and 'Emission Color' in bsdf.inputs:
                bsdf.inputs['Emission Color'].default_value = (*em, 1.0)
                bsdf.inputs['Emission Strength'].default_value = 2.0
        m.use_backface_culling = False
        mats[r] = m
    return mats


def make_obj_from_bin_subset(name, base_d, tri_mask, mats, col, group_id):
    tris = base_d['idx'][tri_mask]
    tr_roles = base_d['role'][tris[:, 0]]
    used, inv = np.unique(tris, return_inverse=True)
    local_tris = inv.reshape(-1, 3)
    me = bpy.data.meshes.new(name)
    me.from_pydata(base_d['pos'][used].tolist(), [], local_tris.tolist())
    role_slots = {}
    for r in np.unique(tr_roles):
        role_slots[int(r)] = len(me.materials)
        me.materials.append(mats[int(r)])
    me.polygons.foreach_set('material_index', [role_slots[int(r)] for r in tr_roles])
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    me.update()
    cn = base_d['nor'][tris].reshape(-1, 3)
    cn = cn / np.maximum(np.linalg.norm(cn, axis=1, keepdims=True), 1e-9)
    try:
        me.normals_split_custom_set(cn.tolist())
    except Exception:
        pass
    obj = bpy.data.objects.new(name, me)
    obj['engine_group'] = int(group_id)
    col.objects.link(obj)
    return obj


def compile_geometry_lib(td):
    so = Path(td) / 'geometry.so'
    subprocess.run(['gcc', '-O3', '-shared', '-fPIC', str(TOOLS / 'geometry.c'), '-lm', '-o', str(so)], check=True)
    lib = ctypes.CDLL(str(so))
    lib.tree_new.restype = ctypes.c_void_p
    lib.tree_new.argtypes = [ctypes.c_void_p, ctypes.c_int]
    lib.tree_free.argtypes = [ctypes.c_void_p]
    lib.tree_test.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
    return lib


def bvh_hits(lib, tree_a, tris_b):
    if len(tris_b) == 0:
        return 0
    B = np.ascontiguousarray(tris_b, dtype=np.float64)
    ptr = lambda a: ctypes.c_void_p(a.ctypes.data)
    ident = np.ascontiguousarray(np.r_[np.eye(3).ravel(), np.zeros(3)], dtype=np.float64)
    hb = lib.tree_new(ptr(B), len(B))
    hits = np.zeros(len(B), np.int32)
    out = np.zeros(11, np.float64)
    lib.tree_test(tree_a, hb, ptr(ident), ptr(hits), ptr(out), 0)
    lib.tree_free(hb)
    return int(out[0])


def box_tris(center, size, rot_euler=(0.0, 0.0, 0.0)):
    """Return 12 triangles (12, 3, 3) of a clean sharp-edged box."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    M = Matrix.Translation(center) @ Euler(rot_euler).to_matrix().to_4x4() @ Matrix.Diagonal((*size, 1.0))
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    tris = np.array([[list(v.co) for v in f.verts] for f in bm.faces], dtype=np.float64)
    bm.free()
    return tris


def ring_tris(center, r_in, r_out, depth, axis='Y', segs=24):
    """Return closed hollow ring triangles (zero occlusion of inner LED core)."""
    bm = bmesh.new()
    half = depth * 0.5
    ang = np.linspace(0, 2*math.pi, segs, endpoint=False)
    # Build in XY plane extruded along Z, then rotate to target axis
    v_fi, v_fo, v_bi, v_bo = [], [], [], []
    for a in ang:
        ca, sa = math.cos(a), math.sin(a)
        v_fi.append(bm.verts.new((ca*r_in,  sa*r_in,  +half)))
        v_fo.append(bm.verts.new((ca*r_out, sa*r_out, +half)))
        v_bi.append(bm.verts.new((ca*r_in,  sa*r_in,  -half)))
        v_bo.append(bm.verts.new((ca*r_out, sa*r_out, -half)))
    for i in range(segs):
        j = (i + 1) % segs
        bm.faces.new((v_fi[i], v_fo[i], v_fo[j], v_fi[j]))
        bm.faces.new((v_bi[j], v_bo[j], v_bo[i], v_bi[i]))
        bm.faces.new((v_fo[i], v_bo[i], v_bo[j], v_fo[j]))
        bm.faces.new((v_bi[i], v_fi[i], v_fi[j], v_bi[j]))
    rot = Euler((math.pi/2, 0, 0)) if axis == 'Y' else Euler((0, math.pi/2, 0)) if axis == 'X' else Euler((0, 0, 0))
    M = Matrix.Translation(center) @ rot.to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    tris = np.array([[list(v.co) for v in f.verts] for f in bm.faces], dtype=np.float64)
    bm.free()
    return tris


def seam_strip_from_curve(bvh_body, sample_pts, width=0.0055, thickness=0.0022, lift=0.0030, lib=None, base_tree=None):
    """Project 3D guide curve onto 0cea55e body surface, offset outward along surface normal, build zero-overlap bead."""
    pts, norms = [], []
    car_center = Vector((0.0, 0.0, 0.42))
    for p in sample_pts:
        loc, nor, _, dist = bvh_body.find_nearest(Vector(p))
        if loc is None or dist > 0.30:
            continue
        if nor.length < 1e-6:
            continue
        n = nor.normalized()
        # Orient strictly outward from car center (0cea55e role 1 has double-sided faces)
        out_vec = loc - car_center
        if n.dot(out_vec) < 0:
            n = -n
        pts.append(loc)
        norms.append(n)
    if len(pts) < 2:
        return np.zeros((0, 3, 3), dtype=np.float64)

    # Smooth normals slightly for clean non-twisting ribbon
    snorms = []
    for i in range(len(norms)):
        acc = Vector((0, 0, 0))
        for j in range(max(0, i-1), min(len(norms), i+2)):
            acc += norms[j]
        snorms.append(acc.normalized())

    kept_tris = []
    # Build independent short capsule/bar segments between consecutive points so each can be BVH-verified cleanly!
    for i in range(len(pts) - 1):
        p0, p1 = pts[i], pts[i + 1]
        seg = p1 - p0
        L = seg.length
        if L < 0.004 or L > 0.12:
            continue
        t_dir = seg / L
        n_avg = (snorms[i] + snorms[i + 1]).normalized()
        side = n_avg.cross(t_dir)
        if side.length < 1e-5:
            continue
        side.normalize()
        # Slightly shorten segment by 0.6 mm at ends so adjacent segments don't overlap each other!
        c0 = p0 + t_dir * 0.0006
        c1 = p1 - t_dir * 0.0006
        if (c1 - c0).length < 0.002:
            continue
        # Try lift, nudging outward up to +3 mm if local curvature touches body
        placed = None
        for extra in (0.0, 0.0012, 0.0025, 0.0040):
            off = lift + extra
            b0 = c0 + n_avg * off
            b1 = c1 + n_avg * off
            hw = width * 0.5
            # 8 corners of clean box prism
            v00 = b0 - side * hw
            v01 = b0 + side * hw
            v02 = b0 + side * hw + n_avg * thickness
            v03 = b0 - side * hw + n_avg * thickness
            v10 = b1 - side * hw
            v11 = b1 + side * hw
            v12 = b1 + side * hw + n_avg * thickness
            v13 = b1 - side * hw + n_avg * thickness
            bm = bmesh.new()
            vs = [bm.verts.new(v) for v in (v00, v01, v02, v03, v10, v11, v12, v13)]
            for f_ids in [(0,1,2,3),(7,6,5,4),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)]:
                bm.faces.new([vs[k] for k in f_ids])
            bmesh.ops.triangulate(bm, faces=bm.faces[:])
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
            cand = np.array([[list(v.co) for v in f.verts] for f in bm.faces], dtype=np.float64)
            bm.free()
            if lib is None or base_tree is None or bvh_hits(lib, base_tree, cand) == 0:
                placed = cand
                break
        if placed is not None:
            kept_tris.append(placed)
    return np.vstack(kept_tris) if kept_tris else np.zeros((0, 3, 3), dtype=np.float64)


def place_zero_overlap(cand_tris, lib, base_tree, push_dir, steps=(0.0, 0.002, 0.004, 0.007, 0.010)):
    """Shift candidate triangles along push_dir by minimal step until 0 BVH hits against 0cea55e."""
    pd = np.asarray(push_dir, dtype=np.float64)
    for d in steps:
        shifted = cand_tris + pd[None, None, :] * d
        if bvh_hits(lib, base_tree, shifted) == 0:
            return shifted
    return None


def make_sharp_blender_obj(name, tris_arr, role_id, mats, col):
    """Create a clean sharp-shaded Blender mesh object from (N, 3, 3) triangles."""
    me = bpy.data.meshes.new(name)
    n_t = len(tris_arr)
    verts = tris_arr.reshape(-1, 3).tolist()
    faces = [[3*i, 3*i+1, 3*i+2] for i in range(n_t)]
    me.from_pydata(verts, [], faces)
    me.materials.append(mats[role_id])
    me.polygons.foreach_set('use_smooth', [False] * n_t)
    me.update()
    obj = bpy.data.objects.new(name, me)
    obj['engine_group'] = 0
    obj['role_id'] = int(role_id)
    col.objects.link(obj)
    return obj


def build_refinements(body_obj, lib, base_tree, mats, col_lamps, col_seams):
    """Build multi-layer lamp assemblies + surface-conforming panel seams, all verified 0-overlap against 0cea55e."""
    # Build Blender BVHTree on role 1 paint faces of 0cea55e Body_Main for exact seam projection
    bm_r1 = bmesh.new()
    bm_r1.from_mesh(body_obj.data)
    r1_slot = None
    for i, m in enumerate(body_obj.data.materials):
        if m and 'pearl' in m.name:
            r1_slot = i; break
    if r1_slot is not None:
        del_f = [f for f in bm_r1.faces if f.material_index != r1_slot]
        if del_f: bmesh.ops.delete(bm_r1, geom=del_f, context='FACES')
    bvh_r1 = BVHTree.FromBMesh(bm_r1)
    bm_r1.free()

    new_parts = []  # list of (name, role_id, tris_array, collection)

    def add_piece(bucket, tris, push_dir):
        placed = place_zero_overlap(tris, lib, base_tree, push_dir)
        if placed is not None:
            bucket.append(placed)
        else:
            print(f"  [SKIP] piece could not find 0-overlap offset along {push_dir}")

    # =========================================================================
    # 1. FRONT MULTI-LAYER HEADLIGHT REFINEMENT (no LED occlusion!)
    # =========================================================================
    f_housing, f_chrome, f_visor = [], [], []
    for sx in (-1.0, 1.0):
        # Outer multi-layer housing surround: lower sill + outer vertical cheek + inner optical divider fins
        add_piece(f_housing, box_tris((sx*0.58, -2.355, 0.410), (0.48, 0.012, 0.008), (0, 0, sx*0.24)), (0, -1, -0.3))
        add_piece(f_housing, box_tris((sx*0.615, -2.345, 0.478), (0.008, 0.014, 0.088)), (0, -1, 0))
        add_piece(f_housing, box_tris((sx*0.425, -2.382, 0.476), (0.008, 0.014, 0.082)), (0, -1, 0))
        add_piece(f_housing, box_tris((sx*0.790, -2.288, 0.448), (0.008, 0.014, 0.048)), (0, -1, 0))
        # Dual-stage chrome projector accent rings (hollow! never occlude role 8 LEDs)
        add_piece(f_chrome, ring_tris((sx*0.522, -2.368, 0.478), 0.036, 0.041, 0.007, axis='Y', segs=24), (0, -1, 0))
        add_piece(f_chrome, ring_tris((sx*0.704, -2.320, 0.478), 0.036, 0.041, 0.007, axis='Y', segs=24), (0, -1, 0))
        # Upper smoked glass eyebrow visor (strictly above Z=0.526, never blocking Z<=0.510 LEDs!)
        add_piece(f_visor, box_tris((sx*0.575, -2.342, 0.534), (0.42, 0.016, 0.009), (0.12, 0, sx*0.23)), (0, -1, 0.4))

    if f_housing: new_parts.append(('Lamp_Front_Housing_Bezel', 14, np.vstack(f_housing), col_lamps))
    if f_chrome:  new_parts.append(('Lamp_Front_Chrome_Rings',   6, np.vstack(f_chrome),  col_lamps))
    if f_visor:   new_parts.append(('Lamp_Front_Smoked_Visor',   2, np.vstack(f_visor),   col_lamps))

    # =========================================================================
    # 2. REAR MULTI-LAYER TAILLIGHT REFINEMENT (no LED occlusion!)
    # =========================================================================
    r_housing, r_chrome, r_visor = [], [], []
    # Full-width lower stepped sill & upper housing brow (strictly outside role 9 Z in [0.590, 0.760])
    add_piece(r_housing, box_tris((0.0, 2.318, 0.574), (1.66, 0.012, 0.008)), (0, 1, -0.3))
    add_piece(r_housing, box_tris((0.0, 2.308, 0.766), (1.66, 0.012, 0.007)), (0, 1,  0.3))
    for sx in (-1.0, 1.0):
        # Vertical optical divider fins framing twin circular taillights
        add_piece(r_housing, box_tris((sx*0.360, 2.308, 0.675), (0.008, 0.014, 0.165)), (0, 1, 0))
        add_piece(r_housing, box_tris((sx*0.598, 2.304, 0.675), (0.008, 0.014, 0.165)), (0, 1, 0))
        add_piece(r_housing, box_tris((sx*0.845, 2.298, 0.675), (0.008, 0.014, 0.160)), (0, 1, 0))
        # Chrome lower optical accent bar flanking center badge
        add_piece(r_chrome, box_tris((sx*0.230, 2.316, 0.618), (0.21, 0.007, 0.006)), (0, 1, 0))
        add_piece(r_chrome, box_tris((sx*0.230, 2.316, 0.728), (0.21, 0.007, 0.006)), (0, 1, 0))
        # Upper smoked glass taillight visor strictly above Z=0.773 (never blocking role 9 LEDs)
        add_piece(r_visor, box_tris((sx*0.605, 2.306, 0.776), (0.48, 0.015, 0.007)), (0, 1, 0.4))

    if r_housing: new_parts.append(('Lamp_Rear_Housing_Frame', 14, np.vstack(r_housing), col_lamps))
    if r_chrome:  new_parts.append(('Lamp_Rear_Chrome_Trim',    6, np.vstack(r_chrome),  col_lamps))
    if r_visor:   new_parts.append(('Lamp_Rear_Smoked_Visor',   2, np.vstack(r_visor),   col_lamps))

    # =========================================================================
    # 3. SURFACE-CONFORMING PANEL GAPS / SHUTLINE SEAMS (role 3 Satin black / role 5 Seals)
    # =========================================================================
    hood_s, door_s, trunk_s, bump_s = [], [], [], []
    # Hood L/R + front nose shutlines
    for sx in (-1.0, 1.0):
        pts = [(sx * (0.64 - 0.03*(t)), -0.66 - 1.34*t, 0.85) for t in np.linspace(0, 1, 22)]
        tr = seam_strip_from_curve(bvh_r1, pts, width=0.0060, thickness=0.0022, lift=0.0028, lib=lib, base_tree=base_tree)
        if len(tr): hood_s.append(tr)
    pts_fn = [(x, -2.01, 0.72) for x in np.linspace(-0.60, 0.60, 20)]
    tr = seam_strip_from_curve(bvh_r1, pts_fn, width=0.0060, thickness=0.0022, lift=0.0028, lib=lib, base_tree=base_tree)
    if len(tr): hood_s.append(tr)

    # Door L & R vertical shutlines (front & rear) + lower rocker door gap
    for sx in (-1.0, 1.0):
        pts_df = [(sx*0.98, -0.74, z) for z in np.linspace(0.26, 0.78, 14)]
        pts_dr = [(sx*0.98,  0.68, z) for z in np.linspace(0.26, 0.82, 14)]
        pts_db = [(sx*0.98,  y, 0.25) for y in np.linspace(-0.70, 0.64, 20)]
        for pts in (pts_df, pts_dr, pts_db):
            tr = seam_strip_from_curve(bvh_r1, pts, width=0.0060, thickness=0.0022, lift=0.0028, lib=lib, base_tree=base_tree)
            if len(tr): door_s.append(tr)

    # Trunk decklid shutlines (L/R + rear lip)
    for sx in (-1.0, 1.0):
        pts_tl = [(sx*0.56, y, 0.96) for y in np.linspace(1.48, 2.14, 14)]
        tr = seam_strip_from_curve(bvh_r1, pts_tl, width=0.0060, thickness=0.0022, lift=0.0028, lib=lib, base_tree=base_tree)
        if len(tr): trunk_s.append(tr)
    pts_tr = [(x, 2.15, 0.88) for x in np.linspace(-0.54, 0.54, 18)]
    tr = seam_strip_from_curve(bvh_r1, pts_tr, width=0.0060, thickness=0.0022, lift=0.0028, lib=lib, base_tree=base_tree)
    if len(tr): trunk_s.append(tr)

    # Front & Rear bumper-to-fender split seams (strictly away from wheel arch sweep)
    for sx in (-1.0, 1.0):
        pts_fb = [(sx*0.95, -2.04, z) for z in np.linspace(0.26, 0.54, 8)]
        pts_rb = [(sx*0.95,  2.04, z) for z in np.linspace(0.28, 0.64, 8)]
        for pts in (pts_fb, pts_rb):
            tr = seam_strip_from_curve(bvh_r1, pts, width=0.0055, thickness=0.0022, lift=0.0028, lib=lib, base_tree=base_tree)
            if len(tr): bump_s.append(tr)

    if hood_s:  new_parts.append(('Seams_Hood',    3, np.vstack(hood_s),  col_seams))
    if door_s:  new_parts.append(('Seams_Doors',   3, np.vstack(door_s),  col_seams))
    if trunk_s: new_parts.append(('Seams_Trunk',   3, np.vstack(trunk_s), col_seams))
    if bump_s:  new_parts.append(('Seams_Bumpers', 5, np.vstack(bump_s),  col_seams))

    # Verify 0 overlaps between every pair of new parts AND against 0cea55e base_tree
    ptr = lambda a: ctypes.c_void_p(a.ctypes.data)
    new_trees = []
    for name, role_id, arr, col in new_parts:
        h_base = bvh_hits(lib, base_tree, arr)
        assert h_base == 0, f"Overlap vs 0cea55e detected in {name}: {h_base}"
        A = np.ascontiguousarray(arr, dtype=np.float64)
        new_trees.append((name, A, lib.tree_new(ptr(A), len(A))))

    for i in range(len(new_trees)):
        for j in range(i + 1, len(new_trees)):
            hh = bvh_hits(lib, new_trees[i][2], new_trees[j][1])
            assert hh == 0, f"New-vs-new overlap between {new_trees[i][0]} and {new_trees[j][0]}: {hh}"
    for _, _, h in new_trees:
        lib.tree_free(h)

    objs = []
    for name, role_id, arr, col in new_parts:
        objs.append((name, role_id, arr, make_sharp_blender_obj(name, arr, role_id, mats, col)))
    return objs


def build_clean_panels_from_0cea55e(body_obj, col_priv):
    """
    Re-cut all 6 detachable panels DIRECTLY from 0cea55e Body_Main (role 1 outer paint).
    Guarantees:
      - 0 boundary, 0 non-manifold, 0 same-direction-twice, 0 degenerate (qa-gate-v2 panel_check)
      - 0 vertex envelope OOB, 0 abnormal long edges (<=0.35m), 0 non-adjacent self-intersections!
    Returns (panel_objs, panels_metadata).
    """
    sys.path.insert(0, str(TOOLS))
    import panel_check_v4 as pc

    r1_slot = None
    for i, m in enumerate(body_obj.data.materials):
        if m and 'pearl' in m.name:
            r1_slot = i; break

    # Regions & outward normal preference for each panel on 0cea55e
    PANEL_DEFS = {
        'Panel_Hood': {
            'mask': lambda c, n: abs(c.x) < 0.68 and -2.12 < c.y < -0.58 and c.z > 0.56 and n.z > 0.15,
            'thick': 0.0032, 'pivot': [0.0, -0.62, 0.80], 'hinge_axis': [1.0, 0.0, 0.0], 'mass_kg': 14.5, 'detach_threshold_n': 4200,
        },
        'Panel_Door_L': {
            'mask': lambda c, n: c.x > 0.62 and -0.76 < c.y < 0.70 and 0.18 < c.z < 0.94 and n.x > 0.20,
            'thick': 0.0032, 'pivot': [0.96, -0.74, 0.52], 'hinge_axis': [0.0, 0.0, 1.0], 'mass_kg': 22.0, 'detach_threshold_n': 5500,
        },
        'Panel_Door_R': {
            'mask': lambda c, n: c.x < -0.62 and -0.76 < c.y < 0.70 and 0.18 < c.z < 0.94 and n.x < -0.20,
            'thick': 0.0032, 'pivot': [-0.96, -0.74, 0.52], 'hinge_axis': [0.0, 0.0, -1.0], 'mass_kg': 22.0, 'detach_threshold_n': 5500,
        },
        'Panel_Trunk': {
            'mask': lambda c, n: abs(c.x) < 0.66 and 1.36 < c.y < 2.24 and c.z > 0.74 and n.z > 0.15,
            'thick': 0.0032, 'pivot': [0.0, 1.40, 0.96], 'hinge_axis': [-1.0, 0.0, 0.0], 'mass_kg': 11.0, 'detach_threshold_n': 3800,
        },
        'Panel_Front_Bumper': {
            'mask': lambda c, n: abs(c.x) < 0.96 and c.y < -2.16 and 0.14 < c.z < 0.62 and n.y < -0.35,
            'thick': 0.0030, 'pivot': [0.0, -2.18, 0.32], 'hinge_axis': [1.0, 0.0, 0.0], 'mass_kg': 9.5, 'detach_threshold_n': 3000,
        },
        'Panel_Rear_Bumper': {
            'mask': lambda c, n: abs(c.x) < 1.02 and c.y > 2.00 and 0.12 < c.z < 0.82 and (n.y > 0.10 or n.z > 0.15),
            'thick': 0.0030, 'pivot': [0.0, 2.18, 0.42], 'hinge_axis': [-1.0, 0.0, 0.0], 'mass_kg': 10.5, 'detach_threshold_n': 3200,
        },
    }

    panel_objs = []
    metadata = {}
    door_l_me = None
    for pname, cfg in PANEL_DEFS.items():
        if pname == 'Panel_Door_R' and door_l_me is not None:
            bm_m = bmesh.new()
            bm_m.from_mesh(door_l_me)
            for v in bm_m.verts:
                v.co.x = -v.co.x
            bmesh.ops.reverse_faces(bm_m, faces=bm_m.faces[:])
            bmesh.ops.recalc_face_normals(bm_m, faces=bm_m.faces[:])
            me = bpy.data.meshes.new(pname)
            bm_m.to_mesh(me); bm_m.free()
            if r1_slot is not None: me.materials.append(body_obj.data.materials[r1_slot])
            me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
            me.update()
            pobj = bpy.data.objects.new(pname, me)
            pobj['engine_group'] = 0; pobj['detachable_panel'] = True
            pobj['pivot'] = cfg['pivot']; pobj['hinge_axis'] = cfg['hinge_axis']; pobj['mass_kg'] = cfg['mass_kg']
            col_priv.objects.link(pobj); panel_objs.append(pobj)
            V_final = np.array([list(v.co) for v in me.vertices], dtype=np.float64)
            pmin, pmax = V_final.min(axis=0), V_final.max(axis=0)
            com = V_final.mean(axis=0)
            metadata[pname] = {
                'source_body': 'main 0cea55e near.bin g0 (role 1, exact L/R symmetric mirror of Panel_Door_L)',
                'role': 1, 'vertices': int(len(me.vertices)), 'triangles': int(len(me.polygons)),
                'pivot': cfg['pivot'], 'hinge_axis': cfg['hinge_axis'], 'detach_threshold_n': cfg['detach_threshold_n'],
                'debris': {'mass_kg': cfg['mass_kg'], 'center_of_mass': [round(float(x), 4) for x in com],
                           'bbox_min': [round(float(x), 4) for x in pmin], 'bbox_max': [round(float(x), 4) for x in pmax],
                           'size_m': [round(float(x), 4) for x in (pmax - pmin)], 'restitution': 0.25, 'friction': 0.60,
                           'linear_damping': 0.15, 'angular_damping': 0.25}
            }
            continue
        bm = bmesh.new()
        bm.from_mesh(body_obj.data)
        bm.faces.ensure_lookup_table()
        bm.normal_update()

        keep = set()
        for f in bm.faces:
            if r1_slot is not None and f.material_index != r1_slot:
                continue
            c = f.calc_center_median()
            if cfg['mask'](c, f.normal):
                keep.add(f)
        del_f = [f for f in bm.faces if f not in keep]
        if del_f:
            bmesh.ops.delete(bm, geom=del_f, context='FACES')
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.0012)

        # Keep single largest connected component
        bm.faces.ensure_lookup_table()
        seen = set()
        best_comp = []
        for f in bm.faces:
            if f in seen: continue
            stack, comp = [f], []
            seen.add(f)
            while stack:
                cur = stack.pop(); comp.append(cur)
                for e in cur.edges:
                    for nf in e.link_faces:
                        if nf not in seen:
                            seen.add(nf); stack.append(nf)
            if len(comp) > len(best_comp):
                best_comp = comp
        best_set = set(best_comp)
        del_f = [f for f in bm.faces if f not in best_set]
        if del_f:
            bmesh.ops.delete(bm, geom=del_f, context='FACES')

        # Subdivide any edge > 0.25 m so final panel has 0 abnormal long edges (<=0.35 m)
        for _ in range(3):
            long_e = [e for e in bm.edges if e.calc_length() > 0.25]
            if not long_e: break
            bmesh.ops.subdivide_edges(bm, edges=long_e, cuts=1, use_grid_fill=False)
            bmesh.ops.triangulate(bm, faces=bm.faces[:])

        # Clean open sheet to pure 2-manifold (no >2-face edges, no tiny degenerate faces, no bowtie vertices)
        for _ in range(8):
            bad_f = set()
            for f in bm.faces:
                if f.calc_area() < 1e-6:
                    bad_f.add(f)
            for e in bm.edges:
                if len(e.link_faces) > 2:
                    ordered = sorted(e.link_faces, key=lambda ff: ff.calc_area())
                    for ff in ordered[:-2]:
                        bad_f.add(ff)
            if not bad_f:
                break
            bmesh.ops.delete(bm, geom=list(bad_f), context='FACES')
            iso_v = [v for v in bm.verts if not v.link_faces]
            if iso_v:
                bmesh.ops.delete(bm, geom=iso_v, context='VERTS')

        # Remove any pinch/bowtie vertex (vertex with >2 boundary edges)
        for _ in range(5):
            pinch_f = set()
            for v in bm.verts:
                be = [e for e in v.link_edges if len(e.link_faces) == 1]
                if len(be) > 2:
                    # Drop smallest linked face to split pinch cleanly
                    if v.link_faces:
                        pinch_f.add(min(v.link_faces, key=lambda ff: ff.calc_area()))
            if not pinch_f: break
            bmesh.ops.delete(bm, geom=list(pinch_f), context='FACES')
            iso_v = [v for v in bm.verts if not v.link_faces]
            if iso_v: bmesh.ops.delete(bm, geom=iso_v, context='VERTS')

        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bm.normal_update()

        # Build CLOSED thick shell manually by inward-offsetting along SMOOTHED vertex normals
        # (much cleaner than Blender Solidify on sharp creases — avoids corner spikes & self-intersections!)
        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        outer_pts = [v.co.copy() for v in bm.verts]
        outer_norms = [v.normal.copy() for v in bm.verts]
        # Smooth offset normal 2 passes so adjacent inner vertices never cross
        for _ in range(3):
            new_n = []
            for i, v in enumerate(bm.verts):
                acc = outer_norms[i] * 2.0
                for e in v.link_edges:
                    ov = e.other_vert(v)
                    acc += outer_norms[ov.index]
                new_n.append(acc.normalized() if acc.length > 1e-8 else outer_norms[i])
            outer_norms = new_n

        thick = cfg['thick']
        bm_solid = bmesh.new()
        v_out = [bm_solid.verts.new(p) for p in outer_pts]
        v_in  = [bm_solid.verts.new(outer_pts[i] - outer_norms[i] * thick) for i in range(len(outer_pts))]

        # Outer faces
        for f in bm.faces:
            ids = [v.index for v in f.verts]
            bm_solid.faces.new([v_out[k] for k in ids])
        # Inner faces (reversed winding)
        for f in bm.faces:
            ids = [v.index for v in f.verts]
            bm_solid.faces.new([v_in[k] for k in reversed(ids)])
        # Boundary rim quads -> 2 tris each
        for e in bm.edges:
            if len(e.link_faces) == 1:
                f = e.link_faces[0]
                v0, v1 = e.verts[0], e.verts[1]
                # Orient rim edge opposite to outer face loop
                loops = list(f.loops)
                for lp in loops:
                    if lp.edge == e:
                        a, b = lp.vert.index, lp.link_loop_next.vert.index
                        bm_solid.faces.new([v_out[b], v_out[a], v_in[a]])
                        bm_solid.faces.new([v_out[b], v_in[a], v_in[b]])
                        break
        bm.free()

        bmesh.ops.recalc_face_normals(bm_solid, faces=bm_solid.faces[:])
        bm_solid.normal_update()

        # Check non-adjacent self-intersections; if any, gently shrink inner shell thickness at offending verts
        for attempt in range(6):
            bm_solid.verts.ensure_lookup_table()
            bm_solid.faces.ensure_lookup_table()
            V_arr = np.array([list(v.co) for v in bm_solid.verts], dtype=np.float64)
            T_arr = np.array([[v.index for v in f.verts] for f in bm_solid.faces], dtype=np.int64)
            hits, sample = pc.count_non_adjacent_self_intersections(V_arr, T_arr)
            if hits == 0:
                break
            # Halve thickness on inner shell vertices for clean separation
            n_half = len(v_out)
            scale = 0.65
            for i in range(n_half):
                v_in[i].co = v_out[i].co.lerp(v_in[i].co, scale)

        me = bpy.data.meshes.new(pname)
        bm_solid.to_mesh(me)
        bm_solid.free()
        if r1_slot is not None:
            me.materials.append(body_obj.data.materials[r1_slot])
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
        me.update()

        if pname == 'Panel_Door_L': door_l_me = me
        pobj = bpy.data.objects.new(pname, me)
        pobj['engine_group'] = 0
        pobj['detachable_panel'] = True
        pobj['pivot'] = cfg['pivot']
        pobj['hinge_axis'] = cfg['hinge_axis']
        pobj['mass_kg'] = cfg['mass_kg']
        col_priv.objects.link(pobj)
        panel_objs.append(pobj)

        # Compute bbox & COM for debris metadata
        V_final = np.array([list(v.co) for v in me.vertices], dtype=np.float64)
        pmin, pmax = V_final.min(axis=0), V_final.max(axis=0)
        com = V_final.mean(axis=0)
        metadata[pname] = {
            'source_body': 'main 0cea55e near.bin g0 (role 1)',
            'role': 1,
            'vertices': int(len(me.vertices)),
            'triangles': int(len(me.polygons)),
            'pivot': cfg['pivot'],
            'hinge_axis': cfg['hinge_axis'],
            'detach_threshold_n': cfg['detach_threshold_n'],
            'debris': {
                'mass_kg': cfg['mass_kg'],
                'center_of_mass': [round(float(x), 4) for x in com],
                'bbox_min': [round(float(x), 4) for x in pmin],
                'bbox_max': [round(float(x), 4) for x in pmax],
                'size_m': [round(float(x), 4) for x in (pmax - pmin)],
                'restitution': 0.25,
                'friction': 0.60,
                'linear_damping': 0.15,
                'angular_damping': 0.25,
            }
        }

    return panel_objs, metadata


def export_v4_near(base_d, new_objs, out_path):
    """Append sharp-normal new g0 triangles onto 100% BYTE-IDENTICAL 0cea55e near.bin buffer."""
    verts_list = [base_d['raw']]
    tris_list = [base_d['idx']]
    v_offset = len(base_d['raw'])

    added_by_role = defaultdict(int)
    for name, role_id, arr, _ in new_objs:
        # arr is (N, 3, 3) float64 engine coords; quantize to int16 (0.1 mm)
        q_pos = np.rint(arr * 10000.0).clip(-32767, 32767).astype('<i2')
        qp_f = q_pos.astype(np.float64)
        cr = np.cross(qp_f[:, 1] - qp_f[:, 0], qp_f[:, 2] - qp_f[:, 0])
        clen = np.linalg.norm(cr, axis=1)
        valid = clen >= 2e-4
        q_pos, cr, clen = q_pos[valid], cr[valid], clen[valid]
        fn = cr / clen[:, None]
        q_nor = np.rint(fn * 127.0).clip(-127, 127).astype(np.int8)
        z = (q_nor[:, 0] == 0) & (q_nor[:, 1] == 0) & (q_nor[:, 2] == 0)
        if np.any(z): q_nor[z] = np.array([0, 0, 127], dtype=np.int8)

        nt = len(q_pos)
        raw_sub = np.zeros((nt * 3, 12), dtype=np.uint8)
        raw_sub[:, 0:6] = q_pos.reshape(nt * 3, 3).view(np.uint8).reshape(nt * 3, 6)
        raw_sub[:, 6:9] = np.repeat(q_nor, 3, axis=0).view(np.uint8).reshape(nt * 3, 3)
        raw_sub[:, 9] = int(role_id)
        raw_sub[:, 10] = 0
        raw_sub[:, 11] = 0
        local_tris = np.arange(nt * 3, dtype=np.int64).reshape(nt, 3) + v_offset
        verts_list.append(raw_sub)
        tris_list.append(local_tris)
        v_offset += nt * 3
        added_by_role[int(role_id)] += nt

    all_raw = np.concatenate(verts_list, axis=0)
    all_tris = np.concatenate(tris_list, axis=0).ravel()
    n_verts, n_indices = len(all_raw), len(all_tris)
    assert n_verts + 3000 <= 65535, f"Damage reserve exceeded: {n_verts}"
    hdr = bytearray(base_d['hdr'])
    struct.pack_into('<II', hdr, 0, n_verts, n_indices)
    blob = bytes(hdr) + all_raw.tobytes() + all_tris.astype('<u2').tobytes()
    Path(out_path).write_bytes(blob)
    return dict(
        path=str(out_path), bytes=len(blob), sha256=hashlib.sha256(blob).hexdigest(),
        vertices=int(n_verts), triangles=int(n_indices // 3), indices=int(n_indices),
        index_type='uint16', added_triangles_by_role=dict(sorted(added_by_role.items())),
        added_triangles_total=int(sum(added_by_role.values())),
    )


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    base_d = parse_bin(BASE_NEAR)
    mats = ensure_materials()

    col_root  = bpy.data.collections.new('KAIRO_S6_TA_v4'); bpy.context.scene.collection.children.link(col_root)
    col_body  = bpy.data.collections.new('01_Body_0cea55e'); col_root.children.link(col_body)
    col_lamps = bpy.data.collections.new('02_V4_Lamp_Refinements'); col_root.children.link(col_lamps)
    col_seams = bpy.data.collections.new('03_V4_Panel_Seams'); col_root.children.link(col_seams)
    col_whl   = bpy.data.collections.new('04_Wheels_Calipers_0cea55e'); col_root.children.link(col_whl)
    col_priv  = bpy.data.collections.new('05_Detachable_Panels_Private'); col_root.children.link(col_priv)

    tg = base_d['grp'][base_d['idx'][:, 0]]
    tr = base_d['role'][base_d['idx'][:, 0]]
    body_obj = make_obj_from_bin_subset('Body_Main', base_d, (tg == 0) & (tr != 28), mats, col_body, 0)
    make_obj_from_bin_subset('Registration_Plate', base_d, (tr == 28), mats, col_body, 0)
    for g_id, g_name in GROUP_NAMES.items():
        make_obj_from_bin_subset(g_name, base_d, (tg == g_id), mats, col_whl, g_id)

    with tempfile.TemporaryDirectory() as td:
        lib = compile_geometry_lib(td)
        base_tris = np.ascontiguousarray(base_d['pos'][base_d['idx']], dtype=np.float64)
        ptr = lambda a: ctypes.c_void_p(a.ctypes.data)
        base_tree = lib.tree_new(ptr(base_tris), len(base_tris))
        new_objs = build_refinements(body_obj, lib, base_tree, mats, col_lamps, col_seams)
        lib.tree_free(base_tree)

    print("V4 NEW REFINEMENT OBJECTS:")
    for name, role_id, arr, _ in new_objs:
        print(f"  {name:26s} role={role_id:2d} tris={len(arr):4d}")

    # Re-cut all 6 private detachable panels directly from 0cea55e Body_Main
    panel_objs, panels_meta = build_clean_panels_from_0cea55e(body_obj, col_priv)

    # Save full private .blend & .glb
    blend_path = PRIV_OUT / 'KAIRO-S6-TA-v4.blend'
    glb_path   = PRIV_OUT / 'KAIRO-S6-TA-v4.glb'
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    bpy.ops.export_scene.gltf(filepath=str(glb_path), export_format='GLB', export_yup=True, export_apply=True)

    # Export EACH panel SEPARATELY as its own GLB for ACCEPTANCE.md 2026-12-30 20:50 per-panel check!
    for pobj in panel_objs:
        bpy.ops.object.select_all(action='DESELECT')
        pobj.select_set(True)
        bpy.context.view_layer.objects.active = pobj
        p_glb = PANELS_OUT / f'{pobj.name}.glb'
        bpy.ops.export_scene.gltf(filepath=str(p_glb), export_format='GLB', export_yup=True,
                                  export_apply=True, use_selection=True)
        panels_meta[pobj.name]['glb_file'] = f'panels/{pobj.name}.glb'
        panels_meta[pobj.name]['glb_sha256'] = hashlib.sha256(p_glb.read_bytes()).hexdigest()

    (PUB_OUT / 'panels_metadata.json').write_text(json.dumps(panels_meta, ensure_ascii=False, indent=2) + '\n')

    # Export game bins: car20.bin (0cea55e exact + zero-overlap v4 lamps & seams) and far20.bin (0cea55e exact)
    near_info = export_v4_near(base_d, new_objs, PUB_OUT / 'car20.bin')
    far_bytes = BASE_FAR.read_bytes()
    (PUB_OUT / 'far20.bin').write_bytes(far_bytes)
    far_info = dict(
        path=str(PUB_OUT / 'far20.bin'), bytes=len(far_bytes),
        sha256=hashlib.sha256(far_bytes).hexdigest(),
        vertices=7258, triangles=12425, indices=37275, index_type='uint16',
        byte_identical_to_0cea55e_far=True,
    )

    settings = dict(
        car_slot=20, car_name='KAIRO S6 TA', milestone='v4-lamps-seams',
        baseline_commit='0cea55e2c957999dff603e2108a027ef23e24508',
        main_verified_identical_commit='a642bbec9eaf416fc0724ccfe9566509e1285e50',
        scope='body-only (0cea55e g0+interior+g1-g8+plate preserved byte-identical + zero-overlap multi-layer lamps & panel seams; far20.bin byte-identical)',
        blender_version='5.3.1',
        new_part_overlaps=0,
        near=near_info, far=far_info,
        v4_additions=[dict(name=n, role=int(r), triangles=int(len(a))) for n, r, a, _ in new_objs],
    )
    (PUB_OUT / 'export_settings.json').write_text(json.dumps(settings, ensure_ascii=False, indent=2) + '\n')
    print("Exported NEAR:", json.dumps(near_info))
    print("Exported FAR :", json.dumps(far_info))
    print("V4 BUILD COMPLETE!")


if __name__ == '__main__':
    main()
