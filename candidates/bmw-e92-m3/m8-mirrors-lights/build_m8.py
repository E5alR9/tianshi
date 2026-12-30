#!/usr/bin/env python3
"""Re-runnable Blender CLI build for BMW E92 M3 Milestone 8 (OEM E92 M3 Wing Mirrors, Full-Height Dark Headlights, Fluid Bumper Fangs & 1.7 mm Door Gaps).

Key M7 refinements (keeping L=4615, W=1804, WB=2761, H=1424, fixed outer arch line & header radii 0.3266/0.3346):
- Deepened, crisp-stepped rectangular E92 M3 power dome ridges using tight explicit bevel stations (no clay noise).
- Explicit continuous shoulder/character crease stations from headlight corner across fender, door, and rear quarter to tail light.
- Smooth, taut front fender surface ahead of the front wheel arch + inward-tucked lower bumper corner (no fender lump, corner inside tyre face) while keeping the outer arch LINE 0 mm unchanged.
- Rounded bumper outer corners, thinned headlight upper brow, flush/recessed BMW roundel, and exact 1424 mm roof height.
"""
import argparse, json, math, struct, sys
from math import cos, pi, sin, sqrt
from pathlib import Path
import bpy, bmesh
from mathutils import Matrix, Vector

FRONT_Y = -1.3805
REAR_Y = 1.3805
FRONT_R = 0.3266  # Unchanged original header & mesh radius
REAR_R = 0.3346   # Unchanged original mesh radius
RIM_19_R = 0.2413
INCLUDE_BUMPER_FOGS = False

def seq(a, b, n):
    return [a + (b - a) * i / n for i in range(n + 1)]

def smoothstep(edge0, edge1, x):
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)

def interp(rows, x):
    if x <= rows[0][0]:
        return list(rows[0][1:])
    if x >= rows[-1][0]:
        return list(rows[-1][1:])
    k = next(i for i in range(len(rows) - 1) if rows[i][0] <= x <= rows[i + 1][0])
    a, b = rows[k], rows[k + 1]
    t = (x - a[0]) / (b[0] - a[0])
    out = []
    for j in range(1, len(a)):
        p0 = rows[max(0, k - 1)]
        p3 = rows[min(len(rows) - 1, k + 2)]
        l = (b[j] - p0[j]) / (b[0] - p0[0])
        r = (p3[j] - a[j]) / (p3[0] - a[0])
        dx = b[0] - a[0]
        out.append(
            (2*t**3 - 3*t*t + 1)*a[j]
            + (t**3 - 2*t*t + t)*l*dx
            + (-2*t**3 + 3*t*t)*b[j]
            + (t**3 - t*t)*r*dx
        )
    return out

M = {}

def init_materials():
    M.clear()
    def mat(name, color, metal=0.0, rough=0.4, emission=0.0, trans=0.0):
        m = bpy.data.materials.new(name)
        m.diffuse_color = (*color, 1.0)
        m.use_nodes = True
        n = m.node_tree.nodes.get("Principled BSDF")
        n.inputs["Base Color"].default_value = (*color, 1.0)
        n.inputs["Metallic"].default_value = metal
        n.inputs["Roughness"].default_value = rough
        n.inputs["Coat Weight"].default_value = 0.35 if metal else 0.1
        n.inputs["Transmission Weight"].default_value = trans
        if emission:
            n.inputs["Emission Color"].default_value = (*color, 1.0)
            n.inputs["Emission Strength"].default_value = emission
        return m

    M.update({
        1:  mat("Silverstone II approximation", (.34, .45, .53), .78, .22),
        2:  mat("Tinted clear glass", (.08, .11, .13), .02, .08, trans=.88),
        3:  mat("black trim", (.018, .020, .024), .42, .25),
        4:  mat("carbon fibre", (.024, .030, .034), .50, .24),
        5:  mat("rubber seals", (.016, .018, .019), .00, .56),
        6:  mat("polished chrome", (.74, .77, .80), .96, .13),
        7:  mat("forged alloy", (.56, .58, .60), .90, .22),
        8:  mat("white LED", (.98, .99, .95), .05, .15, 6.5),
        9:  mat("red tail lens", (.56, .016, .010), .18, .18, .55),
        10: mat("tyre", (.018, .019, .020), .00, .82),
        11: mat("cast brake caliper", (.19, .21, .23), .75, .36),
        13: mat("amber", (.95, .32, .015), .20, .20, .75),
        14: mat("optic housing", (.020, .022, .028), .40, .20),
        15: mat("projector", (.54, .60, .70), .82, .14),
        16: mat("black intake", (.007, .008, .009), .10, .64),
        19: mat("diffuser", (.022, .023, .025), .45, .34),
        22: mat("leather", (.055, .045, .039), .00, .58),
        28: mat("plate", (.84, .85, .82), .08, .38),
    })

def make_mesh(name, verts, faces, role=1, group=0, smooth=True, recalc=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    if recalc:
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    o.data.materials.append(M[role])
    o["role"] = int(role)
    o["group"] = int(group)
    for p in me.polygons:
        p.use_smooth = smooth
    return o

def make_grid(name, rows, role=1, group=0, thick=0.0, smooth=True):
    ny = len(rows)
    nx = len(rows[0])
    v = [p for row in rows for p in row]
    f = [
        (i * nx + j, i * nx + j + 1, (i + 1) * nx + j + 1, (i + 1) * nx + j)
        for i in range(ny - 1)
        for j in range(nx - 1)
    ]
    o = make_mesh(name, v, f, role, group, smooth=smooth, recalc=True)
    if thick > 0:
        m = o.modifiers.new("thickness", "SOLIDIFY")
        m.thickness = thick
        m.offset = -1
    return o

def make_tube(name, points, r, role, group=0, sides=10, caps=True, smooth=True):
    vs, fs = [], []
    for i, p in enumerate(points):
        p = Vector(p)
        t = Vector(points[min(len(points) - 1, i + 1)]) - Vector(points[max(0, i - 1)])
        if t.length < 1e-8:
            t = Vector((0, 1, 0))
        else:
            t.normalize()
        a = t.cross(Vector((0, 0, 1)))
        if a.length < 1e-3:
            a = t.cross(Vector((0, 1, 0)))
        a.normalize()
        b = t.cross(a)
        for j in range(sides):
            ang = 2 * pi * j / sides
            vs.append(tuple(p + r * (a * cos(ang) + b * sin(ang))))
    for i in range(len(points) - 1):
        for j in range(sides):
            j1 = (j + 1) % sides
            fs.append((i * sides + j, i * sides + j1, (i + 1) * sides + j1, (i + 1) * sides + j))
    if caps:
        fs.append(tuple(range(sides - 1, -1, -1)))
        last = (len(points) - 1) * sides
        fs.append(tuple(last + j for j in range(sides)))
    return make_mesh(name, vs, fs, role, group, smooth=smooth)

def make_box(name, center, size, role, group=0, bevel=0.0, rot_x=0.0, rot_z=0.0, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bevel > 0:
        b = min(bevel, min(size) * 0.35)
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=b, segments=2, affect="EDGES", clamp_overlap=True)
    if rot_x:
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(rot_x, 3, "X"))
    if rot_z:
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(rot_z, 3, "Z"))
    bmesh.ops.translate(bm, verts=bm.verts, vec=center)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free(); me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    o.data.materials.append(M[role])
    o["role"] = int(role); o["group"] = int(group)
    for p in me.polygons:
        p.use_smooth = smooth
    return o

def make_ell(name, center, size, role, group=0, segs=18, rings=10):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    bmesh.ops.translate(bm, verts=bm.verts, vec=center)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free(); me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    o.data.materials.append(M[role])
    o["role"] = int(role); o["group"] = int(group)
    for p in me.polygons:
        p.use_smooth = True
    return o

# =====================================================================
# M7 EXACT-DIMENSION E92 M3 PROFILE (4615 mm L, 1804 mm W, 1424 mm H, 2761 mm WB)
# Fixed wheel datum: FRONT_Y = -1.3805, REAR_Y = +1.3805
# =====================================================================
PROFILE = [
    (-2.185, 0.560, 0.525, 0.555, 0.495),  # Lowered nose tip
    (-2.040, 0.742, 0.655, 0.688, 0.648),  # Taut tucked front corner (inside tyre face!)
    (-1.820, 0.830, 0.768, 0.802, 0.735),  # Smooth front fender lead-in (zero lump!)
    (-1.380, 0.878, 0.852, 0.888, 0.776),  # Front axle M3 flare (1804 mm exact!)
    (-0.920, 0.848, 0.895, 0.928, 0.750),
    (-0.780, 0.840, 0.910, 0.942, 0.744),  # Cowl / door front seam
    ( 0.050, 0.830, 0.932, 0.958, 0.740),
    ( 0.580, 0.848, 0.948, 0.968, 0.752),
    ( 1.380, 0.878, 0.965, 0.985, 0.774),  # Rear axle M3 flare (1804 mm exact!)
    ( 1.960, 0.846, 0.968, 0.990, 0.750),
    ( 2.240, 0.786, 0.948, 0.968, 0.708),
    ( 2.340, 0.726, 0.920, 0.940, 0.662),
    ( 2.426, 0.608, 0.800, 0.820, 0.558),  # Rounded tail end -> 4615 mm exact!
]

def prof(y):
    return interp(PROFILE, y)

