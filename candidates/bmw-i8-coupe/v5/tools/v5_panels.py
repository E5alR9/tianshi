"""v5 body shell retopology + closed cabin/roof/rear louvers rebuild for 2014 BMW i8 Coupe.

Strictly preserves:
  - outer wheel-arch line position (front y=-1.40, rear y=+1.40)
  - v3/v4 rear fender half-width 0.970 m (shoulder 0.971 m)
  - factory dimensions 4.689 x 1.942 x 1.293 m (2.080 m with mirrors), wheelbase 2.800 m
  - engine coordinates: +X driver left, -Y forward, +Z up; steering wheel on +X
  - existing 14 PBR materials and role rules (no new global materials)
"""
import math
import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def _smooth(t):
    t = max(0.0, min(1.0, float(t)))
    return t * t * (3.0 - 2.0 * t)


def _rm_objects(prefixes):
    removed = []
    for ob in list(bpy.context.scene.objects):
        if ob.type == 'MESH' and any(ob.name.startswith(p) for p in prefixes):
            removed.append(ob.name)
            bpy.data.objects.remove(ob, do_unlink=True)
    return removed


def _make_grid_mesh(name, grid, mat, make_mesh_obj, flip=False, closed_v=False, smooth=True):
    nu = len(grid)
    nv = len(grid[0])
    verts = [tuple(grid[i][j]) for i in range(nu) for j in range(nv)]
    faces = []
    v_end = nv if closed_v else nv - 1
    for i in range(nu - 1):
        for j in range(v_end):
            j1 = (j + 1) % nv
            a = i * nv + j
            b = (i + 1) * nv + j
            c = (i + 1) * nv + j1
            d = i * nv + j1
            if flip:
                faces.append((a, d, c))
                faces.append((a, c, b))
            else:
                faces.append((a, b, c))
                faces.append((a, c, d))
    return make_mesh_obj(name, verts, faces, mat, smooth=smooth, parent=None)


def _make_box_strip(name, spine_pts, half_w, half_h, mat, make_mesh_obj, normal_axis='y'):
    n = len(spine_pts)
    verts = []
    faces = []
    for i, p in enumerate(spine_pts):
        p = Vector(p)
        if i == 0:
            tang = (Vector(spine_pts[1]) - p).normalized()
        elif i == n - 1:
            tang = (p - Vector(spine_pts[i - 1])).normalized()
        else:
            tang = (Vector(spine_pts[i + 1]) - Vector(spine_pts[i - 1])).normalized()
        if normal_axis == 'y':
            out_n = Vector((0.0, -1.0 if p.y < 0 else 1.0, 0.0))
        elif normal_axis == 'x':
            out_n = Vector((1.0 if p.x >= 0 else -1.0, 0.0, 0.0))
        else:
            out_n = Vector((0.0, 0.0, 1.0))
        side_v = tang.cross(out_n)
        if side_v.length < 1e-6:
            side_v = Vector((0.0, 0.0, 1.0))
        else:
            side_v.normalize()
        up_n = side_v.cross(tang).normalized()
        if up_n.dot(out_n) < 0:
            up_n = -up_n
        ring = [
            p - side_v * half_w - up_n * half_h,
            p + side_v * half_w - up_n * half_h,
            p + side_v * half_w + up_n * half_h,
            p - side_v * half_w + up_n * half_h,
        ]
        for r in ring:
            verts.append((r.x, r.y, r.z))
    for i in range(n - 1):
        b0 = i * 4
        b1 = (i + 1) * 4
        for k in range(4):
            k1 = (k + 1) % 4
            faces.append((b0 + k, b1 + k, b1 + k1))
            faces.append((b0 + k, b1 + k1, b0 + k1))
    faces.append((0, 3, 2))
    faces.append((0, 2, 1))
    e = (n - 1) * 4
    faces.append((e + 0, e + 1, e + 2))
    faces.append((e + 0, e + 2, e + 3))
    return make_mesh_obj(name, verts, faces, mat, smooth=True, parent=None)


