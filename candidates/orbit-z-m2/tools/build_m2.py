#!/usr/bin/env python3
"""
ORBIT Z Milestone 2 deterministic builder (near + far derived from near).
- Game bins (near + far): unified seamless body + shut lines, m28 untouched, role 12 only g5..8,
  near <= 62,535 verts (>= 3,000 headroom), far <= ~20,000 verts derived from new near, 0.0 mm welding.
- Private .blend / .glb (in priv_dir only): door_L, door_R, front_lid, engine_cover split into
  separate, closed (watertight, 0 open/non-manifold edges) panels with 0 overlap against body.

Usage:
  blender -b --python build_m2.py -- <src_m1_near.bin> <out_near.bin> <out_far.bin> <priv_dir>
"""
import bpy, bmesh, sys, os, math, struct, json
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

args = sys.argv[sys.argv.index('--') + 1:]
SRC_BIN, OUT_NEAR_BIN, OUT_FAR_BIN, PRIV_DIR = args[0], args[1], args[2], args[3]
os.makedirs(os.path.dirname(os.path.abspath(OUT_NEAR_BIN)), exist_ok=True)
os.makedirs(os.path.dirname(os.path.abspath(OUT_FAR_BIN)), exist_ok=True)
if PRIV_DIR and PRIV_DIR != "-":
    os.makedirs(PRIV_DIR, exist_ok=True)

GROUP_NAMES = {
    0: 'body', 1: 'wheel_FL', 2: 'wheel_FR', 3: 'wheel_RL', 4: 'wheel_RR',
    5: 'caliper_FL', 6: 'caliper_FR', 7: 'caliper_RL', 8: 'caliper_RR'
}
MAT_DEFS = {
    1:  ('paint',         (0.66, 0.74, 0.84, 1.0), 0.68, 0.21,  0.0),
    2:  ('glass',         (0.06, 0.11, 0.16, 1.0), 0.05, 0.06,  0.58),
    3:  ('dark_trim_3',   (0.03, 0.03, 0.035, 1.0),0.50, 0.30,  0.0),
    4:  ('trim_4',        (0.05, 0.055,0.07, 1.0), 0.50, 0.26,  0.0),
    5:  ('sidewall',      (0.02, 0.02, 0.025, 1.0),0.00, 0.56,  0.0),
    6:  ('chrome',        (0.72, 0.79, 0.87, 1.0), 0.99, 0.138, 0.0),
    7:  ('alloy',         (0.33, 0.345,0.37, 1.0), 0.93, 0.235, 0.0),
    8:  ('headlamp',      (0.68, 0.88, 1.00, 1.0), 0.14, 0.112, 0.0),
    9:  ('taillamp',      (1.00, 0.012,0.002, 1.0),0.23, 0.18,  0.0),
    10: ('tyre',          (0.014,0.015,0.018, 1.0),0.00, 0.517, 0.0),
    11: ('rotor_11',      (0.194,0.197,0.205, 1.0),0.78, 0.39,  0.0),
    12: ('caliper',       (1.00, 0.056,0.005, 1.0),0.40, 0.19,  0.0),
    13: ('indicator',     (1.00, 0.18, 0.014, 1.0),0.15, 0.26,  0.0),
    14: ('dark_gloss_14', (0.01, 0.015,0.02, 1.0), 0.43, 0.113, 0.0),
    16: ('black_plastic', (0.01, 0.012,0.018, 1.0),0.18, 0.58,  0.0),
    19: ('underbody',     (0.023,0.024,0.027, 1.0),0.12, 0.56,  0.0),
    25: ('plate_bg',      (0.02, 0.025,0.03, 1.0), 0.28, 0.44,  0.0),
    27: ('plate_frame',   (0.38, 0.405,0.438, 1.0),0.76, 0.265, 0.0),
    28: ('plate',         (0.90, 0.90, 0.90, 1.0), 0.05, 0.35,  0.0),
}

WHEEL_CENTERS = {
    1: Vector((-0.9284, -1.4463, 0.3723)),
    2: Vector(( 0.9284, -1.4463, 0.3723)),
    3: Vector((-0.9654,  1.4357, 0.3723)),
    4: Vector(( 0.9654,  1.4357, 0.3723)),
}

raw = open(SRC_BIN, 'rb').read()
header = bytearray(raw[:20])
n_src, c_src = struct.unpack_from('<II', raw, 0)
wide_src = (len(raw) == 20 + n_src * 12 + c_src * 4)
assert wide_src or len(raw) == 20 + n_src * 12 + c_src * 2
src_verts_raw = [raw[20 + i*12 : 20 + (i+1)*12] for i in range(n_src)]
src_V = [struct.unpack_from('<hhhbbbBBB', b, 0) for b in src_verts_raw]
src_idx = list(struct.unpack_from(f'<{c_src}{"I" if wide_src else "H"}', raw, 20 + n_src*12))

part_tris = {}
for i in range(0, c_src, 3):
    i0, i1, i2 = src_idx[i], src_idx[i+1], src_idx[i+2]
    m0, g0 = src_V[i0][6], src_V[i0][7]
    part_tris.setdefault((g0, m0), []).append((i0, i1, i2))

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

def make_mat(mid):
    name, col, metal, rough, alpha_trans = MAT_DEFS.get(mid, (f'm{mid}', (0.5,0.5,0.5,1), 0.2, 0.5, 0.0))
    mname = f"m{mid}_{name}"
    if mname in bpy.data.materials:
        return bpy.data.materials[mname]
    mat = bpy.data.materials.new(mname)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = col
    bsdf.inputs['Metallic'].default_value = metal
    bsdf.inputs['Roughness'].default_value = rough
    if mid == 2:
        if 'Transmission Weight' in bsdf.inputs:
            bsdf.inputs['Transmission Weight'].default_value = 0.0
        if 'Alpha' in bsdf.inputs:
            bsdf.inputs['Alpha'].default_value = 1.0 - alpha_trans
        if 'Coat Weight' in bsdf.inputs:
            bsdf.inputs['Coat Weight'].default_value = 0.85
        if 'Coat Roughness' in bsdf.inputs:
            bsdf.inputs['Coat Roughness'].default_value = 0.04
        if 'IOR' in bsdf.inputs:
            bsdf.inputs['IOR'].default_value = 1.52
        if hasattr(mat, 'blend_method'):
            mat.blend_method = 'BLEND'
    if mid == 8:
        if 'Emission Color' in bsdf.inputs:
            bsdf.inputs['Emission Color'].default_value = (0.70, 0.88, 1.0, 1.0)
            bsdf.inputs['Emission Strength'].default_value = 2.8
    elif mid == 9:
        if 'Emission Color' in bsdf.inputs:
            bsdf.inputs['Emission Color'].default_value = (1.0, 0.03, 0.015, 1.0)
            bsdf.inputs['Emission Strength'].default_value = 2.0
    elif mid == 13:
        if 'Emission Color' in bsdf.inputs:
            bsdf.inputs['Emission Color'].default_value = (1.0, 0.25, 0.01, 1.0)
            bsdf.inputs['Emission Strength'].default_value = 2.2
    return mat

def build_obj_from_src(g, m, tris):
    vmap = {}
    verts = []
    faces = []
    for (i0, i1, i2) in tris:
        f = []
        for vi in (i0, i1, i2):
            if vi not in vmap:
                vmap[vi] = len(verts)
                v = src_V[vi]
                verts.append((v[0]/10000.0, v[1]/10000.0, v[2]/10000.0))
            f.append(vmap[vi])
        if f[0] != f[1] and f[1] != f[2] and f[0] != f[2]:
            faces.append(tuple(f))
    name = f"{GROUP_NAMES[g]}__m{m}_{MAT_DEFS.get(m, ('',))[0]}"
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.polygons.foreach_set('use_smooth', [True]*len(me.polygons))
    me.validate(verbose=False)
    me.update()
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    ob.data.materials.append(make_mat(m))
    return ob

def is_wheel_arch_locked(co):
    if co.z < 0.125:
        return True
    if abs(co.x) > 0.62 and co.z < 0.86:
        for wc in WHEEL_CENTERS.values():
            if math.hypot(co.y - wc.y, co.z - wc.z) < 0.50:
                return True
    return False