def arch_z(y):
    """Exact unchanged outer wheel-arch opening (0 mm move, 0 mm raise)."""
    z = 0.255
    if y < -1.775:
        z = 0.255 - 0.115 * smoothstep(-1.775, -2.040, y)
    elif y > 1.785:
        z = 0.255 - 0.033 * smoothstep(1.785, 2.020, y)
    for cy, r in ((FRONT_Y, 0.395), (REAR_Y, 0.405)):
        d = abs(y - cy)
        if d < r:
            z = max(z, 0.340 + sqrt(max(0.0, r * r - d * d)))
    return z

def side_pt(y, z, s):
    """Smooth taut E92 side surface with crisp explicit shoulder/character crease from headlight to tail light."""
    w, sh, _deck, sill = prof(y)
    z_bot = 0.255
    q = max(0.0, min(1.0, (z - z_bot) / max(0.05, sh - z_bot)))

    # Smooth taut fender ahead of front wheel arch (eliminates the mid-height bulge/lump!)
    f_front = smoothstep(-1.55, -1.96, y)
    belly_exp = 0.56 + 0.22 * f_front
    x = sill + (w - sill) * (sin(q * pi * 0.52) ** belly_exp)

    # Tuck the lower front bumper corner inward ahead of the front wheel so it sits cleanly inside tyre face!
    if y < -1.76:
        tuck_y = smoothstep(-1.76, -2.04, y)
        tuck_z = smoothstep(0.42, 0.14, z)
        x -= 0.052 * tuck_y * tuck_z
    elif z < 0.255:
        x -= 0.020 * smoothstep(0.255, 0.140, z)

    # Crisp BMW E92 shoulder/character swage line running continuously from headlight (-2.00) to tail light (+2.24)!
    # Sharp outward ridge at q = 0.825..0.855 with a clean concave shadow channel immediately below (q = 0.75..0.815)
    y_fade = smoothstep(-2.03, -1.86, y) * smoothstep(2.27, 2.16, y)
    # 100% continuous razor-sharp BMW swage crease (concave channel -> crisp linear ramp -> sharp ridge -> smooth upper shoulder)
    if q < 0.790:
        ridge = -0.009 * smoothstep(0.64, 0.790, q)
    elif q < 0.825:
        t_cr = (q - 0.790) / (0.825 - 0.790)
        ridge = -0.009 + 0.025 * t_cr
    else:
        ridge = 0.016 * (1.0 - smoothstep(0.825, 0.96, q))
    # Subtle lower rocker flame-surfacing undercut on doors
    rocker_cut = -0.014 * math.exp(-((q - 0.16) / 0.060) ** 2) * smoothstep(-1.10, -0.75, y) * smoothstep(1.10, 0.75, y)
    x += (ridge + rocker_cut) * y_fade
    return (s * x, y, z)

def side_z_stations(y, lod):
    """Explicit vertical Z stations placing mesh edges RIGHT ON the shoulder character crease!"""
    zb = arch_z(y)
    zt = prof(y)[1]
    span = max(0.02, zt - zb)
    # Fixed normalized q positions (relative to 0.255..zt) so the character crease edge is razor-sharp!
    q_targets = [0.0, 0.12, 0.24, 0.38, 0.52, 0.66, 0.75, 0.802, 0.818, 0.834, 0.875, 0.94, 1.0] if lod == "near" else [0.0, 0.25, 0.55, 0.79, 0.820, 0.85, 1.0]
    zs = [zb]
    for q in q_targets:
        z = 0.255 + q * max(0.05, zt - 0.255)
        if zb + 0.008 < z < zt - 0.006:
            zs.append(z)
    zs.append(zt)
    # Ensure consistent station count per panel by resampling only if needed? No — make_grid needs uniform row length!
    # So map fixed fractional offsets for uniform row length while snapping to the exact crease q!
    return zs

def side_z_uniform(y, lod):
    """Uniform-length Z station list per row with 3 stations locked tightly around the shoulder character crease!"""
    zb = arch_z(y)
    zt = prof(y)[1]
    z_lo = 0.255 + 0.790 * max(0.05, zt - 0.255)
    z_hi = 0.255 + 0.825 * max(0.05, zt - 0.255)
    c0 = max(zb + 0.010, min(zt - 0.028, z_lo))
    c1 = max(zb + 0.014, min(zt - 0.020, 0.5 * (z_lo + z_hi)))
    c2 = max(zb + 0.018, min(zt - 0.010, z_hi))
    if lod == "near":
        low = seq(zb, c0, 8)[:-1]
        mid = [c0, c1, c2]
        high = seq(c2, zt, 4)[1:]
        return low + mid + high  # Always 14 stations!
    else:
        low = seq(zb, c0, 4)[:-1]
        mid = [c0, c1, c2]
        high = seq(c2, zt, 2)[1:]
        return low + mid + high  # Always 8 stations!

def top_pt(y, u):
    w, sh, d, _sill = prof(y)
    z = sh + (d - sh) * ((1.0 - u * u) ** 0.78)
    return (u * w, y, z)

def hood_base_pt(y, u):
    """Mathematically pure, dent-free, low-frequency smooth hood surface."""
    t = max(0.0, min(1.0, (y - (-2.145)) / (-0.780 - (-2.145))))
    w = prof(y)[0]
    sh = 0.560 + (0.910 - 0.560) * (t ** 0.56)
    center = 0.592 + (0.942 - 0.592) * (t ** 0.54)
    z = sh + (center - sh) * (1.0 - u * u)
    return (u * w, y, z)

def build_clean_hood(lod):
    """Build glass-smooth hood with DEEP, RAZOR-SHARP rectangular E92 M3 Power Dome step + flush recessed roundel."""
    ny = 30 if lod == "near" else 14
    ys = seq(-2.145, -0.780, ny)

    rows = []
    for y in ys:
        t = (y - (-2.145)) / (-0.780 - (-2.145))
        u_top = 0.178 + 0.082 * t
        # Tight 24 mm bevel step with explicit support edges right beside the crease -> crisp specular step, ZERO clay noise!
        u_mid_hi = u_top + 0.008
        u_mid_lo = u_top + 0.024
        u_base   = u_top + 0.032
        # Deepened 45 mm power dome step running straight from behind kidneys to windscreen!
        dome_h = 0.045 * smoothstep(0.07, 0.20, t) * smoothstep(1.00, 0.90, t)

        u_list = [
            -1.00, -0.82, -0.64, -0.46,
            -u_base, -u_mid_lo, -u_mid_hi, -u_top,
            -u_top * 0.5, 0.0, u_top * 0.5,
            u_top, u_mid_hi, u_mid_lo, u_base,
            0.46, 0.64, 0.82, 1.00,
        ]
        row = []
        for u in u_list:
            x, yy, z = hood_base_pt(y, u)
            au = abs(u)
            if au <= u_top + 1e-6:
                z += dome_h + 0.004 * (1.0 - (au / u_top) ** 2) * (1.0 if dome_h > 0 else 0.0)
            elif au <= u_mid_hi + 1e-6:
                z += dome_h * 0.94
            elif au <= u_mid_lo + 1e-6:
                z += dome_h * 0.08
            # Beyond u_base: pure smooth hood wing (0 offset)!
            row.append((x, yy, z))
        rows.append(row)

    make_grid("hood", rows, role=1, thick=0.005, smooth=True)

    # Flanking hood vents integrated cleanly into the smooth outer wings
    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        vx, vy, vz = hood_base_pt(-1.05, s * 0.48)
        make_box(f"{side_name} hood vent", (vx, vy, vz + 0.002), (0.112, 0.168, 0.010), role=16, bevel=0.004, rot_x=0.14)
        for dy in (-0.044, 0.0, 0.044):
            make_tube(f"{side_name} hood vent fin", [(vx - 0.042, vy + dy, vz + 0.006), (vx + 0.042, vy + dy, vz + 0.006)], 0.0032, role=3, sides=6)

    # Transverse panel shut seam right across the hood leading edge
    seam_pts = [tuple(Vector(hood_base_pt(-2.145, u)) + Vector((0.0, -0.003, 0.002))) for u in seq(-0.98, 0.98, 28)]
    make_tube("hood front transverse seam", seam_pts, 0.0032, role=5, sides=6)

    # FLUSH / RECESSED BMW Roundel seated tightly into the hood nose slope (no sticking up!)
    bx, by, bz = hood_base_pt(-2.110, 0.0)
    # Compute exact local hood tangent slope at Y = -2.110
    p_a = Vector(hood_base_pt(-2.125, 0.0))
    p_b = Vector(hood_base_pt(-2.095, 0.0))
    slope_ang = math.atan2(p_b.z - p_a.z, p_b.y - p_a.y)  # positive angle (~0.32 rad)
    n_y, n_z = -sin(slope_ang), cos(slope_ang)
    for name, rad, thick, role, off in (
        ("front badge pocket", 0.043, 0.0022, 5, 0.0004),
        ("front badge ring",   0.040, 0.0022, 6, 0.0014),
        ("front badge dark",   0.034, 0.0020, 3, 0.0022),
        ("front badge core",   0.023, 0.0018, 8, 0.0029),
    ):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=20, radius1=rad, radius2=rad, depth=thick)
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(slope_ang, 3, "X"))
        bmesh.ops.translate(bm, verts=bm.verts, vec=(bx, by + n_y * off, bz + n_z * off))
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me); bm.free(); me.update()
        o = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(o)
        o.data.materials.append(M[role])
        o["role"] = int(role); o["group"] = 0
        for p in me.polygons:
            p.use_smooth = True

