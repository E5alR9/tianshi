#!/usr/bin/env python3
"""
ORBIT Z v9 (Pass 2) — Class-A Body Surfacing Rebuild for 《天駛》 (Tianshi)
"""
import bpy, bmesh, sys, math, os
from collections import deque
from mathutils import Vector
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree

args = sys.argv[sys.argv.index('--') + 1:]
SRC_GLB = args[0]
OUTDIR = args[1]
os.makedirs(OUTDIR, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC_GLB)
scene = bpy.context.scene

MATS = {}
for o in bpy.data.objects:
    if o.type == 'MESH' and o.data.materials:
        m = o.data.materials[0]
        MATS[m.name] = m

def get_mat(prefix):
    for k, v in MATS.items():
        if k.startswith(prefix):
            return v
    raise KeyError(f"Material {prefix} not found")

def split_components(bm):
    bm.verts.ensure_lookup_table()
    seen = set()
    comps = []
    for v in bm.verts:
        if v.index in seen:
            continue
        q = deque([v]); seen.add(v.index); cv = []
        while q:
            u = q.popleft(); cv.append(u)
            for e in u.link_edges:
                w = e.other_vert(u)
                if w.index not in seen:
                    seen.add(w.index); q.append(w)
        comps.append(cv)
    comps.sort(key=len, reverse=True)
    return comps

def comp_bbox(verts):
    xs = [v.co.x for v in verts]; ys = [v.co.y for v in verts]; zs = [v.co.z for v in verts]
    return (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))

def extract_component_bm(src_bm, keep_vert_set):
    nbm = bmesh.new(); vmap = {}
    for v in src_bm.verts:
        if v in keep_vert_set:
            vmap[v] = nbm.verts.new(v.co)
    for f in src_bm.faces:
        if all(v in vmap for v in f.verts):
            try:
                nbm.faces.new([vmap[v] for v in f.verts])
            except ValueError:
                pass
    nbm.normal_update()
    return nbm

def taubin_fair(bm, iters=10, lam=0.45, mu=-0.47, crease_deg=38.0, smooth_bnd=True, lock_x0=True):
    crease_rad = math.radians(crease_deg)
    bm.verts.ensure_lookup_table(); bm.edges.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    bnd_verts = set(); crease_verts = set(); pinned = set()
    for e in bm.edges:
        if len(e.link_faces) == 1:
            bnd_verts.add(e.verts[0]); bnd_verts.add(e.verts[1])
        elif len(e.link_faces) == 2 and e.calc_face_angle(0.0) > crease_rad:
            crease_verts.add(e.verts[0]); crease_verts.add(e.verts[1])
    for v in bnd_verts:
        be = [e for e in v.link_edges if len(e.link_faces) == 1]
        if len(be) != 2:
            pinned.add(v)
        else:
            d0 = (be[0].other_vert(v).co - v.co).normalized()
            d1 = (be[1].other_vert(v).co - v.co).normalized()
            if d0.dot(d1) > -0.70:
                pinned.add(v)
    for v in crease_verts:
        if v in bnd_verts:
            pinned.add(v)
        else:
            ce = [e for e in v.link_edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > crease_rad]
            if len(ce) != 2:
                pinned.add(v)

    for _ in range(iters):
        for factor in (lam, mu):
            new_pos = {}
            for v in bm.verts:
                if v in pinned:
                    continue
                if v in bnd_verts:
                    if not smooth_bnd:
                        continue
                    be = [e for e in v.link_edges if len(e.link_faces) == 1]
                    if len(be) == 2:
                        avg = (be[0].other_vert(v).co + be[1].other_vert(v).co) * 0.5
                        p = v.co + (avg - v.co) * (factor * 0.6)
                        if lock_x0 and abs(v.co.x) < 1e-4: p.x = 0.0
                        new_pos[v] = p
                elif v in crease_verts:
                    ce = [e for e in v.link_edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > crease_rad]
                    if len(ce) == 2:
                        avg = (ce[0].other_vert(v).co + ce[1].other_vert(v).co) * 0.5
                        p = v.co + (avg - v.co) * (factor * 0.5)
                        if lock_x0 and abs(v.co.x) < 1e-4: p.x = 0.0
                        new_pos[v] = p
                else:
                    nbrs = [e.other_vert(v).co for e in v.link_edges]
                    if not nbrs: continue
                    avg = sum(nbrs, Vector((0, 0, 0))) / len(nbrs)
                    p = v.co + (avg - v.co) * factor
                    if lock_x0 and abs(v.co.x) < 1e-4: p.x = 0.0
                    new_pos[v] = p
            for v, p in new_pos.items():
                v.co = p
    bm.normal_update()

def enforce_x_symmetry_half(bm):
    del_faces = [f for f in bm.faces if f.calc_center_median().x < -1e-4]
    if del_faces:
        bmesh.ops.delete(bm, geom=del_faces, context='FACES')
    loose_v = [v for v in bm.verts if not v.link_faces]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, context='VERTS')
    for v in bm.verts:
        if abs(v.co.x) < 0.005:
            v.co.x = 0.0
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    bm.normal_update()