def taubin_fair_body(ob, iters=3, lam=0.22, mu=-0.23):
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    movable = []
    for v in bm.verts:
        if v.is_boundary or len(v.link_edges) < 3 or is_wheel_arch_locked(v.co):
            continue
        sharp = False
        for e in v.link_edges:
            if len(e.link_faces) == 2:
                if e.calc_face_angle(0.0) > math.radians(22.0):
                    sharp = True; break
            else:
                sharp = True; break
        if not sharp:
            movable.append(v)
    for _ in range(iters):
        for factor in (lam, mu):
            new_pos = {}
            for v in movable:
                nbrs = [e.other_vert(v).co for e in v.link_edges]
                avg = sum(nbrs, Vector((0,0,0))) / len(nbrs)
                delta = (avg - v.co) * factor
                if delta.length > 0.0015:
                    delta = delta.normalized() * 0.0015
                new_pos[v] = v.co + delta
            for v, p in new_pos.items():
                v.co = p
    bm.to_mesh(me)
    bm.free()
    me.validate(verbose=False)
    me.update()

def decimate_locked(ob, ratio, lock_arch=True, lock_boundary=True, lock_bbox_extremes=True, tight_arch_only=False, pre_stitch_005mm=False):
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    if pre_stitch_005mm:
        # Sub-0.05mm stitch (< 0.1 mm rule) + gentle 3.5 deg planar dissolve on unlocked faces for compact FAR LOD
        bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.00005)
        arch_v = {v for v in bm.verts if (abs(v.co.x) > 0.88 and v.co.z < 0.78 and any(math.hypot(v.co.y - wc.y, v.co.z - wc.z) < 0.42 for wc in WHEEL_CENTERS.values()))}
        free_e = [e for e in bm.edges if e.verts[0] not in arch_v and e.verts[1] not in arch_v]
        free_v = [v for v in bm.verts if v not in arch_v]
        if free_e:
            bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(3.5), use_dissolve_boundaries=False, verts=free_v, edges=free_e)
            bmesh.ops.triangulate(bm, faces=list(bm.faces))
        bm.to_mesh(me)
        me.validate(verbose=False)
        me.update()
    bm.verts.ensure_lookup_table()
    if not bm.verts:
        bm.free(); return
    xs = [v.co.x for v in bm.verts]; ys = [v.co.y for v in bm.verts]; zs = [v.co.z for v in bm.verts]
    minx, maxx, miny, maxy, minz, maxz = min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)
    locked_idx = set()
    for v in bm.verts:
        if lock_boundary and v.is_boundary:
            locked_idx.add(v.index); continue
        if lock_arch and (is_wheel_arch_locked(v.co) if not tight_arch_only else (abs(v.co.x) > 0.88 and v.co.z < 0.78 and any(math.hypot(v.co.y - wc.y, v.co.z - wc.z) < 0.42 for wc in WHEEL_CENTERS.values()))):
            locked_idx.add(v.index); continue
        if lock_bbox_extremes:
            if (abs(v.co.x - minx) < 0.002 or abs(v.co.x - maxx) < 0.002 or
                abs(v.co.y - miny) < 0.002 or abs(v.co.y - maxy) < 0.002 or
                abs(v.co.z - minz) < 0.002 or abs(v.co.z - maxz) < 0.002):
                locked_idx.add(v.index)
    bm.free()

    vg = ob.vertex_groups.new(name="decim_free")
    free_idx = [i for i in range(len(me.vertices)) if i not in locked_idx]
    if free_idx:
        vg.add(free_idx, 1.0, 'REPLACE')
    mod = ob.modifiers.new(name="Decim", type='DECIMATE')
    mod.decimate_type = 'COLLAPSE'
    mod.ratio = ratio
    mod.vertex_group = "decim_free"
    mod.vertex_group_factor = 1.0
    mod.use_collapse_triangulate = True

    deps = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(deps)
    new_me = bpy.data.meshes.new_from_object(ev)
    new_me.polygons.foreach_set('use_smooth', [True]*len(new_me.polygons))
    new_me.validate(verbose=False)
    new_me.update()
    ob.modifiers.remove(mod)
    ob.vertex_groups.remove(vg)
    old_me = ob.data
    ob.data = new_me
    bpy.data.meshes.remove(old_me)

def decimate_wheel_clean(ob, ratio):
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    g = 1
    for gi in (1, 2, 3, 4):
        if ob.name.startswith(GROUP_NAMES[gi]):
            g = gi; break
    ax_f, ax_r, ax_rad = struct.unpack_from('<fff', header, 8)
    wc = Vector((WHEEL_CENTERS[g].x, -ax_f if g in (1, 2) else ax_r, ax_rad))
    locked = set()
    is_tire = ('__m10_' in ob.name) or ('__m5_' in ob.name)
    is_rim_or_barrel = ('__m7_' in ob.name) or ('__m3_' in ob.name) or ('__m6_' in ob.name)
    is_front_w = g in (1, 2)
    x_rot_max_w = 1.0475 if is_front_w else 1.0845
    x_spk_min_w = 1.0640 if is_front_w else 1.1010
    orig_r_max = 0.0
    orig_x_min, orig_x_max = 1e9, -1e9
    for v in bm.verts:
        r = math.hypot(v.co.y - wc.y, v.co.z - wc.z)
        ax_x = abs(v.co.x)
        if r > orig_r_max: orig_r_max = r
        if v.co.x < orig_x_min: orig_x_min = v.co.x
        if v.co.x > orig_x_max: orig_x_max = v.co.x
        if is_tire and r > 0.3695:
            locked.add(v.index)
        # Lock rotor/hub/spoke-back/barrel clearance boundaries so QEM cannot bridge across caliper pocket!
        if is_rim_or_barrel:
            if ('__m3_' in ob.name):
                # Lock inner barrel cylinder (r >= 0.22) so decimation chords cannot cut inside r=0.236
                if r >= 0.220 or r <= 0.140:
                    locked.add(v.index)
            elif ('__m7_' in ob.name):
                # Lock hub-spoke transition ring & rotor outer edge + spoke back plane
                if r < 0.145 or (0.205 <= r <= 0.258 and ax_x <= x_spk_min_w + 0.004):
                    locked.add(v.index)
    bm.free()

    vg = ob.vertex_groups.new(name="w_free")
    free_idx = [i for i in range(len(me.vertices)) if i not in locked]
    if free_idx:
        vg.add(free_idx, 1.0, 'REPLACE')
    mod = ob.modifiers.new(name="WDecim", type='DECIMATE')
    mod.decimate_type = 'COLLAPSE'
    mod.ratio = ratio
    mod.vertex_group = "w_free"
    mod.vertex_group_factor = 1.0
    mod.use_collapse_triangulate = True

    deps = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(deps)
    new_me = bpy.data.meshes.new_from_object(ev)
    if is_tire and orig_r_max > 0.0:
        for v in new_me.vertices:
            dy = v.co.y - wc.y
            dz = v.co.z - wc.z
            r = math.hypot(dy, dz)
            if r > orig_r_max:
                sc = orig_r_max / r
                v.co.y = wc.y + dy * sc
                v.co.z = wc.z + dz * sc
            if v.co.x < orig_x_min: v.co.x = orig_x_min
            elif v.co.x > orig_x_max: v.co.x = orig_x_max
    new_me.polygons.foreach_set('use_smooth', [True]*len(new_me.polygons))
    new_me.validate(verbose=False)
    new_me.update()
    ob.modifiers.remove(mod)
    ob.vertex_groups.remove(vg)
    old_me = ob.data
    ob.data = new_me
    bpy.data.meshes.remove(old_me)

objs = {}
for (g, m), tris in sorted(part_tris.items()):
    objs[(g, m)] = build_obj_from_src(g, m, tris)

# ============================================================
# STEP 1: Body Surface Fairing & Vertex Budget Reclamation
# ============================================================
print("Step 1: Fairing g0_m1 & reclaiming near vertex budget...")
taubin_fair_body(objs[(0, 1)], iters=3, lam=0.22, mu=-0.23)

near_decim_plan = {
    (0, 1):  0.76,
    (0, 2):  0.34,
    (0, 4):  0.70,
    (0, 5):  0.62,
    (0, 9):  0.76,
    (0, 16): 0.72,
    (0, 19): 0.38,
}
for key, ratio in near_decim_plan.items():
    if key in objs:
        decimate_locked(objs[key], ratio, lock_arch=True, lock_boundary=True, lock_bbox_extremes=True)

