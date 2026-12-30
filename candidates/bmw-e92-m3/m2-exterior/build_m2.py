#!/usr/bin/env python3
"""Re-runnable Blender CLI build for BMW E92 M3 Milestone 2 (Exterior Rebuild).

Rebuilds the exterior body, front fascia, hood power dome, side character line,
M side gills, E92 coupe roofline with Hofmeister kink, chrome window surrounds,
L-shaped tail lights, inboard quad exhaust, and 19-inch Style 220M forged
double five-spoke wheels, while keeping all M1 fixes and 0 mm wheel-arch raise.
"""
import argparse, json, math, struct, sys
from math import cos, pi, sin, sqrt
from pathlib import Path
import bpy, bmesh
from mathutils import Matrix, Vector

FRONT_Y = -1.3805
REAR_Y = 1.3805
FRONT_R = 0.3266
REAR_R = 0.3346
RIM_19_R = 0.2413  # 19-inch Style 220M rim radius (19 * 25.4 / 2 = 241.3 mm)
INCLUDE_BUMPER_FOGS = True  # Requested in M2 item 1; OEM E92 M3 omitted fogs for cooling ducts

def seq(a, b, n):
    return [a + (b - a) * i / n for i in range(n + 1)]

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
        2:  mat("Tinted clear glass", (.05, .075, .095), .04, .10, trans=.72),
        3:  mat("black trim", (.018, .020, .024), .42, .25),
        4:  mat("carbon fibre", (.024, .030, .034), .50, .24),
        5:  mat("rubber seals", (.016, .018, .019), .00, .56),
        6:  mat("polished chrome", (.72, .75, .78), .96, .14),
        7:  mat("forged alloy", (.56, .58, .60), .90, .22),
        8:  mat("white LED", (.95, .96, .90), .10, .18, 2.4),
        9:  mat("red tail lens", (.52, .014, .010), .18, .18, .42),
        10: mat("tyre", (.018, .019, .020), .00, .82),
        11: mat("cast brake caliper", (.19, .21, .23), .75, .36),
        13: mat("amber", (.95, .32, .015), .20, .20, .60),
        14: mat("optic housing", (.028, .030, .036), .40, .20),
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
        max_b = min(size) * 0.35
        b = min(bevel, max_b)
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
# E92 M3 EXTERIOR PARAMETRIC SURFACE (Based on BMW UK Presskit P0039864/69/78)
# (y, x_half_max, shoulder_z, center_deck_z, sill_x)
# Sleek low nose (0.63 m at tip), muscular M3 fenders (0.902 m), rising waist,
# low tapered trunk deck. Arch line strictly unchanged!
# =====================================================================
PROFILE = [
    (-2.185, 0.720, 0.625, 0.655, 0.640),
    (-2.060, 0.815, 0.710, 0.735, 0.715),
    (-1.820, 0.875, 0.790, 0.820, 0.765),
    (-1.380, 0.902, 0.848, 0.880, 0.785),  # Front axle M3 flare
    (-0.920, 0.862, 0.885, 0.925, 0.755),
    (-0.620, 0.840, 0.905, 0.945, 0.745),  # Cowl / A-pillar base
    ( 0.050, 0.832, 0.922, 0.950, 0.742),  # Mid door
    ( 0.720, 0.858, 0.942, 0.960, 0.755),  # Rear quarter lead-in
    ( 1.380, 0.902, 0.965, 0.978, 0.780),  # Rear axle M3 flare
    ( 1.880, 0.865, 0.955, 0.972, 0.760),
    ( 2.240, 0.815, 0.928, 0.945, 0.730),
    ( 2.429, 0.735, 0.865, 0.885, 0.680),  # Rear fascia edge
]

def prof(y):
    return interp(PROFILE, y)

def arch_z(y):
    """Exact unchanged wheel-arch opening curve (0 mm raise vs V1/M1)."""
    z = 0.255
    for cy, r in ((FRONT_Y, 0.395), (REAR_Y, 0.405)):
        d = abs(y - cy)
        if d < r:
            z = max(z, 0.340 + sqrt(max(0.0, r * r - d * d)))
    return z

def side_pt(y, z, s):
    w, sh, _deck, sill = prof(y)
    z_bot = 0.255
    q = max(0.0, min(1.0, (z - z_bot) / max(0.05, sh - z_bot)))
    # Tumblehome + sculpted E92 M3 lower body swell
    x = sill + (w - sill) * (sin(q * pi * 0.52) ** 0.58)
    # Crisp BMW E92 side character (waist) crease running continuously front-to-rear
    crease_q = 0.79
    crease = 0.017 * math.exp(-((q - crease_q) / 0.075) ** 2)
    # Lower rocker sculpt undercut
    rocker_cut = -0.012 * math.exp(-((q - 0.18) / 0.10) ** 2)
    # Fade crease gently at very front/rear bumper tips
    y_fade = max(0.0, min(1.0, (y + 2.05) / 0.30)) * max(0.0, min(1.0, (2.36 - y) / 0.25))
    x += (crease + rocker_cut) * y_fade
    return (s * x, y, z)