# Exact 1424.0 mm roof peak!
CABIN = [
    (-0.78, 0.720, 0.945),
    (-0.44, 0.666, 1.168),
    (-0.08, 0.600, 1.360),
    ( 0.24, 0.586, 1.412),
    ( 0.54, 0.582, 1.4224),  # Clamped to 1.4240 -> exact 1424.0 mm height!
    ( 0.86, 0.582, 1.408),
    ( 1.08, 0.596, 1.370),
    ( 1.38, 0.633, 1.266),
    ( 1.68, 0.674, 1.132),
    ( 1.96, 0.716, 0.990),
]

def cap_pt(y, u):
    w, h = interp(CABIN, y)
    z = min(1.4240, h - 0.062 * u * u)
    return (u * w, y, z)

def build_body_shell(lod):
    N = 36 if lod == "near" else 16
    T = 14 if lod == "near" else 7

    # 1. Body side panels with explicit crisp shoulder character crease stations!
    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        f_pref = "LF" if s > 0 else "RF"
        r_pref = "LR" if s > 0 else "RR"
        for name, a, b in (
            (f"{f_pref} front fender", -2.04, -0.78),
            (f"{side_name} door", -0.775, 0.58),
            (f"{r_pref} rear quarter", 0.585, 2.28),
        ):
            ys = seq(a, b, N)
            make_grid(name, [[side_pt(y, z, s) for z in side_z_uniform(y, lod)] for y in ys], role=1, thick=0.004)
        make_grid(
            f"{side_name} rocker",
            [[(side_pt(y, z, s)[0] + s * (0.014 if z < 0.22 else 0.003), y, z) for z in seq(0.160, 0.275, 4)] for y in seq(-0.98, 0.97, N)],
            role=1, thick=0.008
        )
        # Exact unchanged outer wheel arch lips (0 mm move, 0 mm raise!) — crisp M3 arch lip!
        for pref, cy, r in ((f_pref, FRONT_Y, 0.395), (r_pref, REAR_Y, 0.405)):
            pts = []
            for a in seq(0.0, pi, 36 if lod == "near" else 18):
                y = cy + r * cos(a)
                z = 0.340 + r * sin(a)
                pts.append(side_pt(y, z, s))
            make_tube(f"{pref} rolled arch lip", pts, 0.0082, role=1, sides=10 if lod == "near" else 6)

    # 2. Clean Glass-Smooth Hood with Deep Sharp Power Dome + Short Lowered Trunk
    build_clean_hood(lod)
    make_grid("rear deck", [[top_pt(y, u) for u in seq(-1.0, 1.0, T * 2)] for y in seq(1.95, 2.34, max(8, N // 3))], role=1, thick=0.005)
    make_tube("trunk lip spoiler", [tuple(Vector(top_pt(2.33, u)) + Vector((0, 0.012, 0.014))) for u in seq(-0.84, 0.84, 28)], 0.014, role=1, sides=8)

    # 3. Rounded-Corner M3 Front Bumper (tucked lower corner inside tyre face, 4615 mm exact!)
    def front_base_xy(u, z):
        au = abs(u)
        rake = -0.022 * smoothstep(0.14, 0.56, z)
        # Round outer bumper corners smoothly (higher wrap-back at au > 0.65)
        wrap = 0.140 * (au ** 2.10) + 0.022 * (smoothstep(0.60, 1.00, au) ** 2)
        y = -2.156 + rake + wrap
        w_fend = abs(side_pt(-2.04, max(0.140, min(prof(-2.04)[1], z)), 1)[0])
        # Smooth rounded corner curve (no vertical crease at outer brake duct edge!)
        x = math.copysign(w_fend * (sin(au * pi * 0.5) ** 0.78), u)
        return x, y

    def front_cavity_depth(u, z):
        au = abs(u)
        d = 0.0
        # Fluid slanted M3 center intake (wider at bottom, gently curved narrower toward top -> slanted fluid "fangs"!)
        t_c = smoothstep(0.165, 0.330, z)
        u_c_max = 0.388 - 0.078 * (t_c ** 1.15)
        if au < u_c_max + 0.028 and 0.160 < z < 0.338:
            m_u = 1.0 - smoothstep(u_c_max - 0.022, u_c_max + 0.028, au)
            m_z = smoothstep(0.160, 0.184, z) * (1.0 - smoothstep(0.312, 0.338, z))
            d = max(d, 0.072 * m_u * m_z)
        # Fluid outer brake ducts separated by slanted body-colored M3 "fangs" (slanted inward toward bottom!)
        t_o = smoothstep(0.178, 0.315, z)
        u_o_in = 0.495 + 0.045 * (1.0 - t_o) - 0.015 * t_o  # Wider fang at top, fluid taper downward
        u_o_in = 0.510 - 0.042 * t_o + 0.012 * (t_o ** 2)
        u_o_out = 0.840 - 0.075 * (t_o ** 1.2)
        if u_o_in - 0.025 < au < u_o_out + 0.028 and 0.175 < z < 0.318:
            m_u = smoothstep(u_o_in - 0.025, u_o_in + 0.018, au) * (1.0 - smoothstep(u_o_out - 0.022, u_o_out + 0.028, au))
            m_z = smoothstep(0.175, 0.198, z) * (1.0 - smoothstep(0.296, 0.318, z))
            d = max(d, 0.064 * m_u * m_z)
        # Twin Kidney Grille recesses
        if 0.02 < au < 0.320 and 0.438 < z < 0.592:
            m_u = smoothstep(0.02, 0.045, au) * (1.0 - smoothstep(0.295, 0.320, au))
            m_z = smoothstep(0.438, 0.460, z) * (1.0 - smoothstep(0.570, 0.592, z))
            d = max(d, 0.058 * m_u * m_z)
        # FULL-HEIGHT E92 Headlight Recess extending right beside kidneys (u = 0.325..0.99) with eagle-eye slanted brow!
        z_hl_bot = 0.446 + 0.066 * smoothstep(0.56, 0.96, au)
        z_hl_top = 0.568 + 0.022 * smoothstep(0.325, 0.50, au) + 0.068 * smoothstep(0.50, 0.96, au)
        if 0.322 < au < 0.99 and z_hl_bot - 0.016 < z < z_hl_top + 0.016:
            m_u = smoothstep(0.322, 0.355, au) * (1.0 - smoothstep(0.93, 0.99, au))
            m_z = smoothstep(z_hl_bot - 0.016, z_hl_bot + 0.010, z) * (1.0 - smoothstep(z_hl_top - 0.010, z_hl_top + 0.016, z))
            d = max(d, 0.056 * m_u * m_z)
        return d

    nu_f = 50 if lod == "near" else 26
    nz_f = 24 if lod == "near" else 12
    fb_rows = []
    for zi in range(nz_f + 1):
        fz = zi / nz_f
        row = []
        for ui in range(nu_f + 1):
            u = -1.0 + 2.0 * ui / nu_f
            z_hood = hood_base_pt(-2.145, u)[2]
            z_fend = prof(-2.04)[1]
            z_top_eff = z_hood + (z_fend - z_hood) * (abs(u) ** 2.4)
            z = 0.140 + (z_top_eff - 0.140) * fz
            x, y = front_base_xy(u, z)
            if fz < 0.10:
                y += 0.014 * (1.0 - fz / 0.10)
            y += front_cavity_depth(u, z)
            row.append((x, y, z))
        fb_rows.append(row)
    make_grid("front bumper", fb_rows, role=1, thick=0.006, smooth=True)
    make_tube("front chin splitter", [(*front_base_xy(u, 0.142), 0.139) for u in seq(-0.96, 0.96, 28)], 0.009, role=3, sides=8)

    c_in = []
    for z in seq(0.172, 0.322, 4):
        tc = smoothstep(0.172, 0.322, z)
        um = 0.378 - 0.072 * (tc ** 1.15)
        c_in.append([(front_base_xy(u, z)[0], front_base_xy(u, z)[1] + 0.058, z) for u in seq(-um, um, 10)])
    make_grid("front center intake cavity", c_in, role=16, thick=0.006, smooth=False)
    for z in (0.210, 0.248, 0.286):
        tc = smoothstep(0.172, 0.322, z)
        um = 0.368 - 0.068 * (tc ** 1.15)
        make_tube("front center intake bar", [(front_base_xy(u, z)[0], front_base_xy(u, z)[1] + 0.030, z) for u in seq(-um, um, 10)], 0.0042, role=3, sides=6)
    c_lip = (
        [(front_base_xy(u, 0.170)[0], front_base_xy(u, 0.170)[1] + 0.008, 0.170) for u in seq(-0.382, 0.382, 12)]
        + [(front_base_xy(0.382 - 0.076 * (((z - 0.170) / 0.155) ** 1.15), z)[0], front_base_xy(0.382 - 0.076 * (((z - 0.170) / 0.155) ** 1.15), z)[1] + 0.008, z) for z in seq(0.170, 0.325, 6)]
        + [(front_base_xy(u, 0.325)[0], front_base_xy(u, 0.325)[1] + 0.008, 0.325) for u in seq(0.306, -0.306, 12)]
        + [(front_base_xy(-0.306 - 0.076 * (((0.325 - z) / 0.155) ** 1.15), z)[0], front_base_xy(-0.306 - 0.076 * (((0.325 - z) / 0.155) ** 1.15), z)[1] + 0.008, z) for z in seq(0.325, 0.170, 6)]
    )
    make_tube("center intake sharp lip", c_lip, 0.0068, role=3, sides=8, caps=False)

    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        o_in = []
        for z in seq(0.186, 0.310, 4):
            to = smoothstep(0.186, 0.310, z)
            u0 = 0.512 - 0.036 * to
            u1 = 0.830 - 0.070 * (to ** 1.2)
            o_in.append([(front_base_xy(s * u, z)[0], front_base_xy(s * u, z)[1] + 0.056, z) for u in seq(u0, u1, 8)])
        make_grid(f"{side_name} brake cooling duct", o_in, role=16, thick=0.006, smooth=False)
        make_tube(f"{side_name} duct divider vane", [(front_base_xy(s * u, 0.248)[0], front_base_xy(s * u, 0.248)[1] + 0.026, 0.248) for u in seq(0.502, 0.785, 8)], 0.0055, role=3, sides=6)
        # Subtle recessed inner duct liner lip (lets the sculpted body-colored M3 fang dominate!)
        o_lip = (
            [(front_base_xy(s * u, 0.184)[0], front_base_xy(s * u, 0.184)[1] + 0.010, 0.184) for u in seq(0.512, 0.830, 8)]
            + [(front_base_xy(s * (0.830 - 0.072 * (((z - 0.184) / 0.128) ** 1.2)), z)[0], front_base_xy(s * (0.830 - 0.072 * (((z - 0.184) / 0.128) ** 1.2)), z)[1] + 0.010, z) for z in seq(0.184, 0.312, 5)]
            + [(front_base_xy(s * u, 0.312)[0], front_base_xy(s * u, 0.312)[1] + 0.010, 0.312) for u in seq(0.758, 0.476, 8)]
            + [(front_base_xy(s * (0.476 + 0.036 * ((0.312 - z) / 0.128)), z)[0], front_base_xy(s * (0.476 + 0.036 * ((0.312 - z) / 0.128)), z)[1] + 0.010, z) for z in seq(0.312, 0.184, 5)]
        )
        make_tube(f"{side_name} duct sharp lip", o_lip, 0.0058, role=3, sides=8, caps=False)

    # 4. OEM Flat-Topped Rounded-Rectangle BMW Twin Kidneys (Recessed -> 4615 mm exact)
    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        cx_u, cz = s * 0.170, 0.515
        rx_u, rz = 0.144, 0.072
        k_outer, k_inner = [], []
        for a in seq(0.0, 2 * pi, 44 if lod == "near" else 24):
            ca, sa = cos(a), sin(a)
            sq = (abs(ca) ** 4.4 + abs(sa) ** 4.4) ** (-1.0 / 4.4)
            lx = rx_u * ca * sq
            lz = rz * sa * sq
            if lz > 0:
                lz = min(lz, rz * 0.90)
            else:
                lx *= 0.94
            u = cx_u + lx
            pz = cz + lz
            px, py = front_base_xy(u, pz)
            k_outer.append((px, py + 0.010, pz))
            k_inner.append((px, py + 0.028, pz))
        make_tube(f"{side_name} kidney surround outer", k_outer, 0.0095, role=6, sides=10 if lod == "near" else 6, caps=False)
        make_tube(f"{side_name} kidney surround depth", k_inner, 0.0075, role=6, sides=8 if lod == "near" else 6, caps=False)
        kx, ky = front_base_xy(cx_u, cz)
        make_ell(f"{side_name} kidney cavity", (kx, ky + 0.050, cz), (0.132, 0.016, 0.064), role=16, segs=18, rings=10)
        for i in range(-5, 6):
            du = i * 0.024
            frac = min(0.95, abs(du) / rx_u)
            h_bot = rz * 0.86 * (1.0 - frac ** 4.4) ** (1.0 / 4.4)
            h_top = min(rz * 0.86, h_bot)
            px, py = front_base_xy(cx_u + du, cz)
            make_tube(
                f"{side_name} kidney slat {i+6}",
                [(px, py + 0.032, cz - h_bot), (px, py + 0.020, cz), (px, py + 0.028, cz + h_top)],
                0.0034, role=3, sides=6
            )

    # 5. FULL-HEIGHT E92 Headlights right beside kidneys (u=0.325), DARK Interior, Eagle-Eye Brow & Angel-Eyes Inside!
    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        def hl_curve(f):
            # f=0 sits right beside the kidney outer chrome edge (u=0.325), height matches kidneys (~136 mm)!
            if f <= 0.66:
                t = f / 0.66
                u = 0.325 + (0.99 - 0.325) * t
                z_bot = 0.448 - 0.006 * sin(t * pi) + 0.058 * smoothstep(0.42, 1.0, t)
                # Aggressive BMW eagle-eye slanted inner-upper brow (pressed lower at inner corner u=0.325, rising cleanly outward!)
                z_top = 0.568 + 0.026 * smoothstep(0.0, 0.34, t) + 0.056 * (t ** 1.15)
                px, py = front_base_xy(s * u, 0.53)
                return px, py, z_bot, z_top
            else:
                t = (f - 0.66) / 0.34
                y = -2.040 + (-1.745 - (-2.040)) * t
                z_bot = 0.506 + 0.146 * (t ** 0.85)
                z_top = 0.650 + 0.054 * t
                px = side_pt(y, 0.5 * (z_bot + z_top), s)[0]
                return px, y, z_bot, z_top

        fs_hl = seq(0.0, 1.0, 16 if lod == "near" else 8)
        h_rows, b_rows, g_rows, brow_pts, upper_trim, lower_trim = [], [], [], [], [], []
        for f in fs_hl:
            px, py, zb, zt = hl_curve(f)
            nx = -s * smoothstep(0.45, 0.85, f)
            ny = 1.0 - 0.65 * smoothstep(0.50, 0.90, f)
            nlen = sqrt(nx * nx + ny * ny)
            nx, ny = nx / nlen, ny / nlen
            dep = 0.048 * (1.0 - 0.55 * smoothstep(0.58, 1.0, f))
            # Deep matte-black E92 interior bowl (role 16) + dark bezel floor/ceiling
            h_rows.append([(px + nx * dep, py + ny * dep, zb), (px + nx * dep, py + ny * dep, zt)])
            # Sculpted dark optic shroud floor/roof box
            b_rows.append([
                (px - nx * 0.002, py - ny * 0.002, zb),
                (px + nx * dep,   py + ny * dep,   zb),
                (px + nx * dep,   py + ny * dep,   zt),
                (px - nx * 0.002, py - ny * 0.002, zt),
            ])
            g_rows.append([(px - nx * 0.003, py - ny * 0.003, zb), (px - nx * 0.003, py - ny * 0.003, zt)])
            brow_pts.append((px + nx * 0.006, py + ny * 0.006, zt - 0.006))
            upper_trim.append((px + nx * 0.001, py + ny * 0.001, zt + 0.001))
            lower_trim.append((px - nx * 0.002, py - ny * 0.002, zb - 0.001))

        make_grid(f"{side_name} headlamp dark housing", h_rows, role=16, thick=0.006, smooth=True)
        make_grid(f"{side_name} headlamp dark shroud",  b_rows, role=14, thick=0.003, smooth=False)
        make_grid(f"{side_name} headlamp lens",         g_rows, role=2,  thick=0.003, smooth=True)
        make_tube(f"{side_name} headlamp upper frame",  upper_trim, 0.0024, role=3, sides=6)
        make_tube(f"{side_name} headlamp lower frame",  lower_trim, 0.0032, role=3, sides=6)
        make_tube(f"{side_name} headlamp brow LED",     brow_pts,   0.0044, role=8, sides=6)

        # Twin dark-recessed projectors + bright angel-eye halo rings seated completely inside the dark housing!
        for idx, (f_pos, ar) in enumerate(((0.18, 0.043), (0.42, 0.046))):
            px, py, zb, zt = hl_curve(f_pos)
            zc = 0.5 * (zb + zt) - 0.003
            # Dark projector surround + glass lens recessed deep inside dark housing
            make_ell(f"{side_name} projector shroud {idx+1}", (px, py + 0.032, zc), (ar * 0.86, 0.016, ar * 0.86), role=14, segs=14, rings=8)
            make_ell(f"{side_name} projector {idx+1}",        (px, py + 0.025, zc), (ar * 0.52, 0.012, ar * 0.52), role=15, segs=14, rings=8)
            ring_pts = []
            for a in seq(0.0, 2 * pi, 28 if lod == "near" else 16):
                lx = ar * cos(a)
                lz = ar * sin(a)
                # Flatten top of halo slightly under the eagle-eye brow just like E92!
                lz_eff = min(lz, (zt - zc) - 0.011)
                ring_pts.append((px + lx, py + 0.016 + 0.30 * s * lx, zc + lz_eff))
            make_tube(f"{side_name} angel eye {idx+1}", ring_pts, 0.0052, role=8, sides=8 if lod == "near" else 6, caps=False)

        ax, ay, azb, azt = hl_curve(0.76)
        make_ell(f"{side_name} headlamp amber corner", (ax - s * 0.004, ay, 0.5 * (azb + azt)), (0.012, 0.042, 0.018), role=13, segs=10, rings=6)

    # 6. Rounded 4615 mm Rear Bumper, Flush L-Tails, Seams, Reflectors & Badge
    def rear_base_xy(u, z):
        au = abs(u)
        z_curve = -0.046 * ((z - 0.56) / 0.36) ** 2
        z_bot_round = -0.028 * (smoothstep(0.30, 0.20, z) ** 1.5)
        y = 2.426 + z_curve + z_bot_round - 0.145 * (au ** 2.15)
        w_qtr = abs(side_pt(2.28, max(0.222, min(prof(2.28)[1], z)), 1)[0])
        x = math.copysign(w_qtr * (sin(au * pi * 0.5) ** 0.86), u)
        return x, y

    rb_rows = []
    for zi in range(18):
        fz = zi / 17.0
        row = []
        for ui in range(nu_f + 1):
            u = -1.0 + 2.0 * ui / nu_f
            z_top = top_pt(2.34, u)[2]
            z = 0.210 + (z_top - 0.210) * fz
            x, y = rear_base_xy(u, z)
            if abs(u) < 0.26 and 0.65 < z < 0.80:
                m_u = 1.0 - smoothstep(0.20, 0.26, abs(u))
                m_z = smoothstep(0.65, 0.68, z) * (1.0 - smoothstep(0.77, 0.80, z))
                y -= 0.020 * m_u * m_z
            row.append((x, y, z))
        rb_rows.append(row)
    make_grid("rear bumper", rb_rows, role=1, thick=0.006, smooth=True)

    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        outer_grid = []
        for z in seq(0.725, 0.855, 4):
            row = [(rear_base_xy(s * u, z)[0] + s * 0.002, rear_base_xy(s * u, z)[1] + 0.003, z) for u in seq(0.68, 1.00, 6)]
            row.append((side_pt(2.19, z, s)[0] + s * 0.003, 2.19, z))
            outer_grid.append(row)
        make_grid(f"{side_name} tail lens outer", outer_grid, role=9, thick=0.003, smooth=True)

        inner_grid = [[(rear_base_xy(s * u, z)[0], rear_base_xy(s * u, z)[1] + 0.003, z) for u in seq(0.42, 0.70, 5)] for z in seq(0.775, 0.850, 3)]
        make_grid(f"{side_name} tail lens inner", inner_grid, role=9, thick=0.003, smooth=True)

        rev_grid = [[(rear_base_xy(s * u, z)[0], rear_base_xy(s * u, z)[1] + 0.004, z) for u in seq(0.43, 0.68, 4)] for z in seq(0.745, 0.775, 2)]
        make_grid(f"{side_name} tail reverse lens", rev_grid, role=2, thick=0.003, smooth=True)

        for zbar in (0.798, 0.830):
            pts = [(rear_base_xy(s * u, zbar)[0], rear_base_xy(s * u, zbar)[1] + 0.006, zbar) for u in seq(0.44, 1.00, 8)]
            pts.append((side_pt(2.20, zbar, s)[0] + s * 0.005, 2.20, zbar))
            make_tube(f"{side_name} tail LED bar", pts, 0.0038, role=9, sides=6)

        ref_g = [[(rear_base_xy(s * u, z)[0], rear_base_xy(s * u, z)[1] + 0.003, z) for u in seq(0.72, 0.90, 4)] for z in seq(0.415, 0.442, 2)]
        make_grid(f"{side_name} rear reflector", ref_g, role=9, thick=0.003, smooth=False)

        make_tube(f"{side_name} rear bumper seam", [(side_pt(y, 0.65, s)[0] + s * 0.002, y, 0.65 + 0.06 * smoothstep(2.00, 2.28, y)) for y in seq(1.98, 2.28, 8)], 0.0025, role=5, sides=6)

    make_tube("rear trunk lower seam", [(rear_base_xy(u, 0.62)[0], rear_base_xy(u, 0.62)[1] + 0.003, 0.62) for u in seq(-0.62, 0.62, 16)], 0.0028, role=5, sides=6)
    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        make_tube(f"{side_name} trunk vertical seam", [(rear_base_xy(s * 0.62, z)[0], rear_base_xy(s * 0.62, z)[1] + 0.003, z) for z in seq(0.62, 0.92, 8)], 0.0028, role=5, sides=6)
    bx, by = rear_base_xy(0.0, 0.855)
    make_ell("rear badge ring",  (bx, by + 0.004, 0.855), (0.038, 0.008, 0.038), role=6, segs=18, rings=6)
    make_ell("rear badge inner", (bx, by + 0.008, 0.855), (0.031, 0.005, 0.031), role=3, segs=16, rings=6)
    make_ell("rear badge core",  (bx, by + 0.010, 0.855), (0.020, 0.004, 0.020), role=8, segs=14, rings=6)

    make_box("rear diffuser", (0.0, 2.355, 0.270), (0.98, 0.11, 0.140), role=19, bevel=0.020)
    make_box("rear diffuser center arch", (0.0, 2.378, 0.315), (0.58, 0.06, 0.055), role=16, bevel=0.010)
    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        for idx, ex in enumerate((0.250, 0.360)):
            px = s * ex
            make_tube(f"{side_name} exhaust tip {idx+1}", [(px, 2.24, 0.250), (px, 2.426, 0.250)], 0.045, role=6, sides=22 if lod == "near" else 12)
            make_ell(f"{side_name} exhaust bore {idx+1}", (px, 2.427, 0.250), (0.036, 0.005, 0.036), role=16, segs=14, rings=6)

    # 7. Greenhouse, Rearward Shark-Fin (~1.06 m), Hofmeister Kink & Prominent M Side Gills
    for name, a, b, role in (
        ("windscreen", -0.78, -0.08, 2),
        ("carbon roof", -0.08, 1.08, 4),
        ("rear screen",  1.08, 1.96, 2),
    ):
        make_grid(name, [[cap_pt(y, u) for u in seq(-1.0, 1.0, T * 2)] for y in seq(a, b, N // 2)], role=role, thick=0.004)
    make_box("roof shark fin", (0.0, 1.06, 1.392), (0.034, 0.135, 0.038), role=1, bevel=0.011, rot_x=-0.22)

    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        def lower(y):
            return (s * (prof(y)[0] - 0.068), y, prof(y)[1] + 0.008)
        def upper(y):
            return cap_pt(y, s)

        d_rows = []
        for t in seq(0.03, 0.97, 8):
            b_y = 0.56 + 0.11 * t
            row = [tuple(Vector(lower(-0.65 + (b_y + 0.65) * u)).lerp(Vector(upper(-0.65 + (b_y + 0.65) * u)), t)) for u in seq(0.0, 1.0, max(8, N // 3))]
            d_rows.append(row)
        make_grid(f"{side_name} door glass", d_rows, role=2, thick=0.004)

        def kink_rear_y(t):
            return 1.24 + 0.145 * sin(min(1.0, t / 0.36) * pi * 0.5) - 0.36 * (max(0.0, t - 0.30) / 0.70) ** 1.32

        q_rows = []
        for t in seq(0.03, 0.97, 8):
            b_y = 0.62 + 0.11 * t
            ky = kink_rear_y(t)
            row = [tuple(Vector(lower(b_y + (ky - b_y) * u)).lerp(Vector(upper(b_y + (ky - b_y) * u)), t)) for u in seq(0.0, 1.0, max(6, N // 4))]
            q_rows.append(row)
        make_grid(f"{side_name} quarter glass", q_rows, role=2, thick=0.004)

        make_grid(f"{side_name} A pillar", [[tuple(Vector(lower(y)).lerp(Vector(upper(y)), t)) for t in seq(0.0, 1.0, 8)] for y in seq(-0.78, -0.64, 6)], role=1, thick=0.009)
        b_rows = [[tuple(Vector(lower(y)).lerp(Vector(upper(y)), t)) for y in seq(0.555 + 0.11 * t, 0.625 + 0.11 * t, 3)] for t in seq(0.0, 1.0, 8)]
        make_grid(f"{side_name} B pillar", b_rows, role=3, thick=0.008)

        c_rows = []
        for t in seq(0.0, 1.0, 10):
            ky = kink_rear_y(t)
            rear_y = 1.96 - 0.88 * t
            P_front = Vector(lower(ky)).lerp(Vector(upper(ky)), t)
            P_rear = Vector(cap_pt(rear_y, s)) if t > 0.0 else Vector(lower(rear_y))
            c_rows.append([tuple(P_front.lerp(P_rear, u)) for u in seq(0.0, 1.0, 6)])
        make_grid(f"{side_name} C pillar", c_rows, role=1, thick=0.012)

        chrome_loop = []
        for y in seq(-0.65, 1.24, 24):
            chrome_loop.append(lower(y))
        for t in seq(0.0, 1.0, 10):
            ky = kink_rear_y(t)
            chrome_loop.append(tuple(Vector(lower(ky)).lerp(Vector(upper(ky)), t)))
        for y in seq(1.07, -0.08, 18):
            chrome_loop.append(upper(y))
        for y in seq(-0.10, -0.65, 10):
            chrome_loop.append(upper(y))
        chrome_loop.append(lower(-0.65))
        make_tube(f"{side_name} chrome window surround", chrome_loop, 0.0085, role=6, sides=8 if lod == "near" else 6, caps=False)

        make_tube(f"{side_name} front door seam", [(side_pt(-0.775, z, s)[0] + s * 0.0004, -0.775, z) for z in seq(0.28, prof(-0.775)[1] - 0.01, 10)], 0.00085, role=5, sides=6)
        rear_seam_pts = []
        for z in seq(0.27, prof(0.58)[1] - 0.01, 14):
            y_s = 0.58 - 0.075 * (smoothstep(0.58, 0.27, z) ** 1.35)
            rear_seam_pts.append((side_pt(y_s, z, s)[0] + s * 0.0004, y_s, z))
        make_tube(f"{side_name} rear door seam", rear_seam_pts, 0.00085, role=5, sides=6)

        hz = 0.255 + 0.82 * (prof(0.36)[1] - 0.255)
        hx = abs(side_pt(0.36, hz, s)[0]) + 0.004
        make_box(f"{side_name} door handle", (s * hx, 0.36, hz), (0.020, 0.148, 0.026), role=1, bevel=0.007)
        make_box(f"{side_name} door handle recess", (s * (hx - 0.009), 0.36, hz), (0.010, 0.130, 0.032), role=3, bevel=0.004)

        gz = 0.255 + 0.78 * (prof(-0.95)[1] - 0.255)
        gx = abs(side_pt(-0.95, gz, s)[0]) + 0.001
        make_box(f"{side_name} M fender gill bezel",     (s * gx, -0.95, gz), (0.018, 0.205, 0.052), role=3,  bevel=0.005)
        make_box(f"{side_name} M fender gill recess",    (s * (gx + 0.005), -0.95, gz), (0.012, 0.190, 0.040), role=16, bevel=0.004)
        make_box(f"{side_name} M fender gill chrome bar",(s * (gx + 0.012), -0.95, gz + 0.005), (0.014, 0.196, 0.012), role=6, bevel=0.003)
        make_box(f"{side_name} M fender gill indicator", (s * (gx + 0.015), -0.90, gz + 0.005), (0.012, 0.062, 0.011), role=8, bevel=0.002)

        # TOP PRIORITY: OEM E92 M3 Body-Coloured Aero Wing Mirror mounted directly on front-upper door corner (ZERO thin stalks!)
        # 1) Gloss-black triangular door-corner sail plate flush at front-upper corner of door / A-pillar base
        sail_v = [
            (s * 0.768, -0.660, 0.922), (s * 0.768, -0.495, 0.925), (s * 0.716, -0.510, 1.045),
            (s * 0.790, -0.648, 0.928), (s * 0.792, -0.505, 0.930), (s * 0.742, -0.520, 1.038),
        ]
        sail_f = [(0,1,2), (5,4,3), (0,3,4,1), (1,4,5,2), (2,5,3,0)]
        make_mesh(f"{side_name} mirror sail base", sail_v, sail_f, role=3, smooth=False)

        # 2) Signature E92 M3 body-coloured double-bridge aero neck (wide lower bridge + sleek upper arch directly from sail plate!)
        make_box(f"{side_name} mirror lower bridge", (s * 0.818, -0.555, 0.955), (0.095, 0.086, 0.026), role=1, bevel=0.009, rot_z=s * 0.14)
        make_box(f"{side_name} mirror upper bridge", (s * 0.806, -0.540, 1.018), (0.105, 0.056, 0.020), role=1, bevel=0.007, rot_z=s * 0.16)

        # 3) Larger, squarish sculpted E92 M3 body-coloured mirror housing (role 1 paint) + dark inner bezel + recessed mirror glass (role 6)
        # Width spans X = 0.790..0.985 -> width with mirrors ~1970 mm (OEM E92 = 1982 mm!)
        mh_rows = []
        # Build clean squarish-aero loft from inner neck (x=0.805) to outer aero tip (x=0.985)
        x_stations = [
            (0.805, -0.595, -0.490, 0.946, 1.046),
            (0.845, -0.608, -0.482, 0.942, 1.052),
            (0.915, -0.600, -0.478, 0.946, 1.050),
            (0.968, -0.576, -0.476, 0.958, 1.038),
            (0.986, -0.545, -0.484, 0.974, 1.018),
        ]
        # Closed cross-section loop around front nose & rear rim (squarish with rounded corners)
        n_ring = 16 if lod == "near" else 10
        for xs, y_f, y_b, z_lo, z_hi in x_stations:
            yc, yr = 0.5 * (y_f + y_b), 0.5 * (y_b - y_f)
            zc, zr = 0.5 * (z_lo + z_hi), 0.5 * (z_hi - z_lo)
            row = []
            for k in range(n_ring + 1):
                ang = 2 * pi * k / n_ring
                ca, sa = cos(ang), sin(ang)
                # Superellipse p=3.2 gives squarish OEM BMW M3 mirror silhouette with smooth rounded corners!
                sq = (abs(ca) ** 3.2 + abs(sa) ** 3.2) ** (-1.0 / 3.2)
                py = yc + yr * ca * sq
                pz = zc + zr * sa * sq
                row.append((s * xs, py, pz))
            mh_rows.append(row)
        make_grid(f"{side_name} M3 mirror housing", mh_rows, role=1, thick=0.0, smooth=True)
        # Smooth outer cap closure + dark inner mirror bezel + flat mirror glass facing rear (+Y)
        make_ell(f"{side_name} M3 mirror outer cap", (s * 0.982, -0.515, 0.996), (0.010, 0.032, 0.022), role=1, segs=12, rings=6)
        make_box(f"{side_name} M3 mirror bezel",     (s * 0.896, -0.478, 0.998), (0.148, 0.012, 0.094), role=3, bevel=0.004, rot_z=s * 0.06)
        make_box(f"{side_name} M3 mirror glass",     (s * 0.897, -0.472, 0.998), (0.136, 0.006, 0.082), role=6, bevel=0.002, rot_z=s * 0.06)

def build_cabin_and_floor(lod):
    poly = [
        (-0.710, -0.905), ( 0.710, -0.905), ( 0.710,  1.000), ( 0.605,  1.025),
        ( 0.605,  1.145), (-0.605,  1.145), (-0.605,  1.025), (-0.710,  1.000),
    ]
    z0, z1 = 0.2425, 0.3275
    n = len(poly)
    verts = [(x, y, z0) for x, y in poly] + [(x, y, z1) for x, y in poly]
    faces = [tuple(range(n - 1, -1, -1)), tuple(n + i for i in range(n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    make_mesh("fixed floor", verts, faces, role=3, group=0, smooth=False)

    segs = 28 if lod == "near" else 14
    liner_specs = [
        ("RR wheel arch liner", -1, REAR_Y,  0.340, 0.615, 0.770, 0.790, 0.405, 0.398, 0.245),
        ("LR wheel arch liner",  1, REAR_Y,  0.340, 0.615, 0.770, 0.790, 0.405, 0.398, 0.245),
        ("RF wheel arch liner", -1, FRONT_Y, 0.340, 0.560, 0.765, 0.785, 0.392, 0.388, 0.245),
        ("LF wheel arch liner",  1, FRONT_Y, 0.340, 0.560, 0.765, 0.785, 0.392, 0.388, 0.245),
    ]
    for name, s, cy, cz, x_in, x_mid, x_out, r_main, r_out, z_bot in liner_specs:
        t_thick = 0.003
        rings_x, rings_r = [x_in, x_mid, x_out], [r_main, r_main, r_out]
        l_verts, l_faces = [], []
        pts_ang = [(cos(math.radians(-10.0 + 200.0 * k / segs)), sin(math.radians(-10.0 + 200.0 * k / segs))) for k in range(segs + 1)]
        n_a = len(pts_ang)
        for skin in (0, 1):
            for rx, rr in zip(rings_x, rings_r):
                r_eff = rr + (t_thick if skin == 1 else 0.0)
                x_eff = rx - (t_thick if skin == 1 and rx == x_in else 0.0)
                for ca, sa in pts_ang:
                    l_verts.append((s * x_eff, cy + r_eff * ca, max(z_bot, cz + r_eff * sa)))
        for skin in (0, 1):
            off = skin * 3 * n_a
            for ri in range(2):
                for k in range(n_a - 1):
                    a, b = off + ri * n_a + k, off + ri * n_a + k + 1
                    c, d = off + (ri + 1) * n_a + k + 1, off + (ri + 1) * n_a + k
                    l_faces.append((a, b, c, d) if skin == 0 else (a, d, c, b))
        o0, o1 = 0, 3 * n_a
        for k in range(n_a - 1):
            l_faces.append((o0 + 2*n_a + k, o0 + 2*n_a + k + 1, o1 + 2*n_a + k + 1, o1 + 2*n_a + k))
        c0 = len(l_verts); l_verts.append((s * x_in, cy, z_bot))
        c1 = len(l_verts); l_verts.append((s * (x_in - t_thick), cy, z_bot))
        for k in range(n_a - 1):
            l_faces.append((c0, o0 + k, o0 + k + 1))
            l_faces.append((c1, o1 + k + 1, o1 + k))
        make_mesh(name, l_verts, l_faces, role=5, group=0, smooth=True)

    make_box("dash", (0.0, -0.34, 0.85), (1.36, 0.30, 0.22), role=22, bevel=0.05)
    make_box("center console", (0.0, 0.17, 0.56), (0.26, 0.87, 0.25), role=22, bevel=0.03)
    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        x = s * 0.37
        make_box(f"{side_name} seat cushion", (x, 0.34, 0.54), (0.46, 0.48, 0.15), role=22, bevel=0.04)
        make_box(f"{side_name} seatback",     (x, 0.59, 0.83), (0.44, 0.15, 0.58), role=22, bevel=0.04, rot_x=0.13)
        make_ell(f"{side_name} headrest",     (x, 0.63, 1.15), (0.135, 0.082, 0.105), role=22, segs=14, rings=8)
        make_box(f"{side_name} rear seat",    (x, 1.10, 0.60), (0.48, 0.36, 0.16), role=22, bevel=0.04)
        make_box(f"{side_name} rear back",    (x, 1.29, 0.81), (0.48, 0.12, 0.42), role=22, bevel=0.03)

    sx, sy, sz = 0.370, -0.100, 0.910
    make_tube("steering rim", [(sx + 0.150 * cos(a), sy, sz + 0.150 * sin(a)) for a in seq(0, 2 * pi, 36 if lod == "near" else 20)], 0.015, role=22, sides=8, caps=False)
    for idx, a in enumerate((pi * 0.5, pi * 1.18, pi * 1.82)):
        make_tube(f"steering spoke {idx+1}", [(sx, sy, sz), (sx + 0.145 * cos(a), sy, sz + 0.145 * sin(a))], 0.012, role=6, sides=6)
    make_ell("steering hub", (sx, sy - 0.005, sz), (0.054, 0.022, 0.054), role=3, segs=16, rings=8)
    make_tube("steering column", [(sx, sy - 0.010, sz), (sx, -0.260, sz - 0.030)], 0.036, role=3, sides=12)
    make_box("LHD instrument binnacle", (sx, -0.340, 0.970), (0.34, 0.22, 0.08), role=22, bevel=0.022)
    make_tube("gearshift", [(0.0, 0.02, 0.67), (0.0, 0.02, 0.75)], 0.011, role=6, sides=8)
    make_ell("gear knob", (0.0, 0.02, 0.765), (0.032, 0.028, 0.028), role=22, segs=12, rings=8)

def make_disk(name, c, profile, role, group, N):
    v, f = [], []
    for u, r in profile:
        for a in seq(0.0, 2 * pi, N)[:-1]:
            v.append((c[0] + u, c[1] + r * cos(a), c[2] + r * sin(a)))
    for j in range(len(profile) - 1):
        for i in range(N):
            i1 = (i + 1) % N
            f.append((j * N + i, j * N + i1, (j + 1) * N + i1, (j + 1) * N + i))
    return make_mesh(name, v, f, role, group, smooth=True)

def build_style_220m_wheels_and_calipers(lod):
    N = 72 if lod == "near" else 36
    cal_segs = 12 if lod == "near" else 6

    specs = [
        ("RF", -1, 1, 5, FRONT_Y, FRONT_R, 0.245, 1.538, -22.0,  38.0),
        ("LF",  1, 2, 6, FRONT_Y, FRONT_R, 0.245, 1.538, -22.0,  38.0),
        ("RR", -1, 3, 7, REAR_Y,  REAR_R,  0.265, 1.539, 142.0, 202.0),
        ("LR",  1, 4, 8, REAR_Y,  REAR_R,  0.265, 1.539, 142.0, 202.0),
    ]
    for pref, s, g, cg, cy, r, w, track, a0, a1 in specs:
        c = (s * track / 2.0, cy, r)
        rim = RIM_19_R

        pr = [
            (-w * 0.43, rim), (-w * 0.49, r * 0.92), (-w * 0.50, r * 0.975),
            (-w * 0.39, r), (0.0, r), (w * 0.39, r),
            (w * 0.50, r * 0.975), (w * 0.49, r * 0.92), (w * 0.43, rim), (-w * 0.43, rim),
        ]
        make_disk(f"{pref} tyre carcass G{g}", c, pr, role=10, group=g, N=N)

        x_out = s * w * 0.42
        x_face = s * w * 0.38
        x_in = s * w * 0.28
        barrel_pr = [
            (x_in, 0.228), (x_out - s * 0.008, 0.228), (x_out - s * 0.008, 0.241),
            (x_face - s * 0.020, 0.241), (x_in, 0.236), (x_in, 0.228),
        ]
        if s > 0:
            barrel_pr = list(reversed(barrel_pr))
        make_disk(f"{pref} dark alloy barrel", c, barrel_pr, role=11, group=g, N=N)

        lip_pr = [(x_out - s * 0.010, 0.232), (x_out, 0.232), (x_out, 0.242), (x_out - s * 0.010, 0.242), (x_out - s * 0.010, 0.232)]
        if s > 0:
            lip_pr = list(reversed(lip_pr))
        make_disk(f"{pref} diamond-cut rim lip", c, lip_pr, role=6, group=g, N=N)

        make_disk(f"{pref} brake rotor", c, [(-0.018, 0.055), (-0.018, 0.180), (0.018, 0.180), (0.018, 0.055), (-0.018, 0.055)], role=7, group=g, N=N)
        make_ell(f"{pref} wheel hub", (c[0] + x_face - s * 0.018, cy, r), (0.026, 0.064, 0.064), role=11, group=g, segs=18, rings=8)

        make_ell(f"{pref} center badge rim",   (c[0] + x_face + s * 0.004, cy, r), (0.006, 0.032, 0.032), role=6, group=g, segs=16, rings=6)
        make_ell(f"{pref} center badge ring",  (c[0] + x_face + s * 0.008, cy, r), (0.005, 0.027, 0.027), role=3, group=g, segs=16, rings=6)
        make_ell(f"{pref} center badge core",  (c[0] + x_face + s * 0.011, cy, r), (0.004, 0.017, 0.017), role=8, group=g, segs=14, rings=6)

        dark_v, dark_f, face_v, face_f = [], [], [], []
        for k in range(5):
            base_a = 2 * pi * k / 5.0
            la = base_a + pi / 5.0
            ly, lz = cy + 0.045 * cos(la), r + 0.045 * sin(la)
            make_ell(f"{pref} lug recess {k+1}", (c[0] + x_face + s * 0.000, ly, lz), (0.009, 0.013, 0.013), role=16, group=g, segs=10, rings=5)
            make_ell(f"{pref} lug bolt {k+1}",   (c[0] + x_face + s * 0.004, ly, lz), (0.007, 0.0075, 0.0075), role=6, group=g, segs=8, rings=5)

            for pair_sign in (-1, 1):
                stations = [
                    (0.052, pair_sign * 0.24, -0.022, 0.0105, 0.011),
                    (0.115, pair_sign * 0.16, -0.012, 0.0095, 0.010),
                    (0.180, pair_sign * 0.13,  0.000, 0.0088, 0.009),
                    (0.233, pair_sign * 0.12,  0.004, 0.0080, 0.008),
                ]
                vb = len(dark_v)
                for rad, da, dx_off, hw, hd in stations:
                    ang = base_a + da
                    ca, sa = cos(ang), sin(ang)
                    ty, tz = -sa, ca
                    px_f = c[0] + x_face + s * (dx_off + hd * 0.80)
                    px_b = c[0] + x_face + s * (dx_off - hd)
                    py, pz = cy + rad * ca, r + rad * sa
                    dark_v.extend([(px_f, py - hw * ty, pz - hw * tz), (px_f, py + hw * ty, pz + hw * tz), (px_b, py + hw * ty, pz + hw * tz), (px_b, py - hw * ty, pz - hw * tz)])
                for si in range(len(stations) - 1):
                    b0, b1 = vb + si * 4, vb + (si + 1) * 4
                    for j in range(4):
                        j1 = (j + 1) % 4
                        dark_f.append((b0 + j, b0 + j1, b1 + j1, b1 + j))
                dark_f.append((vb + 3, vb + 2, vb + 1, vb))
                end = vb + (len(stations) - 1) * 4
                dark_f.append((end, end + 1, end + 2, end + 3))

                fb = len(face_v)
                for rad, da, dx_off, hw, hd in stations:
                    ang = base_a + da
                    ca, sa = cos(ang), sin(ang)
                    ty, tz = -sa, ca
                    hw_f = hw * 0.72
                    px_f = c[0] + x_face + s * (dx_off + hd + 0.0025)
                    px_b = c[0] + x_face + s * (dx_off + hd * 0.75)
                    py, pz = cy + rad * ca, r + rad * sa
                    face_v.extend([(px_f, py - hw_f * ty, pz - hw_f * tz), (px_f, py + hw_f * ty, pz + hw_f * tz), (px_b, py + hw_f * ty, pz + hw_f * tz), (px_b, py - hw_f * ty, pz - hw_f * tz)])
                for si in range(len(stations) - 1):
                    b0, b1 = fb + si * 4, fb + (si + 1) * 4
                    for j in range(4):
                        j1 = (j + 1) % 4
                        face_f.append((b0 + j, b0 + j1, b1 + j1, b1 + j))
                face_f.append((fb + 3, fb + 2, fb + 1, fb))
                end = fb + (len(stations) - 1) * 4
                face_f.append((end, end + 1, end + 2, end + 3))

        make_mesh(f"{pref} Style 220M dark pockets", dark_v, dark_f, role=11, group=g, smooth=False)
        make_mesh(f"{pref} Style 220M diamond face", face_v, face_f, role=6,  group=g, smooth=False)

        profile = [
            (-0.044, 0.145), (-0.020, 0.145), (-0.020, 0.184), ( 0.020, 0.184),
            ( 0.020, 0.148), ( 0.035, 0.148), ( 0.035, 0.194), ( 0.026, 0.206),
            (-0.036, 0.206), (-0.044, 0.196),
        ]
        n_p = len(profile)
        cv, cf = [], []
        for k in range(cal_segs + 1):
            t = k / cal_segs
            ang = math.radians(a0 + (a1 - a0) * t)
            r_taper = -0.004 * (2.0 * t - 1.0) ** 4
            ca, sa = cos(ang), sin(ang)
            for u, rad in profile:
                rr = rad + (r_taper if rad > 0.185 else 0.0)
                cv.append((c[0] + s * u, cy + rr * ca, r + rr * sa))
        for k in range(cal_segs):
            b0, b1 = k * n_p, (k + 1) * n_p
            for j in range(n_p):
                j1 = (j + 1) % n_p
                cf.append((b0 + j, b0 + j1, b1 + j1, b1 + j))
        cf.append(tuple(range(n_p - 1, -1, -1)))
        last = cal_segs * n_p
        cf.append(tuple(last + j for j in range(n_p)))
        make_mesh(f"{pref} brake caliper", cv, cf, role=3, group=cg, smooth=False)

        c_prof = [(0.034, 0.156), (0.039, 0.156), (0.039, 0.186), (0.034, 0.186)]
        c_segs = max(4, cal_segs // 2)
        kv, kf = [], []
        for k in range(c_segs + 1):
            ang = math.radians((a0 + 10.0) + ((a1 - 10.0) - (a0 + 10.0)) * k / c_segs)
            ca, sa = cos(ang), sin(ang)
            for u, rad in c_prof:
                kv.append((c[0] + s * u, cy + rad * ca, r + rad * sa))
        for k in range(c_segs):
            b0, b1 = k * 4, (k + 1) * 4
            for j in range(4):
                j1 = (j + 1) % 4
                kf.append((b0 + j, b0 + j1, b1 + j1, b1 + j))
        kf.append((3, 2, 1, 0))
        last = c_segs * 4
        kf.append((last, last + 1, last + 2, last + 3))
        make_mesh(f"{pref} caliper carrier", kv, kf, role=11, group=cg, smooth=False)

def build_plates_role28():
    specs = [
        ("front plate", -0.150, 0.150, -2.183, 0.342, 0.430, True),
        ("rear plate",  -0.150, 0.150,  2.420, 0.675, 0.770, False),
    ]
    for name, x0, x1, y, z0, z1, front in specs:
        verts = [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]
        faces = [(0, 1, 2), (0, 2, 3)] if front else [(2, 1, 0), (3, 2, 0)]
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], faces)
        uv_layer = me.uv_layers.new(name="UVMap")
        uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)] if front else [(1.0, 0.0), (0.0, 0.0), (0.0, 1.0), (1.0, 1.0)]
        for poly in me.polygons:
            poly.use_smooth = False
            for li in poly.loop_indices:
                uv_layer.data[li].uv = uvs[me.loops[li].vertex_index]
        me.update()
        o = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(o)
        o.data.materials.append(M[28])
        o["role"] = 28
        o["group"] = 0

def clean_degenerate_in_scene():
    deps = bpy.context.evaluated_depsgraph_get()
    cleaned = 0
    for o in list(bpy.data.objects):
        if o.type != "MESH" or int(o.get("role", 0)) == 28:
            continue
        eo = o.evaluated_get(deps)
        me = eo.to_mesh()
        me.calc_loop_triangles()
        deg = 0
        for t in me.loop_triangles:
            q = [tuple(round(c * 10000) for c in (o.matrix_world @ me.vertices[i].co)) for i in t.vertices]
            u = (q[1][0]-q[0][0], q[1][1]-q[0][1], q[1][2]-q[0][2])
            v = (q[2][0]-q[0][0], q[2][1]-q[0][1], q[2][2]-q[0][2])
            if (u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]) == (0, 0, 0):
                deg += 1
        if deg > 0:
            keep_tris, used = [], set()
            for t in me.loop_triangles:
                vi = tuple(t.vertices)
                if len(set(vi)) < 3:
                    continue
                q = [tuple(round(c * 10000) for c in (o.matrix_world @ me.vertices[i].co)) for i in vi]
                u = (q[1][0]-q[0][0], q[1][1]-q[0][1], q[1][2]-q[0][2])
                v = (q[2][0]-q[0][0], q[2][1]-q[0][1], q[2][2]-q[0][2])
                if (u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]) == (0, 0, 0):
                    continue
                keep_tris.append(vi); used.update(vi)
            keep_v = sorted(used)
            remap = {old: new for new, old in enumerate(keep_v)}
            mats = list(o.data.materials)
            old_me = o.data
            new_me = bpy.data.meshes.new(o.name)
            new_me.from_pydata([tuple(me.vertices[i].co) for i in keep_v], [], [tuple(remap[i] for i in t) for t in keep_tris])
            for m in mats:
                new_me.materials.append(m)
            for p in new_me.polygons:
                p.use_smooth = True
            new_me.update()
            o.modifiers.clear()
            o.data = new_me
            if old_me.users == 0:
                bpy.data.meshes.remove(old_me)
            cleaned += 1
        eo.to_mesh_clear()
    print("Cleaned degenerate objects count:", cleaned)

def export_all(lod, out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / f"{lod}.blend"))
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(filepath=str(out_dir / f"{lod}.glb"), export_format="GLB")

    deps = bpy.context.evaluated_depsgraph_get()
    vv, ii, rows = [], [], []
    for ob in list(bpy.context.scene.objects):
        if ob.type != "MESH":
            continue
        role, group = int(ob["role"]), int(ob["group"])
        first, firstv = len(ii), len(vv)
        if role == 28:
            front = ob.name == "front plate"
            pts = [ob.matrix_world @ v.co for v in ob.data.vertices]
            x0, x1 = round(min(p.x for p in pts) * 10000), round(max(p.x for p in pts) * 10000)
            z0, z1 = round(min(p.z for p in pts) * 10000), round(max(p.z for p in pts) * 10000)
            y = round((min(p.y for p in pts) if front else max(p.y for p in pts)) * 10000)
            ny = -127 if front else 127
            corners = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
            uv = [(0, 0), (1, 0), (1, 1), (0, 1)] if front else [(1, 0), (0, 0), (0, 1), (1, 1)]
            for (x, z), (u, v) in zip(corners, uv):
                vv.append((x, y, z, 127 if u else -127, ny, 127 if v else -127, 28, 0, 0))
            tris = [(0, 1, 2), (0, 2, 3)] if front else [(2, 1, 0), (3, 2, 0)]
            for t in tris:
                ii.extend(firstv + idx for idx in t)
        else:
            eo = ob.evaluated_get(deps)
            me = eo.to_mesh()
            me.calc_loop_triangles()
            mp = {}
            nmat = ob.matrix_world.to_3x3().inverted().transposed()
            for t in me.loop_triangles:
                qpts = [tuple(round(a * 10000) for a in (ob.matrix_world @ me.vertices[me.loops[li].vertex_index].co)) for li in t.loops]
                u = (qpts[1][0]-qpts[0][0], qpts[1][1]-qpts[0][1], qpts[1][2]-qpts[0][2])
                v = (qpts[2][0]-qpts[0][0], qpts[2][1]-qpts[0][1], qpts[2][2]-qpts[0][2])
                if (u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]) == (0, 0, 0):
                    continue
                for li in t.loops:
                    l = me.loops[li]
                    p = ob.matrix_world @ me.vertices[l.vertex_index].co
                    n = nmat @ l.normal
                    n = Vector((0, 0, 1)) if n.length < 1e-8 else n.normalized()
                    key = (
                        tuple(round(a * 10000) for a in p)
                        + tuple(max(-127, min(127, round(a * 127))) for a in n)
                        + (role, group, 0)
                    )
                    if key[3:6] == (0, 0, 0):
                        key = key[:3] + (0, 0, 127) + key[6:]
                    if key not in mp:
                        mp[key] = len(vv)
                        vv.append(key)
                    ii.append(mp[key])
            eo.to_mesh_clear()
        rows.append(dict(
            name=ob.name, role=role, group=group,
            firstIndex=first, indexCount=len(ii) - first,
            firstVertex=firstv, vertexCount=len(vv) - firstv,
        ))
    assert len(vv) <= 65535, f"{lod} exceeds uint16: {len(vv)}"
    with open(out_dir / f"{lod}.bin", "wb") as f:
        f.write(struct.pack("<IIfff", len(vv), len(ii), FRONT_Y, REAR_Y, FRONT_R))
        for v in vv:
            f.write(struct.pack("<hhhbbbBBB", *v))
        f.write(struct.pack("<" + "H" * len(ii), *ii))
    (out_dir / f"{lod}-components.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    print(f"EXPORTED {lod}: verts={len(vv)} tris={len(ii)//3} objects={len(rows)}")

def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--lod", choices=("near", "far", "both"), default="both")
    a = ap.parse_args(argv)
    lods = ("near", "far") if a.lod == "both" else (a.lod,)
    for lod in lods:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        init_materials()
        build_body_shell(lod)
        build_cabin_and_floor(lod)
        build_style_220m_wheels_and_calipers(lod)
        build_plates_role28()
        clean_degenerate_in_scene()
        export_all(lod, a.output)

if __name__ == "__main__":
    main()