def mirror_x_bm(bm):
    orig_verts = list(bm.verts); orig_faces = list(bm.faces)
    vmap = {}
    for v in orig_verts:
        vmap[v] = v if abs(v.co.x) < 1e-4 else bm.verts.new(Vector((-v.co.x, v.co.y, v.co.z)))
    for f in orig_faces:
        try:
            bm.faces.new([vmap[v] for v in reversed(f.verts)])
        except ValueError:
            pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()

def make_obj(name, bm, mat, smooth=True, split_deg=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); me.update()
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = smooth
    if split_deg is not None:
        mod = o.modifiers.new("EdgeSplit", 'EDGE_SPLIT')
        mod.use_edge_angle = True
        mod.split_angle = math.radians(split_deg)
        mod.use_edge_sharp = True
    return o

def apply_subsurf_and_fair(bm, levels=1, crease_deg=42.0, pre_iters=12, post_iters=3, sym=True, circularize_arches=False):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0008)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    try:
        bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if len(e.link_faces) == 1], sides=4)
    except Exception:
        pass
    bmesh.ops.join_triangles(bm, faces=bm.faces, angle_face_threshold=0.78, angle_shape_threshold=0.78)
    if sym:
        enforce_x_symmetry_half(bm)
    if circularize_arches:
        for yc, r_min, r_max in ((-1.446, 0.37, 0.49), (1.436, 0.37, 0.49)):
            hub_z = 0.372
            arch_vs = []
            for v in bm.verts:
                if v.co.x > 0.85 and any(len(e.link_faces) == 1 for e in v.link_edges):
                    dy = v.co.y - yc; dz = v.co.z - hub_z
                    r = math.hypot(dy, dz); ang = math.atan2(dz, dy)
                    if r_min < r < r_max and math.radians(12) < ang < math.radians(168):
                        arch_vs.append((ang, r, v))
            if len(arch_vs) >= 8:
                arch_vs.sort(key=lambda t: t[0])
                rs = [t[1] for t in arch_vs]; xs = [t[2].co.x for t in arch_vs]
                for i, (ang, r, v) in enumerate(arch_vs):
                    lo = max(0, i - 2); hi = min(len(arch_vs), i + 3)
                    r_sm = sum(rs[lo:hi]) / (hi - lo)
                    x_sm = sum(xs[lo:hi]) / (hi - lo)
                    v.co.y = yc + math.cos(ang) * r_sm
                    v.co.z = hub_z + math.sin(ang) * r_sm
                    v.co.x = x_sm
    if pre_iters > 0:
        taubin_fair(bm, iters=pre_iters, lam=0.45, mu=-0.47, crease_deg=crease_deg, smooth_bnd=True, lock_x0=sym)
    if sym:
        mirror_x_bm(bm)
    if levels > 0:
        me = bpy.data.meshes.new("_tmp_sub")
        bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new("_tmp_sub", me)
        scene.collection.objects.link(o)
        tbm = bmesh.new(); tbm.from_mesh(me)
        crease_layer = tbm.edges.layers.float.new("crease_edge")
        cr_rad = math.radians(crease_deg)
        for e in tbm.edges:
            if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > cr_rad:
                e[crease_layer] = 0.85
            elif len(e.link_faces) == 1:
                e[crease_layer] = 0.25
        tbm.to_mesh(me); tbm.free()
        mod = o.modifiers.new("Subsurf", 'SUBSURF')
        mod.levels = levels; mod.render_levels = levels
        mod.boundary_smooth = 'PRESERVE_CORNERS'
        deps = bpy.context.evaluated_depsgraph_get()
        ev = o.evaluated_get(deps); me_ev = ev.to_mesh()
        nbm = bmesh.new(); nbm.from_mesh(me_ev)
        ev.to_mesh_clear()
        bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.meshes.remove(me, do_unlink=True)
        bm = nbm
    if post_iters > 0:
        taubin_fair(bm, iters=post_iters, lam=0.38, mu=-0.40, crease_deg=crease_deg, smooth_bnd=False, lock_x0=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm

# ============================================================
# 1. INSPECT & FILTER body__m5_sidewall (remove ugly sticks & crude wheel wells)
# ============================================================
m5_obj = bpy.data.objects['body__m5_sidewall']
m5_bm = bmesh.new(); m5_bm.from_mesh(m5_obj.data); m5_bm.transform(m5_obj.matrix_world)
bmesh.ops.remove_doubles(m5_bm, verts=m5_bm.verts, dist=0.0005)
m5_comps = split_components(m5_bm)
m5_keep_comps = []
for cv in m5_comps:
    x0, x1, y0, y1, z0, z1 = comp_bbox(cv)
    n = len(cv)
    if n >= 100 and y0 < -2.2 and y1 < -1.2 and (x0 > 0.30 or x1 < -0.30):
        continue
    if (x1 - x0) > 0.40 and z0 < 0.16 and (y1 < -0.95 or y0 > 0.95):
        continue
    if y0 > -0.95 and y1 < 0.65 and z0 < 0.25 and z1 < 0.40 and (x0 > 0.88 or x1 < -0.88):
        continue
    if n <= 15 and (x0 > 0.92 or x1 < -0.92):
        continue
    m5_keep_comps.append(cv)

# Also build BVH of the original side-intake dark backing (m16) so we prevent paint poke-through!
m16_obj = bpy.data.objects['body__m16_black_plastic']
m16_bm_orig = bmesh.new(); m16_bm_orig.from_mesh(m16_obj.data); m16_bm_orig.transform(m16_obj.matrix_world)
bmesh.ops.remove_doubles(m16_bm_orig, verts=m16_bm_orig.verts, dist=0.0005)
m16_comps = split_components(m16_bm_orig)

# ============================================================
# 2. REBUILD body__m1_paint (CLASS-A SHELL + CLEAN PARAMETRIC SHUTLINES + ZERO POKE-THROUGH)
# ============================================================
m1_obj = bpy.data.objects['body__m1_paint']
m1_bm_orig = bmesh.new(); m1_bm_orig.from_mesh(m1_obj.data); m1_bm_orig.transform(m1_obj.matrix_world)
bmesh.ops.remove_doubles(m1_bm_orig, verts=m1_bm_orig.verts, dist=0.0005)
m1_comps = split_components(m1_bm_orig)

main_paint_bvh = None
groove_ribbons_bm = bmesh.new()

def sample_surface_curve(bvh, ray_origins_dirs):
    """Cast rays onto the smooth subdivided paint shell to get a 100% flush, smooth curve."""
    pts = []
    for orig, d in ray_origins_dirs:
        loc, n, idx, dist = bvh.ray_cast(orig, d.normalized(), 2.0)
        if loc is not None:
            pts.append((loc.copy(), n.normalized()))
    return pts

def carve_and_ribbon_from_surface_pts(bm, surf_pts_pos_x, half_w=0.010, depth=0.0042, rib_w=0.0024):
    if len(surf_pts_pos_x) < 2:
        return
    # Smooth point positions slightly along curve
    pts = [p for p, _ in surf_pts_pos_x]
    nrms = [n for _, n in surf_pts_pos_x]
    for _ in range(3):
        npts = [pts[0]]
        for i in range(1, len(pts) - 1):
            npts.append(pts[i] * 0.5 + (pts[i - 1] + pts[i + 1]) * 0.25)
        npts.append(pts[-1])
        pts = npts

    for side in (1.0, -1.0):
        cpts = [Vector((side * p.x, p.y, p.z)) for p in pts]
        cnrms = [Vector((side * n.x, n.y, n.z)).normalized() for n in nrms]
        segs = [(cpts[i], cpts[i + 1]) for i in range(len(cpts) - 1)]
        hw2 = half_w * half_w
        # Carve smooth V-groove into paint mesh
        for v in bm.verts:
            if side * v.co.x < 0.05:
                continue
            best_d2 = hw2
            for a, b in segs:
                ab = b - a; l2 = ab.length_squared
                if l2 < 1e-10: continue
                t = max(0.0, min(1.0, (v.co - a).dot(ab) / l2))
                d2 = (v.co - (a + ab * t)).length_squared
                if d2 < best_d2:
                    best_d2 = d2
            if best_d2 < hw2:
                d = math.sqrt(best_d2)
                w = 0.5 * (1.0 + math.cos(math.pi * d / half_w))
                v.co -= v.normal * (depth * w)

        # Build continuous recessed dark backing ribbon seated inside the groove
        prev_pair = None
        for i in range(len(cpts)):
            p = cpts[i]; nrm = cnrms[i]
            if i == 0:
                tang = (cpts[1] - cpts[0]).normalized()
            elif i == len(cpts) - 1:
                tang = (cpts[-1] - cpts[-2]).normalized()
            else:
                tang = (cpts[i + 1] - cpts[i - 1]).normalized()
            bitang = nrm.cross(tang)
            if bitang.length < 1e-6:
                continue
            bitang.normalize()
            # Seat ribbon cleanly right on the carved groove floor (+0.0012m above carved surface -> recessed below outer lip, 100% continuous)
            base = p - nrm * (depth * 0.12) + nrm * 0.0014
            vL = groove_ribbons_bm.verts.new(base - bitang * rib_w)
            vR = groove_ribbons_bm.verts.new(base + bitang * rib_w)
            if prev_pair is not None:
                vs = (prev_pair[0], prev_pair[1], vR, vL) if side > 0 else (prev_pair[0], vL, vR, prev_pair[1])
                try:
                    groove_ribbons_bm.faces.new(vs)
                except ValueError:
                    pass
            prev_pair = (vL, vR)

rebuilt_m1_bms = []
for idx, cv in enumerate(m1_comps):
    x0, x1, y0, y1, z0, z1 = comp_bbox(cv)
    if x1 < -0.05:
        continue
    cbm = extract_component_bm(m1_bm_orig, set(cv))
    is_main = (idx == 0)
    is_paired = (x0 > 0.05)

    if is_main:
        cbm = apply_subsurf_and_fair(cbm, levels=1, crease_deg=42.0, pre_iters=14, post_iters=4, sym=True, circularize_arches=True)
        cbm.normal_update()
        # Prevent side-intake paint poke-through: gently recess paint verts inside the side-intake pocket
        for v in cbm.verts:
            ax = abs(v.co.x)
            if -0.36 < v.co.y < 0.94 and 0.22 < v.co.z < 0.70 and ax > 0.91:
                t = (v.co.y - (-0.36)) / (0.94 - (-0.36))
                z_lo = 0.22 + 0.06 * t
                z_hi = 0.36 + 0.34 * t
                if z_lo < v.co.z < z_hi:
                    margin = min(v.co.z - z_lo, z_hi - v.co.z)
                    w = min(1.0, margin / 0.03)
                    v.co.x -= math.copysign(0.026 * w, v.co.x)
        cbm.normal_update()
        main_paint_bvh = BVHTree.FromBMesh(cbm)

        # Build silky-smooth parametric shutlines projected directly onto main_paint_bvh!
        # 1) Hood side shutline: smooth curve from y=-2.26 (x=0.455) to y=-1.38 (x=0.505)
        hood_rays = []
        for i in range(28):
            t = i / 27.0
            yy = -2.26 + t * (-1.38 - (-2.26))
            # Gentle S-curve matching the sculpted hood valley
            xx = 0.435 + 0.065 * (t ** 1.2)
            hood_rays.append((Vector((xx, yy, 1.5)), Vector((0, 0, -1))))
        hood_pts = sample_surface_curve(main_paint_bvh, hood_rays)
        carve_and_ribbon_from_surface_pts(cbm, hood_pts, half_w=0.010, depth=0.0040, rib_w=0.0022)

        # 2) Front door vertical shutline: behind front wheel arch, z=0.17..0.72
        door_f_rays = []
        for i in range(22):
            t = i / 21.0
            zz = 0.17 + t * (0.72 - 0.17)
            # Sweeps slightly forward at mid-height then back near A-pillar
            yy = -0.90 - 0.08 * math.sin(math.pi * t) - 0.03 * t
            door_f_rays.append((Vector((1.5, yy, zz)), Vector((-1, 0, 0))))
        door_f_pts = sample_surface_curve(main_paint_bvh, door_f_rays)
        carve_and_ribbon_from_surface_pts(cbm, door_f_pts, half_w=0.009, depth=0.0040, rib_w=0.0022)

        # 3) Lower door sill shutline: y=-0.90 to y=0.58 at z=0.185
        door_s_rays = []
        for i in range(26):
            t = i / 25.0
            yy = -0.89 + t * (0.56 - (-0.89))
            zz = 0.185 + 0.015 * t
            door_s_rays.append((Vector((1.5, yy, zz)), Vector((-1, 0, 0))))
        door_s_pts = sample_surface_curve(main_paint_bvh, door_s_rays)
        carve_and_ribbon_from_surface_pts(cbm, door_s_pts, half_w=0.009, depth=0.0035, rib_w=0.0020)

        cbm.normal_update()
        main_paint_bvh = BVHTree.FromBMesh(cbm)
        rebuilt_m1_bms.append(cbm)
    elif len(cv) >= 30:
        cbm = apply_subsurf_and_fair(cbm, levels=1, crease_deg=40.0, pre_iters=8, post_iters=2, sym=(not is_paired))
        if is_paired:
            mirror_x_bm(cbm)
        rebuilt_m1_bms.append(cbm)
    else:
        bmesh.ops.remove_doubles(cbm, verts=cbm.verts, dist=0.0005)
        bmesh.ops.recalc_face_normals(cbm, faces=cbm.faces)
        try:
            bmesh.ops.bevel(cbm, geom=list(cbm.edges), offset=0.004, segments=2, affect='EDGES', clamp_overlap=True)
        except Exception:
            pass
        if is_paired:
            mirror_x_bm(cbm)
        rebuilt_m1_bms.append(cbm)

m1_final_bm = bmesh.new()
for cbm in rebuilt_m1_bms:
    me_t = bpy.data.meshes.new("_m1t"); cbm.to_mesh(me_t); cbm.free()
    m1_final_bm.from_mesh(me_t); bpy.data.meshes.remove(me_t, do_unlink=True)
m1_bm_orig.free()

# ============================================================
# 3. TAPERED ROLLED PAINT WHEEL ARCH LIPS (m1_paint) + CLEAN INNER LINERS (m16)
# ============================================================
AX = {'F': -1.446, 'R': 1.436}
HUBZ = 0.372
liner_bm = bmesh.new()

def ray_paint(origin, direction, dist=3.0):
    loc, n, idx, d = main_paint_bvh.ray_cast(Vector(origin), Vector(direction).normalized(), dist)
    return loc, n

for axle in ('F', 'R'):
    yc = AX[axle]
    a0, a1 = (15, 165) if axle == 'F' else (18, 162)
    pts = []
    for ad in range(a0, a1 + 1, 3):
        ang = math.radians(ad)
        u = Vector((0, math.cos(ang), math.sin(ang)))
        hit_r = None; hit_x = None
        rr = 0.365
        while rr < 0.56:
            p = Vector((0, yc, HUBZ)) + u * rr
            loc, n = ray_paint(Vector((1.4, p.y, p.z)), Vector((-1, 0, 0)), 1.0)
            if loc is not None and loc.x > 0.85:
                hit_r = rr; hit_x = loc.x
                break
            rr += 0.0025
        if hit_r is not None:
            pts.append((ang, hit_r, hit_x))

    if len(pts) >= 10:
        for _ in range(4):
            npts = [pts[0]]
            for i in range(1, len(pts) - 1):
                ang = pts[i][0]
                r = pts[i][1] * 0.5 + (pts[i - 1][1] + pts[i + 1][1]) * 0.25
                x = pts[i][2] * 0.5 + (pts[i - 1][2] + pts[i + 1][2]) * 0.25
                npts.append((ang, r, x))
            npts.append(pts[-1])
            pts = npts

        for side in (1.0, -1.0):
            prof = [
                ( 0.013, -0.001),
                ( 0.007,  0.004),
                ( 0.001,  0.005),
                (-0.003,  0.001),
                (-0.005, -0.015),
                (-0.005, -0.036),
            ]
            rings = []
            n_pts = len(pts)
            for idx_p, (ang, r, x) in enumerate(pts):
                # Smooth fade-in/out at ends so rolled lip blends invisibly into bumper/rocker
                t_end = min(idx_p, n_pts - 1 - idx_p) / 4.0
                env = min(1.0, t_end)
                u = Vector((0, math.cos(ang), math.sin(ang)))
                ring = []
                for dr, dx in prof:
                    dx_eff = dx * env if dx > 0 else dx
                    p = Vector((side * (x + dx_eff), yc + u.y * (r + dr), HUBZ + u.z * (r + dr)))
                    ring.append(m1_final_bm.verts.new(p))
                rings.append(ring)
            for i in range(len(rings) - 1):
                for j in range(len(prof) - 1):
                    v00, v01 = rings[i][j], rings[i][j + 1]
                    v10, v11 = rings[i + 1][j], rings[i + 1][j + 1]
                    face_vs = (v00, v10, v11, v01) if side > 0 else (v00, v01, v11, v10)
                    try: m1_final_bm.faces.new(face_vs)
                    except ValueError: pass

            # Deep matte-black wheelhouse inner liner (m16)
            lrings = []
            lpts = []
            r_first, x_first = pts[0][1], pts[0][2]
            r_last, x_last = pts[-1][1], pts[-1][2]
            for ad in range(2, a0, 5): lpts.append((math.radians(ad), r_first, x_first))
            lpts.extend(pts)
            for ad in range(a1 + 5, 179, 5): lpts.append((math.radians(ad), r_last, x_last))
            for ang, r, x in lpts:
                u = Vector((0, math.cos(ang), math.sin(ang)))
                r_in = max(0.395, r - 0.006); r_deep = r_in + 0.015
                p0 = Vector((side * (x - 0.028), yc + u.y * r_in, HUBZ + u.z * r_in))
                p1 = Vector((side * (x - 0.16),  yc + u.y * r_deep, HUBZ + u.z * r_deep))
                p2 = Vector((side * 0.52,        yc + u.y * r_deep, HUBZ + u.z * r_deep))
                p3 = Vector((side * 0.52,        yc + u.y * 0.12,   HUBZ + u.z * 0.12))
                lrings.append([liner_bm.verts.new(p0), liner_bm.verts.new(p1), liner_bm.verts.new(p2), liner_bm.verts.new(p3)])
            for i in range(len(lrings) - 1):
                for j in range(3):
                    v00, v01 = lrings[i][j], lrings[i][j + 1]
                    v10, v11 = lrings[i + 1][j], lrings[i + 1][j + 1]
                    face_vs = (v00, v01, v11, v10) if side > 0 else (v00, v10, v11, v01)
                    try: liner_bm.faces.new(face_vs)
                    except ValueError: pass

bmesh.ops.recalc_face_normals(m1_final_bm, faces=m1_final_bm.faces)
bmesh.ops.recalc_face_normals(liner_bm, faces=liner_bm.faces)
bmesh.ops.recalc_face_normals(groove_ribbons_bm, faces=groove_ribbons_bm.faces)
make_obj("v9_body__m1_paint", m1_final_bm, get_mat("m1_"), smooth=True, split_deg=44.0)
m1_final_bm.free()

# ============================================================
# 4. REBUILD body__m2_glass (LIQUID-SMOOTH CURVED GLASS)
# ============================================================
m2_obj = bpy.data.objects['body__m2_glass']
m2_bm_orig = bmesh.new(); m2_bm_orig.from_mesh(m2_obj.data); m2_bm_orig.transform(m2_obj.matrix_world)
bmesh.ops.remove_doubles(m2_bm_orig, verts=m2_bm_orig.verts, dist=0.0005)
m2_comps = split_components(m2_bm_orig)
m2_final_bm = bmesh.new()
for idx, cv in enumerate(m2_comps):
    x0, x1, y0, y1, z0, z1 = comp_bbox(cv)
    if x1 < -0.05: continue
    cbm = extract_component_bm(m2_bm_orig, set(cv))
    is_paired = (x0 > 0.05)
    cbm = apply_subsurf_and_fair(cbm, levels=1, crease_deg=48.0, pre_iters=10, post_iters=3, sym=(not is_paired))
    if is_paired: mirror_x_bm(cbm)
    me_t = bpy.data.meshes.new("_m2t"); cbm.to_mesh(me_t); cbm.free()
    m2_final_bm.from_mesh(me_t); bpy.data.meshes.remove(me_t, do_unlink=True)
m2_bm_orig.free()
make_obj("v9_body__m2_glass", m2_final_bm, get_mat("m2_"), smooth=True, split_deg=50.0)
m2_final_bm.free()

# ============================================================
# 5. REBUILD body__m5_sidewall (CLEAN WINDOW RUBBER SURROUNDS, NO EXCESS SUBSURF)
# ============================================================
m5_final_bm = bmesh.new()
for cv in m5_keep_comps:
    x0, x1, y0, y1, z0, z1 = comp_bbox(cv)
    if x1 < -0.05: continue
    cbm = extract_component_bm(m5_bm, set(cv))
    is_paired = (x0 > 0.05)
    cbm = apply_subsurf_and_fair(cbm, levels=0, crease_deg=45.0, pre_iters=5, post_iters=0, sym=(not is_paired))
    if is_paired: mirror_x_bm(cbm)
    me_t = bpy.data.meshes.new("_m5t"); cbm.to_mesh(me_t); cbm.free()
    m5_final_bm.from_mesh(me_t); bpy.data.meshes.remove(me_t, do_unlink=True)
m5_bm.free()
make_obj("v9_body__m5_sidewall", m5_final_bm, get_mat("m5_"), smooth=True, split_deg=45.0)
m5_final_bm.free()

# ============================================================
# 6. REBUILD body__m4_trim_4 (REMOVE JAGGED ARCH SHARDS, FAIR & MICRO-BEVEL AERO)
# ============================================================
m4_obj = bpy.data.objects['body__m4_trim_4']
m4_bm_orig = bmesh.new(); m4_bm_orig.from_mesh(m4_obj.data); m4_bm_orig.transform(m4_obj.matrix_world)
bmesh.ops.remove_doubles(m4_bm_orig, verts=m4_bm_orig.verts, dist=0.0005)
m4_comps = split_components(m4_bm_orig)
m4_final_bm = bmesh.new()
skipped_m4 = 0
for idx, cv in enumerate(m4_comps):
    x0, x1, y0, y1, z0, z1 = comp_bbox(cv)
    if x1 < -0.03: continue
    if 120 <= len(cv) <= 190 and x0 > 0.94 and z0 < 0.16 and z1 > 0.78 and (y1 < -0.95 or y0 > 0.95):
        skipped_m4 += 1; continue
    cbm = extract_component_bm(m4_bm_orig, set(cv))
    is_paired = (x0 > 0.03)
    bmesh.ops.remove_doubles(cbm, verts=cbm.verts, dist=0.0005)
    bmesh.ops.recalc_face_normals(cbm, faces=cbm.faces)
    bmesh.ops.join_triangles(cbm, faces=cbm.faces, angle_face_threshold=0.65, angle_shape_threshold=0.65)
    if len(cbm.verts) >= 40:
        taubin_fair(cbm, iters=3, lam=0.35, mu=-0.37, crease_deg=35.0, smooth_bnd=False, lock_x0=(not is_paired))
    sharp_edges = [e for e in cbm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(40.0)]
    if sharp_edges and 20 <= len(cbm.faces) < 250:
        try:
            bmesh.ops.bevel(cbm, geom=sharp_edges, offset=0.0020, segments=1, affect='EDGES', clamp_overlap=True)
        except Exception:
            pass
    if is_paired: mirror_x_bm(cbm)
    me_t = bpy.data.meshes.new("_m4t"); cbm.to_mesh(me_t); cbm.free()
    m4_final_bm.from_mesh(me_t); bpy.data.meshes.remove(me_t, do_unlink=True)
m4_bm_orig.free()
print(f"m4_trim_4 rebuilt (removed {skipped_m4} +X jagged arch shards)")
make_obj("v9_body__m4_trim_4", m4_final_bm, get_mat("m4_"), smooth=True, split_deg=38.0)
m4_final_bm.free()

# ============================================================
# 7. PRECISION DOUBLE-WALLED CHAMFERED HEX EXHAUSTS + m7 + m16
# ============================================================
def build_hex_exhausts(alloy_bm, dark_bm):
    for side in (1.0, -1.0):
        cx, cz = side * 0.407, 0.340
        y_back, y_front = 2.295, 2.468
        r_out = 0.088; r_in = 0.072
        ang_pts = []
        for k in range(6):
            a = math.radians(k * 60.0)
            for da in (-4.5, 4.5):
                aa = a + math.radians(da)
                ang_pts.append((math.cos(aa), math.sin(aa)))
        N = len(ang_pts)
        rings_spec = [
            (y_back,          r_out * 1.02),
            (y_front - 0.010, r_out),
            (y_front,         r_out - 0.004),
            (y_front,         r_in + 0.004),
            (y_front - 0.012, r_in),
            (y_back + 0.04,   r_in * 0.96),
        ]
        rings = []
        for yy, rr in rings_spec:
            rings.append([alloy_bm.verts.new(Vector((cx + ca * rr * 1.06, yy, cz + sa * rr * 0.92))) for ca, sa in ang_pts])
        for i in range(len(rings) - 1):
            for j in range(N):
                jn = (j + 1) % N
                try: alloy_bm.faces.new((rings[i][j], rings[i][jn], rings[i + 1][jn], rings[i + 1][j]))
                except ValueError: pass
        d_rings = []
        for yy, rr in ((y_front - 0.016, r_in * 0.97), (y_back + 0.01, r_in * 0.85)):
            d_rings.append([dark_bm.verts.new(Vector((cx + ca * rr * 1.06, yy, cz + sa * rr * 0.92))) for ca, sa in ang_pts])
        for j in range(N):
            jn = (j + 1) % N
            try: dark_bm.faces.new((d_rings[0][jn], d_rings[0][j], d_rings[1][j], d_rings[1][jn]))
            except ValueError: pass
        c_back = dark_bm.verts.new(Vector((cx, y_back + 0.01, cz)))
        for j in range(N):
            jn = (j + 1) % N
            try: dark_bm.faces.new((d_rings[1][jn], d_rings[1][j], c_back))
            except ValueError: pass

m7_obj = bpy.data.objects['body__m7_alloy']
m7_bm_orig = bmesh.new(); m7_bm_orig.from_mesh(m7_obj.data); m7_bm_orig.transform(m7_obj.matrix_world)
bmesh.ops.remove_doubles(m7_bm_orig, verts=m7_bm_orig.verts, dist=0.0005)
m7_final_bm = bmesh.new()
for cv in split_components(m7_bm_orig):
    x0, x1, y0, y1, z0, z1 = comp_bbox(cv)
    if y0 > 2.28 and z0 > 0.22 and z1 < 0.45 and (0.28 < x0 < 0.36 or -0.36 < x1 < -0.28):
        continue
    cbm = extract_component_bm(m7_bm_orig, set(cv))
    me_t = bpy.data.meshes.new("_m7t"); cbm.to_mesh(me_t); cbm.free()
    m7_final_bm.from_mesh(me_t); bpy.data.meshes.remove(me_t, do_unlink=True)
m7_bm_orig.free()

m16_final_bm = bmesh.new()
for cv in m16_comps:
    x0, x1, y0, y1, z0, z1 = comp_bbox(cv)
    if y0 > 2.30 and z0 > 0.24 and z1 < 0.43 and (0.28 < x0 < 0.38 or -0.38 < x1 < -0.28):
        continue
    cbm = extract_component_bm(m16_bm_orig, set(cv))
    me_t = bpy.data.meshes.new("_m16t"); cbm.to_mesh(me_t); cbm.free()
    m16_final_bm.from_mesh(me_t); bpy.data.meshes.remove(me_t, do_unlink=True)
m16_bm_orig.free()

build_hex_exhausts(m7_final_bm, m16_final_bm)
for extra_bm in (liner_bm, groove_ribbons_bm):
    me_t = bpy.data.meshes.new("_ext"); extra_bm.to_mesh(me_t); extra_bm.free()
    m16_final_bm.from_mesh(me_t); bpy.data.meshes.remove(me_t, do_unlink=True)

bmesh.ops.recalc_face_normals(m7_final_bm, faces=m7_final_bm.faces)
bmesh.ops.recalc_face_normals(m16_final_bm, faces=m16_final_bm.faces)
make_obj("v9_body__m7_alloy", m7_final_bm, get_mat("m7_"), smooth=True, split_deg=38.0)
make_obj("v9_body__m16_black_plastic", m16_final_bm, get_mat("m16_"), smooth=True, split_deg=40.0)
m7_final_bm.free(); m16_final_bm.free()

# ============================================================
# 8. UPGRADE LIGHTS (SYMMETRIC SEAMLESS TAILLIGHT TUBE + CRISP HEADLIGHTS)
# ============================================================
for lname, sub_lvl, split_d, do_sym in [
    ('body__m8_headlamp', 1, 42.0, True),
    ('body__m9_taillamp', 1, 42.0, True),
    ('body__m14_dark_gloss_14', 0, 40.0, True),
    ('body__m13_indicator', 0, 40.0, True),
]:
    lo = bpy.data.objects[lname]
    lbm = bmesh.new(); lbm.from_mesh(lo.data); lbm.transform(lo.matrix_world)
    bmesh.ops.remove_doubles(lbm, verts=lbm.verts, dist=0.0012)
    lbm = apply_subsurf_and_fair(lbm, levels=sub_lvl, crease_deg=48.0, pre_iters=2 if sub_lvl else 1, post_iters=1 if sub_lvl else 0, sym=do_sym)
    make_obj("v9_" + lname, lbm, lo.data.materials[0], smooth=True, split_deg=split_d)
    lbm.free()

# Remove replaced original body objects
for name in [
    'body__m1_paint', 'body__m2_glass', 'body__m4_trim_4', 'body__m5_sidewall',
    'body__m7_alloy', 'body__m8_headlamp', 'body__m9_taillamp', 'body__m13_indicator',
    'body__m14_dark_gloss_14', 'body__m16_black_plastic'
]:
    o = bpy.data.objects.get(name)
    if o:
        me = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.meshes.remove(me, do_unlink=True)

deps = bpy.context.evaluated_depsgraph_get()
tot_tris = 0; body_tris = 0
for o in bpy.data.objects:
    if o.type != 'MESH': continue
    ev = o.evaluated_get(deps); me = ev.to_mesh(); me.calc_loop_triangles()
    tc = len(me.loop_triangles); tot_tris += tc
    if not o.name.startswith(('wheel_', 'caliper_')): body_tris += tc
    ev.to_mesh_clear()

print(f"NEAR TOTAL: {tot_tris} tris (body={body_tris}, wheels+calipers={tot_tris - body_tris})")
near_blend = os.path.join(OUTDIR, "orbit-z_v9_near.blend")
near_glb = os.path.join(OUTDIR, "orbit-z_v9_near.glb")
bpy.ops.wm.save_as_mainfile(filepath=near_blend)
bpy.ops.export_scene.gltf(filepath=near_glb, export_format='GLB')
print("Saved", near_blend, near_glb)

# FAR LOD: target ~13,000 body tris (+ 3,823 orig far wheels/plate = ~16,800 total, well inside 12k-21k!)
ratio = min(0.85, 12800.0 / max(1, body_tris))
print(f"Building FAR LOD with body decimate ratio={ratio:.3f}")
for o in list(bpy.data.objects):
    if o.type != 'MESH' or o.name.startswith(('wheel_', 'caliper_')):
        continue
    if any(k in o.name for k in ('m28_plate', 'm25_plate', 'm27_plate', 'm6_chrome', 'm13_indicator')):
        continue
    es = o.modifiers.get("EdgeSplit")
    if es: o.modifiers.remove(es)
    dm = o.modifiers.new("Decimate", 'DECIMATE')
    dm.decimate_type = 'COLLAPSE'
    dm.ratio = ratio if ('m1_paint' in o.name or 'm2_glass' in o.name) else min(0.75, ratio * 1.4)
    dm.use_collapse_triangulate = False
    es2 = o.modifiers.new("EdgeSplit", 'EDGE_SPLIT')
    es2.use_edge_angle = True
    es2.split_angle = math.radians(42.0)

deps = bpy.context.evaluated_depsgraph_get()
far_body_tris = 0
for o in bpy.data.objects:
    if o.type != 'MESH' or o.name.startswith(('wheel_', 'caliper_')): continue
    ev = o.evaluated_get(deps); me = ev.to_mesh(); me.calc_loop_triangles()
    far_body_tris += len(me.loop_triangles); ev.to_mesh_clear()
print(f"FAR BODY TRIS: {far_body_tris} (estimated total with orig far wheels: ~{far_body_tris + 3823})")

far_blend = os.path.join(OUTDIR, "orbit-z_v9_far.blend")
far_glb = os.path.join(OUTDIR, "orbit-z_v9_far.glb")
bpy.ops.wm.save_as_mainfile(filepath=far_blend)
bpy.ops.export_scene.gltf(filepath=far_glb, export_format='GLB')
print("Saved", far_blend, far_glb)