def hood_power_dome(y, u):
    """Iconic E92 M3 raised central power dome bulge on the hood."""
    # Active along Y = -1.92..-0.68, |u| <= 0.34
    if y < -1.95 or y > -0.64:
        return 0.0
    # Longitudinal smooth envelope
    ty_front = max(0.0, min(1.0, (y + 1.94) / 0.28))
    ty_rear = max(0.0, min(1.0, (-0.66 - y) / 0.18))
    env_y = (ty_front ** 2 * (3 - 2 * ty_front)) * (ty_rear ** 2 * (3 - 2 * ty_rear))
    # Slightly narrower toward the front nose
    half_u = 0.24 + 0.10 * max(0.0, min(1.0, (y + 1.90) / 1.10))
    au = abs(u)
    if au >= half_u:
        return 0.0
    tu = 1.0 - (au / half_u) ** 2
    # Crisp shoulder ridge + domed center (+40 mm peak)
    return 0.040 * env_y * (tu ** 1.35)

def top_pt(y, u, with_dome=False):
    w, sh, d, _sill = prof(y)
    z = sh + (d - sh) * ((1.0 - u * u) ** 0.78)
    if with_dome:
        z += hood_power_dome(y, u)
    return (u * w, y, z)

# Sleek E92 Coupe greenhouse profile: (y, half_width, center_roof_z)
CABIN = [
    (-0.68, 0.720, 0.945),  # Windscreen base (swept forward)
    (-0.36, 0.665, 1.175),  # Raked A-pillar mid
    (-0.02, 0.600, 1.382),  # Windscreen header
    ( 0.36, 0.585, 1.424),  # Roof peak (exact 1424 mm spec!)
    ( 0.74, 0.580, 1.404),  # Rear roof arc
    ( 0.98, 0.600, 1.355),  # Rear screen header
    ( 1.34, 0.655, 1.185),  # Fastback rear screen mid
    ( 1.68, 0.715, 0.975),  # Rear screen base at trunk deck
]

def cap_pt(y, u):
    w, h = interp(CABIN, y)
    return (u * w, y, h - 0.068 * u * u)