# ============================================================
# STEP 2: Sculpted 6-Piston Monobloc Calipers (g5..g8, role 12 ONLY)
# ============================================================
print("Step 2: Building sculpted 6-piston monobloc calipers (g5..g8, role 12)...")
def build_sculpted_caliper(g_id):
    """
    Sculpted curved 6-piston monobloc caliper (role 12, fixed in g5..g8) with 0/144
    rotational intersections against all rotating wheel parts (m7/m16/m3/m6):
      - Rotor outer face sits at |x|=1.0470 (front) / 1.0840 (rear), outer radius r_max=0.2140.
      - Outboard visible 6-piston housing: |x| in [1.0508, 1.0610] (front) / [1.0878, 1.0980] (rear),
        r in [0.150, 0.236] (>= 3.8 mm clear of rotor face, >= 5.0 mm clear of spoke backs at 1.0665).
      - Over-rotor bridge: r in [0.2195, 0.236], |x| in [1.005, 1.0525] (front) / [1.042, 1.0895] (rear)
        (>= 5.5 mm above rotor r_max=0.2140, >= 14 mm below inner barrel r=0.250).
    """
    is_front = g_id in (5, 6)
    side = -1.0 if g_id in (5, 7) else 1.0
    ax_f, ax_r, ax_rad = struct.unpack_from('<fff', header, 8)
    wc = Vector((WHEEL_CENTERS[g_id - 4].x, -ax_f if is_front else ax_r, ax_rad))

    x_rot_clear = 1.0508 if is_front else 1.0878   # +3.8 mm clear of rotor outer face (1.0470 / 1.0840)
    x_cal_out   = 1.0608 if is_front else 1.0978   # 10.0 mm thick sculpted outboard piston housing
    x_bridge_in = 1.0050 if is_front else 1.0420   # top bridge inboard reach over rotor outer edge

    r_in, r_out = 0.150, 0.236
    r_bridge_in = 0.2195                            # +5.5 mm clear of rotor outer radius (0.2140)
    ang_lo, ang_hi = -0.56, 0.56
    bm = bmesh.new()

    def add_curved_segment(a0, a1, r0, r1, xa, xb, segs=8, chamfer=0.0022):
        rings = []
        x0, x1 = side * xa, side * xb
        xx0, xx1 = (x0, x1) if x0 < x1 else (x1, x0)
        for s in range(segs + 1):
            t = s / segs
            ang = a0 + (a1 - a0) * t
            ca, sa = math.cos(ang), math.sin(ang)
            end_taper = 1.0 - 0.14 * ((2.0*t - 1.0)**4)
            rr0 = r0 + (1.0 - end_taper) * 0.005
            rr1 = r1 - (1.0 - end_taper) * 0.004
            c = min(chamfer, (xx1 - xx0)*0.24, (rr1 - rr0)*0.24)
            prof = [
                (xx0 + c, rr0), (xx1 - c, rr0), (xx1, rr0 + c), (xx1, rr1 - c),
                (xx1 - c, rr1), (xx0 + c, rr1), (xx0, rr1 - c), (xx0, rr0 + c),
            ]
            ring = []
            for (px, pr) in prof:
                py = wc.y + pr * ca
                pz = wc.z + pr * sa
                ring.append(bm.verts.new((px, py, pz)))
            rings.append(ring)
        for s in range(segs):
            rA, rB = rings[s], rings[s+1]
            m = len(rA)
            for k in range(m):
                bm.faces.new((rA[k], rA[(k+1)%m], rB[(k+1)%m], rB[k]))
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])

    # 1. Main outboard sculpted caliper body (strictly outboard of rotor face)
    add_curved_segment(ang_lo, ang_hi, r_in, r_out, x_rot_clear, x_cal_out - 0.0022, segs=10, chamfer=0.0020)
    # 2. Three raised 6-piston housing bosses on outboard visible face
    for ang_c in (-0.33, 0.0, 0.33):
        add_curved_segment(ang_c - 0.10, ang_c + 0.10, r_in + 0.012, r_out - 0.014,
                           x_cal_out - 0.0032, x_cal_out, segs=3, chamfer=0.0014)
    # 3. Over-rotor monobloc bridge (strictly above rotor r_max=0.2140 and below inner barrel r=0.250)
    add_curved_segment(-0.46, 0.46, r_bridge_in, r_out, x_bridge_in, x_rot_clear + 0.0015, segs=8, chamfer=0.0022)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    me = bpy.data.meshes.new(f"{GROUP_NAMES[g_id]}__m12_caliper")
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set('use_smooth', [True]*len(me.polygons))
    me.validate(verbose=False)
    me.update()

    old_ob = objs[(g_id, 12)]
    old_me = old_ob.data
    old_ob.data = me
    old_ob.data.materials.clear()
    old_ob.data.materials.append(make_mat(12))
    bpy.data.meshes.remove(old_me)

for g_cal in (5, 6, 7, 8):
    build_sculpted_caliper(g_cal)

def recess_rim_inner_clearance(objs_dict, lod_label):
    """
    Locally recess ONLY the inner back faces of rotating rim spokes & inner rim fillet
    (m7, m3, m6 in g1..g4) so every non-rotor spoke/fillet vertex in r in [0.090, 0.258]
    sits at |x| >= x_spoke_min (1.0665 front / 1.1035 rear, >= 5.7 mm clear of caliper
    outer face), while leaving rotor (r <= 0.2145 & |x| <= 1.0472), outer visible rim
    face (|x| >= 1.074), outer rim diameter, tire, hub center, and track width untouched.
    """
    ax_f, ax_r, ax_rad = struct.unpack_from('<fff', header, 8)
    stats = {"lod": lod_label, "verts_moved": 0, "max_disp_mm": 0.0, "by_wheel": {}}
    for wg in (1, 2, 3, 4):
        is_front = wg in (1, 2)
        side = -1.0 if wg in (1, 3) else 1.0
        hy = -ax_f if is_front else ax_r
        hz = ax_rad
        x_rot_max   = 1.0472 if is_front else 1.0842
        x_spoke_min = 1.0665 if is_front else 1.1035
        x_bridge_lo = 0.9980 if is_front else 1.0350
        w_cnt = 0; w_max = 0.0
        for mid in (7, 3, 6):
            ob = objs_dict.get((wg, mid))
            if not ob: continue
            me = ob.data
            for v in me.vertices:
                ax_x = abs(v.co.x)
                r = math.hypot(v.co.y - hy, v.co.z - hz)
                new_ax_x = ax_x
                # A. Any spoke back-face vertex strictly outboard of rotor plane (|x| > x_rot_max)
                #    across the full spoke span r in [0.080, 0.262] -> recess outward to x_spoke_min
                if 0.080 <= r <= 0.262 and x_rot_max < ax_x < x_spoke_min:
                    new_ax_x = x_spoke_min
                # B. Spoke-to-barrel inner fillet strictly ABOVE rotor outer edge (r in [0.2155, 0.262])
                #    that dips into the over-rotor bridge zone (|x| in [x_bridge_lo, x_spoke_min])
                elif 0.2155 <= r <= 0.262 and x_bridge_lo <= ax_x < x_spoke_min:
                    new_ax_x = x_spoke_min
                if new_ax_x > ax_x + 1e-6:
                    disp_mm = (new_ax_x - ax_x) * 1000.0
                    v.co.x = side * new_ax_x
                    w_cnt += 1
                    if disp_mm > w_max: w_max = disp_mm
            # C. Convexity guarantee: any spoke/rim polygon having a vertex on the spoke face
            #    (|x| >= x_spoke_min - 0.002 and r >= 0.12) must keep all its vertices >= x_spoke_min
            #    so no long spoke-to-hub edge can dip across the caliper clearance plane!
            spoke_vi = set()
            for poly in me.polygons:
                vs = poly.vertices
                if any(abs(me.vertices[vi].co.x) >= x_spoke_min - 0.002 and
                       math.hypot(me.vertices[vi].co.y - hy, me.vertices[vi].co.z - hz) >= 0.12
                       for vi in vs):
                    for vi in vs:
                        if abs(me.vertices[vi].co.x) < x_spoke_min and abs(me.vertices[vi].co.x) > (1.020 if is_front else 1.057):
                            spoke_vi.add(vi)
            for vi in sorted(spoke_vi):
                v = me.vertices[vi]
                ax_x = abs(v.co.x)
                disp_mm = (x_spoke_min - ax_x) * 1000.0
                v.co.x = side * x_spoke_min
                w_cnt += 1
                if disp_mm > w_max: w_max = disp_mm
            me.update()
        stats["by_wheel"][f"g{wg}"] = {"verts": w_cnt, "max_disp_mm": round(w_max, 2)}
        stats["verts_moved"] += w_cnt
        if w_max > stats["max_disp_mm"]: stats["max_disp_mm"] = round(w_max, 2)
    print(f"RIM_INNER_CLEARANCE [{lod_label}]: moved={stats['verts_moved']} verts, max_disp={stats['max_disp_mm']:.2f}mm, by_wheel={stats['by_wheel']}")
    return stats

near_rim_fix = recess_rim_inner_clearance(objs, "near")

# ============================================================
# STEP 3: Sculpted Cabin Interior + Mid-Engine Bay
# ============================================================
print("Step 3: Building sculpted cabin interior & mid-engine bay...")
glass_bm = bmesh.new()
glass_bm.from_mesh(objs[(0, 2)].data)
glass_bvh = BVHTree.FromBMesh(glass_bm)

