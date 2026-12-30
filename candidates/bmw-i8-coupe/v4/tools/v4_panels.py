"""v4 major body panel rebuild for 2014 BMW i8 Coupe.

Rebuilds exterior panels toward factory 2014 BMW i8 Coupe proportions while strictly
preserving:
  - outer wheel-arch line position (front y=-1.40, rear y=+1.40)
  - v3 rear fender half-width 0.970 m (shoulder 0.971 m)
  - factory dimensions 4.689 x 1.942 x 1.293 m (2.080 m with mirrors), wheelbase 2.800 m
  - engine coordinates: +X driver left, -Y forward, +Z up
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


def _make_grid_mesh(name, grid, mat, make_mesh_obj, flip=False, closed_v=False):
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
    return make_mesh_obj(name, verts, faces, mat, smooth=True, parent=None)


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


def _nose_y_surface(ax, z):
    y_plan = -2.3445 + 0.245 * (_smooth((ax - 0.14) / 0.74) ** 1.55)
    y_chin = 0.130 * (_smooth((0.45 - z) / 0.30) ** 1.20)
    return y_plan + y_chin


def _tail_y_surface(ax, z):
    y_plan = 2.3445 - 0.145 * (_smooth((ax - 0.22) / 0.66) ** 1.50)
    y_diff = -0.135 * (_smooth((0.52 - z) / 0.36) ** 1.20)
    return y_plan + y_diff


def v4_sculpt_shell(log):
    """Sculpt front nose/hood, rear overhang/diffuser undercut, and side teardrop pocket.
    Strictly locks front wheel arch (|y+1.40| < 0.46) and rear wheel arch (|y-1.40| < 0.46).
    Includes B_ARCH strictly outside the wheel-arch zones so no lower edge floats.
    """
    skip_prefix = (
        'INTERIOR', 'H_CABIN', 'H_Window', 'H_Cabin', 'Mirror ',
        'Flying buttress', 'Door flush handle',
    )
    moved = {}
    for ob in list(bpy.context.scene.objects):
        if ob.type != 'MESH' or ob.name.startswith(skip_prefix):
            continue
        is_side = ob.name.startswith('A_SIDE') or ob.name.startswith('B_ARCH')
        mw = ob.matrix_world
        inv = mw.inverted()
        n = 0
        for v in ob.data.vertices:
            w = mw @ v.co
            orig = w.copy()
            ax = abs(w.x)
            sgn = 1.0 if w.x >= 0.0 else -1.0

            # 1. Front overhang (y < -1.86; strictly zero at/behind y = -1.86 -> front arch locked)
            if orig.y < -1.86:
                wy = _smooth((-1.86 - orig.y) / 0.42)
                wy_tip = _smooth((-1.92 - orig.y) / 0.40)
                dy_plan = 0.245 * wy * (_smooth((ax - 0.14) / 0.74) ** 1.55)
                dy_chin = 0.130 * wy * (_smooth((0.45 - orig.z) / 0.30) ** 1.20)
                # Pull outer A_SIDE/B_ARCH front corner smoothly inward so it wraps seamlessly into FRONT fascia
                dx_base = 0.065 * wy_tip * _smooth((ax - 0.30) / 0.58)
                dx_side = (0.065 * wy_tip * _smooth((ax - 0.65) / 0.25)) if is_side else 0.0
                w.y += dy_plan + dy_chin
                # Also ensure A_SIDE/B_ARCH front corner never protrudes ahead of the curved fascia
                if is_side:
                    y_lim = _nose_y_surface(max(0.0, ax - (dx_base + dx_side)), orig.z) + 0.040
                    if w.y < y_lim:
                        w.y = w.y + wy * (y_lim - w.y)
                w.x -= sgn * (dx_base + dx_side)

            # 2. Front hood slope down toward low i8 nose (C2-smooth gate around front fender arch!)
            if orig.y < -1.10 and orig.z > 0.44:
                wy_h = _smooth((-1.10 - orig.y) / 1.20) ** 1.15
                wy_past_arch = _smooth((-1.82 - orig.y) / 0.20)
                wx_inboard = 1.0 - _smooth((ax - 0.58) / 0.20)
                arch_gate = wy_past_arch + (1.0 - wy_past_arch) * wx_inboard
                wz_h = _smooth((orig.z - 0.44) / 0.18)
                w.z -= 0.095 * wy_h * wz_h * arch_gate

            # 3. Rear overhang (y > 1.86; strictly zero at/ahead of y = 1.86 -> rear arch & 0.970 m locked)
            if orig.y > 1.86:
                wy = _smooth((orig.y - 1.86) / 0.42)
                wy_tip = _smooth((orig.y - 1.94) / 0.38)
                dy_plan = 0.145 * wy * (_smooth((ax - 0.22) / 0.66) ** 1.50)
                dy_diff = 0.135 * wy * (_smooth((0.52 - orig.z) / 0.36) ** 1.20)
                dx_base = 0.048 * wy_tip * _smooth((ax - 0.38) / 0.50)
                dx_side = (0.065 * wy_tip * _smooth((ax - 0.65) / 0.25)) if is_side else 0.0
                w.y -= (dy_plan + dy_diff)
                if is_side:
                    y_lim = _tail_y_surface(max(0.0, ax - (dx_base + dx_side)), orig.z) - 0.040
                    if w.y > y_lim:
                        w.y = w.y + wy * (y_lim - w.y)
                w.x -= sgn * (dx_base + dx_side)

            # 4. Side teardrop / streamflow concave pocket (strictly between wheel arches; skip B_ARCH)
            if not ob.name.startswith('B_ARCH') and -0.82 < orig.y < 0.86 and 0.24 < orig.z < 0.68 and ax > 0.72:
                wy_td = _smooth((orig.y + 0.82) / 0.30) * (1.0 - _smooth((orig.y - 0.56) / 0.30))
                wz_td = _smooth((orig.z - 0.24) / 0.14) * (1.0 - _smooth((orig.z - 0.52) / 0.16))
                teardrop_bias = 0.65 + 0.35 * _smooth((orig.y + 0.50) / 0.95)
                depth = 0.030 * wy_td * wz_td * teardrop_bias
                w.x -= sgn * depth

            if (w - orig).length > 1e-6:
                v.co = inv @ w
                n += 1
        if n:
            ob.data.update()
            moved[ob.name] = n
    log['v4_sculpt_shell'] = moved


def _build_bvh(ob_names):
    dg = bpy.context.evaluated_depsgraph_get()
    trees = []
    for ob in bpy.context.scene.objects:
        if ob.type == 'MESH' and any(ob.name.startswith(p) for p in ob_names):
            trees.append(BVHTree.FromObject(ob, dg))
    return trees


def _raycast_top_z(trees, x, y, z_start=1.50):
    best = None
    for t in trees:
        loc, _, _, _ = t.ray_cast(Vector((x, y, z_start)), Vector((0.0, 0.0, -1.0)), 1.5)
        if loc is not None and (best is None or loc.z > best):
            best = loc.z
    return best


def _raycast_side_x(trees, side, y, z):
    best = None
    for t in trees:
        loc, _, _, _ = t.ray_cast(Vector((side * 1.40, y, z)), Vector((-side, 0.0, 0.0)), 0.95)
        if loc is not None and abs(loc.x) > 0.55:
            if best is None or abs(loc.x) > best:
                best = abs(loc.x)
    return best


def _raycast_front_y(trees, x, z):
    best = None
    for t in trees:
        loc, _, _, _ = t.ray_cast(Vector((x, -2.60, z)), Vector((0.0, 1.0, 0.0)), 0.95)
        if loc is not None and (best is None or loc.y < best):
            best = loc.y
    return best


def _raycast_rear_y(trees, x, z):
    best = None
    for t in trees:
        loc, _, _, _ = t.ray_cast(Vector((x, 2.60, z)), Vector((0.0, -1.0, 0.0)), 0.95)
        if loc is not None and (best is None or loc.y > best):
            best = loc.y
    return best


def v4_rebuild_front_details(log, mats, make_mesh_obj, lod_name):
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
    ))
    bpy.context.view_layer.update()

    hood_trees = _build_bvh(('A_BODY', 'FRONT bonnet-to-fascia lip'))
    nose_trees = _build_bvh(('A_BODY', 'A_SIDE', 'FRONT fascia continuous', 'FRONT bonnet-to-fascia lip'))

    mat_carbon = mats['Satin exposed carbon']
    mat_intake = mats['Recessed intake']
    mat_blue = mats['Electric blue accent']
    mat_led = mats['Cool white LED']

    nu_hood = 18 if lod_name == 'near' else (12 if lod_name == 'mid' else 8)
    nv_hood = 10 if lod_name == 'near' else 6

    # 1. U-shaped Bonnet Black Belt (strictly +4.5 mm above hood surface, zero poke-through)
    ys = np.linspace(-2.06, -0.88, nu_hood)
    grid = []
    for y in ys:
        t = (y + 2.06) / (-0.88 + 2.06)
        half_w = 0.21 + 0.14 * (t ** 0.78)
        row = []
        for s in np.linspace(-1.0, 1.0, nv_hood):
            x = s * half_w
            z_hit = _raycast_top_z(hood_trees, x, y)
            if z_hit is None:
                z_hit = 0.65 + 0.22 * t
            row.append((x, y, z_hit + 0.0045))
        grid.append(row)
    _make_grid_mesh('BONNET black central contrast panel', grid, mat_carbon, make_mesh_obj, flip=True)

    # 2. Wide BMW i8 Kidney Grilles + Electric Blue Accent Frames
    for side in (-1, 1):
        tag = '-1' if side == 1 else '1'
        ring_2d = [
            (0.042, 0.556), (0.140, 0.562), (0.265, 0.558), (0.375, 0.548),
            (0.392, 0.518), (0.370, 0.468), (0.310, 0.446), (0.185, 0.442),
            (0.068, 0.448), (0.034, 0.478), (0.034, 0.530), (0.042, 0.556),
        ]
        def nose_pt(ax, z, dy_off=-0.006):
            x = side * ax
            yh = _raycast_front_y(nose_trees, x, z)
            if yh is None:
                yh = _nose_y_surface(ax, z)
            return (x, yh + dy_off, z)

        cx, cz = 0.212, 0.502
        c_pt = nose_pt(cx, cz, dy_off=-0.012)
        k_verts = [c_pt]
        k_faces = []
        for ax, z in ring_2d[:-1]:
            k_verts.append(nose_pt(ax, z, dy_off=-0.011))
        m = len(ring_2d) - 1
        for i in range(m):
            a = 1 + i
            b = 1 + (i + 1) % m
            k_faces.append((0, a, b) if side == 1 else (0, b, a))
        make_mesh_obj(f'Kidney closed grille {tag}', k_verts, k_faces, mat_intake, smooth=False, parent=None)

        spine = [nose_pt(ax, z, dy_off=-0.014) for ax, z in ring_2d]
        _make_box_strip(f'Kidney electric trim {tag}', spine, 0.011, 0.007, mat_blue, make_mesh_obj, normal_axis='y')

        # 3. Slim Laser Headlights flanking kidneys
        hl_u = 10 if lod_name == 'near' else 6
        hl_v = 5
        hl_grid = []
        for u in np.linspace(0.0, 1.0, hl_u):
            ax = 0.405 + u * 0.405
            z_bot = 0.485 + 0.055 * (u ** 1.1)
            z_top = 0.558 + 0.052 * (u ** 0.9) - 0.018 * (u ** 3.0)
            row = []
            for v in np.linspace(0.0, 1.0, hl_v):
                z = z_bot + v * (z_top - z_bot)
                row.append(nose_pt(ax, z, dy_off=-0.006))
            hl_grid.append(row)
        _make_grid_mesh(f'Headlamp dark housing {tag}', hl_grid, mat_intake, make_mesh_obj, flip=(side == -1))

        led_pts = [
            nose_pt(0.425, 0.542, -0.011),
            nose_pt(0.425, 0.502, -0.011),
            nose_pt(0.540, 0.514, -0.011),
            nose_pt(0.670, 0.538, -0.011),
            nose_pt(0.785, 0.562, -0.011),
        ]
        _make_box_strip(f'Headlamp U LED {tag}', led_pts, 0.008, 0.006, mat_led, make_mesh_obj, normal_axis='y')

        brow_pts = [
            nose_pt(0.430, 0.550, -0.010),
            nose_pt(0.570, 0.565, -0.010),
            nose_pt(0.720, 0.584, -0.010),
        ]
        _make_box_strip(f'Headlamp laser blue brow {tag}', brow_pts, 0.005, 0.004, mat_blue, make_mesh_obj, normal_axis='y')

        # 4. Sweeping Front Bumper Air Curtain
        ac_u = 10 if lod_name == 'near' else 6
        ac_v = 5
        ac_grid = []
        for u in np.linspace(0.0, 1.0, ac_u):
            ax = 0.37 + u * 0.40
            z_lo = 0.165 + 0.115 * (u ** 1.4)
            z_hi = 0.300 + 0.165 * (u ** 0.9)
            row = []
            for v in np.linspace(0.0, 1.0, ac_v):
                z = z_lo + v * (z_hi - z_lo)
                row.append(nose_pt(ax, z, dy_off=-0.006))
            ac_grid.append(row)
        _make_grid_mesh(f'Front bumper air curtain {tag}', ac_grid, mat_intake, make_mesh_obj, flip=(side == -1))

        lip_pts = [nose_pt(0.39 + t * 0.37, 0.170 + 0.095 * (t ** 1.4), -0.010) for t in np.linspace(0.0, 1.0, 7)]
        _make_box_strip(f'Air curtain blue lower lip {tag}', lip_pts, 0.009, 0.006, mat_blue, make_mesh_obj, normal_axis='y')

    # 5. Front lower central cooling section
    cc_grid = []
    for x in np.linspace(-0.36, 0.36, 9):
        row = []
        for z in np.linspace(0.160, 0.310, 4):
            yh = _raycast_front_y(nose_trees, x, z)
            if yh is None:
                yh = _nose_y_surface(abs(x), z)
            row.append((x, yh - 0.006, z))
        cc_grid.append(row)
    _make_grid_mesh('Front lower central cooling section', cc_grid, mat_intake, make_mesh_obj, flip=True)
    log['v4_front_details'] = 'rebuilt'


def v4_rebuild_floating_buttress(log, mats, make_mesh_obj, lod_name):
    """Rebuild the 2014 BMW i8 floating C-pillar buttress:
    starts flush at the cabin roof C-pillar (|x| 0.45..0.57, z=1.24), sweeps smoothly down
    over the rear fender shoulder with a dark aerodynamic air channel underneath, and
    tapers cleanly into the rear tail corner right above the U-shaped taillight."""
    _rm_objects(('Flying buttress', 'Roof layered rail'))
    mat_body = mats['Ionic silver white']
    mat_carbon = mats['Satin exposed carbon']

    n_st = 22 if lod_name == 'near' else (14 if lod_name == 'mid' else 10)
    n_w = 5

    ts = np.linspace(0.0, 1.0, n_st)
    for side in (-1, 1):
        tag = '-1' if side == 1 else '1'
        top_g, bot_g, out_g, inn_g = [], [], [], []
        rail_pts = []
        for t in ts:
            y = 0.50 + t * (2.215 - 0.50)
            # Monotonic fastback roofline descent from roof edge z=1.235 down to tail corner z=0.795
            z_top_in = 1.235 - 0.440 * (t ** 0.96)
            z_top_out = z_top_in - (0.018 + 0.024 * math.sin(math.pi * t))
            thick = 0.044 * (1.0 - 0.42 * math.sin(math.pi * t)) * (1.0 - 0.25 * t)
            # Root tucked seamlessly into H_CABIN roof [0.44, 0.57], widens over shoulder, tucks at tail [0.58, 0.78]
            ax_in = 0.445 + 0.145 * _smooth(t / 0.55) - 0.010 * _smooth((t - 0.78) / 0.22)
            ax_out = 0.575 + 0.265 * _smooth(t / 0.52) - 0.060 * _smooth((t - 0.72) / 0.28)

            top_row, bot_row, out_row, inn_row = [], [], [], []
            for s in np.linspace(0.0, 1.0, n_w):
                ax = ax_in + s * (ax_out - ax_in)
                crown = 0.008 * math.sin(math.pi * s) * (0.4 + 0.6 * math.sin(math.pi * t))
                zt = z_top_in + s * (z_top_out - z_top_in) + crown
                zb = zt - thick + 0.007 * math.sin(math.pi * s) * math.sin(math.pi * t)
                top_row.append((side * ax, y, zt))
                bot_row.append((side * ax, y, zb))
            for s in np.linspace(0.0, 1.0, 4):
                bulge = 0.004 * math.sin(math.pi * s)
                out_row.append((side * (ax_out + bulge), y, (z_top_out - thick) + s * thick))
                inn_row.append((side * ax_in, y, (z_top_in - thick) + s * thick))
            top_g.append(top_row)
            bot_g.append(bot_row)
            out_g.append(out_row)
            inn_g.append(inn_row)

            if t <= 0.65:
                rail_pts.append((side * (ax_in - 0.003), y, z_top_in + 0.002))

        _make_grid_mesh(f'Flying buttress top {tag}', top_g, mat_body, make_mesh_obj, flip=(side == 1))
        _make_grid_mesh(f'Flying buttress underside {tag}', bot_g, mat_carbon, make_mesh_obj, flip=(side == -1))
        _make_grid_mesh(f'Flying buttress outer {tag}', out_g, mat_body, make_mesh_obj, flip=(side == -1))
        _make_grid_mesh(f'Flying buttress inner {tag}', inn_g, mat_carbon, make_mesh_obj, flip=(side == 1))
        if len(rail_pts) >= 2:
            _make_box_strip(f'Roof layered rail {tag}', rail_pts, 0.007, 0.004, mat_carbon, make_mesh_obj, normal_axis='z')

    log['v4_buttress'] = f'rebuilt ({n_st} stations)'


def v4_rebuild_side_shutlines_and_blue_sill(log, mats, make_mesh_obj, lod_name):
    _rm_objects(('Butterfly door shutline', 'blue lower sill accent'))
    bpy.context.view_layer.update()

    side_trees = _build_bvh(('A_SIDE', 'BUTTERFLY DOOR', 'i8 black side air curtain'))
    mat_gap = mats['Painted panel gap']
    mat_blue = mats['Electric blue accent']

    def side_pt(side, y, z, off=0.0025):
        xh = _raycast_side_x(side_trees, side, y, z)
        if xh is None:
            xh = 0.89
        return (side * (xh + off), y, z)

    for side in (-1, 1):
        tag = '-1' if side == 1 else '1'
        seam_yz = [
            (-0.82, 0.80), (-0.80, 0.67), (-0.79, 0.54), (-0.78, 0.41), (-0.77, 0.29),
            (-0.52, 0.29), (-0.22, 0.30), (0.08, 0.31), (0.36, 0.33), (0.52, 0.35),
            (0.56, 0.47), (0.60, 0.59), (0.64, 0.70), (0.68, 0.80),
        ]
        pts = [side_pt(side, y, z, off=0.0028) for y, z in seam_yz]
        _make_box_strip(f'Butterfly door shutline {tag}', pts, 0.0045, 0.0030, mat_gap, make_mesh_obj, normal_axis='x')

        n_sill = 18 if lod_name == 'near' else 11
        sill_pts = []
        for t in np.linspace(0.0, 1.0, n_sill):
            y = -0.84 + t * (0.94 + 0.84)
            z = 0.165 + 0.035 * (t ** 2.0) + 0.165 * (_smooth((t - 0.82) / 0.18) ** 1.4)
            sill_pts.append(side_pt(side, y, z, off=0.0045))
        _make_box_strip(f'blue lower sill accent {tag}', sill_pts, 0.015, 0.0055, mat_blue, make_mesh_obj, normal_axis='x')

    log['v4_side_shutlines_and_sill'] = 'rebuilt'


def v4_rebuild_rear_details(log, mats, make_mesh_obj, lod_name):
    _rm_objects((
        'Tail black glass housing',
        'Tail signature red blade',
        'Rear bumper lower dark insert',
        'Rear diffuser fin',
        'Rear dark license plate recess',
        'Rear lower blue accent',
    ))
    bpy.context.view_layer.update()

    rear_trees = _build_bvh(('A_BODY', 'A_SIDE', 'REAR fascia continuous', 'REAR bonnet-to-fascia lip'))
    mat_carbon = mats['Satin exposed carbon']
    mat_intake = mats['Recessed intake']
    mat_red = mats['Brake & rear light']
    mat_blue = mats['Electric blue accent']

    def rear_pt(x, z, dy_off=0.006):
        yh = _raycast_rear_y(rear_trees, x, z)
        if yh is None:
            yh = _tail_y_surface(abs(x), z)
        return (x, yh + dy_off, z)

    for side in (-1, 1):
        tag = '-1' if side == 1 else '1'
        tu = 10 if lod_name == 'near' else 6
        tv = 5
        t_grid = []
        for u in np.linspace(0.0, 1.0, tu):
            ax = 0.36 + u * 0.45
            z_lo = 0.635 + 0.020 * (u ** 1.2)
            z_hi = 0.770 + 0.028 * (u ** 0.8)
            row = []
            for v in np.linspace(0.0, 1.0, tv):
                z = z_lo + v * (z_hi - z_lo)
                row.append(rear_pt(side * ax, z, dy_off=0.006))
            t_grid.append(row)
        _make_grid_mesh(f'Tail black glass housing {tag}', t_grid, mat_carbon, make_mesh_obj, flip=(side == 1))

        u_pts = [
            rear_pt(side * 0.39, 0.758, 0.012),
            rear_pt(side * 0.54, 0.768, 0.012),
            rear_pt(side * 0.70, 0.776, 0.012),
            rear_pt(side * 0.790, 0.760, 0.012),
            rear_pt(side * 0.798, 0.712, 0.012),
            rear_pt(side * 0.760, 0.672, 0.012),
            rear_pt(side * 0.60, 0.660, 0.012),
            rear_pt(side * 0.41, 0.652, 0.012),
        ]
        _make_box_strip(f'Tail signature red blade {tag}', u_pts, 0.011, 0.007, mat_red, make_mesh_obj, normal_axis='y')

        rb_pts = [
            rear_pt(side * 0.49, 0.215, 0.010),
            rear_pt(side * 0.64, 0.225, 0.010),
            rear_pt(side * 0.75, 0.260, 0.010),
            rear_pt(side * 0.77, 0.355, 0.010),
            rear_pt(side * 0.74, 0.445, 0.010),
        ]
        _make_box_strip(f'Rear lower blue accent {tag}', rb_pts, 0.010, 0.006, mat_blue, make_mesh_obj, normal_axis='y')

    du = 14 if lod_name == 'near' else 9
    dv = 5
    d_grid = []
    for x in np.linspace(-0.74, 0.74, du):
        row = []
        z_top = 0.385 - 0.025 * _smooth((abs(x) - 0.45) / 0.30)
        for v in np.linspace(0.0, 1.0, dv):
            z = 0.155 + v * (z_top - 0.155)
            row.append(rear_pt(x, z, dy_off=0.005))
        d_grid.append(row)
    _make_grid_mesh('Rear bumper lower dark insert -1', d_grid, mat_intake, make_mesh_obj, flip=False)

    for idx, fx in enumerate((-0.44, -0.17, 0.17, 0.44)):
        fin_pts = [rear_pt(fx, z, dy_off=0.018) for z in np.linspace(0.165, 0.355, 5)]
        _make_box_strip(f'Rear diffuser fin {idx}', fin_pts, 0.007, 0.014, mat_carbon, make_mesh_obj, normal_axis='y')

    lp_grid = []
    for x in np.linspace(-0.30, 0.30, 7):
        row = []
        for z in np.linspace(0.425, 0.565, 4):
            row.append(rear_pt(x, z, dy_off=0.005))
        lp_grid.append(row)
    _make_grid_mesh('Rear dark license plate recess', lp_grid, mat_intake, make_mesh_obj, flip=False)

    log['v4_rear_details'] = 'rebuilt'