def build_body_shell(lod):
    N = 32 if lod == "near" else 14
    T = 12 if lod == "near" else 6

    # 1. Body side panels (RF/LF front fender, R/L door, RR/LR rear quarter, R/L rocker)
    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        f_pref = "LF" if s > 0 else "RF"
        r_pref = "LR" if s > 0 else "RR"
        for name, a, b in (
            (f"{f_pref} front fender", -2.14, -0.64),
            (f"{side_name} door", -0.635, 0.76),
            (f"{r_pref} rear quarter", 0.765, 2.41),
        ):
            ys = seq(a, b, N)
            make_grid(name, [[side_pt(y, z, s) for z in seq(arch_z(y), prof(y)[1], T)] for y in ys], role=1, thick=0.004)
        # Sculpted M3 side skirt / rocker
        make_grid(
            f"{side_name} rocker",
            [[(side_pt(y, z, s)[0] + s * (0.014 if z < 0.23 else 0.004), y, z) for z in seq(0.185, 0.275, 4)] for y in seq(-0.98, 0.97, N)],
            role=1, thick=0.008
        )
        # Exact unchanged wheel arch lips (0 mm arch raise!)
        for pref, cy, r in ((f_pref, FRONT_Y, 0.395), (r_pref, REAR_Y, 0.405)):
            pts = []
            for a in seq(0.0, pi, 32 if lod == "near" else 18):
                y = cy + r * cos(a)
                z = 0.340 + r * sin(a)
                pts.append(side_pt(y, z, s))
            make_tube(f"{pref} rolled arch lip", pts, 0.007, role=1, sides=10 if lod == "near" else 6)

    # 2. Hood with M3 Power Dome & flush hood vents + Rear trunk deck with subtle lip
    make_grid("hood", [[top_pt(y, u, with_dome=True) for u in seq(-1.0, 1.0, T * 2)] for y in seq(-2.15, -0.62, N)], role=1, thick=0.005)
    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        # Flush recessed M3 hood vents flanking the power dome
        vx = s * 0.40
        vz = top_pt(-0.96, vx / prof(-0.96)[0], with_dome=False)[2] + 0.002
        make_box(f"{side_name} hood vent", (vx, -0.96, vz), (0.115, 0.175, 0.012), role=16, bevel=0.004, rot_x=0.14)
        for dy in (-0.045, 0.0, 0.045):
            make_tube(f"{side_name} hood vent fin", [(vx - 0.045, -0.96 + dy, vz + 0.007), (vx + 0.045, -0.96 + dy, vz + 0.007)], 0.0035, role=3, sides=6)

    make_grid("rear deck", [[top_pt(y, u) for u in seq(-1.0, 1.0, T * 2)] for y in seq(1.66, 2.41, N // 2)], role=1, thick=0.005)
    make_tube("trunk lip spoiler", [tuple(Vector(top_pt(2.35, u)) + Vector((0, 0.015, 0.014))) for u in seq(-0.84, 0.84, 24)], 0.015, role=1, sides=8)

    # 3. Sculpted M3 Front Bumper (curved wrap, three large intakes, integrated fogs, NO boxy blocks)
    # Upper bumper bridge & curved wrap
    w_f, sh_f, _d_f, sl_f = prof(-2.185)
    b_rows = []
    for q, z, y_off in (
        (0.00, 0.175, -0.010),  # Low M3 chin lip
        (0.20, 0.230, -0.018),
        (0.45, 0.390, -0.022),  # Mid bumper bar
        (0.75, 0.530, -0.015),  # Below kidneys / headlights
        (1.00, sh_f,   0.000),
    ):
        row = []
        for u in seq(-1.0, 1.0, T * 2):
            x = (sl_f + (w_f - sl_f) * q) * u
            # Smooth BMW E92 nose plan-view curve (sweeps back toward outer corners)
            y = -2.185 + y_off + 0.165 * (u * u) * (1.0 - 0.15 * q)
            row.append((x, y, z))
        b_rows.append(row)
    make_grid("front bumper", b_rows, role=1, thick=0.006)
    # Lower front chin splitter accent (dark trim)
    make_tube("front chin splitter", [((sl_f * 0.96) * u, -2.198 + 0.160 * u * u, 0.172) for u in seq(-0.96, 0.96, 24)], 0.010, role=3, sides=8)

    # Three large recessed M3 bumper intakes
    # Center wide trapezoidal intake (|X| <= 0.355, Z = 0.205..0.375)
    make_box("front center intake cavity", (0.0, -2.172, 0.290), (0.710, 0.075, 0.170), role=16, bevel=0.014)
    for z in (0.245, 0.290, 0.335):
        make_tube("front center intake bar", [(-0.345, -2.206, z), (0.345, -2.206, z)], 0.005, role=3, sides=6)

    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        # Vertical sculpted splitter pillar separating center & outer intakes
        make_box(f"{side_name} bumper intake pillar", (s * 0.395, -2.175, 0.290), (0.075, 0.065, 0.185), role=1, bevel=0.016, rot_z=s * 0.12)
        # Outer large brake / oil-cooler intake (swept with bumper corner)
        make_box(f"{side_name} front outer intake", (s * 0.595, -2.115, 0.290), (0.305, 0.085, 0.160), role=16, bevel=0.014, rot_z=-s * 0.28)
        make_tube(
            f"{side_name} outer intake vane",
            [(s * 0.455, -2.155, 0.285), (s * 0.725, -2.070, 0.285)],
            0.006, role=3, sides=6
        )
        if INCLUDE_BUMPER_FOGS:
            # Sleek flush-integrated fog light projector tucked in outer intake corner
            make_ell(f"{side_name} bumper fog bezel", (s * 0.680, -2.088, 0.315), (0.036, 0.022, 0.028), role=14, segs=14, rings=8)
            make_ell(f"{side_name} bumper fog lens",  (s * 0.682, -2.096, 0.315), (0.026, 0.012, 0.020), role=8,  segs=14, rings=8)

    # 4. BMW E92 Twin Kidney Grille (horizontal rounded-trapezoid, chrome surround, vertical slats)
    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        cx = s * 0.172
        cz = 0.595
        rx, rz = 0.138, 0.074
        k_pts = []
        for a in seq(0.0, 2 * pi, 36 if lod == "near" else 20):
            # Rounded-trapezoid BMW kidney profile (wider top, angled inner bottom)
            ca, sa = cos(a), sin(a)
            squircle = (abs(ca) ** 2.6 + abs(sa) ** 2.6) ** (-1.0 / 2.6)
            lx = rx * ca * squircle * (1.0 + 0.08 * sa)
            lz = rz * sa * squircle
            px = cx + lx
            py = -2.198 + 0.155 * (px / 0.76) ** 2
            k_pts.append((px, py, cz + lz))
        make_tube(f"{side_name} kidney surround", k_pts, 0.0085, role=6, sides=8 if lod == "near" else 6, caps=False)
        # Recessed dark kidney cavity
        make_ell(f"{side_name} kidney cavity", (cx, -2.182 + 0.155 * (cx / 0.76) ** 2, cz), (rx * 0.96, 0.022, rz * 0.94), role=16, segs=18, rings=10)
        # 10 slim vertical kidney slats
        for i in range(-4, 5):
            dx = i * 0.026
            frac = min(0.95, abs(dx) / rx)
            h = rz * 0.88 * sqrt(max(0.0, 1.0 - frac ** 2.6))
            px = cx + dx
            py = -2.197 + 0.155 * (px / 0.76) ** 2
            make_tube(f"{side_name} kidney slat", [(px, py, cz - h), (px, py, cz + h)], 0.0032, role=3, sides=6)

    # 5. Swept-Back E92 Angel-Eye Twin Halo-Ring Headlights
    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        # Dark sculpted optic housing following nose-to-fender sweep
        h_verts = [
            (s * 0.355, -2.142, 0.565),
            (s * 0.545, -2.092, 0.558),
            (s * 0.725, -2.005, 0.578),
            (s * 0.800, -1.895, 0.655),
            (s * 0.735, -1.945, 0.685),
            (s * 0.545, -2.055, 0.668),
            (s * 0.365, -2.125, 0.652),
        ]
        make_mesh(f"{side_name} headlamp housing", h_verts, [(0, 1, 2, 3, 4, 5, 6)], role=14, smooth=False)
        # Clear tinted outer headlamp glass slightly proud of housing
        g_verts = [(x + s * 0.004, y - 0.012, z) for (x, y, z) in h_verts]
        make_mesh(f"{side_name} headlamp lens", g_verts, [(0, 1, 2, 3, 4, 5, 6)], role=2, smooth=False)
        # Twin Angel-Eye Halo Rings + Projectors
        for idx, (ax, ay, az, ar) in enumerate((
            (0.455, -2.122, 0.612, 0.039),
            (0.595, -2.068, 0.618, 0.043),
        )):
            # Projector optic inside halo
            make_ell(f"{side_name} projector {idx+1}", (s * ax, ay + 0.006, az), (ar * 0.75, 0.016, ar * 0.75), role=15, segs=14, rings=8)
            # Crisp Angel-Eye halo ring (tilted to follow bumper sweep)
            ring_pts = []
            for a in seq(0.0, 2 * pi, 28 if lod == "near" else 16):
                lx = ar * cos(a)
                lz = ar * sin(a)
                px = s * ax + lx
                py = ay + (0.34 * s * lx)
                ring_pts.append((px, py, az + lz))
            make_tube(f"{side_name} angel eye {idx+1}", ring_pts, 0.0042, role=8, sides=6, caps=False)
        # Upper LED eyebrow + amber outer corner marker
        make_tube(
            f"{side_name} headlamp brow",
            [(s * 0.375, -2.132, 0.652), (s * 0.560, -2.068, 0.668), (s * 0.750, -1.948, 0.678)],
            0.0045, role=8, sides=6
        )
        make_ell(f"{side_name} headlamp amber corner", (s * 0.745, -1.965, 0.630), (0.025, 0.042, 0.024), role=13, segs=10, rings=6)

    # 6. Rear Bumper, L-Shaped Tail Lights & Inboard Quad Exhaust
    w_r, sh_r, _d_r, sl_r = prof(2.429)
    rb_rows = []
    for q, z, y_off in (
        (0.00, 0.215, -0.010),
        (0.28, 0.355,  0.004),
        (0.62, 0.585,  0.012),
        (0.85, 0.765,  0.005),
        (1.00, sh_r,   0.000),
    ):
        row = []
        for u in seq(-1.0, 1.0, T * 2):
            x = (sl_r + (w_r - sl_r) * q) * u
            y = 2.429 + y_off - 0.135 * (u * u) * (1.0 - 0.25 * q)
            row.append((x, y, z))
        rb_rows.append(row)
    make_grid("rear bumper", rb_rows, role=1, thick=0.006)

    # Sculpted dark rear diffuser & inboard M3 quad exhaust (matching P0039878.JPG)
    make_box("rear diffuser", (0.0, 2.385, 0.275), (0.94, 0.11, 0.135), role=19, bevel=0.020)
    make_box("rear diffuser center arch", (0.0, 2.405, 0.315), (0.58, 0.06, 0.055), role=16, bevel=0.010)
    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        for idx, ex in enumerate((0.245, 0.340)):
            px = s * ex
            make_tube(f"{side_name} exhaust tip {idx+1}", [(px, 2.26, 0.252), (px, 2.438, 0.252)], 0.039, role=6, sides=20 if lod == "near" else 12)
            make_ell(f"{side_name} exhaust bore {idx+1}", (px, 2.440, 0.252), (0.031, 0.005, 0.031), role=16, segs=14, rings=6)

    # E92 L-Shaped Wrap-Around Tail Lights (role 9 red + subtle clear reverse bar + LED bars)
    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        # Outer quarter section (taller) + stepped inner trunk section (L-shape!)
        tv = [
            (s * 0.345, 2.416, 0.838),  # inner top
            (s * 0.560, 2.392, 0.844),  # mid top
            (s * 0.775, 2.320, 0.842),  # outer rear top
            (s * 0.835, 2.185, 0.835),  # quarter wrap front top
            (s * 0.828, 2.180, 0.735),  # quarter wrap front bottom
            (s * 0.762, 2.325, 0.728),  # outer rear bottom
            (s * 0.555, 2.398, 0.735),  # L-step bottom
            (s * 0.545, 2.400, 0.768),  # L-step inner riser
            (s * 0.345, 2.418, 0.772),  # inner bottom
        ]
        make_mesh(f"{side_name} tail lens", tv, [(0, 1, 2, 3, 4, 5, 6, 7, 8)], role=9, smooth=False)
        # Clear reverse-light strip on inner lower edge
        rv = [
            (s * 0.355, 2.420, 0.768),
            (s * 0.535, 2.404, 0.765),
            (s * 0.535, 2.405, 0.742),
            (s * 0.355, 2.421, 0.745),
        ]
        make_mesh(f"{side_name} tail reverse lens", rv, [(0, 1, 2, 3)], role=2, smooth=False)
        # Dual horizontal illuminated LED light-guide bars
        for zbar in (0.790, 0.818):
            make_tube(
                f"{side_name} tail LED bar",
                [(s * 0.365, 2.424, zbar), (s * 0.560, 2.400, zbar), (s * 0.768, 2.330, zbar - 0.004), (s * 0.828, 2.195, zbar - 0.010)],
                0.0045, role=9, sides=6
            )

    # 7. E92 Coupe Greenhouse, Roofline, Fastback Rear Window, Hofmeister Kink & Chrome Surrounds
    for name, a, b, role in (
        ("windscreen", -0.68, -0.02, 2),
        ("carbon roof", -0.02, 0.98, 4),
        ("rear screen", 0.98, 1.68, 2),
    ):
        make_grid(name, [[cap_pt(y, u) for u in seq(-1.0, 1.0, T * 2)] for y in seq(a, b, N // 2)], role=role, thick=0.004)
    # Shark-fin roof antenna
    make_box("roof shark fin", (0.0, 0.88, 1.410), (0.036, 0.145, 0.052), role=1, bevel=0.012, rot_x=-0.18)

    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        def lower(y):
            return (s * (prof(y)[0] - 0.068), y, prof(y)[1] + 0.008)
        def upper(y):
            return cap_pt(y, s)

        # Door glass (-0.55..0.58)
        d_rows = []
        for y in seq(-0.55, 0.58, N // 2):
            A, B = Vector(lower(y)), Vector(upper(y))
            d_rows.append([tuple(A.lerp(B, t)) for t in seq(0.03, 0.97, 8)])
        make_grid(f"{side_name} door glass", d_rows, role=2, thick=0.004)

        # Quarter glass with authentic BMW Hofmeister Kink at rear corner!
        # Lower edge ends at Y=1.18; mid-height bulges back to Y=1.31 before hooking forward!
        q_rows = []
        n_t = 8
        for ti, t in enumerate(seq(0.03, 0.97, n_t)):
            # Rear Y boundary as function of vertical fraction t (0=bottom, 1=top)
            # Hofmeister kink: hooks forward near t=0.0..0.25, reaches farthest back around t=0.35, then sweeps smoothly forward along roofline to t=1.0
            kink_y = 1.18 + 0.13 * sin(min(1.0, t / 0.42) * pi * 0.5) - 0.25 * (max(0.0, t - 0.35) / 0.65) ** 1.35
            row = []
            for u in seq(0.0, 1.0, max(6, N // 4)):
                y = 0.635 + (kink_y - 0.635) * u
                A, B = Vector(lower(y)), Vector(upper(y))
                row.append(tuple(A.lerp(B, t)))
            q_rows.append(row)
        make_grid(f"{side_name} quarter glass", q_rows, role=2, thick=0.004)

        # A-pillar (body colour), slim B-pillar (gloss black), wide sculpted C-pillar (body colour with Hofmeister kink edge!)
        make_grid(
            f"{side_name} A pillar",
            [[tuple(Vector(lower(y)).lerp(Vector(upper(y)), t)) for t in seq(0.0, 1.0, 8)] for y in seq(-0.68, -0.54, 6)],
            role=1, thick=0.009
        )
        make_grid(
            f"{side_name} B pillar",
            [[tuple(Vector(lower(y)).lerp(Vector(upper(y)), t)) for t in seq(0.0, 1.0, 8)] for y in seq(0.575, 0.640, 4)],
            role=3, thick=0.008
        )
        c_rows = []
        for t in seq(0.0, 1.0, 8):
            kink_y = 1.18 + 0.13 * sin(min(1.0, t / 0.42) * pi * 0.5) - 0.25 * (max(0.0, t - 0.35) / 0.65) ** 1.35
            rear_y = 1.68 - 0.70 * t  # aligns with raked rear screen edge (1.68 at bottom -> 0.98 at top)
            row = []
            for u in seq(0.0, 1.0, 6):
                y = kink_y + (rear_y - kink_y) * u
                A, B = Vector(lower(y)), Vector(upper(y))
                row.append(tuple(A.lerp(B, t)))
            c_rows.append(row)
        make_grid(f"{side_name} C pillar", c_rows, role=1, thick=0.010)

        # Continuous Chrome Window Surround (role 6) tracing beltline -> A-pillar -> roof -> Hofmeister kink!
        chrome_loop = []
        for y in seq(-0.56, 1.18, 22):
            chrome_loop.append(lower(y))
        for t in seq(0.0, 1.0, 10):
            kink_y = 1.18 + 0.13 * sin(min(1.0, t / 0.42) * pi * 0.5) - 0.25 * (max(0.0, t - 0.35) / 0.65) ** 1.35
            chrome_loop.append(tuple(Vector(lower(kink_y)).lerp(Vector(upper(kink_y)), t)))
        for y in seq(0.98, -0.02, 16):
            chrome_loop.append(upper(y))
        for y in seq(-0.04, -0.56, 10):
            chrome_loop.append(upper(y))
        chrome_loop.append(lower(-0.56))
        make_tube(f"{side_name} chrome window surround", chrome_loop, 0.0085, role=6, sides=8 if lod == "near" else 6, caps=False)

        # Door shut lines
        for y in (-0.635, 0.76):
            make_tube(f"{side_name} shut line", [(side_pt(y, z, s)[0] + s * 0.001, y, z) for z in seq(0.28, prof(y)[1] - 0.01, 10)], 0.0025, role=5, sides=6)

        # Sleek body-coloured door handle aligned on the side character crease
        hz = 0.255 + 0.79 * (prof(0.42)[1] - 0.255)
        hx = abs(side_pt(0.42, hz, s)[0]) + 0.008
        make_box(f"{side_name} door handle", (s * hx, 0.42, hz), (0.024, 0.148, 0.026), role=1, bevel=0.008)
        make_box(f"{side_name} door handle recess", (s * (hx - 0.010), 0.42, hz), (0.012, 0.130, 0.032), role=3, bevel=0.004)

        # Flush M Side Gill on front fender (recessed dark vent + slim chrome M bar + side indicator)
        gz = 0.255 + 0.78 * (prof(-0.82)[1] - 0.255)
        gx = abs(side_pt(-0.82, gz, s)[0]) - 0.002
        make_box(f"{side_name} M fender gill recess", (s * gx, -0.82, gz), (0.018, 0.175, 0.044), role=16, bevel=0.006)
        make_box(f"{side_name} M fender gill chrome bar", (s * (gx + 0.008), -0.82, gz + 0.004), (0.010, 0.165, 0.009), role=6, bevel=0.002)
        make_box(f"{side_name} M fender gill indicator", (s * (gx + 0.009), -0.78, gz + 0.004), (0.010, 0.052, 0.008), role=8, bevel=0.002)

        # Authentic E92 M3 Aerodynamic Double-Stalk Mirror (sleek proportions)
        for dy, dz in ((-0.022, -0.010), (0.034, 0.012)):
            make_tube(
                f"{side_name} mirror stalk",
                [(s * 0.755, -0.45 + dy, 0.960 + dz), (s * 0.875, -0.41 + dy * 0.6, 1.015 + dz * 0.4)],
                0.010, role=1, sides=8
            )
        make_ell(f"{side_name} mirror housing", (s * 0.915, -0.415, 1.022), (0.052, 0.088, 0.042), role=1, segs=18, rings=10)
        make_ell(f"{side_name} mirror glass",   (s * 0.918, -0.336, 1.022), (0.044, 0.007, 0.033), role=6, segs=14, rings=8)

def build_cabin_and_floor(lod):
    """Build cabin with M1 +X LHD steering wheel/column/binnacle, rear floor cutout & 4 wheel arch liners."""
    # Rear floor with symmetric rear cutouts (|X| <= 0.605 for Y=1.025..1.145)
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

    # 4 cosmetic wheel arch liners (role 5, group 0), strictly inside outer arches
    segs = 28 if lod == "near" else 14
    liner_specs = [
        ("RR wheel arch liner", -1, REAR_Y,  0.340, 0.615, 0.770, 0.790, 0.405, 0.398, 0.245),
        ("LR wheel arch liner",  1, REAR_Y,  0.340, 0.615, 0.770, 0.790, 0.405, 0.398, 0.245),
        ("RF wheel arch liner", -1, FRONT_Y, 0.340, 0.560, 0.765, 0.785, 0.392, 0.388, 0.245),
        ("LF wheel arch liner",  1, FRONT_Y, 0.340, 0.560, 0.765, 0.785, 0.392, 0.388, 0.245),
    ]
    for name, s, cy, cz, x_in, x_mid, x_out, r_main, r_out, z_bot in liner_specs:
        t_thick = 0.003
        rings_x = [x_in, x_mid, x_out]
        rings_r = [r_main, r_main, r_out]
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

    # Cabin seats, dash, console & +X LHD steering wheel
    make_box("dash", (0.0, -0.31, 0.84), (1.36, 0.30, 0.22), role=22, bevel=0.05)
    make_box("center console", (0.0, 0.17, 0.56), (0.26, 0.87, 0.25), role=22, bevel=0.03)
    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        x = s * 0.37
        make_box(f"{side_name} seat cushion", (x, 0.31, 0.54), (0.46, 0.48, 0.15), role=22, bevel=0.04)
        make_box(f"{side_name} seatback",     (x, 0.56, 0.83), (0.44, 0.15, 0.58), role=22, bevel=0.04, rot_x=0.13)
        make_ell(f"{side_name} headrest",     (x, 0.60, 1.15), (0.135, 0.082, 0.105), role=22, segs=14, rings=8)
        make_box(f"{side_name} rear seat",    (x, 1.06, 0.60), (0.48, 0.36, 0.16), role=22, bevel=0.04)
        make_box(f"{side_name} rear back",    (x, 1.25, 0.81), (0.48, 0.12, 0.42), role=22, bevel=0.03)

    # +X LHD steering wheel, hub, column, instrument binnacle & gearshift
    sx, sy, sz = 0.370, -0.080, 0.905
    make_tube("steering rim", [(sx + 0.150 * cos(a), sy, sz + 0.150 * sin(a)) for a in seq(0, 2 * pi, 36 if lod == "near" else 20)], 0.015, role=22, sides=8, caps=False)
    for idx, a in enumerate((pi * 0.5, pi * 1.18, pi * 1.82)):
        make_tube(f"steering spoke {idx+1}", [(sx, sy, sz), (sx + 0.145 * cos(a), sy, sz + 0.145 * sin(a))], 0.012, role=6, sides=6)
    make_ell("steering hub", (sx, sy - 0.005, sz), (0.054, 0.022, 0.054), role=3, segs=16, rings=8)
    make_tube("steering column", [(sx, sy - 0.010, sz), (sx, -0.240, sz - 0.030)], 0.036, role=3, sides=12)
    make_box("LHD instrument binnacle", (sx, -0.310, 0.965), (0.34, 0.22, 0.08), role=22, bevel=0.022)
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
    """Build 19-inch BMW Style 220M forged double five-spoke wheels + gloss-black M3 calipers."""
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
        rim = RIM_19_R  # 19-inch Style 220M rim!

        # 1. Low-profile 19-inch tire carcass (245/35 ZR19 front, 265/35 ZR19 rear; same outer radius!)
        pr = [
            (-w * 0.43, rim), (-w * 0.49, r * 0.92), (-w * 0.50, r * 0.975),
            (-w * 0.39, r), (0.0, r), (w * 0.39, r),
            (w * 0.50, r * 0.975), (w * 0.49, r * 0.92), (w * 0.43, rim), (-w * 0.43, rim),
        ]
        make_disk(f"{pref} tyre carcass G{g}", c, pr, role=10, group=g, N=N)

        # 2. Properly mirrored 19-inch alloy barrel (symmetric on -X and +X!)
        x_out = s * w * 0.42
        x_face = s * w * 0.38
        x_in = s * w * 0.28
        barrel_pr = [
            (x_in, 0.228), (x_out, 0.228), (x_out, 0.242),
            (x_face - s * 0.020, 0.242), (x_in, 0.236), (x_in, 0.228),
        ]
        if s > 0:
            barrel_pr = list(reversed(barrel_pr))
        make_disk(f"{pref} alloy barrel", c, barrel_pr, role=7, group=g, N=N)

        # 3. Ventilated brake rotor (role 6)
        make_disk(f"{pref} brake rotor", c, [(-0.018, 0.055), (-0.018, 0.180), (0.018, 0.180), (0.018, 0.055), (-0.018, 0.055)], role=6, group=g, N=N)

        # 4. Recessed Style 220M center hub, 5 lug bolts & roundel cap
        make_ell(f"{pref} wheel hub", (c[0] + x_face - s * 0.018, cy, r), (0.026, 0.062, 0.062), role=7, group=g, segs=18, rings=8)
        make_ell(f"{pref} center cap", (c[0] + x_face + s * 0.004, cy, r), (0.008, 0.032, 0.032), role=3, group=g, segs=16, rings=6)

        # 5. Style 220M Forged Double Five-Spoke (5 pairs of slim sculpted Y-spokes, 10 spokes total)
        # Build all 10 spokes into one clean wheel-spoke mesh per wheel for crisp normals & low object overhead
        sp_verts, sp_faces = [], []
        for k in range(5):
            base_a = 2 * pi * k / 5.0
            # Lug bolt between spoke pairs
            la = base_a + pi / 5.0
            make_ell(f"{pref} lug bolt {k+1}", (c[0] + x_face + s * 0.002, cy + 0.044 * cos(la), r + 0.044 * sin(la)), (0.008, 0.009, 0.009), role=6, group=g, segs=8, rings=5)

            for pair_sign in (-1, 1):
                # Style 220M signature: narrow parallel-to-slightly-flared twin spokes per pair,
                # concave from center hub out to 19" rim lip, slim machined rectangular cross-section!
                stations = [
                    (0.052, pair_sign * 0.24, -0.022, 0.0095, 0.011),  # Hub root
                    (0.115, pair_sign * 0.16, -0.012, 0.0085, 0.010),  # Mid concave
                    (0.180, pair_sign * 0.13,  0.000, 0.0078, 0.009),  # Outer split
                    (0.233, pair_sign * 0.12,  0.004, 0.0072, 0.008),  # Rim lip land
                ]
                v_base = len(sp_verts)
                for rad, da, dx_off, half_w, half_d in stations:
                    ang = base_a + da
                    ca, sa = cos(ang), sin(ang)
                    # Tangential vector in YZ plane: (-sa, ca)
                    ty, tz = -sa, ca
                    px_f = c[0] + x_face + s * (dx_off + half_d)
                    px_b = c[0] + x_face + s * (dx_off - half_d)
                    py = cy + rad * ca
                    pz = r + rad * sa
                    sp_verts.extend([
                        (px_f, py - half_w * ty, pz - half_w * tz),
                        (px_f, py + half_w * ty, pz + half_w * tz),
                        (px_b, py + half_w * ty, pz + half_w * tz),
                        (px_b, py - half_w * ty, pz - half_w * tz),
                    ])
                for si in range(len(stations) - 1):
                    b0 = v_base + si * 4
                    b1 = v_base + (si + 1) * 4
                    for j in range(4):
                        j1 = (j + 1) % 4
                        sp_faces.append((b0 + j, b0 + j1, b1 + j1, b1 + j))
                sp_faces.append((v_base + 3, v_base + 2, v_base + 1, v_base))
                end = v_base + (len(stations) - 1) * 4
                sp_faces.append((end, end + 1, end + 2, end + 3))
        make_mesh(f"{pref} Style 220M spokes", sp_verts, sp_faces, role=7, group=g, smooth=False)

        # 6. Factory Gloss-Black E92 M3 Floating Caliper (role 3) + Cast-Grey Carrier (role 11), fixed groups 5..8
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
    """Single-sided role-28 front & rear plates (8 verts / 4 tris total)."""
    specs = [
        ("front plate", -0.150, 0.150, -2.212, 0.405, 0.507, True),
        ("rear plate",  -0.150, 0.150,  2.444, 0.695, 0.797, False),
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