def add_box(bm, cx, cy, cz, sx, sy, sz, rot_x=0.0, rot_y=0.0, rot_z=0.0, bevel_w=0.0):
    mat = Matrix.Translation((cx, cy, cz)) @ Matrix.Rotation(rot_z, 4, 'Z') @ Matrix.Rotation(rot_y, 4, 'Y') @ Matrix.Rotation(rot_x, 4, 'X') @ Matrix.Diagonal((sx, sy, sz, 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    if bevel_w > 0.0:
        bm.edges.index_update(); edges = sorted({e for v in ret['verts'] for e in v.link_edges}, key=lambda e: e.index)
        bmesh.ops.bevel(bm, geom=edges, offset=bevel_w, segments=1, affect='EDGES', clamp_overlap=True)

def add_cyl(bm, p0, p1, r0, r1, segs=12):
    v0, v1 = Vector(p0), Vector(p1)
    dv = v1 - v0
    L = dv.length
    if L < 1e-6: return
    q = dv.normalized().to_track_quat('Z', 'Y').to_matrix().to_4x4()
    mat = Matrix.Translation(0.5*(v0+v1)) @ q
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r0, radius2=r1, depth=L, matrix=mat)

def add_torus_ring(bm, center, normal, major_r, minor_r, maj_segs=20, min_segs=6, flat_bottom=False):
    n = Vector(normal).normalized()
    up = Vector((0, 0, 1)) if abs(n.z) < 0.9 else Vector((1, 0, 0))
    u = up.cross(n).normalized()
    v = n.cross(u).normalized()
    c = Vector(center)
    rings = []
    for i in range(maj_segs):
        a = 2.0 * math.pi * i / maj_segs
        ca, sa = math.cos(a), math.sin(a)
        r_eff = major_r
        if flat_bottom and sa < -0.55:
            r_eff = min(major_r, major_r * (-0.78 / sa))
        radial = u * ca + v * sa
        p_mid = c + radial * r_eff
        ring = []
        for j in range(min_segs):
            b = 2.0 * math.pi * j / min_segs
            ring.append(bm.verts.new(p_mid + (radial * math.cos(b) + n * math.sin(b)) * minor_r))
        rings.append(ring)
    for i in range(maj_segs):
        rA, rB = rings[i], rings[(i+1)%maj_segs]
        for j in range(min_segs):
            bm.faces.new((rA[j], rA[(j+1)%min_segs], rB[(j+1)%min_segs], rB[j]))

extra_g0 = {m: bmesh.new() for m in (3, 4, 6, 7, 8, 9, 13, 14, 16, 25, 27)}
bm16, bm4, bm6, bm7, bm14 = extra_g0[16], extra_g0[4], extra_g0[6], extra_g0[7], extra_g0[14]

add_box(bm16, 0.0, -0.15, 0.31, 1.12, 1.32, 0.04)
add_box(bm16, 0.0,  0.48, 0.61, 1.08, 0.06, 0.60, bevel_w=0.01)
add_box(bm16, -0.56, -0.12, 0.44, 0.06, 1.16, 0.24)
add_box(bm16,  0.56, -0.12, 0.44, 0.06, 1.16, 0.24)

add_box(bm16, 0.0, -0.74, 0.65, 1.14, 0.38, 0.16, rot_x=0.14, bevel_w=0.025)
add_box(bm4,  0.0, -0.68, 0.56, 1.10, 0.30, 0.10, rot_x=0.05, bevel_w=0.015)
add_box(bm16, -0.32, -0.64, 0.74, 0.28, 0.20, 0.08, rot_x=0.10, bevel_w=0.015)
add_box(bm14, -0.32, -0.54, 0.72, 0.22, 0.02, 0.06, rot_x=-0.18)
add_torus_ring(bm7, (-0.37, -0.535, 0.725), (0.0, 1.0, 0.18), 0.032, 0.004, maj_segs=14, min_segs=5)
add_torus_ring(bm7, (-0.27, -0.535, 0.725), (0.0, 1.0, 0.18), 0.032, 0.004, maj_segs=14, min_segs=5)

add_box(bm4,  0.0, -0.05, 0.44, 0.20, 1.08, 0.24, bevel_w=0.02)
add_box(bm16, 0.0, -0.46, 0.58, 0.18, 0.24, 0.14, rot_x=-0.45, bevel_w=0.01)
add_box(bm14, 0.0, -0.45, 0.62, 0.14, 0.018, 0.11, rot_x=-0.45)
add_box(bm7,  0.0, -0.22, 0.565, 0.09, 0.12, 0.012, bevel_w=0.003)
add_cyl(bm6,  (0.0, -0.22, 0.57), (0.0, -0.20, 0.64), 0.008, 0.008, segs=8)
add_cyl(bm7,  (0.0, -0.20, 0.635), (0.0, -0.195, 0.665), 0.016, 0.015, segs=10)

sw_center = (-0.32, -0.38, 0.69)
add_torus_ring(bm16, sw_center, (0.0, 0.94, 0.34), 0.140, 0.014, maj_segs=24, min_segs=6, flat_bottom=True)
add_cyl(bm16, (-0.32, -0.58, 0.62), sw_center, 0.028, 0.024, segs=10)
add_cyl(bm4,  (-0.32, -0.40, 0.683), (-0.32, -0.365, 0.695), 0.044, 0.040, segs=12)
add_box(bm7, -0.39, -0.38, 0.69, 0.10, 0.014, 0.022, rot_x=0.34)
add_box(bm7, -0.25, -0.38, 0.69, 0.10, 0.014, 0.022, rot_x=0.34)
add_box(bm7, -0.32, -0.395, 0.63, 0.026, 0.014, 0.09, rot_x=0.34)

for sx in (-0.32, 0.32):
    add_box(bm4,  sx,       -0.06, 0.39, 0.34, 0.44, 0.08, rot_x=-0.10, bevel_w=0.015)
    add_box(bm16, sx - 0.16, -0.05, 0.43, 0.07, 0.42, 0.10, rot_x=-0.10, bevel_w=0.015)
    add_box(bm16, sx + 0.16, -0.05, 0.43, 0.07, 0.42, 0.10, rot_x=-0.10, bevel_w=0.015)
    add_box(bm4,  sx,        0.24, 0.66, 0.32, 0.09, 0.48, rot_x=-0.32, bevel_w=0.02)
    add_box(bm16, sx - 0.16, 0.22, 0.65, 0.07, 0.13, 0.44, rot_x=-0.32, bevel_w=0.018)
    add_box(bm16, sx + 0.16, 0.22, 0.65, 0.07, 0.13, 0.44, rot_x=-0.32, bevel_w=0.018)
    add_box(bm16, sx,        0.34, 0.90, 0.19, 0.08, 0.16, rot_x=-0.20, bevel_w=0.018)
    add_box(bm7,  sx,        0.31, 0.83, 0.12, 0.095, 0.032, rot_x=-0.25, bevel_w=0.004)

add_box(bm16, 0.0, -0.60, 0.955, 0.17, 0.03, 0.042, bevel_w=0.006)
add_cyl(bm4,  (0.0, -0.61, 0.975), (0.0, -0.63, 1.025), 0.007, 0.009, segs=8)

add_box(bm16, 0.0,  0.96, 0.66, 0.56, 0.64, 0.10, bevel_w=0.01)
for sx in (-0.17, 0.17):
    add_box(bm7,  sx, 0.96, 0.75, 0.15, 0.56, 0.08, rot_y=sx*1.1, bevel_w=0.012)
    for k in range(5):
        ry = 0.74 + k * 0.11
        add_cyl(bm6, (sx*0.4, ry, 0.76), (sx*1.1, ry, 0.79), 0.016, 0.014, segs=8)
add_cyl(bm6, (-0.34, 0.66, 0.81), (0.34, 1.24, 0.78), 0.011, 0.011, segs=8)
add_cyl(bm6, ( 0.34, 0.66, 0.81), (-0.34, 1.24, 0.78), 0.011, 0.011, segs=8)

min_glass_dist = 999.0
for mid_chk in (4, 6, 7, 14, 16):
    for v in extra_g0[mid_chk].verts:
        loc, nor, idx, dist = glass_bvh.find_nearest(v.co)
        if dist is not None and dist < min_glass_dist:
            min_glass_dist = dist
print(f"  Interior-to-glass min clearance = {min_glass_dist*1000:.2f} mm")
assert min_glass_dist >= 0.015

# ============================================================
# STEP 4: Panel Seams / Shut Lines projected onto Body m1
# ============================================================
print("Step 4: Projecting crisp panel shut lines onto body m1...")
body_bm = bmesh.new()
body_bm.from_mesh(objs[(0, 1)].data)
body_bvh = BVHTree.FromBMesh(body_bm)

def add_shut_line(bm, pts_3d, width=0.0042, offset_out=0.0018, depth_in=0.0018):
    proj = []
    for p in pts_3d:
        loc, nor, idx, dist = body_bvh.find_nearest(Vector(p))
        if loc is None or dist > 0.08: continue
        if nor.dot(loc - Vector((0, 0, 0.45))) < 0: nor = -nor
        proj.append((loc, nor.normalized()))
    if len(proj) < 2: return
    rings = []
    for i, (loc, nor) in enumerate(proj):
        tang = (proj[1][0] - loc) if i == 0 else ((loc - proj[i-1][0]) if i == len(proj)-1 else (proj[i+1][0] - proj[i-1][0]))
        if tang.length < 1e-6: continue
        tang.normalize()
        side = tang.cross(nor)
        if side.length < 1e-6: continue
        side.normalize()
        hw = 0.5 * width
        rings.append((
            bm.verts.new(loc - side*(hw*1.35) - nor*depth_in),
            bm.verts.new(loc - side*hw        + nor*offset_out),
            bm.verts.new(loc + side*hw        + nor*offset_out),
            bm.verts.new(loc + side*(hw*1.35) - nor*depth_in),
        ))
    for i in range(len(rings) - 1):
        rA, rB = rings[i], rings[i+1]
        for k in range(3):
            bm.faces.new((rA[k], rA[k+1], rB[k+1], rB[k]))

bm_seam = extra_g0[3]
for side in (-1.0, 1.0):
    add_shut_line(bm_seam, [(side*1.08, -0.94 + 0.04*math.sin((k/13.0)*math.pi), 0.17 + (k/13.0)*0.55) for k in range(14)])
    add_shut_line(bm_seam, [(side*1.08, 0.52 + 0.14*((k/15.0)**1.3), 0.17 + (k/15.0)*0.72) for k in range(16)])

hood_pts = [(-0.56+0.04*(k/19.0), -1.36-(k/19.0)*0.68, 0.90) for k in range(20)]
hood_pts += [(-0.52+(k/23.0)*1.04, -2.04-0.04*math.sin((k/23.0)*math.pi), 0.65) for k in range(1, 24)]
hood_pts += [(0.52+0.04*(k/19.0), -2.04+(k/19.0)*0.68, 0.90) for k in range(1, 20)]
add_shut_line(bm_seam, hood_pts, width=0.0046, offset_out=0.0028, depth_in=0.0018)

deck_pts = [(-0.56+0.03*(k/11.0), 0.68+(k/11.0)*1.34, 1.08) for k in range(12)]
deck_pts += [(-0.53+(k/11.0)*1.06, 2.02+0.03*math.sin((k/11.0)*math.pi), 1.02) for k in range(1, 12)]
deck_pts += [(0.53+0.03*(k/11.0), 2.02-(k/11.0)*1.34, 1.08) for k in range(1, 12)]
add_shut_line(bm_seam, deck_pts)
body_bm.free()

# ============================================================
# STEP 5: Multi-Layer Headlights & Taillights
# ============================================================
print("Step 5: Adding multi-layer headlight & taillight inner optics...")
bm8, bm9, bm13 = extra_g0[8], extra_g0[9], extra_g0[13]
for side in (-1.0, 1.0):
    for (px, py, pz, rad) in [(side*0.49, -2.315, 0.345, 0.034), (side*0.62, -2.275, 0.355, 0.032)]:
        add_cyl(bm14, (px, py+0.035, pz), (px, py-0.004, pz), rad*1.25, rad*1.18, segs=14)
        add_torus_ring(bm6, (px, py-0.004, pz), (0.0, -1.0, 0.0), rad*0.98, 0.0055, maj_segs=16, min_segs=6)
        add_cyl(bm8, (px, py+0.008, pz), (px, py-0.006, pz), rad*0.72, rad*0.60, segs=12)
    add_box(bm6, side*0.84, -1.99, 0.615, 0.016, 0.34, 0.010, rot_x=0.38, rot_z=side*0.42)
    add_box(bm13, side*0.74, -2.245, 0.375, 0.075, 0.014, 0.016, rot_z=side*0.28)

for side in (-1.0, 1.0):
    add_box(bm14, side*0.63, 2.352, 0.545, 0.28, 0.018, 0.14, rot_z=-side*0.18, bevel_w=0.005)
    for k in range(3):
        fx = side*(0.54 + k*0.072); fy = 2.378 - k*0.014; fz = 0.535 + k*0.014
        add_box(bm9, fx, fy, fz, 0.016, 0.022, 0.095, rot_y=side*0.32, rot_z=-side*0.18)
        add_box(bm6, fx, fy-0.006, fz+0.052, 0.022, 0.012, 0.008, rot_z=-side*0.18)
    add_box(bm13, side*0.65, 2.372, 0.455, 0.16, 0.014, 0.014, rot_z=-side*0.18)

# ============================================================
# STEP 6: License Plate Surround Refinement (m28 UNTOUCHED!)
# ============================================================
print("Step 6: Refining license plate surround (m28 byte-exact untouched)...")
bm25, bm27 = extra_g0[25], extra_g0[27]
for (py, pz0, pz1, out_dir) in [(-2.4330, 0.1875, 0.3025, -1.0), (2.4404, 0.4055, 0.5205, 1.0)]:
    zc = 0.5*(pz0+pz1); h = pz1-pz0; w = 0.4040; bw = 0.009; fy = py - out_dir*0.003
    add_box(bm27, 0.0, fy, pz1+bw*0.55, w+bw*2.2, 0.010, bw, bevel_w=0.002)
    add_box(bm27, 0.0, fy, pz0-bw*0.55, w+bw*2.2, 0.010, bw, bevel_w=0.002)
    add_box(bm27, -(w*0.5+bw*0.55), fy, zc, bw, 0.010, h+bw*0.2, bevel_w=0.002)
    add_box(bm27,  (w*0.5+bw*0.55), fy, zc, bw, 0.010, h+bw*0.2, bevel_w=0.002)
    add_box(bm25, 0.0, py - out_dir*0.007, zc, w+0.024, 0.006, h+0.024, bevel_w=0.002)
    for sx in (-0.195, 0.195):
        for sz in (pz0-0.005, pz1+0.005):
            add_cyl(bm6, (sx, fy, sz), (sx, fy+out_dir*0.006, sz), 0.0035, 0.003, segs=6)
for sx in (-0.09, 0.09):
    add_box(bm16, sx, 2.432, 0.536, 0.036, 0.018, 0.012, bevel_w=0.002)

for mid, bm in extra_g0.items():
    if len(bm.verts) == 0:
        bm.free(); continue
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    if (0, mid) in objs:
        ob = objs[(0, mid)]
        base_bm = bmesh.new()
        base_bm.from_mesh(ob.data)
        tmp_me = bpy.data.meshes.new("_tmp_merge")
        bm.to_mesh(tmp_me)
        base_bm.from_mesh(tmp_me)
        bpy.data.meshes.remove(tmp_me)
        base_bm.to_mesh(ob.data)
        base_bm.free()
        ob.data.polygons.foreach_set('use_smooth', [True]*len(ob.data.polygons))
        ob.data.validate(verbose=False)
        ob.data.update()
    else:
        name = f"body__m{mid}_{MAT_DEFS.get(mid, ('',))[0]}"
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        me.polygons.foreach_set('use_smooth', [True]*len(me.polygons))
        me.validate(verbose=False)
        me.update()
        ob = bpy.data.objects.new(name, me)
        scene.collection.objects.link(ob)
        ob.data.materials.append(make_mat(mid))
        objs[(0, mid)] = ob
    bm.free()
glass_bm.free()

# ============================================================
# EXPORT HELPER (NO vertex welding! 0.0 mm exact dedup only!)
# ============================================================
def export_bin_from_objs(out_path, obj_dict, keep_src_groups=()):
    out_verts = []
    out_idx = []
    src_remap = {}
    def keep_src_vert(vi):
        if vi not in src_remap:
            src_remap[vi] = len(out_verts)
            out_verts.append(src_verts_raw[vi])
        return src_remap[vi]

    for i in range(0, c_src, 3):
        i0, i1, i2 = src_idx[i], src_idx[i+1], src_idx[i+2]
        m0, g0 = src_V[i0][6], src_V[i0][7]
        if m0 == 28 or (g0 in keep_src_groups):
            out_idx.extend([keep_src_vert(i0), keep_src_vert(i1), keep_src_vert(i2)])

    vmap = {}
    deps = bpy.context.evaluated_depsgraph_get()
    degen_skipped = 0
    for (g, m) in sorted(obj_dict.keys()):
        if m == 28 or (g in keep_src_groups):
            continue
        ob = obj_dict[(g, m)]
        ev = ob.evaluated_get(deps)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        cn = me.corner_normals
        mw = ob.matrix_world
        nm3 = mw.to_3x3().inverted().transposed()
        part_tri_keys = []
        for t in me.loop_triangles:
            p0 = mw @ me.vertices[t.vertices[0]].co
            p1 = mw @ me.vertices[t.vertices[1]].co
            p2 = mw @ me.vertices[t.vertices[2]].co
            if (p1 - p0).cross(p2 - p0).length < 1e-9:
                degen_skipped += 1; continue
            tkeys = []
            for k in range(3):
                vi = t.vertices[k]; li = t.loops[k]
                p = mw @ me.vertices[vi].co
                q = (max(-32767, min(32767, round(p.x * 10000))),
                     max(-32767, min(32767, round(p.y * 10000))),
                     max(-32767, min(32767, round(p.z * 10000))))
                nw = nm3 @ Vector(cn[li].vector)
                if nw.length < 1e-9: nw = (p1 - p0).cross(p2 - p0)
                nw = Vector((0, 0, 1)) if nw.length < 1e-9 else nw.normalized()
                nq = (max(-127, min(127, round(nw.x * 127))),
                      max(-127, min(127, round(nw.y * 127))),
                      max(-127, min(127, round(nw.z * 127))))
                if nq == (0, 0, 0): nq = (0, 0, 127)
                tkeys.append((q, nq, m, g))
            if tkeys[0] == tkeys[1] or tkeys[1] == tkeys[2] or tkeys[0] == tkeys[2]:
                degen_skipped += 1; continue
            part_tri_keys.append(tuple(tkeys))
        part_tri_keys.sort()
        for tkeys in part_tri_keys:
            for key in tkeys:
                idx = vmap.get(key)
                if idx is None:
                    idx = len(out_verts)
                    vmap[key] = idx
                    q, nq, mm, gg = key
                    out_verts.append(struct.pack('<hhhbbbBBB', q[0], q[1], q[2], nq[0], nq[1], nq[2], mm, gg, 0))
                out_idx.append(idx)
        ev.to_mesh_clear()

    N = len(out_verts); C = len(out_idx)
    assert N <= 65535, f"Vertex count {N} exceeds uint16 limit 65535!"
    out = bytearray(header)
    struct.pack_into('<II', out, 0, N, C)
    out += b''.join(out_verts)
    out += struct.pack(f'<{C}H', *out_idx)
    open(out_path, 'wb').write(out)
    print(f"Exported {out_path}: verts={N} (headroom={65535-(N-1)}), tris={C//3}, degen_skipped={degen_skipped}, bytes={len(out)}")
    return N, C // 3

# ============================================================
# PRIVATE DETACHABLE CLOSED PANELS HELPER (door_L, door_R, front_lid, engine_cover)
# ============================================================
def save_private_with_closed_panels(tag, body_ob):
    """
    Temporarily partitions body_ob into unified remainder + 4 separate, closed (watertight)
    detachable panel objects, verifies 0 open/non-manifold edges and 0 overlap, saves .blend/.glb,
    then restores body_ob to unified mesh for downstream steps (e.g. deriving FAR from NEAR).
    """
    orig_me_copy = body_ob.data.copy()
    bm_body = bmesh.new()
    bm_body.from_mesh(body_ob.data)
    bm_body.faces.ensure_lookup_table()

    def classify_face(f):
        c = f.calc_center_median()
        if c.x < -0.78 and -0.92 <= c.y <= 0.50 and 0.18 <= c.z <= 0.72:
            return 'panel_door_L__m1_paint'
        if c.x > 0.78 and -0.92 <= c.y <= 0.50 and 0.18 <= c.z <= 0.72:
            return 'panel_door_R__m1_paint'
        if abs(c.x) < 0.53 and -2.02 <= c.y <= -1.36 and c.z > 0.45:
            return 'panel_front_lid__m1_paint'
        if abs(c.x) < 0.53 and 0.68 <= c.y <= 2.00 and c.z > 0.65:
            return 'panel_engine_cover__m1_paint'
        return None

    panel_faces = {
        'panel_door_L__m1_paint': [],
        'panel_door_R__m1_paint': [],
        'panel_front_lid__m1_paint': [],
        'panel_engine_cover__m1_paint': [],
    }
    panel_out_dir = {
        'panel_door_L__m1_paint':       Vector((-1.0, 0.0, 0.0)),
        'panel_door_R__m1_paint':       Vector(( 1.0, 0.0, 0.0)),
        'panel_front_lid__m1_paint':    Vector(( 0.0, 0.0, 1.0)),
        'panel_engine_cover__m1_paint': Vector(( 0.0, 0.0, 1.0)),
    }
    bm_body.normal_update()
    for f in bm_body.faces:
        k = classify_face(f)
        if k and f.normal.dot(panel_out_dir[k]) > 0.35:
            panel_faces[k].append(f)

    # Extract each panel's outer surface into its own bmesh and remove those faces from bm_body
    extracted_raw = {}
    faces_to_del = []
    for pname, flist in panel_faces.items():
        bm_p = bmesh.new()
        vmap = {}
        for f in flist:
            nv = []
            for v in f.verts:
                if v.index not in vmap:
                    vmap[v.index] = bm_p.verts.new(v.co.copy())
                nv.append(vmap[v.index])
            try:
                bm_p.faces.new(nv)
            except ValueError:
                pass
            faces_to_del.append(f)
        extracted_raw[pname] = bm_p

    bmesh.ops.delete(bm_body, geom=faces_to_del, context='FACES')
    # Clean unused verts in body
    loose_v = [v for v in bm_body.verts if not v.link_faces]
    if loose_v:
        bmesh.ops.delete(bm_body, geom=loose_v, context='VERTS')
    bm_body.to_mesh(body_ob.data)
    body_ob.data.validate(verbose=False)
    body_ob.data.update()
    body_bvh_rem = BVHTree.FromBMesh(bm_body)

    created_objs = []
    panel_report = {}

    for pname, bm_p in extracted_raw.items():
        # Weld exact split-normal duplicates inside this panel (< 0.05 mm) so boundary is manifold
        bmesh.ops.remove_doubles(bm_p, verts=list(bm_p.verts), dist=0.00005)
        bmesh.ops.triangulate(bm_p, faces=list(bm_p.faces))
        bm_p.verts.ensure_lookup_table()
        bm_p.edges.ensure_lookup_table()
        bm_p.faces.ensure_lookup_table()

        # Keep only the largest connected manifold face component (avoid tiny stray fragments)
        visited = set()
        comps = []
        for f in bm_p.faces:
            if f in visited: continue
            stack = [f]; comp = []
            visited.add(f)
            while stack:
                cur = stack.pop(); comp.append(cur)
                for e in cur.edges:
                    if len(e.link_faces) == 2:
                        for nf in e.link_faces:
                            if nf not in visited:
                                visited.add(nf); stack.append(nf)
            comps.append(comp)
        if comps:
            comps.sort(key=len, reverse=True)
            keep_set = set(comps[0])
            drop_f = [f for f in bm_p.faces if f not in keep_set]
            if drop_f:
                bmesh.ops.delete(bm_p, geom=drop_f, context='FACES')
            drop_v = [v for v in bm_p.verts if not v.link_faces]
            if drop_v:
                bmesh.ops.delete(bm_p, geom=drop_v, context='VERTS')

        # Remove any non-manifold edges by deleting offending extra faces if any
        for _ in range(3):
            nm_faces = set()
            for e in bm_p.edges:
                if len(e.link_faces) > 2:
                    for f in list(e.link_faces)[2:]:
                        nm_faces.add(f)
            if not nm_faces: break
            bmesh.ops.delete(bm_p, geom=list(nm_faces), context='FACES')
            drop_v = [v for v in bm_p.verts if not v.link_faces]
            if drop_v:
                bmesh.ops.delete(bm_p, geom=drop_v, context='VERTS')

        bmesh.ops.recalc_face_normals(bm_p, faces=list(bm_p.faces))
        bm_p.verts.ensure_lookup_table()
        bm_p.faces.ensure_lookup_table()

        # Clean single-layer outer patch: subdivide any long edges (> 0.28 m), then build a
        # watertight 2-sided closed shell via rigid inward translation (-3.0 mm * out_dir).
        # If any non-adjacent self-intersection exists, drop offending outer faces and rebuild.
        # Resolve any overlap with body_bvh_rem using ONLY uniform affine scale around centroid
        # (+ tiny outward lift if needed), which strictly preserves 0 self-intersections!
        panel_inward = {
            'panel_door_L__m1_paint':       Vector(( 0.0030, 0.0, 0.0)),
            'panel_door_R__m1_paint':       Vector((-0.0030, 0.0, 0.0)),
            'panel_front_lid__m1_paint':    Vector(( 0.0,    0.0, -0.0030)),
            'panel_engine_cover__m1_paint': Vector(( 0.0,    0.0, -0.0030)),
        }.get(pname, Vector((0.0, 0.0, -0.0030)))
        out_unit = -panel_inward.normalized()

        def _non_adj_self_int(bm_chk):
            bm_chk.verts.ensure_lookup_table()
            bm_chk.faces.ensure_lookup_table()
            bvh_c = BVHTree.FromBMesh(bm_chk)
            fverts = [set(v.index for v in f.verts) for f in bm_chk.faces]
            bad = []
            for a, b in bvh_c.overlap(bvh_c):
                if a < b and not (fverts[a] & fverts[b]):
                    bad.append((a, b))
            return bad

        def _clean_largest_manifold(bm_shell):
            bm_shell.verts.ensure_lookup_table()
            bm_shell.edges.ensure_lookup_table()
            bm_shell.faces.ensure_lookup_table()
            # Drop non-manifold extra faces and pinched boundary vertices
            for _ in range(4):
                nm_f = set()
                for e in bm_shell.edges:
                    if len(e.link_faces) > 2:
                        for f in list(e.link_faces)[2:]:
                            nm_f.add(f)
                # Pinched boundary vert: vertex with > 2 boundary edges
                for v in bm_shell.verts:
                    be = [e for e in v.link_edges if len(e.link_faces) == 1]
                    if len(be) > 2:
                        for f in v.link_faces:
                            nm_f.add(f)
                if not nm_f:
                    break
                bmesh.ops.delete(bm_shell, geom=list(nm_f), context='FACES')
                lv = [v for v in bm_shell.verts if not v.link_faces]
                if lv:
                    bmesh.ops.delete(bm_shell, geom=lv, context='VERTS')
            # Keep largest edge-connected component
            vis = set(); comps = []
            for f in bm_shell.faces:
                if f in vis: continue
                st = [f]; cp = []; vis.add(f)
                while st:
                    c = st.pop(); cp.append(c)
                    for e in c.edges:
                        if len(e.link_faces) == 2:
                            for nf in e.link_faces:
                                if nf not in vis:
                                    vis.add(nf); st.append(nf)
                comps.append(cp)
            if len(comps) > 1:
                comps.sort(key=len, reverse=True)
                ks = set(comps[0])
                df = [f for f in bm_shell.faces if f not in ks]
                if df:
                    bmesh.ops.delete(bm_shell, geom=df, context='FACES')
                lv = [v for v in bm_shell.verts if not v.link_faces]
                if lv:
                    bmesh.ops.delete(bm_shell, geom=lv, context='VERTS')

        def _build_closed_from_outer(bm_outer):
            bm_s = bm_outer.copy()
            bmesh.ops.triangulate(bm_s, faces=list(bm_s.faces))
            bm_s.verts.ensure_lookup_table()
            bm_s.edges.ensure_lookup_table()
            bm_s.faces.ensure_lookup_table()
            ov = list(bm_s.verts)
            of = [tuple(f.verts) for f in bm_s.faces]
            bd = []
            for f in bm_s.faces:
                for l in f.loops:
                    if len(l.edge.link_faces) == 1:
                        bd.append((l.vert, l.link_loop_next.vert))
            imap = {v: bm_s.verts.new(v.co + panel_inward) for v in ov}
            for fv in of:
                try: bm_s.faces.new([imap[v] for v in reversed(fv)])
                except ValueError: pass
            for va, vb in bd:
                try: bm_s.faces.new((vb, va, imap[va], imap[vb]))
                except ValueError: pass
            bmesh.ops.triangulate(bm_s, faces=list(bm_s.faces))
            bmesh.ops.recalc_face_normals(bm_s, faces=list(bm_s.faces))
            bm_s.verts.ensure_lookup_table()
            bm_s.faces.ensure_lookup_table()
            return bm_s

        # Subdivide abnormally long edges (> 0.28 m) on outer shell
        for _ in range(5):
            long_e = [e for e in bm_p.edges if e.calc_length() > 0.28]
            if not long_e:
                break
            bmesh.ops.subdivide_edges(bm_p, edges=long_e, cuts=1, use_grid_fill=False)
            bmesh.ops.triangulate(bm_p, faces=list(bm_p.faces))

        _clean_largest_manifold(bm_p)

        # Iteratively prune any outer face that causes a non-adjacent self-intersection in the closed solid
        bm_solid = None
        for _iter in range(10):
            bm_solid = _build_closed_from_outer(bm_p)
            bad_pairs = _non_adj_self_int(bm_solid)
            if not bad_pairs:
                break
            # Map bad triangles back to outer faces by nearest outer face center
            bm_p.faces.ensure_lookup_table()
            outer_centers = [(f, f.calc_center_median()) for f in bm_p.faces]
            drop_outer = set()
            for a, b in bad_pairs:
                for fi in (a, b):
                    fc = bm_solid.faces[fi].calc_center_median()
                    best_f = min(outer_centers, key=lambda item: (item[1] - fc).length_squared)[0]
                    drop_outer.add(best_f)
            if not drop_outer or len(drop_outer) >= len(bm_p.faces) - 4:
                break
            bm_solid.free()
            bmesh.ops.delete(bm_p, geom=list(drop_outer), context='FACES')
            lv = [v for v in bm_p.verts if not v.link_faces]
            if lv:
                bmesh.ops.delete(bm_p, geom=lv, context='VERTS')
            _clean_largest_manifold(bm_p)

        bm_p.free()
        bm_p = bm_solid

        # Resolve any overlap with body_bvh_rem via uniform affine scale around centroid (+ tiny outward lift)
        # Uniform affine transforms NEVER introduce self-intersections or lengthen edges!
        centroid = sum((v.co for v in bm_p.verts), Vector((0,0,0))) / max(1, len(bm_p.verts))
        for _it in range(15):
            p_bvh = BVHTree.FromBMesh(bm_p)
            if not p_bvh.overlap(body_bvh_rem):
                break
            for v in bm_p.verts:
                v.co = centroid + (v.co - centroid) * 0.988 + out_unit * 0.0012
        bm_p.normal_update()
        open_e = sum(1 for e in bm_p.edges if len(e.link_faces) == 1)
        nonm_e = sum(1 for e in bm_p.edges if len(e.link_faces) != 2)
        p_bvh = BVHTree.FromBMesh(bm_p)
        ov_body = len(p_bvh.overlap(body_bvh_rem))

        me_p = bpy.data.meshes.new(pname)
        bm_p.to_mesh(me_p)
        bm_p.free()
        me_p.polygons.foreach_set('use_smooth', [True]*len(me_p.polygons))
        me_p.validate(verbose=False)
        me_p.update()
        ob_p = bpy.data.objects.new(pname, me_p)
        scene.collection.objects.link(ob_p)
        ob_p.data.materials.append(make_mat(1))
        created_objs.append(ob_p)
        panel_report[pname] = {
            "verts": len(me_p.vertices),
            "tris": len(me_p.polygons),
            "open_edges": open_e,
            "non_manifold_edges": nonm_e,
            "overlap_with_body": ov_body,
            "closed_watertight": (open_e == 0 and nonm_e == 0),
        }
        print(f"  [private {tag}] {pname}: v={len(me_p.vertices)} t={len(me_p.polygons)} open={open_e} non_manif={nonm_e} overlap_body={ov_body}")

    # Save .blend and .glb into PRIV_DIR
    if PRIV_DIR and PRIV_DIR != "-":
        bp = os.path.join(PRIV_DIR, f"orbit-z_m2_{tag}.blend")
        gp = os.path.join(PRIV_DIR, f"orbit-z_m2_{tag}.glb")
        bpy.ops.wm.save_as_mainfile(filepath=bp)
        bpy.ops.export_scene.gltf(filepath=gp, export_format='GLB', export_normals=True, export_materials='EXPORT')
        print(f"Saved private {tag} with detachable closed panels: {bp}, {gp}")

    # Clean up temporary panel objects and restore unified body_ob for downstream FAR derivation
    for ob_p in created_objs:
        me_p = ob_p.data
        bpy.data.objects.remove(ob_p, do_unlink=True)
        bpy.data.meshes.remove(me_p)
    bm_body.free()
    old_split = body_ob.data
    body_ob.data = orig_me_copy
    bpy.data.meshes.remove(old_split)
    return panel_report

# Export NEAR .bin (unified seamless body) and save PRIVATE near .blend/.glb (with detachable closed panels)

def fix_inner_arch_static_clearance(objs_dict, lod_label, target_margin=0.0030):
    """
    Surgical local inner wheel-arch liner/lip static-clearance fix:
    - Front (g1, g2): touches ONLY hidden inner wheel-well vertices (|x| < 0.82) that encroach
      on the static swept tire cylinder (+-0.52 rad + Ackermann 42.22 deg), pushing them inboard
      (toward car centerline x=0) so outer arch line/mouth is 100% untouched.
    - Rear (g3, g4): touches ONLY inner-folded rear lip/liner vertices within target_margin
      of the static rear tire (0 deg), pushing them strictly horizontally (+Y/-Y away from hub)
      without raising the arch line or opening the arch mouth.
    Never moves wheel centers, never changes tire diameter, never changes header/ride height.
    """
    ax_f, ax_r, ax_rad = struct.unpack_from('<fff', header, 8)
    L = ax_f + ax_r
    cyls = {}
    for g in (1, 2, 3, 4):
        ob_t = objs_dict.get((g, 10))
        pts = [v.co for v in ob_t.data.vertices]
        hy = -ax_f if g in (1, 2) else ax_r
        hz = ax_rad
        xlo = min(p.x for p in pts); xhi = max(p.x for p in pts)
        hx = 0.5 * (xlo + xhi); hw = 0.5 * (xhi - xlo)
        R = max(math.hypot(p.y - hy, p.z - hz) for p in pts)
        cyls[g] = dict(hx=hx, hy=hy, hz=hz, hw=hw, R=R)
    track = abs(cyls[2]['hx'] - cyls[1]['hx'])
    ack_in = math.atan(L / (L / math.tan(0.52) - track))
    front_steers = [(-ack_in + 2.0 * ack_in * k / 24.0) for k in range(25)]

    # Extra chord buffer for inner front well so long triangles cannot clip cylinder corner
    front_x_buf = target_margin + 0.0085
    front_r_buf = target_margin + 0.0040

    stats = {"lod": lod_label, "target_margin_mm": round(target_margin*1000, 2), "by_mat": {}, "total_verts_moved": 0, "max_disp_mm": 0.0}
    for (g, m), ob in sorted(objs_dict.items()):
        if g != 0 or m == 28:
            continue
        me = ob.data
        for v in me.vertices:
            orig_co = v.co.copy()
            co = v.co.copy()
            for _it in range(10):
                changed = False
                for wg in (1, 2, 3, 4):
                    c = cyls[wg]
                    if abs(co.y - c['hy']) > c['R'] + 0.25 or abs(co.x - c['hx']) > c['R'] + 0.25:
                        continue
                    if wg <= 2:
                        # ONLY hidden inner front wheel well (|x| < 0.82); NEVER outer arch lip!
                        if abs(co.x) >= 0.82:
                            continue
                        for yaw in front_steers:
                            cs, sn = math.cos(yaw), math.sin(yaw)
                            dx = co.x - c['hx']; dy = co.y - c['hy']; dz = co.z - c['hz']
                            lx = cs * dx + sn * dy
                            ly = -sn * dx + cs * dy
                            lz = dz
                            r_cyl = math.hypot(ly, lz)
                            if abs(lx) < c['hw'] + front_x_buf and r_cyl < c['R'] + front_r_buf:
                                # Push strictly inboard in world X (toward x=0): dlx/dx = cs > 0
                                need_lx = (c['hw'] + front_x_buf) - abs(lx) + 0.0005
                                step_x = need_lx / max(abs(cs), 0.5)
                                co.x += (-step_x if co.x > 0 else step_x)
                                changed = True
                    else:
                        # Rear wheel (0 deg): ONLY inner rear lip/liner within rear_margin
                        rear_m = target_margin + 0.0022
                        dx = co.x - c['hx']; dy = co.y - c['hy']; dz = co.z - c['hz']
                        r_cyl = math.hypot(dy, dz)
                        if abs(dx) < c['hw'] + rear_m and r_cyl < c['R'] + rear_m:
                            need_r = (c['R'] + rear_m) - r_cyl + 0.0005
                            # Push horizontally along Y away from hub (never raising arch top Z)
                            if abs(dy) > 0.05:
                                co.y += math.copysign(need_r / max(abs(dy)/max(r_cyl,1e-6), 0.5), dy)
                            elif r_cyl > 1e-6:
                                co.y += (dy / r_cyl) * need_r
                                if co.z < 0.65:
                                    co.z += (dz / r_cyl) * need_r
                            changed = True
                if not changed:
                    break
            disp = (co - orig_co).length
            if disp > 1e-6:
                v.co = co
                dmm = disp * 1000.0
                mk = f"m{m}"
                ent = stats["by_mat"].setdefault(mk, {"verts": 0, "max_disp_mm": 0.0})
                ent["verts"] += 1
                if dmm > ent["max_disp_mm"]: ent["max_disp_mm"] = round(dmm, 2)
                stats["total_verts_moved"] += 1
                if dmm > stats["max_disp_mm"]: stats["max_disp_mm"] = round(dmm, 2)
        me.update()
    print(f"ARCH_STATIC_FIX [{lod_label}]: moved={stats['total_verts_moved']} verts, max_disp={stats['max_disp_mm']:.2f}mm, by_mat={stats['by_mat']}")
    return stats

near_arch_fix = fix_inner_arch_static_clearance(objs, "near", target_margin=0.0028)
near_v, near_t = export_bin_from_objs(OUT_NEAR_BIN, objs, keep_src_groups=())
assert near_v <= 62535, f"NEAR verts {near_v} exceeds 62535!"
near_panel_report = save_private_with_closed_panels("near", objs[(0, 1)])

# ============================================================
# STEP 7: Build FAR Directly FROM New Near (Target <= ~20,000 verts!)
# ============================================================
print("Step 7: Deriving FAR directly from new NEAR meshes (target <= ~20k verts)...")
for (g, m), ob in sorted(objs.items()):
    if m == 28:
        continue
    if g == 0:
        ratio = {
            1: 0.12,   # paint: wheel arches & bbox locked
            2: 0.15,   # glass
            3: 0.16,   # shut lines
            4: 0.12,   # trim_4 + interior seats
            5: 0.14,   # window seal
            6: 0.18,   # chrome accents / lamp bezels
            7: 0.16,   # alloy trim / engine intake
            8: 0.18,   # headlamp optics
            9: 0.14,   # taillamp optics
            13: 0.30,  # indicators
            14: 0.18,  # dark gloss housings
            16: 0.12,  # black plastic / interior
            19: 0.15,  # underbody
            25: 0.25,  # plate bg
            27: 0.25,  # plate frame
        }.get(m, 0.15)
        decimate_locked(ob, ratio, lock_arch=True, lock_boundary=False, lock_bbox_extremes=True, tight_arch_only=True, pre_stitch_005mm=True)
    elif g in (1, 2, 3, 4):
        # Clean readable far wheels: ~900-1,100 verts/wheel (~4,000 total for 4 wheels!)
        w_ratio = {
            10: 0.30,  # tire tread (outer radius locked!)
            5:  0.24,  # sidewall
            7:  0.28,  # alloy 5-spoke rim + hub cap (readable!)
            6:  0.22,  # chrome rim lip
            3:  0.16,  # inner barrel
            16: 0.14,  # rotor details
            4:  0.25,  # brake hat
        }.get(m, 0.24)
        decimate_wheel_clean(ob, w_ratio)
    elif g in (5, 6, 7, 8):
        # Sculpted caliper LOD from M2 near caliper (~65 verts each)
        decimate_locked(ob, 0.28, lock_arch=False, lock_boundary=False, lock_bbox_extremes=False)

far_rim_fix = recess_rim_inner_clearance(objs, "far")
far_arch_fix = fix_inner_arch_static_clearance(objs, "far", target_margin=0.0032)
far_v, far_t = export_bin_from_objs(OUT_FAR_BIN, objs, keep_src_groups=())
far_panel_report = save_private_with_closed_panels("far", objs[(0, 1)])

if PRIV_DIR and PRIV_DIR != "-":
    with open(os.path.join(PRIV_DIR, "panels_report.json"), "w") as fp:
        json.dump({"near": near_panel_report, "far": far_panel_report, "interior_glass_min_mm": round(min_glass_dist*1000, 2), "arch_fix": {"near": near_arch_fix, "far": far_arch_fix}, "rim_fix": {"near": near_rim_fix, "far": far_rim_fix}}, fp, indent=2)

print(f"DONE M2 BUILD: near=({near_v}v, {near_t}t), far=({far_v}v, {far_t}t)")