def _trim_mesh_y(ob, y_min, y_max):
    """Clip a mesh cleanly along planes y = y_min and y = y_max using bmesh bisect."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    for plane_y, normal_y, clear_outer, clear_inner in (
        (y_min, 1.0, False, True),
        (y_max, 1.0, True, False),
    ):
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
        if not geom:
            break
        bmesh.ops.bisect_plane(
            bm, geom=geom,
            plane_co=Vector((0.0, plane_y, 0.0)),
            plane_no=Vector((0.0, normal_y, 0.0)),
            clear_outer=clear_outer,
            clear_inner=clear_inner,
        )
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()


def _build_bvh(ob_names):
    dg = bpy.context.evaluated_depsgraph_get()
    trees = []
    for ob in bpy.context.scene.objects:
        if ob.type == 'MESH' and any(ob.name.startswith(p) for p in ob_names):
            trees.append(BVHTree.FromObject(ob, dg))
    return trees


def _raycast_top_z(trees, x, y, z_start=1.60):
    best = None
    for t in trees:
        loc, _, _, _ = t.ray_cast(Vector((x, y, z_start)), Vector((0.0, 0.0, -1.0)), 1.6)
        if loc is not None and (best is None or loc.z > best):
            best = loc.z
    return best


def _raycast_side_x(trees, side, y, z):
    best = None
    for t in trees:
        loc, _, _, _ = t.ray_cast(Vector((side * 1.40, y, z)), Vector((-side, 0.0, 0.0)), 0.95)
        if loc is not None and abs(loc.x) > 0.50:
            if best is None or abs(loc.x) > best:
                best = abs(loc.x)
    return best


def _raycast_front_y(trees, x, z):
    best = None
    for t in trees:
        loc, _, _, _ = t.ray_cast(Vector((x, -2.60, z)), Vector((0.0, 1.0, 0.0)), 1.0)
        if loc is not None and (best is None or loc.y < best):
            best = loc.y
    return best


def _raycast_rear_y(trees, x, z):
    best = None
    for t in trees:
        loc, _, _, _ = t.ray_cast(Vector((x, 2.60, z)), Vector((0.0, -1.0, 0.0)), 1.0)
        if loc is not None and (best is None or loc.y > best):
            best = loc.y
    return best


def _sample_cross_section_perimeter(trees, y_plane, n_ang, z_bot=0.145):
    """Sample a smooth closed-top perimeter (left sill -> left fender -> top deck -> right fender -> right sill)
    at y = y_plane by casting inward rays from an outer elliptical ring."""
    # Angle theta from 0 (right sill +X, z_bot) -> pi/2 (top center, x=0) -> pi (left sill -X, z_bot)
    # Use +X = driver left, so theta=0 is (+X, z_bot), theta=pi/2 is (0, z_top), theta=pi is (-X, z_bot)
    pts = []
    cz = 0.36
    for k in range(n_ang):
        th = math.pi * k / (n_ang - 1)
        ct = math.cos(th)
        st = math.sin(th)
        if k == 0:
            xh = _raycast_side_x(trees, 1.0, y_plane, z_bot + 0.03)
            pts.append((xh if xh else 0.87, y_plane, z_bot))
            continue
        if k == n_ang - 1:
            xh = _raycast_side_x(trees, -1.0, y_plane, z_bot + 0.03)
            pts.append((-(xh if xh else 0.87), y_plane, z_bot))
            continue
        # Cast ray inward toward (0, y_plane, cz) from outer ring
        ro = Vector((1.55 * ct, y_plane, cz + 1.15 * st))
        rd = (Vector((0.0, y_plane, cz)) - ro).normalized()
        best_loc = None
        best_dist = 1e9
        for t in trees:
            loc, _, _, dist = t.ray_cast(ro, rd, 2.0)
            if loc is not None and dist < best_dist and loc.z >= z_bot - 0.02:
                best_dist = dist
                best_loc = loc
        if best_loc is not None:
            pts.append((best_loc.x, y_plane, max(z_bot, best_loc.z)))
        else:
            pts.append((0.88 * ct, y_plane, max(z_bot, cz + 0.45 * st)))

    # Symmetrize left/right cleanly so front & rear shells are 100% mirror-symmetric
    half = n_ang // 2
    sym = list(pts)
    for k in range(half):
        j = n_ang - 1 - k
        ax = 0.5 * (abs(pts[k][0]) + abs(pts[j][0]))
        z = 0.5 * (pts[k][2] + pts[j][2])
        sym[k] = (ax, y_plane, z)
        sym[j] = (-ax, y_plane, z)
    if n_ang % 2 == 1:
        sym[half] = (0.0, y_plane, pts[half][2])

    # Keep u=0 perimeter exact to A_SIDE/A_BODY (no inward shrinkage -> zero weld slit)
    return sym


def v5_retopo_and_weld_shell(log, mats, make_mesh_obj, lod_name, clean_mesh_object):
    """Retopologize & weld A_SIDE, A_BODY, FRONT fascia, and REAR fascia into ONE seamless
    continuous exterior shell with zero front/rear corner seam, soft front fender transition,
    and higher-density smooth side teardrop concave surface.
    Strictly preserves front/rear outer wheel-arch openings and v3 0.970 m rear fender width!"""
    # 1. Remove old overlapping front/rear fascia & lip slabs
    _rm_objects((
        'FRONT fascia continuous',
        'FRONT bonnet-to-fascia lip',
        'REAR fascia continuous',
        'REAR bonnet-to-fascia lip',
    ))
    bpy.context.view_layer.update()

    # 2. Sample exact cross-section perimeters at y = -1.86 (ahead of front arch) and y = +1.86 (behind rear arch)
    # BEFORE trimming, so our new continuous nose & tail shells match A_SIDE + A_BODY 100% flush!
    shell_trees = _build_bvh(('A_BODY', 'A_SIDE'))
    n_ang = 33 if lod_name == 'near' else (23 if lod_name == 'mid' else 17)
    front_ring = _sample_cross_section_perimeter(shell_trees, -1.860, n_ang, z_bot=0.140)
    rear_ring = _sample_cross_section_perimeter(shell_trees, 1.860, n_ang, z_bot=0.145)

    # 3. Trim A_SIDE, A_BODY, and B_ARCH cleanly to y in [-1.860, +1.860]
    # Wheel arches (front y=-1.40 +-0.43, rear y=+1.40 +-0.43) are 100% inside [-1.860, +1.860] and UNTOUCHED!
    for ob in list(bpy.context.scene.objects):
        if ob.type == 'MESH' and ob.name.startswith(('A_SIDE', 'A_BODY', 'B_ARCH')):
            _trim_mesh_y(ob, -1.860, 1.860)

    # 4. Soften front fender upper transition (y in [-1.86, -1.52], z > 0.62, strictly above front wheel arch!)
    # and gently slope the inner hood toward the sleek nose (locked on wheel-arch outer crown)
    for ob in list(bpy.context.scene.objects):
        if ob.type != 'MESH' or not ob.name.startswith(('A_BODY', 'A_SIDE')):
            continue
        for v in ob.data.vertices:
            y = v.co.y
            ax = abs(v.co.x)
            z = v.co.z
            # Soft hood slope toward y = -1.86 (strictly inboard of front wheel-arch outer crown)
            if y < -1.10 and z > 0.56:
                wy = _smooth((-1.10 - y) / 0.76)
                wx_in = 1.0 - _smooth((ax - 0.58) / 0.22)
                wz = _smooth((z - 0.56) / 0.16)
                v.co.z -= 0.042 * wy * wx_in * wz
            # Soften upper front fender corner above arch at y in [-1.86, -1.62]
            if y < -1.62 and z > 0.72 and ax > 0.66:
                wy_f = _smooth((-1.62 - y) / 0.24)
                wz_f = _smooth((z - 0.72) / 0.12)
                v.co.z -= 0.018 * wy_f * wz_f
                v.co.x -= math.copysign(0.012 * wy_f * wz_f, v.co.x)
        ob.data.update()

    # Re-sample the front ring at y = -1.860 after soft fender blend so weld is 100% exact
    bpy.context.view_layer.update()
    shell_trees2 = _build_bvh(('A_BODY', 'A_SIDE'))
    front_ring = _sample_cross_section_perimeter(shell_trees2, -1.860, n_ang, z_bot=0.140)

    mat_body = mats['Ionic silver white']
    n_u = 14 if lod_name == 'near' else (9 if lod_name == 'mid' else 6)

    # 5. Loft SEAMLESS CONTINUOUS FRONT NOSE SHELL from y = -1.860 to y = -2.3445
    # Curves smoothly in plan (elliptical prow), slopes hood down to sleek nose tip z=0.555,
    # and undercuts chin cleanly below kidneys -> ZERO corner seam!
    f_grid = []
    for iu in range(n_u):
        u = iu / (n_u - 1)  # 0 at y=-1.860 weld ring, 1 at nose tip
        row = []
        for k in range(n_ang):
            x0, _, z0 = front_ring[k]
            ax0 = abs(x0)
            sgn = 1.0 if x0 >= 0 else -1.0
            th = math.pi * k / (n_ang - 1)
            # Smooth compound plan-view rounding: center reaches y=-2.3445, outer cheeks sweep back smoothly
            center_factor = math.sin(th) ** 0.75  # 1 at center top, 0 at outer sill
            # Wait: at nose tip (u=1), we want a full front face spanning x in [-0.72, +0.72], z in [0.145, 0.565]
            # Parameterize lateral taper cleanly by u^1.55
            x_scale = 1.0 - 0.14 * (u ** 1.45) - 0.10 * (u ** 2.6)
            x = x0 * x_scale
            # Smooth downward hood/fender slope to authentic low i8 nose (z_top ~ 0.565 at tip)
            z_top_drop = 0.135 * (u ** 1.15) * _smooth((z0 - 0.30) / 0.45)
            z = max(0.145, z0 - z_top_drop)
            # Longitudinal progression: center leads to -2.3445, outer sides curve back cleanly, chin undercuts
            y_base = -1.860 - 0.4845 * (u ** 0.88)
            dy_plan = 0.235 * (u ** 1.15) * (_smooth((abs(x) - 0.12) / 0.74) ** 1.65)
            dy_chin = 0.120 * (u ** 1.10) * (_smooth((0.44 - z) / 0.29) ** 1.25)
            y = max(-2.3445, y_base + dy_plan + dy_chin)
            row.append((x, y, z))
        f_grid.append(row)

    # Close the front nose face cleanly with a smooth pinch-free convex vertical grid (no bottom notch!)
    tip_row = f_grid[-1]
    half = n_ang // 2
    x_max_f = max(abs(p[0]) for p in tip_row)
    z_top_f = tip_row[half][2]
    z_bot_f = 0.145
    fcap = []
    for s_x in np.linspace(1.0, -1.0, 17 if lod_name == 'near' else 11):
        row = []
        ax_col = abs(s_x) * x_max_f
        # Upper edge follows tip_row profile smoothly
        z_hi = z_top_f - 0.06 * (s_x * s_x)
        for v_z in np.linspace(0.0, 1.0, 9 if lod_name == 'near' else 6):
            z = z_bot_f + v_z * (z_hi - z_bot_f)
            x = s_x * x_max_f * (0.94 + 0.06 * math.sin(math.pi * v_z))
            dy_plan = 0.235 * (_smooth((abs(x) - 0.12) / 0.74) ** 1.65)
            dy_chin = 0.120 * (_smooth((0.44 - z) / 0.29) ** 1.25)
            y = max(-2.3445, -2.3445 + dy_plan + dy_chin)
            row.append((x, y, z))
        fcap.append(row)
    front_ob = _make_grid_mesh('FRONT fascia continuous', f_grid, mat_body, make_mesh_obj, flip=True)
    front_cap = _make_grid_mesh('FRONT fascia cap', fcap, mat_body, make_mesh_obj, flip=False)

    # 6. Loft SEAMLESS CONTINUOUS REAR TAIL SHELL from y = +1.860 to y = +2.3445
    r_grid = []
    for iu in range(n_u):
        u = iu / (n_u - 1)
        row = []
        for k in range(n_ang):
            x0, _, z0 = rear_ring[k]
            x_scale = 1.0 - 0.095 * (u ** 1.40) - 0.055 * (u ** 2.4)
            x = x0 * x_scale
            # Slight upward kick toward rear deck lip at center, smooth taper at sides
            z = max(0.148, z0 - 0.035 * (u ** 1.2) * _smooth((z0 - 0.60) / 0.30))
            y_base = 1.860 + 0.4845 * (u ** 0.88)
            dy_plan = 0.145 * (u ** 1.15) * (_smooth((abs(x) - 0.20) / 0.68) ** 1.60)
            dy_diff = 0.135 * (u ** 1.10) * (_smooth((0.52 - z) / 0.37) ** 1.25)
            y = min(2.3445, y_base - dy_plan - dy_diff)
            row.append((x, y, z))
        r_grid.append(row)

    # Close the rear tail face cleanly with a smooth pinch-free convex vertical grid
    rtip = r_grid[-1]
    half_r = n_ang // 2
    x_max_r = max(abs(p[0]) for p in rtip)
    z_top_r = rtip[half_r][2]
    z_bot_r = 0.148
    rcap = []
    for s_x in np.linspace(1.0, -1.0, 17 if lod_name == 'near' else 11):
        row = []
        z_hi = z_top_r - 0.03 * (s_x * s_x)
        for v_z in np.linspace(0.0, 1.0, 9 if lod_name == 'near' else 6):
            z = z_bot_r + v_z * (z_hi - z_bot_r)
            x = s_x * x_max_r * (0.95 + 0.05 * math.sin(math.pi * v_z))
            dy_plan = 0.145 * (_smooth((abs(x) - 0.20) / 0.68) ** 1.60)
            dy_diff = 0.135 * (_smooth((0.52 - z) / 0.37) ** 1.25)
            y = min(2.3445, 2.3445 - dy_plan - dy_diff)
            row.append((x, y, z))
        rcap.append(row)
    rear_ob = _make_grid_mesh('REAR fascia continuous', r_grid, mat_body, make_mesh_obj, flip=False)
    rear_cap = _make_grid_mesh('REAR fascia cap', rcap, mat_body, make_mesh_obj, flip=True)

    # 7. Subdivide & densify side teardrop concave pocket on A_SIDE and BUTTERFLY DOOR
    # (strictly between wheel arches: y in [-0.78, +0.80], z in [0.24, 0.68])
    td_sub = 0
    for ob in list(bpy.context.scene.objects):
        if ob.type != 'MESH' or not ob.name.startswith(('A_SIDE', 'BUTTERFLY DOOR')):
            continue
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bm.verts.ensure_lookup_table()
        # Subdivide interior teardrop edges on near/mid so teardrop shading is dense & silky smooth
        if lod_name in ('near', 'mid'):
            td_edges = []
            for e in bm.edges:
                v0, v1 = e.verts[0].co, e.verts[1].co
                if (-0.74 < v0.y < 0.76 and -0.74 < v1.y < 0.76 and
                    0.25 < v0.z < 0.68 and 0.25 < v1.z < 0.68 and
                    abs(v0.x) > 0.72 and abs(v1.x) > 0.72 and e.calc_length() > 0.045):
                    td_edges.append(e)
            if td_edges:
                bmesh.ops.subdivide_edges(bm, edges=td_edges, cuts=1, use_grid_fill=False)
                bmesh.ops.triangulate(bm, faces=bm.faces)
                td_sub += len(td_edges)
        # Apply smooth teardrop concavity
        td_verts = []
        for v in bm.verts:
            y, z, ax = v.co.y, v.co.z, abs(v.co.x)
            if -0.80 < y < 0.84 and 0.23 < z < 0.69 and ax > 0.72:
                wy = _smooth((y + 0.80) / 0.28) * (1.0 - _smooth((y - 0.56) / 0.28))
                wz = _smooth((z - 0.23) / 0.14) * (1.0 - _smooth((z - 0.53) / 0.16))
                bias = 0.65 + 0.35 * _smooth((y + 0.48) / 0.96)
                v.co.x -= math.copysign(0.034 * wy * wz * bias, v.co.x)
                if not v.is_boundary and -0.70 < y < 0.72 and 0.28 < z < 0.64:
                    td_verts.append(v)
        # Smooth interior teardrop normals/positions for clean highlights
        if td_verts:
            bmesh.ops.smooth_vert(bm, verts=td_verts, factor=0.35, use_axis_x=True, use_axis_y=False, use_axis_z=False)
        bm.to_mesh(ob.data)
        bm.free()
        ob.data.update()

    # 8. Weld A_BODY + A_SIDE (-1/1) + FRONT fascia + REAR fascia into ONE unified continuous body shell
    # so there are ZERO split-normal creases or seams along y = +-1.86!
    weld_targets = [
        ob for ob in bpy.context.scene.objects
        if ob.type == 'MESH' and (
            ob.name.startswith('A_BODY') or ob.name.startswith('A_SIDE') or
            ob in (front_ob, front_cap, rear_ob, rear_cap)
        )
    ]
    bpy.ops.object.select_all(action='DESELECT')
    for ob in weld_targets:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = weld_targets[0]
    bpy.ops.object.join()
    unified = bpy.context.view_layer.objects.active
    unified.name = 'A_BODY_WELDED_SHELL'

    bm = bmesh.new()
    bm.from_mesh(unified.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.004)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(unified.data)
    bm.free()
    unified.data.update()
    clean_mesh_object(unified, area_eps=1e-9, weld_eps=5e-5)

    log['v5_retopo_weld'] = {'n_ang': n_ang, 'n_u': n_u, 'teardrop_subdiv_edges': td_sub, 'welded_verts': len(unified.data.vertices)}


def v5_rebuild_closed_cabin_and_louvers(log, mats, make_mesh_obj, lod_name):
    """Replace original H_CABIN with a closed 2014 BMW i8 Coupe cabin, roof, A-pillars,
    side window line with Hofmeister kink, rear glass, and stepped black glass engine louvers."""
    _rm_objects((
        'H_CABIN',
        'H_Cabin body shell seal',
        'H_Window structural side pillar',
        'Roof layered rail',
    ))

    mat_glass = mats['Dark laminated glass']
    mat_carbon = mats['Satin exposed carbon']
    mat_body = mats['Ionic silver white']

    nu = 20 if lod_name == 'near' else (14 if lod_name == 'mid' else 10)
    nv = 11 if lod_name == 'near' else 7

    # Profile functions for the authentic 2014 BMW i8 Coupe greenhouse (max height = 1.293 m!)
    def roof_z_center(y):
        # Windshield base y=-0.92 (z=0.835) -> header y=-0.22 (z=1.225) -> peak y=+0.08 (z=1.293)
        # -> C-pillar y=+0.95 (z=1.125) -> rear hatch end y=+1.96 (z=0.845)
        if y < -0.22:
            t = _smooth((y + 0.92) / 0.70)
            return 0.835 + 0.390 * (t ** 0.82)
        elif y < 0.08:
            t = (y + 0.22) / 0.30
            return 1.225 + 0.068 * math.sin(0.5 * math.pi * t)
        else:
            t = max(0.0, min(1.0, (y - 0.08) / 1.88))
            return 1.293 - 0.448 * (t ** 1.08)

    def cabin_half_width_top(y):
        # Tapers smoothly: windshield base 0.66 -> header 0.56 -> roof peak 0.54 -> C-pillar 0.47 -> rear glass 0.43
        if y < -0.22:
            t = (y + 0.92) / 0.70
            return 0.66 - 0.10 * _smooth(t)
        else:
            t = max(0.0, min(1.0, (y + 0.22) / 2.18))
            return 0.56 - 0.13 * (t ** 0.90)

    def beltline_z(y):
        # Rises gently from cowl z=0.825 at y=-0.92 to rear quarter z=0.915 at y=+0.95
        t = max(0.0, min(1.0, (y + 0.92) / 1.87))
        return 0.825 + 0.090 * (t ** 1.15)

    def beltline_half_width(y):
        # Flush with door/shoulder beltline: 0.74 at cowl -> 0.78 at mid-door -> 0.72 at rear quarter
        t = max(0.0, min(1.0, (y + 0.92) / 1.87))
        return 0.74 + 0.04 * math.sin(math.pi * t) - 0.03 * (t ** 2.0)

    # 1. Windshield (y in [-0.92, -0.22], Dark laminated glass, role 2)
    ws_grid = []
    for y in np.linspace(-0.92, -0.22, 10 if lod_name == 'near' else 6):
        hw = cabin_half_width_top(y)
        zc = roof_z_center(y)
        row = []
        for s in np.linspace(-1.0, 1.0, nv):
            x = s * hw
            # Wrap-around curvature
            dy_wrap = 0.055 * (s * s) * (1.0 - 0.35 * _smooth((y + 0.92) / 0.70))
            dz_camber = -0.028 * (s * s)
            row.append((x, y + dy_wrap, zc + dz_camber))
        ws_grid.append(row)
    _make_grid_mesh('V5_CABIN_WINDSHIELD', ws_grid, mat_glass, make_mesh_obj, flip=True)

    # 2. Closed Gloss-Black Carbon Roof Panel (y in [-0.22, +0.96], Satin exposed carbon, role 3)
    rf_grid = []
    ys_rf = sorted(set(list(np.linspace(-0.22, 0.96, 12 if lod_name == 'near' else 7)) + [0.08]))
    for y in ys_rf:
        hw = cabin_half_width_top(y) - 0.035  # framed by body-color roof rails
        zc = roof_z_center(y)
        row = []
        for s in np.linspace(-1.0, 1.0, nv):
            x = s * hw
            dz_camber = -0.024 * (s * s)
            row.append((x, y, min(1.293, zc + dz_camber)))
        rf_grid.append(row)
    _make_grid_mesh('V5_CABIN_ROOF_CARBON', rf_grid, mat_carbon, make_mesh_obj, flip=True)

    # 3. Rear Hatch Glass (y in [+0.94, +1.96], Dark laminated glass, role 2)
    rg_grid = []
    for y in np.linspace(0.94, 1.96, 10 if lod_name == 'near' else 6):
        hw = cabin_half_width_top(y)
        zc = roof_z_center(y)
        row = []
        for s in np.linspace(-1.0, 1.0, nv):
            x = s * hw
            dz_camber = -0.018 * (s * s)
            row.append((x, y, zc + dz_camber))
        rg_grid.append(row)
    _make_grid_mesh('V5_CABIN_REAR_GLASS', rg_grid, mat_glass, make_mesh_obj, flip=True)

    # 4. Stepped Black Glass Rear Engine Deck Louvers (6 crisp stepped horizontal louvers!)
    n_louv = 6 if lod_name != 'far' else 4
    for idx in range(n_louv):
        t0 = idx / n_louv
        y_f = 1.12 + t0 * 0.86
        y_b = y_f + 0.125
        hw_f = cabin_half_width_top(y_f) - 0.025
        hw_b = cabin_half_width_top(y_b) - 0.025
        z_f = roof_z_center(y_f) + 0.008
        z_b = roof_z_center(y_b) + 0.022  # stepped upward lip at rear of each louver!
        # Top stepped glass slat + dark carbon vertical step riser
        l_grid = []
        for y_s, hw_s, z_s in (
            (y_f, hw_f, z_f - 0.010),
            (y_f, hw_f, z_f),
            (y_b, hw_b, z_b),
            (y_b, hw_b, z_b - 0.018),
        ):
            row = [(s * hw_s, y_s, z_s - 0.016 * (s * s)) for s in np.linspace(-1.0, 1.0, 7)]
            l_grid.append(row)
        _make_grid_mesh(f'V5_REAR_LOUVER_{idx}', l_grid, mat_carbon, make_mesh_obj, flip=True, smooth=False)

    # 5. Side Windows (with sleek Hofmeister kink) + Body-Color A-Pillar/Roof Rails + B-Pillar
    for side in (-1, 1):
        tag = '-1' if side == 1 else '1'

        # Body-color A-pillar + roof side rail flowing continuously from cowl y=-0.92 into C-pillar y=+0.96
        rail_pts = []
        for y in np.linspace(-0.92, 0.96, 16 if lod_name == 'near' else 10):
            hw = cabin_half_width_top(y)
            zc = roof_z_center(y) - 0.030
            dy_wrap = 0.055 * (1.0 - _smooth((y + 0.92) / 0.70)) if y < -0.22 else 0.0
            rail_pts.append((side * (hw - 0.008), y + dy_wrap, zc))
        _make_box_strip(f'V5_CABIN_A_PILLAR_RAIL {tag}', rail_pts, 0.022, 0.011, mat_body, make_mesh_obj, normal_axis='z')

        # Side Window Glass (y in [-0.82, +0.94], tapers cleanly at rear quarter into Hofmeister kink)
        sg_grid = []
        for y in np.linspace(-0.82, 0.94, 14 if lod_name == 'near' else 9):
            t = (y + 0.82) / 1.76
            x_top = cabin_half_width_top(y)
            z_top = roof_z_center(y) - 0.032
            x_bot = beltline_half_width(y)
            z_bot = beltline_z(y)
            # Authentic Hofmeister kink: lift bottom rear corner sharply for t > 0.78
            if t > 0.78:
                tk = _smooth((t - 0.78) / 0.22)
                z_bot = z_bot + tk * (z_top - z_bot - 0.015)
                x_bot = x_bot + tk * (x_top - x_bot)
            row = []
            for v in np.linspace(0.0, 1.0, 5):
                # Subtle outward tumblehome curve
                bulge = 0.016 * math.sin(math.pi * v)
                x = x_bot + v * (x_top - x_bot) + bulge
                z = z_bot + v * (z_top - z_bot)
                row.append((side * x, y, z))
            sg_grid.append(row)
        _make_grid_mesh(f'V5_CABIN_SIDE_GLASS {tag}', sg_grid, mat_glass, make_mesh_obj, flip=(side == -1))

        # Black window lower beltline seal + B-pillar (y=+0.48)
        belt_pts = [(side * (beltline_half_width(y) + 0.004), y, beltline_z(y)) for y in np.linspace(-0.86, 0.96, 12)]
        _make_box_strip(f'V5_CABIN_WINDOW_TRIM {tag}', belt_pts, 0.010, 0.008, mat_carbon, make_mesh_obj, normal_axis='x')

        y_bp = 0.46
        bp_pts = [
            (side * (beltline_half_width(y_bp) + 0.006), y_bp, beltline_z(y_bp)),
            (side * (0.5 * (beltline_half_width(y_bp) + cabin_half_width_top(y_bp)) + 0.014), y_bp + 0.02, 0.5 * (beltline_z(y_bp) + roof_z_center(y_bp))),
            (side * (cabin_half_width_top(y_bp) + 0.004), y_bp + 0.04, roof_z_center(y_bp) - 0.028),
        ]
        _make_box_strip(f'V5_CABIN_B_PILLAR {tag}', bp_pts, 0.022, 0.010, mat_carbon, make_mesh_obj, normal_axis='x')

        # Rear hatch side carbon rail framing the stepped louvers
        hr_pts = [(side * (cabin_half_width_top(y) + 0.005), y, roof_z_center(y) - 0.015) for y in np.linspace(0.92, 1.98, 9)]
        _make_box_strip(f'V5_REAR_HATCH_RAIL {tag}', hr_pts, 0.016, 0.012, mat_carbon, make_mesh_obj, normal_axis='z')

    log['v5_cabin_and_louvers'] = {'louvers': n_louv}


def v5_rebuild_floating_buttress(log, mats, make_mesh_obj, lod_name):
    """Rebuild the 2014 BMW i8 floating C-pillar buttress with curved, twisted trailing tip
    that envelops and connects seamlessly into the upper edge of the layered U-shaped taillight."""
    _rm_objects(('Flying buttress',))
    mat_body = mats['Ionic silver white']
    mat_carbon = mats['Satin exposed carbon']

    n_st = 24 if lod_name == 'near' else (15 if lod_name == 'mid' else 10)
    n_w = 5

    ts = np.linspace(0.0, 1.0, n_st)
    for side in (-1, 1):
        tag = '-1' if side == 1 else '1'
        top_g, bot_g, out_g, inn_g = [], [], [], []
        for t in ts:
            # Flows continuously out of V5_CABIN_A_PILLAR_RAIL (y=0.48, z=1.225, ax~0.50)
            # down and around the rear shoulder, curving smoothly INWARD & DOWNWARD to wrap over taillight (y=2.24, z=0.775)!
            y = 0.48 + t * (2.255 - 0.48)
            # Smooth fastback descent with curved wrap-down at tail end (t > 0.78)
            tail_wrap = _smooth((t - 0.76) / 0.24)
            z_top_in = 1.225 - 0.415 * (t ** 0.96) - 0.032 * (tail_wrap ** 1.4)
            # Authentic airfoil twist: outer edge dips gently mid-span and wraps down onto taillight upper lip at tail
            z_top_out = z_top_in - (0.016 + 0.024 * math.sin(math.pi * t) + 0.014 * tail_wrap)
            thick = 0.044 * (1.0 - 0.40 * math.sin(math.pi * t)) * (1.0 - 0.35 * tail_wrap)

            # Lateral sweep: starts on cabin rail [0.47, 0.56], widens over shoulder, then curves smoothly INWARD at tail
            # so it envelops the taillight upper edge [0.44, 0.78] cleanly!
            ax_in = 0.470 + 0.125 * math.sin(math.pi * (t ** 0.85)) - 0.035 * tail_wrap
            ax_out = 0.565 + 0.285 * _smooth(t / 0.55) - 0.085 * (tail_wrap ** 1.25)

            top_row, bot_row, out_row, inn_row = [], [], [], []
            for s in np.linspace(0.0, 1.0, n_w):
                ax = ax_in + s * (ax_out - ax_in)
                # Curved trailing edge arc in Y so outer corner sweeps smoothly forward-around the tail corner
                y_s = y - 0.055 * (s ** 1.5) * (0.35 + 0.65 * tail_wrap)
                crown = 0.009 * math.sin(math.pi * s) * (0.4 + 0.6 * math.sin(math.pi * t))
                zt = z_top_in + s * (z_top_out - z_top_in) + crown
                zb = zt - thick + 0.007 * math.sin(math.pi * s) * math.sin(math.pi * t)
                top_row.append((side * ax, y_s, zt))
                bot_row.append((side * ax, y_s, zb))
            y_out = y - 0.055 * (0.35 + 0.65 * tail_wrap)
            for s in np.linspace(0.0, 1.0, 4):
                bulge = 0.005 * math.sin(math.pi * s)
                out_row.append((side * (ax_out + bulge), y_out, (z_top_out - thick) + s * thick))
                inn_row.append((side * ax_in, y, (z_top_in - thick) + s * thick))
            top_g.append(top_row)
            bot_g.append(bot_row)
            out_g.append(out_row)
            inn_g.append(inn_row)

        _make_grid_mesh(f'Flying buttress top {tag}', top_g, mat_body, make_mesh_obj, flip=(side == 1))
        _make_grid_mesh(f'Flying buttress underside {tag}', bot_g, mat_carbon, make_mesh_obj, flip=(side == -1))
        _make_grid_mesh(f'Flying buttress outer {tag}', out_g, mat_body, make_mesh_obj, flip=(side == -1))
        _make_grid_mesh(f'Flying buttress inner {tag}', inn_g, mat_carbon, make_mesh_obj, flip=(side == 1))

    log['v5_buttress'] = f'rebuilt with curved taillight wrap ({n_st} stations)'


def v5_rebuild_front_side_rear_details(log, mats, make_mesh_obj, lod_name):
    """Rebuild all exterior details (hood U-belt, kidneys, laser headlights, front air curtains,
    butterfly door shutlines, blue sill accent, layered U-taillights, rear U-blue trim, finned diffuser)
    conforming strictly to the new seamless welded v5 shell."""
    _rm_objects((
        'BONNET black central contrast panel',
        'Kidney closed grille',
        'Kidney electric trim',
        'Headlamp dark housing',
        'Headlamp U LED',
        'Headlamp laser blue brow',
        'Front bumper air curtain',
        'Air curtain blue lower lip',
        'Front lower central cooling section',
        'Butterfly door shutline',
        'blue lower sill accent',
        'Tail black glass housing',
        'Tail signature red blade',
        'Rear bumper lower dark insert',
        'Rear diffuser fin',
        'Rear dark license plate recess',
        'Rear lower blue accent',
    ))
    bpy.context.view_layer.update()

    shell_trees = _build_bvh(('A_BODY_WELDED_SHELL', 'BUTTERFLY DOOR', 'i8 black side air curtain'))
    mat_carbon = mats['Satin exposed carbon']
    mat_intake = mats['Recessed intake']
    mat_blue = mats['Electric blue accent']
    mat_led = mats['Cool white LED']
    mat_red = mats['Brake & rear light']
    mat_gap = mats['Painted panel gap']

    def front_pt(x, z, dy_off=-0.006):
        yh = _raycast_front_y(shell_trees, x, z)
        if yh is None:
            yh = -2.30
        return (x, max(-2.3445, yh + dy_off), z)

    def rear_pt(x, z, dy_off=0.006):
        yh = _raycast_rear_y(shell_trees, x, z)
        if yh is None:
            yh = 2.28
        return (x, min(2.3445, yh + dy_off), z)

    def side_pt(side, y, z, off=0.003):
        xh = _raycast_side_x(shell_trees, side, y, z)
        if xh is None:
            xh = 0.88
        return (side * min(0.971, xh + off), y, z)

    # --- 1. U-shaped Bonnet Black Belt ---
    nu_h = 18 if lod_name == 'near' else (12 if lod_name == 'mid' else 8)
    nv_h = 9 if lod_name == 'near' else 5
    h_grid = []
    for y in np.linspace(-2.05, -0.90, nu_h):
        t = (y + 2.05) / 1.15
        hw = 0.21 + 0.14 * (t ** 0.78)
        row = []
        for s in np.linspace(-1.0, 1.0, nv_h):
            x = s * hw
            zh = _raycast_top_z(shell_trees, x, y)
            if zh is None:
                zh = 0.62 + 0.22 * t
            row.append((x, y, zh + 0.0045))
        h_grid.append(row)
    _make_grid_mesh('BONNET black central contrast panel', h_grid, mat_carbon, make_mesh_obj, flip=True)

    # --- 2. Kidneys, Slim Laser Headlights, Sweeping Front Air Curtains ---
    for side in (-1, 1):
        tag = '-1' if side == 1 else '1'
        ring_2d = [
            (0.040, 0.542), (0.140, 0.548), (0.265, 0.544), (0.375, 0.534),
            (0.390, 0.505), (0.368, 0.456), (0.308, 0.436), (0.185, 0.432),
            (0.066, 0.438), (0.032, 0.466), (0.032, 0.516), (0.040, 0.542),
        ]
        k_verts = [front_pt(side * 0.210, 0.490, -0.011)]
        for ax, z in ring_2d[:-1]:
            k_verts.append(front_pt(side * ax, z, -0.009))
        m = len(ring_2d) - 1
        k_faces = [(0, 1 + i, 1 + (i + 1) % m) if side == 1 else (0, 1 + (i + 1) % m, 1 + i) for i in range(m)]
        make_mesh_obj(f'Kidney closed grille {tag}', k_verts, k_faces, mat_intake, smooth=False, parent=None)

        spine = [front_pt(side * ax, z, -0.013) for ax, z in ring_2d]
        _make_box_strip(f'Kidney electric trim {tag}', spine, 0.011, 0.007, mat_blue, make_mesh_obj, normal_axis='y')

        # Slim sweeping laser headlights
        hl_u = 10 if lod_name == 'near' else 6
        hl_grid = []
        for u in np.linspace(0.0, 1.0, hl_u):
            ax = 0.402 + u * 0.395
            z_lo = 0.472 + 0.056 * (u ** 1.1)
            z_hi = 0.542 + 0.050 * (u ** 0.9) - 0.016 * (u ** 3.0)
            hl_grid.append([front_pt(side * ax, z_lo + v * (z_hi - z_lo), -0.006) for v in np.linspace(0.0, 1.0, 5)])
        _make_grid_mesh(f'Headlamp dark housing {tag}', hl_grid, mat_intake, make_mesh_obj, flip=(side == -1))

        led_pts = [
            front_pt(side * 0.422, 0.528, -0.011),
            front_pt(side * 0.422, 0.488, -0.011),
            front_pt(side * 0.535, 0.500, -0.011),
            front_pt(side * 0.660, 0.525, -0.011),
            front_pt(side * 0.775, 0.550, -0.011),
        ]
        _make_box_strip(f'Headlamp U LED {tag}', led_pts, 0.008, 0.006, mat_led, make_mesh_obj, normal_axis='y')

        brow_pts = [front_pt(side * ax, z, -0.010) for ax, z in ((0.428, 0.536), (0.565, 0.550), (0.715, 0.570))]
        _make_box_strip(f'Headlamp laser blue brow {tag}', brow_pts, 0.005, 0.004, mat_blue, make_mesh_obj, normal_axis='y')

        # Sweeping diagonal black front air curtains
        ac_u = 10 if lod_name == 'near' else 6
        ac_grid = []
        for u in np.linspace(0.0, 1.0, ac_u):
            ax = 0.365 + u * 0.385
            z_lo = 0.165 + 0.115 * (u ** 1.4)
            z_hi = 0.295 + 0.160 * (u ** 0.9)
            ac_grid.append([front_pt(side * ax, z_lo + v * (z_hi - z_lo), -0.006) for v in np.linspace(0.0, 1.0, 5)])
        _make_grid_mesh(f'Front bumper air curtain {tag}', ac_grid, mat_intake, make_mesh_obj, flip=(side == -1))

        lip_pts = [front_pt(side * (0.385 + t * 0.355), 0.170 + 0.095 * (t ** 1.4), -0.010) for t in np.linspace(0.0, 1.0, 7)]
        _make_box_strip(f'Air curtain blue lower lip {tag}', lip_pts, 0.009, 0.006, mat_blue, make_mesh_obj, normal_axis='y')

        # --- 3. Side Butterfly Door Shutlines & Blue Lower Sill Accent ---
        seam_yz = [
            (-0.82, 0.80), (-0.80, 0.67), (-0.79, 0.54), (-0.78, 0.41), (-0.77, 0.29),
            (-0.52, 0.29), (-0.22, 0.30), (0.08, 0.31), (0.36, 0.33), (0.52, 0.35),
            (0.56, 0.47), (0.60, 0.59), (0.64, 0.70), (0.68, 0.80),
        ]
        _make_box_strip(f'Butterfly door shutline {tag}', [side_pt(side, y, z, 0.0030) for y, z in seam_yz],
                        0.0045, 0.0030, mat_gap, make_mesh_obj, normal_axis='x')

        n_sill = 18 if lod_name == 'near' else 11
        sill_pts = [
            side_pt(side, -0.84 + t * 1.78, 0.165 + 0.035 * (t ** 2.0) + 0.165 * (_smooth((t - 0.82) / 0.18) ** 1.4), 0.0048)
            for t in np.linspace(0.0, 1.0, n_sill)
        ]
        _make_box_strip(f'blue lower sill accent {tag}', sill_pts, 0.015, 0.0055, mat_blue, make_mesh_obj, normal_axis='x')

        # --- 4. Rear Layered U-Shaped Taillights & U-Shaped Rear Blue Accent (matching ref_rear!) ---
        tu = 10 if lod_name == 'near' else 6
        t_grid = []
        for u in np.linspace(0.0, 1.0, tu):
            ax = 0.35 + u * 0.43
            z_lo = 0.640 + 0.018 * (u ** 1.2)
            z_hi = 0.768 + 0.024 * (u ** 0.8)
            t_grid.append([rear_pt(side * ax, z_lo + v * (z_hi - z_lo), 0.006) for v in np.linspace(0.0, 1.0, 5)])
        _make_grid_mesh(f'Tail black glass housing {tag}', t_grid, mat_carbon, make_mesh_obj, flip=(side == 1))

        # Layered U-shaped red LED blade (open inward, curving crisply around outer corner)
        u_pts = [
            rear_pt(side * 0.38, 0.756, 0.012),
            rear_pt(side * 0.53, 0.764, 0.012),
            rear_pt(side * 0.68, 0.770, 0.012),
            rear_pt(side * 0.765, 0.755, 0.012),
            rear_pt(side * 0.772, 0.710, 0.012),
            rear_pt(side * 0.735, 0.672, 0.012),
            rear_pt(side * 0.58, 0.660, 0.012),
            rear_pt(side * 0.40, 0.654, 0.012),
        ]
        _make_box_strip(f'Tail signature red blade {tag}', u_pts, 0.012, 0.007, mat_red, make_mesh_obj, normal_axis='y')

        # Iconic U-shaped rear bumper electric blue trim (from under taillight -> outer cheek -> lower diffuser)
        rb_pts = [
            rear_pt(side * 0.44, 0.575, 0.010),
            rear_pt(side * 0.64, 0.575, 0.010),
            rear_pt(side * 0.745, 0.545, 0.010),
            rear_pt(side * 0.765, 0.415, 0.010),
            rear_pt(side * 0.730, 0.305, 0.010),
            rear_pt(side * 0.580, 0.255, 0.010),
            rear_pt(side * 0.460, 0.215, 0.010),
        ]
        _make_box_strip(f'Rear lower blue accent {tag}', rb_pts, 0.013, 0.006, mat_blue, make_mesh_obj, normal_axis='y')

    # --- 5. Front lower central cooling section ---
    cc_grid = [[front_pt(x, z, -0.006) for z in np.linspace(0.160, 0.305, 4)] for x in np.linspace(-0.35, 0.35, 9)]
    _make_grid_mesh('Front lower central cooling section', cc_grid, mat_intake, make_mesh_obj, flip=True)

    # --- 6. Full-width Sculpted Rear Diffuser + 4 Vertical Aero Fins + License Plate Recess ---
    du = 14 if lod_name == 'near' else 9
    d_grid = []
    for x in np.linspace(-0.72, 0.72, du):
        z_top = 0.380 - 0.025 * _smooth((abs(x) - 0.42) / 0.30)
        d_grid.append([rear_pt(x, 0.155 + v * (z_top - 0.155), 0.005) for v in np.linspace(0.0, 1.0, 5)])
    _make_grid_mesh('Rear bumper lower dark insert -1', d_grid, mat_intake, make_mesh_obj, flip=False)

    for idx, fx in enumerate((-0.42, -0.16, 0.16, 0.42)):
        fin_pts = [rear_pt(fx, z, 0.017) for z in np.linspace(0.165, 0.350, 5)]
        _make_box_strip(f'Rear diffuser fin {idx}', fin_pts, 0.007, 0.013, mat_carbon, make_mesh_obj, normal_axis='y')

    lp_grid = [[rear_pt(x, z, 0.005) for z in np.linspace(0.420, 0.555, 4)] for x in np.linspace(-0.30, 0.30, 7)]
    _make_grid_mesh('Rear dark license plate recess', lp_grid, mat_intake, make_mesh_obj, flip=False)

    log['v5_details'] = 'rebuilt'
