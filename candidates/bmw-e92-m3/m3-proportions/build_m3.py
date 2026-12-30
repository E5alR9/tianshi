#!/usr/bin/env python3
"""Re-runnable Blender CLI build for BMW E92 M3 Milestone 3 (Proportions & 3D Cavities).

Fixes overall E92 proportions aligned to BMW factory blueprint/press photos
(4615 mm length, 2761 mm wheelbase datum, 1804 mm coupe body width, 1424 mm height),
keeps wheel centers and outer wheel-arch line strictly unchanged (0 mm move/raise),
recesses headlights and 3 front intakes as real 3D cavities (INCLUDE_BUMPER_FOGS=False),
rounds bumper corners, sharpens power-dome ridges & side character crease,
fixes front plate clip, enlarges/extends quad exhaust tips, and builds two-tone
diamond-cut 19-inch Style 220M wheels using existing roles only.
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
RIM_19_R = 0.2413          # 19-inch Style 220M rim radius (241.3 mm)
INCLUDE_BUMPER_FOGS = False  # OEM E92 M3 factory design: brake/oil cooling ducts, no fog lights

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
# E92 M3 BLUEPRINT-ALIGNED BODY PROFILE (4615 mm L, 1804 mm W, 1424 mm H, 2761 mm WB)
# Fixed wheel datum: FRONT_Y = -1.3805, REAR_Y = +1.3805
# Front overhang ~800 mm (Y=-2.180), Rear overhang ~1050 mm (Y=+2.430)
# (y, x_half_max, shoulder_z, center_deck_z, sill_x)
# =====================================================================
PROFILE = [
    (-2.180, 0.560, 0.560, 0.595, 0.500),  # Rounded low BMW nose tip!
    (-2.060, 0.765, 0.695, 0.725, 0.685),  # Steeply sloping hood nose
    (-1.820, 0.865, 0.805, 0.835, 0.765),  # Front fender corner
    (-1.380, 0.902, 0.870, 0.905, 0.790),  # Front axle M3 flare (1804 mm width!)
    (-0.920, 0.862, 0.910, 0.945, 0.760),  # Rear of front fender
    (-0.740, 0.848, 0.925, 0.960, 0.750),  # Cowl / raked A-pillar base
    ( 0.050, 0.836, 0.942, 0.968, 0.745),  # Mid door
    ( 0.760, 0.864, 0.962, 0.980, 0.760),  # Rear quarter lead-in
    ( 1.380, 0.902, 0.985, 1.000, 0.785),  # Rear axle M3 haunch flare (1804 mm!)
    ( 1.960, 0.862, 0.990, 1.015, 0.760),  # Rear glass base -> short trunk start
    ( 2.260, 0.805, 0.975, 0.995, 0.720),  # Short sculpted trunk
    ( 2.380, 0.745, 0.940, 0.960, 0.675),  # Trunk trailing edge
    ( 2.430, 0.640, 0.860, 0.880, 0.590),  # Rounded rear bumper wrap
]

def prof(y):
    return interp(PROFILE, y)

def arch_z(y):
    """Exact unchanged outer wheel-arch line (0 mm move, 0 mm raise vs V1/M1/M2)."""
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
    # Sculpted E92 tumblehome
    x = sill + (w - sill) * (sin(q * pi * 0.53) ** 0.55)
    # Crisp BMW E92 side character (waist) crease (narrower, sharper stamped sheet-metal ridge!)
    crease_q = 0.80
    crease = 0.020 * math.exp(-((q - crease_q) / 0.042) ** 2)
    # Secondary lower shadow crease above side skirt
    rocker_cut = -0.015 * math.exp(-((q - 0.16) / 0.065) ** 2)
    y_fade = smoothstep(-2.06, -1.78, y) * smoothstep(2.38, 2.16, y)
    x += (crease + rocker_cut) * y_fade
    return (s * x, y, z)

def hood_power_dome(y, u):
    """Iconic E92 M3 hood power dome with CRISP left/right flanking ridges."""
    if y < -1.96 or y > -0.72:
        return 0.0
    env_y = smoothstep(-1.95, -1.68, y) * smoothstep(-0.73, -0.90, y)
    half_u = 0.21 + 0.11 * smoothstep(-1.90, -0.82, y)
    au = abs(u)
    if au >= half_u + 0.06:
        return 0.0
    # Flat-topped central dome + crisp stamped character ridges along both edges!
    dome = 0.042 * (1.0 - smoothstep(half_u * 0.72, half_u + 0.015, au))
    ridge = 0.011 * math.exp(-((au - half_u * 0.86) / 0.026) ** 2)
    return env_y * (dome + ridge)

def top_pt(y, u, with_dome=False):
    w, sh, d, _sill = prof(y)
    z = sh + (d - sh) * ((1.0 - u * u) ** 0.76)
    if with_dome:
        z += hood_power_dome(y, u)
    return (u * w, y, z)

# =====================================================================
# BLUEPRINT-ALIGNED E92 COUPE GREENHOUSE (Taller, Rearward-Shifted, Longer Rear Glass, Short Trunk!)
# (y, half_width, center_roof_z)
# =====================================================================
CABIN = [
    (-0.78, 0.725, 0.960),  # Raked windscreen base at cowl
    (-0.44, 0.670, 1.175),  # Long raked A-pillar mid
    (-0.08, 0.605, 1.365),  # Windscreen header
    ( 0.24, 0.590, 1.416),  # Front roof arch
    ( 0.54, 0.585, 1.424),  # Roof peak (exact 1424 mm!) shifted rearward!
    ( 0.86, 0.585, 1.412),  # High rear roof crown
    ( 1.08, 0.600, 1.375),  # Rear glass header
    ( 1.38, 0.638, 1.275),  # Gentle fastback rear glass mid-upper
    ( 1.68, 0.680, 1.148),  # Gentle fastback rear glass mid-lower
    ( 1.96, 0.722, 1.015),  # Rear glass base -> leaving SHORT ~38 cm trunk!
]

def cap_pt(y, u):
    w, h = interp(CABIN, y)
    return (u * w, y, h - 0.062 * u * u)

def build_body_shell(lod):
    N = 36 if lod == "near" else 16
    T = 14 if lod == "near" else 7

    # 1. Body side panels (continuous fender -> door -> rear quarter + rounded front/rear bumper wraps)
    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        f_pref = "LF" if s > 0 else "RF"
        r_pref = "LR" if s > 0 else "RR"
        for name, a, b in (
            (f"{f_pref} front fender", -2.04, -0.74),
            (f"{side_name} door", -0.735, 0.74),
            (f"{r_pref} rear quarter", 0.745, 2.34),
        ):
            ys = seq(a, b, N)
            make_grid(name, [[side_pt(y, z, s) for z in seq(arch_z(y), prof(y)[1], T)] for y in ys], role=1, thick=0.004)
        # Sculpted M3 side skirt / rocker
        make_grid(
            f"{side_name} rocker",
            [[(side_pt(y, z, s)[0] + s * (0.015 if z < 0.23 else 0.004), y, z) for z in seq(0.180, 0.275, 4)] for y in seq(-0.98, 0.97, N)],
            role=1, thick=0.008
        )
        # Exact unchanged outer wheel arch lips (0 mm move, 0 mm raise!)
        for pref, cy, r in ((f_pref, FRONT_Y, 0.395), (r_pref, REAR_Y, 0.405)):
            pts = []
            for a in seq(0.0, pi, 32 if lod == "near" else 18):
                y = cy + r * cos(a)
                z = 0.340 + r * sin(a)
                pts.append(side_pt(y, z, s))
            make_tube(f"{pref} rolled arch lip", pts, 0.007, role=1, sides=10 if lod == "near" else 6)

    # 2. Hood with Crisp Power Dome Ridges & Flanking Vents + Short Trunk Deck with Crisp Lip Spoiler
    make_grid("hood", [[top_pt(y, u, with_dome=True) for u in seq(-1.0, 1.0, T * 2)] for y in seq(-2.06, -0.74, N)], role=1, thick=0.005)
    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        vx = s * 0.40
        vz = top_pt(-1.04, vx / prof(-1.04)[0], with_dome=False)[2] + 0.003
        make_box(f"{side_name} hood vent", (vx, -1.04, vz), (0.115, 0.170, 0.012), role=16, bevel=0.004, rot_x=0.12)
        for dy in (-0.045, 0.0, 0.045):
            make_tube(f"{side_name} hood vent fin", [(vx - 0.044, -1.04 + dy, vz + 0.007), (vx + 0.044, -1.04 + dy, vz + 0.007)], 0.0035, role=3, sides=6)

    # Short E92 M3 trunk deck (Y = 1.95..2.38, ~43 cm!) + crisp trailing-edge lip spoiler
    make_grid("rear deck", [[top_pt(y, u) for u in seq(-1.0, 1.0, T * 2)] for y in seq(1.95, 2.38, max(8, N // 3))], role=1, thick=0.005)
    make_tube("trunk lip spoiler", [tuple(Vector(top_pt(2.35, u)) + Vector((0, 0.018, 0.018))) for u in seq(-0.86, 0.86, 28)], 0.016, role=1, sides=8)

    # 3. Rounded E92 M3 Front Bumper with REAL 3D RECESSED CAVITIES (3 Intakes + Twin Headlight Buckets + Twin Kidneys)
    # No fog lights (INCLUDE_BUMPER_FOGS = False -> factory brake/oil cooling ducts!)
    def front_base_xy(u, z):
        # Smooth organic rounded nose plan-view: nose center at Y=-2.180, wrapping tangentially back to front fender at Y=-2.040!
        au = abs(u)
        y = -2.180 + 0.140 * (au ** 2.15)
        w_fend = abs(side_pt(-2.04, max(0.255, min(prof(-2.04)[1], z)), 1)[0])
        # Smooth elliptical plan-view corner rounding
        x = math.copysign(w_fend * (sin(au * pi * 0.5) ** 0.86), u)
        return x, y

    def front_cavity_depth(u, z):
        """Returns +Y inward 3D cavity recess depth (m) for the 3 intakes, headlights & kidneys."""
        au = abs(u)
        d = 0.0
        # Central wide trapezoidal M3 intake (|u| <= 0.37, z = 0.195..0.355)
        if au < 0.39 and 0.185 < z < 0.365:
            m_u = 1.0 - smoothstep(0.32, 0.39, au)
            m_z = smoothstep(0.185, 0.215, z) * (1.0 - smoothstep(0.335, 0.365, z))
            d = max(d, 0.068 * m_u * m_z)
        # Outer brake/oil cooling duct intakes (0.48 <= |u| <= 0.80, z = 0.200..0.345)
        if 0.45 < au < 0.83 and 0.190 < z < 0.355:
            m_u = smoothstep(0.45, 0.51, au) * (1.0 - smoothstep(0.76, 0.83, au))
            m_z = smoothstep(0.190, 0.220, z) * (1.0 - smoothstep(0.325, 0.355, z))
            d = max(d, 0.065 * m_u * m_z)
        # Twin kidney grille recesses (0.04 <= |u| <= 0.34, z = 0.485..0.605)
        if 0.03 < au < 0.36 and 0.475 < z < 0.615:
            m_u = smoothstep(0.03, 0.07, au) * (1.0 - smoothstep(0.31, 0.36, au))
            m_z = smoothstep(0.475, 0.505, z) * (1.0 - smoothstep(0.585, 0.615, z))
            d = max(d, 0.048 * m_u * m_z)
        # Swept-back headlight 3D buckets (0.42 <= |u| <= 0.90, z = 0.495..0.635 rising outward)
        z_hl_bot = 0.495 + 0.075 * smoothstep(0.55, 0.92, au)
        z_hl_top = 0.615 + 0.085 * smoothstep(0.55, 0.92, au)
        if 0.40 < au < 0.93 and z_hl_bot - 0.02 < z < z_hl_top + 0.02:
            m_u = smoothstep(0.40, 0.46, au) * (1.0 - smoothstep(0.86, 0.93, au))
            m_z = smoothstep(z_hl_bot - 0.02, z_hl_bot + 0.015, z) * (1.0 - smoothstep(z_hl_top - 0.015, z_hl_top + 0.02, z))
            d = max(d, 0.058 * m_u * m_z)
        return d

    nu_f = 44 if lod == "near" else 22
    nz_f = 22 if lod == "near" else 12
    fb_rows = []
    for zi in range(nz_f + 1):
        fz = zi / nz_f
        row = []
        for ui in range(nu_f + 1):
            u = -1.0 + 2.0 * ui / nu_f
            z_top = top_pt(-2.06, u)[2]
            # Smooth nose crown drop from hood (-2.06) to bumper lip (-2.18)
            z_top_eff = 0.595 + (z_top - 0.595) * (abs(u) ** 1.35)
            z = 0.168 + (z_top_eff - 0.168) * fz
            x, y = front_base_xy(u, z)
            # Subtle chin tuck & rounded upper nose
            if fz < 0.12:
                y += 0.018 * (1.0 - fz / 0.12)
            elif fz > 0.88:
                y += 0.024 * ((fz - 0.88) / 0.12) ** 1.5
            y += front_cavity_depth(u, z)
            row.append((x, y, z))
        fb_rows.append(row)
    make_grid("front bumper", fb_rows, role=1, thick=0.006, smooth=True)
    # Lower chin lip splitter accent
    make_tube("front chin splitter", [(*front_base_xy(u, 0.170), 0.166) for u in seq(-0.92, 0.92, 28)], 0.009, role=3, sides=8)

    # Dark recessed backing liners inside the 3 real 3D front bumper intake cavities
    c_in = [[(front_base_xy(u, z)[0], front_base_xy(u, z)[1] + 0.056, z) for u in seq(-0.34, 0.34, 10)] for z in seq(0.205, 0.345, 4)]
    make_grid("front center intake cavity", c_in, role=16, thick=0.006, smooth=False)
    for z in (0.240, 0.278, 0.316):
        make_tube("front center intake bar", [(front_base_xy(u, z)[0], front_base_xy(u, z)[1] + 0.032, z) for u in seq(-0.33, 0.33, 10)], 0.0045, role=3, sides=6)

    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        o_in = [[(front_base_xy(s * u, z)[0], front_base_xy(s * u, z)[1] + 0.052, z) for u in seq(0.49, 0.78, 8)] for z in seq(0.210, 0.335, 4)]
        make_grid(f"{side_name} brake cooling duct", o_in, role=16, thick=0.006, smooth=False)
        make_tube(f"{side_name} duct divider vane", [(front_base_xy(s * u, 0.272)[0], front_base_xy(s * u, 0.272)[1] + 0.028, 0.272) for u in seq(0.50, 0.77, 8)], 0.006, role=3, sides=6)

    # 4. BMW E92 Twin Kidney Grilles seated cleanly inside the 3D kidney recesses
    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        cx_u, cz = s * 0.185, 0.545
        rx_u, rz = 0.140, 0.058
        k_pts = []
        for a in seq(0.0, 2 * pi, 36 if lod == "near" else 20):
            ca, sa = cos(a), sin(a)
            sq = (abs(ca) ** 2.6 + abs(sa) ** 2.6) ** (-1.0 / 2.6)
            u = cx_u + rx_u * ca * sq * (1.0 + 0.08 * sa)
            pz = cz + rz * sa * sq
            px, py = front_base_xy(u, pz)
            k_pts.append((px, py + 0.008, pz))
        make_tube(f"{side_name} kidney surround", k_pts, 0.008, role=6, sides=8 if lod == "near" else 6, caps=False)
        kx, ky = front_base_xy(cx_u, cz)
        make_ell(f"{side_name} kidney cavity", (kx, ky + 0.036, cz), (0.125, 0.015, 0.052), role=16, segs=18, rings=10)
        for i in range(-4, 5):
            du = i * 0.028
            frac = min(0.95, abs(du) / rx_u)
            h = rz * 0.86 * sqrt(max(0.0, 1.0 - frac ** 2.6))
            px, py = front_base_xy(cx_u + du, cz)
            make_tube(f"{side_name} kidney slat", [(px, py + 0.016, cz - h), (px, py + 0.016, cz + h)], 0.0032, role=3, sides=6)

    # 5. Swept-Back E92 Angel-Eye Twin Halo-Ring Headlights seated inside real 3D Headlight Buckets
    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        hl_rows = []
        for u in seq(0.45, 0.88, 6):
            z0 = 0.505 + 0.075 * smoothstep(0.55, 0.90, u)
            z1 = 0.605 + 0.085 * smoothstep(0.55, 0.90, u)
            px, py = front_base_xy(s * u, 0.56)
            hl_rows.append([(px, py + 0.044, z0), (px, py + 0.044, z1)])
        make_grid(f"{side_name} headlamp housing", hl_rows, role=14, thick=0.006, smooth=False)
        # Flush outer clear glass cover bridging the 3D bucket opening
        gl_rows = []
        for u in seq(0.44, 0.89, 6):
            z0 = 0.502 + 0.075 * smoothstep(0.55, 0.90, u)
            z1 = 0.608 + 0.085 * smoothstep(0.55, 0.90, u)
            px, py = front_base_xy(s * u, 0.56)
            gl_rows.append([(px, py + 0.004, z0), (px, py + 0.004, z1)])
        make_grid(f"{side_name} headlamp lens", gl_rows, role=2, thick=0.004, smooth=True)

        # Twin Angel-Eye Halo Rings + Projectors nestled inside the recessed 3D cavity!
        for idx, (au, az, ar) in enumerate(((0.55, 0.556, 0.036), (0.71, 0.578, 0.040))):
            px, py = front_base_xy(s * au, az)
            make_ell(f"{side_name} projector {idx+1}", (px, py + 0.034, az), (ar * 0.72, 0.014, ar * 0.72), role=15, segs=14, rings=8)
            ring_pts = []
            for a in seq(0.0, 2 * pi, 28 if lod == "near" else 16):
                lx = ar * cos(a)
                lz = ar * sin(a)
                rx_p = px + lx
                ry_p = py + 0.022 + 0.32 * s * lx
                ring_pts.append((rx_p, ry_p, az + lz))
            make_tube(f"{side_name} angel eye {idx+1}", ring_pts, 0.0044, role=8, sides=6, caps=False)
        # Upper LED eyebrow + amber outer corner marker inside cavity
        brow_pts = []
        for u in seq(0.46, 0.87, 8):
            z1 = 0.602 + 0.084 * smoothstep(0.55, 0.90, u)
            px, py = front_base_xy(s * u, z1)
            brow_pts.append((px, py + 0.018, z1))
        make_tube(f"{side_name} headlamp brow", brow_pts, 0.0048, role=8, sides=6)
        ax, ay = front_base_xy(s * 0.85, 0.625)
        make_ell(f"{side_name} headlamp amber corner", (ax, ay + 0.024, 0.625), (0.020, 0.034, 0.020), role=13, segs=10, rings=6)

    # 6. Rounded Rear Bumper, L-Shaped Tail Lights & Enlarged/Extended Quad Exhaust
    def rear_base_xy(u, z):
        au = abs(u)
        # Smooth organic rear bumper corner wrap: center at Y=2.430, wrapping tangentially back to rear quarter at Y=2.340!
        y = 2.430 - 0.095 * (au ** 2.1)
        w_qtr = abs(side_pt(2.34, max(0.255, min(prof(2.34)[1], z)), 1)[0])
        x = math.copysign(w_qtr * (sin(au * pi * 0.5) ** 0.85), u)
        return x, y

    rb_rows = []
    for zi in range(14):
        fz = zi / 13.0
        row = []
        for ui in range(nu_f + 1):
            u = -1.0 + 2.0 * ui / nu_f
            z_top = top_pt(2.38, u)[2]
            z = 0.215 + (z_top - 0.215) * fz
            x, y = rear_base_xy(u, z)
            # Subtle rear license plate pocket recess (|u| < 0.25, z = 0.68..0.82)
            if abs(u) < 0.26 and 0.67 < z < 0.83:
                m_u = 1.0 - smoothstep(0.20, 0.26, abs(u))
                m_z = smoothstep(0.67, 0.70, z) * (1.0 - smoothstep(0.80, 0.83, z))
                y -= 0.022 * m_u * m_z
            row.append((x, y, z))
        rb_rows.append(row)
    make_grid("rear bumper", rb_rows, role=1, thick=0.006, smooth=True)

    # Sculpted dark rear diffuser & ENLARGED/EXTENDED inboard M3 quad exhaust (90 mm tips protruding clearly!)
    make_box("rear diffuser", (0.0, 2.385, 0.275), (0.98, 0.11, 0.145), role=19, bevel=0.020)
    make_box("rear diffuser center arch", (0.0, 2.408, 0.320), (0.58, 0.06, 0.055), role=16, bevel=0.010)
    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        for idx, ex in enumerate((0.250, 0.360)):
            px = s * ex
            make_tube(f"{side_name} exhaust tip {idx+1}", [(px, 2.25, 0.255), (px, 2.462, 0.255)], 0.045, role=6, sides=22 if lod == "near" else 12)
            make_ell(f"{side_name} exhaust bore {idx+1}", (px, 2.464, 0.255), (0.036, 0.005, 0.036), role=16, segs=14, rings=6)

    # E92 L-Shaped Wrap-Around Tail Lights following rounded rear corner
    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        tv = [
            (s * 0.335, rear_base_xy(s * 0.44, 0.87)[1] + 0.008, 0.875),
            (s * 0.545, rear_base_xy(s * 0.72, 0.87)[1] + 0.008, 0.882),
            (s * 0.730, rear_base_xy(s * 0.96, 0.87)[1] + 0.008, 0.878),
            (side_pt(2.19, 0.87, s)[0] + s * 0.008, 2.190, 0.870),
            (side_pt(2.18, 0.77, s)[0] + s * 0.008, 2.185, 0.770),
            (s * 0.720, rear_base_xy(s * 0.95, 0.76)[1] + 0.008, 0.762),
            (s * 0.540, rear_base_xy(s * 0.71, 0.76)[1] + 0.008, 0.768),
            (s * 0.530, rear_base_xy(s * 0.70, 0.80)[1] + 0.008, 0.802),
            (s * 0.335, rear_base_xy(s * 0.44, 0.80)[1] + 0.008, 0.806),
        ]
        make_mesh(f"{side_name} tail lens", tv, [(0, 1, 2, 3, 4, 5, 6, 7, 8)], role=9, smooth=False)
        rv = [
            (s * 0.345, rear_base_xy(s * 0.45, 0.80)[1] + 0.010, 0.802),
            (s * 0.525, rear_base_xy(s * 0.69, 0.80)[1] + 0.010, 0.799),
            (s * 0.525, rear_base_xy(s * 0.69, 0.77)[1] + 0.010, 0.775),
            (s * 0.345, rear_base_xy(s * 0.45, 0.77)[1] + 0.010, 0.778),
        ]
        make_mesh(f"{side_name} tail reverse lens", rv, [(0, 1, 2, 3)], role=2, smooth=False)
        for zbar in (0.824, 0.854):
            make_tube(
                f"{side_name} tail LED bar",
                [
                    (s * 0.355, rear_base_xy(s * 0.46, zbar)[1] + 0.013, zbar),
                    (s * 0.545, rear_base_xy(s * 0.72, zbar)[1] + 0.013, zbar),
                    (s * 0.725, rear_base_xy(s * 0.96, zbar)[1] + 0.013, zbar - 0.003),
                    (side_pt(2.20, zbar, s)[0] + s * 0.011, 2.200, zbar - 0.008),
                ],
                0.0045, role=9, sides=6
            )

    # 7. Blueprint-Aligned Taller/Rearward E92 Coupe Greenhouse, Long Rear Glass, Hofmeister Kink & Chrome Surrounds
    for name, a, b, role in (
        ("windscreen", -0.78, -0.08, 2),
        ("carbon roof", -0.08, 1.08, 4),
        ("rear screen",  1.08, 1.96, 2),
    ):
        make_grid(name, [[cap_pt(y, u) for u in seq(-1.0, 1.0, T * 2)] for y in seq(a, b, N // 2)], role=role, thick=0.004)
    make_box("roof shark fin", (0.0, 0.96, 1.425), (0.036, 0.145, 0.048), role=1, bevel=0.012, rot_x=-0.16)

    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        def lower(y):
            return (s * (prof(y)[0] - 0.068), y, prof(y)[1] + 0.008)
        def upper(y):
            return cap_pt(y, s)

        # Door glass (-0.64..0.60, with raked B-pillar!)
        d_rows = []
        for t in seq(0.03, 0.97, 8):
            y_front = -0.66 + 0.56 * t * 0.0  # front edge follows A-pillar via lower/upper lerp
            b_y = 0.58 + 0.10 * t  # BMW raked B-pillar leaning slightly back
            row = []
            for u in seq(0.0, 1.0, max(8, N // 3)):
                y = -0.65 + (b_y - (-0.65)) * u
                row.append(tuple(Vector(lower(y)).lerp(Vector(upper(y)), t)))
            d_rows.append(row)
        make_grid(f"{side_name} door glass", d_rows, role=2, thick=0.004)

        # Quarter glass with authentic BMW Hofmeister Kink extending back over rear axle (Y ~ 1.36 m!)
        def kink_rear_y(t):
            return 1.28 + 0.13 * sin(min(1.0, t / 0.40) * pi * 0.5) - 0.34 * (max(0.0, t - 0.34) / 0.66) ** 1.30

        q_rows = []
        for t in seq(0.03, 0.97, 8):
            b_y = 0.64 + 0.10 * t
            ky = kink_rear_y(t)
            row = []
            for u in seq(0.0, 1.0, max(6, N // 4)):
                y = b_y + (ky - b_y) * u
                row.append(tuple(Vector(lower(y)).lerp(Vector(upper(y)), t)))
            q_rows.append(row)
        make_grid(f"{side_name} quarter glass", q_rows, role=2, thick=0.004)

        # A-pillar, raked gloss-black B-pillar, and watertight sculpted C-pillar joining fastback rear glass!
        make_grid(
            f"{side_name} A pillar",
            [[tuple(Vector(lower(y)).lerp(Vector(upper(y)), t)) for t in seq(0.0, 1.0, 8)] for y in seq(-0.78, -0.64, 6)],
            role=1, thick=0.009
        )
        b_rows = []
        for t in seq(0.0, 1.0, 8):
            y0, y1 = 0.575 + 0.10 * t, 0.645 + 0.10 * t
            b_rows.append([tuple(Vector(lower(y)).lerp(Vector(upper(y)), t)) for y in seq(y0, y1, 3)])
        make_grid(f"{side_name} B pillar", b_rows, role=3, thick=0.008)

        c_rows = []
        for t in seq(0.0, 1.0, 10):
            ky = kink_rear_y(t)
            rear_y = 1.96 - 0.88 * t  # Exact rear screen edge from Y=1.96 (t=0) to Y=1.08 (t=1)!
            P_front = Vector(lower(ky)).lerp(Vector(upper(ky)), t)
            P_rear = Vector(cap_pt(rear_y, s)) if t > 0.0 else Vector(lower(rear_y))
            c_rows.append([tuple(P_front.lerp(P_rear, u)) for u in seq(0.0, 1.0, 6)])
        make_grid(f"{side_name} C pillar", c_rows, role=1, thick=0.012)

        # Continuous Chrome Window Surround (role 6) tracing beltline -> Hofmeister kink -> roofline -> raked A-pillar
        chrome_loop = []
        for y in seq(-0.65, 1.28, 24):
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

        # Door shut lines
        for y in (-0.735, 0.74):
            make_tube(f"{side_name} shut line", [(side_pt(y, z, s)[0] + s * 0.001, y, z) for z in seq(0.28, prof(y)[1] - 0.01, 10)], 0.0025, role=5, sides=6)

        # Sleek body-coloured door handle aligned on waist crease
        hz = 0.255 + 0.80 * (prof(0.46)[1] - 0.255)
        hx = abs(side_pt(0.46, hz, s)[0]) + 0.008
        make_box(f"{side_name} door handle", (s * hx, 0.46, hz), (0.024, 0.148, 0.026), role=1, bevel=0.008)
        make_box(f"{side_name} door handle recess", (s * (hx - 0.010), 0.46, hz), (0.012, 0.130, 0.032), role=3, bevel=0.004)

        # Flush M Side Gill on front fender
        gz = 0.255 + 0.79 * (prof(-0.92)[1] - 0.255)
        gx = abs(side_pt(-0.92, gz, s)[0]) - 0.002
        make_box(f"{side_name} M fender gill recess", (s * gx, -0.92, gz), (0.018, 0.175, 0.044), role=16, bevel=0.006)
        make_box(f"{side_name} M fender gill chrome bar", (s * (gx + 0.008), -0.92, gz + 0.004), (0.010, 0.165, 0.009), role=6, bevel=0.002)
        make_box(f"{side_name} M fender gill indicator", (s * (gx + 0.009), -0.88, gz + 0.004), (0.010, 0.052, 0.008), role=8, bevel=0.002)

        # E92 M3 Aerodynamic Double-Stalk Mirror
        for dy, dz in ((-0.022, -0.010), (0.034, 0.012)):
            make_tube(
                f"{side_name} mirror stalk",
                [(s * 0.755, -0.52 + dy, 0.980 + dz), (s * 0.875, -0.48 + dy * 0.6, 1.035 + dz * 0.4)],
                0.010, role=1, sides=8
            )
        make_ell(f"{side_name} mirror housing", (s * 0.915, -0.485, 1.042), (0.052, 0.088, 0.042), role=1, segs=18, rings=10)
        make_ell(f"{side_name} mirror glass",   (s * 0.918, -0.406, 1.042), (0.044, 0.007, 0.033), role=6, segs=14, rings=8)

def build_cabin_and_floor(lod):
    """Build cabin preserving all M1 fixes (+X LHD steering, rear floor cutout, 4 wheel arch liners)."""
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
    """Build TWO-TONE DIAMOND-CUT 19-inch BMW Style 220M wheels (existing bright role 6 + dark role 11/3) + M3 calipers."""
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

        # 1. Low-profile 19-inch tire carcass (same outer radii)
        pr = [
            (-w * 0.43, rim), (-w * 0.49, r * 0.92), (-w * 0.50, r * 0.975),
            (-w * 0.39, r), (0.0, r), (w * 0.39, r),
            (w * 0.50, r * 0.975), (w * 0.49, r * 0.92), (w * 0.43, rim), (-w * 0.43, rim),
        ]
        make_disk(f"{pref} tyre carcass G{g}", c, pr, role=10, group=g, N=N)

        # 2. Two-tone mirrored 19-inch barrel: dark ferric-grey inner barrel (role 11) + diamond-cut bright outer lip ring (role 6)!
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

        lip_pr = [
            (x_out - s * 0.010, 0.232), (x_out, 0.232), (x_out, 0.242), (x_out - s * 0.010, 0.242), (x_out - s * 0.010, 0.232)
        ]
        if s > 0:
            lip_pr = list(reversed(lip_pr))
        make_disk(f"{pref} diamond-cut rim lip", c, lip_pr, role=6, group=g, N=N)

        # 3. Brake rotor (role 7)
        make_disk(f"{pref} brake rotor", c, [(-0.018, 0.055), (-0.018, 0.180), (0.018, 0.180), (0.018, 0.055), (-0.018, 0.055)], role=7, group=g, N=N)

        # 4. Dark recessed hub bowl (role 11) + bright lug bolts (role 6) + gloss-black center cap (role 3)
        make_ell(f"{pref} wheel hub", (c[0] + x_face - s * 0.018, cy, r), (0.026, 0.062, 0.062), role=11, group=g, segs=18, rings=8)
        make_ell(f"{pref} center cap", (c[0] + x_face + s * 0.004, cy, r), (0.008, 0.032, 0.032), role=3, group=g, segs=16, rings=6)

        # 5. Two-Tone Diamond-Cut Style 220M Double Five-Spoke:
        #    - Dark ferric-grey spoke body / inner flanks (role 11)
        #    - Bright machined diamond-cut outer spoke face strip (role 6)
        dark_v, dark_f = [], []
        face_v, face_f = [], []
        for k in range(5):
            base_a = 2 * pi * k / 5.0
            la = base_a + pi / 5.0
            make_ell(f"{pref} lug bolt {k+1}", (c[0] + x_face + s * 0.002, cy + 0.044 * cos(la), r + 0.044 * sin(la)), (0.008, 0.009, 0.009), role=6, group=g, segs=8, rings=5)

            for pair_sign in (-1, 1):
                stations = [
                    (0.052, pair_sign * 0.24, -0.022, 0.0105, 0.011),
                    (0.115, pair_sign * 0.16, -0.012, 0.0095, 0.010),
                    (0.180, pair_sign * 0.13,  0.000, 0.0088, 0.009),
                    (0.233, pair_sign * 0.12,  0.004, 0.0080, 0.008),
                ]
                # Dark inner spoke body (role 11)
                vb = len(dark_v)
                for rad, da, dx_off, hw, hd in stations:
                    ang = base_a + da
                    ca, sa = cos(ang), sin(ang)
                    ty, tz = -sa, ca
                    px_f = c[0] + x_face + s * (dx_off + hd * 0.80)
                    px_b = c[0] + x_face + s * (dx_off - hd)
                    py, pz = cy + rad * ca, r + rad * sa
                    dark_v.extend([
                        (px_f, py - hw * ty, pz - hw * tz),
                        (px_f, py + hw * ty, pz + hw * tz),
                        (px_b, py + hw * ty, pz + hw * tz),
                        (px_b, py - hw * ty, pz - hw * tz),
                    ])
                for si in range(len(stations) - 1):
                    b0, b1 = vb + si * 4, vb + (si + 1) * 4
                    for j in range(4):
                        j1 = (j + 1) % 4
                        dark_f.append((b0 + j, b0 + j1, b1 + j1, b1 + j))
                dark_f.append((vb + 3, vb + 2, vb + 1, vb))
                end = vb + (len(stations) - 1) * 4
                dark_f.append((end, end + 1, end + 2, end + 3))

                # Bright diamond-cut machined outer face plate (role 6, slightly narrower & proud by 2.5 mm!)
                fb = len(face_v)
                for rad, da, dx_off, hw, hd in stations:
                    ang = base_a + da
                    ca, sa = cos(ang), sin(ang)
                    ty, tz = -sa, ca
                    hw_f = hw * 0.72
                    px_f = c[0] + x_face + s * (dx_off + hd + 0.0025)
                    px_b = c[0] + x_face + s * (dx_off + hd * 0.75)
                    py, pz = cy + rad * ca, r + rad * sa
                    face_v.extend([
                        (px_f, py - hw_f * ty, pz - hw_f * tz),
                        (px_f, py + hw_f * ty, pz + hw_f * tz),
                        (px_b, py + hw_f * ty, pz + hw_f * tz),
                        (px_b, py - hw_f * ty, pz - hw_f * tz),
                    ])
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
    """Single-sided role-28 front & rear plates (8 verts / 4 tris total), ZERO clip."""
    # Front bumper nose bridge at Y=-2.180 -> front plate at Y=-2.198 (+18 mm clear!)
    # Rear license plate recess at Y=2.408 -> rear plate at Y=2.426 (+18 mm clear!)
    specs = [
        ("front plate", -0.150, 0.150, -2.198, 0.375, 0.468, True),
        ("rear plate",  -0.150, 0.150,  2.426, 0.700, 0.798, False),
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
