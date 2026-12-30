#!/usr/bin/env python3
"""Re-runnable Blender CLI build for BMW E92 M3 Milestone 4 (Blueprint Alignment).

Aligns nose/hood/chin/forward-raked fascia, rounded 4615 mm tail end with flush
L-tail lights, rear seams/reflectors/roundel badge, blueprint-matched side door
gaps/waistline/Hofmeister kink, exact 245/35R19 + 265/35R19 tyre ODs (0 mm arch
or wheel-centre shift), sharp duct lips, and bright angel-eye halo rings.
"""
import argparse, json, math, struct, sys
from math import cos, pi, sin, sqrt
from pathlib import Path
import bpy, bmesh
from mathutils import Matrix, Vector

FRONT_Y = -1.3805
REAR_Y = 1.3805
# Verified OEM 19" Style 220M tyres (BIMMERtips, Tire Rack/rimlist, bmwoemwheelstyles):
# Front 245/35 R19 -> OD 654.1 mm (R = 0.32705 m); Rear 265/35 R19 -> OD 668.1 mm (R = 0.33405 m)
FRONT_R = 0.3271
REAR_R = 0.3341
RIM_19_R = 0.2413
INCLUDE_BUMPER_FOGS = False  # Factory E92 M3 brake/oil cooling ducts, no fog lights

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
        2:  mat("Tinted clear glass", (.08, .11, .13), .02, .08, trans=.86),
        3:  mat("black trim", (.018, .020, .024), .42, .25),
        4:  mat("carbon fibre", (.024, .030, .034), .50, .24),
        5:  mat("rubber seals", (.016, .018, .019), .00, .56),
        6:  mat("polished chrome", (.72, .75, .78), .96, .14),
        7:  mat("forged alloy", (.56, .58, .60), .90, .22),
        8:  mat("white LED", (.98, .99, .95), .05, .15, 6.0),
        9:  mat("red tail lens", (.56, .016, .010), .18, .18, .55),
        10: mat("tyre", (.018, .019, .020), .00, .82),
        11: mat("cast brake caliper", (.19, .21, .23), .75, .36),
        13: mat("amber", (.95, .32, .015), .20, .20, .75),
        14: mat("optic housing", (.024, .026, .032), .40, .20),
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
# M4 BLUEPRINT-ALIGNED E92 M3 PROFILE (4615 mm L, 1804 mm W, 1424 mm H, 2761 mm WB)
# Fixed wheel datum: FRONT_Y = -1.3805, REAR_Y = +1.3805
# Front nose tip Y = -2.185, Rear tail tip Y = +2.430 -> 4615.0 mm EXACT!
# Lowered nose/hood leading edge + lowered rear trunk trailing edge per blueprint!
# (y, x_half_max, shoulder_z, center_deck_z, sill_x)
# =====================================================================
PROFILE = [
    (-2.185, 0.540, 0.525, 0.555, 0.490),  # Low blueprint nose tip (Z ~ 525 mm)
    (-2.060, 0.760, 0.655, 0.690, 0.680),  # Steeply dropping hood nose
    (-1.820, 0.858, 0.768, 0.805, 0.758),  # Front fender corner
    (-1.380, 0.882, 0.852, 0.892, 0.778),  # Front axle M3 flare (1804 mm with crease!)
    (-0.920, 0.852, 0.895, 0.932, 0.752),  # Rear of front fender
    (-0.780, 0.844, 0.910, 0.945, 0.746),  # Cowl / door front seam
    ( 0.050, 0.834, 0.932, 0.958, 0.742),  # Mid door
    ( 0.580, 0.852, 0.948, 0.968, 0.754),  # Blueprint front door rear edge!
    ( 1.380, 0.882, 0.965, 0.985, 0.776),  # Rear axle M3 haunch flare (1804 mm!)
    ( 1.960, 0.850, 0.968, 0.990, 0.752),  # Rear glass base -> short trunk start
    ( 2.240, 0.790, 0.948, 0.968, 0.710),  # Short tapered trunk
    ( 2.340, 0.730, 0.920, 0.940, 0.665),  # Lowered blueprint trunk trailing edge!
    ( 2.430, 0.610, 0.800, 0.820, 0.560),  # Rounded tail end (Y = +2.430 -> 4615 mm exact!)
]

def prof(y):
    return interp(PROFILE, y)

def arch_z(y):
    """Exact unchanged outer wheel-arch line (0 mm move, 0 mm raise vs V1/M1/M2/M3)."""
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
    x = sill + (w - sill) * (sin(q * pi * 0.53) ** 0.55)
    # Blueprint-aligned crisp BMW side character (waist) crease from front arch to tail light
    crease_q = 0.81
    crease = 0.018 * math.exp(-((q - crease_q) / 0.038) ** 2)
    rocker_cut = -0.014 * math.exp(-((q - 0.16) / 0.060) ** 2)
    y_fade = smoothstep(-2.04, -1.78, y) * smoothstep(2.36, 2.15, y)
    x += (crease + rocker_cut) * y_fade
    return (s * x, y, z)

def hood_power_dome(y, u):
    """Iconic E92 M3 hood power dome with crisp left/right flanking ridges."""
    if y < -1.96 or y > -0.74:
        return 0.0
    env_y = smoothstep(-1.95, -1.68, y) * smoothstep(-0.75, -0.92, y)
    half_u = 0.21 + 0.11 * smoothstep(-1.90, -0.82, y)
    au = abs(u)
    if au >= half_u + 0.06:
        return 0.0
    dome = 0.042 * (1.0 - smoothstep(half_u * 0.72, half_u + 0.015, au))
    ridge = 0.012 * math.exp(-((au - half_u * 0.86) / 0.024) ** 2)
    return env_y * (dome + ridge)

def top_pt(y, u, with_dome=False):
    w, sh, d, _sill = prof(y)
    z = sh + (d - sh) * ((1.0 - u * u) ** 0.76)
    if with_dome:
        z += hood_power_dome(y, u)
    return (u * w, y, z)

# Blueprint-aligned E92 Coupe Greenhouse
CABIN = [
    (-0.78, 0.722, 0.945),  # Raked windscreen base
    (-0.44, 0.668, 1.168),  # Raked A-pillar mid
    (-0.08, 0.602, 1.362),  # Windscreen header
    ( 0.24, 0.588, 1.415),  # Front roof arch
    ( 0.54, 0.584, 1.424),  # Roof peak (exact 1424 mm!)
    ( 0.86, 0.584, 1.410),  # Rear roof crown
    ( 1.08, 0.598, 1.372),  # Rear glass header
    ( 1.38, 0.635, 1.268),  # Gentle fastback rear glass
    ( 1.68, 0.676, 1.132),  # Lower rear glass
    ( 1.96, 0.718, 0.990),  # Rear glass base -> short trunk!
]

def cap_pt(y, u):
    w, h = interp(CABIN, y)
    return (u * w, y, h - 0.062 * u * u)

def build_body_shell(lod):
    N = 36 if lod == "near" else 16
    T = 14 if lod == "near" else 7

    # 1. Body side panels (blueprint door gaps: front door -0.78..+0.58!)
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
            make_grid(name, [[side_pt(y, z, s) for z in seq(arch_z(y), prof(y)[1], T)] for y in ys], role=1, thick=0.004)
        make_grid(
            f"{side_name} rocker",
            [[(side_pt(y, z, s)[0] + s * (0.015 if z < 0.22 else 0.004), y, z) for z in seq(0.160, 0.275, 4)] for y in seq(-0.98, 0.97, N)],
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

    # 2. Lowered Hood with Crisp Power Dome Ridges & Vents + Lowered Short Trunk with Lip Spoiler
    make_grid("hood", [[top_pt(y, u, with_dome=True) for u in seq(-1.0, 1.0, T * 2)] for y in seq(-2.155, -0.78, N)], role=1, thick=0.005)
    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        vx = s * 0.40
        vz = top_pt(-1.05, vx / prof(-1.05)[0], with_dome=False)[2] + 0.003
        make_box(f"{side_name} hood vent", (vx, -1.05, vz), (0.115, 0.170, 0.012), role=16, bevel=0.004, rot_x=0.12)
        for dy in (-0.045, 0.0, 0.045):
            make_tube(f"{side_name} hood vent fin", [(vx - 0.044, -1.05 + dy, vz + 0.007), (vx + 0.044, -1.05 + dy, vz + 0.007)], 0.0035, role=3, sides=6)

    # Short trunk deck lowered to blueprint trailing edge (Y = 1.95..2.34, Z ~ 0.94 m!)
    make_grid("rear deck", [[top_pt(y, u) for u in seq(-1.0, 1.0, T * 2)] for y in seq(1.95, 2.34, max(8, N // 3))], role=1, thick=0.005)
    make_tube("trunk lip spoiler", [tuple(Vector(top_pt(2.33, u)) + Vector((0, 0.014, 0.014))) for u in seq(-0.84, 0.84, 28)], 0.014, role=1, sides=8)

    # 3. Forward-Raked E92 Front Bumper: Lowered Chin (Z=140 mm!), Sharp 3D Cavities, NO Fog Lights
    def front_base_xy(u, z):
        au = abs(u)
        # Forward-raked BMW E92 nose: upper nose crest at Y=-2.185, lower chin tucks gently back to Y=-2.162!
        rake = -0.024 * smoothstep(0.14, 0.56, z)
        y = -2.161 + rake + 0.135 * (au ** 2.10)
        w_fend = abs(side_pt(-2.04, max(0.255, min(prof(-2.04)[1], z)), 1)[0])
        x = math.copysign(w_fend * (sin(au * pi * 0.5) ** 0.86), u)
        return x, y

    def front_cavity_depth(u, z):
        """Sharp-edged 3D cavities for 3 lower intakes, twin kidneys & swept headlight buckets."""
        au = abs(u)
        d = 0.0
        # Central wide trapezoidal M3 intake (sharp 0.025 transitions!)
        if au < 0.39 and 0.160 < z < 0.340:
            m_u = 1.0 - smoothstep(0.355, 0.39, au)
            m_z = smoothstep(0.160, 0.180, z) * (1.0 - smoothstep(0.320, 0.340, z))
            d = max(d, 0.070 * m_u * m_z)
        # Outer brake/oil cooling ducts (sharp transitions!)
        if 0.47 < au < 0.83 and 0.165 < z < 0.330:
            m_u = smoothstep(0.47, 0.495, au) * (1.0 - smoothstep(0.80, 0.83, au))
            m_z = smoothstep(0.165, 0.185, z) * (1.0 - smoothstep(0.310, 0.330, z))
            d = max(d, 0.068 * m_u * m_z)
        # Twin kidney recesses
        if 0.03 < au < 0.36 and 0.450 < z < 0.580:
            m_u = smoothstep(0.03, 0.06, au) * (1.0 - smoothstep(0.32, 0.36, au))
            m_z = smoothstep(0.450, 0.475, z) * (1.0 - smoothstep(0.555, 0.580, z))
            d = max(d, 0.048 * m_u * m_z)
        # Swept headlight 3D buckets
        z_hl_bot = 0.460 + 0.075 * smoothstep(0.55, 0.92, au)
        z_hl_top = 0.580 + 0.085 * smoothstep(0.55, 0.92, au)
        if 0.40 < au < 0.93 and z_hl_bot - 0.015 < z < z_hl_top + 0.015:
            m_u = smoothstep(0.40, 0.44, au) * (1.0 - smoothstep(0.88, 0.93, au))
            m_z = smoothstep(z_hl_bot - 0.015, z_hl_bot + 0.010, z) * (1.0 - smoothstep(z_hl_top - 0.010, z_hl_top + 0.015, z))
            d = max(d, 0.054 * m_u * m_z)
        return d

    nu_f = 48 if lod == "near" else 24
    nz_f = 24 if lod == "near" else 12
    fb_rows = []
    for zi in range(nz_f + 1):
        fz = zi / nz_f
        row = []
        for ui in range(nu_f + 1):
            u = -1.0 + 2.0 * ui / nu_f
            z_top_eff = top_pt(-2.155, u)[2] + 0.012
            z = 0.140 + (z_top_eff - 0.140) * fz  # Chin lowered 28 mm to Z=140 mm!
            x, y = front_base_xy(u, z)
            if fz < 0.10:
                y += 0.014 * (1.0 - fz / 0.10)
            y += front_cavity_depth(u, z)
            row.append((x, y, z))
        fb_rows.append(row)
    make_grid("front bumper", fb_rows, role=1, thick=0.006, smooth=True)
    make_tube("front chin splitter", [(*front_base_xy(u, 0.142), 0.139) for u in seq(-0.92, 0.92, 28)], 0.009, role=3, sides=8)

    # Dark recessed backing liners + SHARP intake frame lips around all 3 ducts!
    c_in = [[(front_base_xy(u, z)[0], front_base_xy(u, z)[1] + 0.058, z) for u in seq(-0.36, 0.36, 10)] for z in seq(0.175, 0.325, 4)]
    make_grid("front center intake cavity", c_in, role=16, thick=0.006, smooth=False)
    for z in (0.212, 0.250, 0.288):
        make_tube("front center intake bar", [(front_base_xy(u, z)[0], front_base_xy(u, z)[1] + 0.030, z) for u in seq(-0.35, 0.35, 10)], 0.0045, role=3, sides=6)
    # Sharp perimeter lip around center intake
    c_lip = (
        [(front_base_xy(u, 0.172)[0], front_base_xy(u, 0.172)[1] + 0.006, 0.172) for u in seq(-0.37, 0.37, 12)]
        + [(front_base_xy(0.37, z)[0], front_base_xy(0.37, z)[1] + 0.006, z) for z in seq(0.172, 0.328, 4)]
        + [(front_base_xy(u, 0.328)[0], front_base_xy(u, 0.328)[1] + 0.006, 0.328) for u in seq(0.37, -0.37, 12)]
        + [(front_base_xy(-0.37, z)[0], front_base_xy(-0.37, z)[1] + 0.006, z) for z in seq(0.328, 0.172, 4)]
    )
    make_tube("center intake sharp lip", c_lip, 0.0065, role=3, sides=6, caps=False)

    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        o_in = [[(front_base_xy(s * u, z)[0], front_base_xy(s * u, z)[1] + 0.056, z) for u in seq(0.49, 0.80, 8)] for z in seq(0.180, 0.315, 4)]
        make_grid(f"{side_name} brake cooling duct", o_in, role=16, thick=0.006, smooth=False)
        make_tube(f"{side_name} duct divider vane", [(front_base_xy(s * u, 0.248)[0], front_base_xy(s * u, 0.248)[1] + 0.026, 0.248) for u in seq(0.50, 0.79, 8)], 0.006, role=3, sides=6)
        o_lip = (
            [(front_base_xy(s * u, 0.178)[0], front_base_xy(s * u, 0.178)[1] + 0.006, 0.178) for u in seq(0.485, 0.805, 8)]
            + [(front_base_xy(s * 0.805, z)[0], front_base_xy(s * 0.805, z)[1] + 0.006, z) for z in seq(0.178, 0.318, 4)]
            + [(front_base_xy(s * u, 0.318)[0], front_base_xy(s * u, 0.318)[1] + 0.006, 0.318) for u in seq(0.805, 0.485, 8)]
            + [(front_base_xy(s * 0.485, z)[0], front_base_xy(s * 0.485, z)[1] + 0.006, z) for z in seq(0.318, 0.178, 4)]
        )
        make_tube(f"{side_name} duct sharp lip", o_lip, 0.0065, role=3, sides=6, caps=False)

    # 4. BMW E92 Twin Kidney Grilles + Front Nose BMW Roundel Badge
    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        cx_u, cz = s * 0.185, 0.515
        rx_u, rz = 0.140, 0.056
        k_pts = []
        for a in seq(0.0, 2 * pi, 36 if lod == "near" else 20):
            ca, sa = cos(a), sin(a)
            sq = (abs(ca) ** 2.6 + abs(sa) ** 2.6) ** (-1.0 / 2.6)
            u = cx_u + rx_u * ca * sq * (1.0 + 0.08 * sa)
            pz = cz + rz * sa * sq
            px, py = front_base_xy(u, pz)
            k_pts.append((px, py + 0.006, pz))
        make_tube(f"{side_name} kidney surround", k_pts, 0.008, role=6, sides=8 if lod == "near" else 6, caps=False)
        kx, ky = front_base_xy(cx_u, cz)
        make_ell(f"{side_name} kidney cavity", (kx, ky + 0.036, cz), (0.125, 0.015, 0.050), role=16, segs=18, rings=10)
        for i in range(-4, 5):
            du = i * 0.028
            frac = min(0.95, abs(du) / rx_u)
            h = rz * 0.86 * sqrt(max(0.0, 1.0 - frac ** 2.6))
            px, py = front_base_xy(cx_u + du, cz)
            make_tube(f"{side_name} kidney slat", [(px, py + 0.014, cz - h), (px, py + 0.014, cz + h)], 0.0032, role=3, sides=6)

    # Front nose BMW roundel badge
    make_ell("front badge ring",  (0.0, -2.142, 0.602), (0.038, 0.038, 0.008), role=6, segs=18, rings=6)
    make_ell("front badge inner", (0.0, -2.142, 0.607), (0.032, 0.032, 0.005), role=3, segs=16, rings=6)

    # 5. Swept-Back E92 Headlights with BRIGHT Angel-Eye Twin Halo Rings (existing role 8!)
    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        hl_rows = []
        for u in seq(0.45, 0.88, 6):
            z0 = 0.470 + 0.075 * smoothstep(0.55, 0.90, u)
            z1 = 0.570 + 0.085 * smoothstep(0.55, 0.90, u)
            px, py = front_base_xy(s * u, 0.52)
            hl_rows.append([(px, py + 0.042, z0), (px, py + 0.042, z1)])
        make_grid(f"{side_name} headlamp housing", hl_rows, role=14, thick=0.006, smooth=False)
        gl_rows = []
        for u in seq(0.44, 0.89, 6):
            z0 = 0.468 + 0.075 * smoothstep(0.55, 0.90, u)
            z1 = 0.574 + 0.085 * smoothstep(0.55, 0.90, u)
            px, py = front_base_xy(s * u, 0.52)
            gl_rows.append([(px, py + 0.003, z0), (px, py + 0.003, z1)])
        make_grid(f"{side_name} headlamp lens", gl_rows, role=2, thick=0.003, smooth=True)

        # Brighter, slightly thicker Angel-Eye Halo Rings positioned cleanly forward inside cavity!
        for idx, (au, az, ar) in enumerate(((0.55, 0.522, 0.036), (0.71, 0.544, 0.040))):
            px, py = front_base_xy(s * au, az)
            make_ell(f"{side_name} projector {idx+1}", (px, py + 0.028, az), (ar * 0.72, 0.014, ar * 0.72), role=15, segs=14, rings=8)
            ring_pts = []
            for a in seq(0.0, 2 * pi, 28 if lod == "near" else 16):
                lx = ar * cos(a)
                lz = ar * sin(a)
                rx_p = px + lx
                ry_p = py + 0.011 + 0.30 * s * lx
                ring_pts.append((rx_p, ry_p, az + lz))
            make_tube(f"{side_name} angel eye {idx+1}", ring_pts, 0.0058, role=8, sides=8 if lod == "near" else 6, caps=False)
        brow_pts = []
        for u in seq(0.46, 0.87, 8):
            z1 = 0.568 + 0.084 * smoothstep(0.55, 0.90, u)
            px, py = front_base_xy(s * u, z1)
            brow_pts.append((px, py + 0.011, z1))
        make_tube(f"{side_name} headlamp brow", brow_pts, 0.0055, role=8, sides=6)
        ax, ay = front_base_xy(s * 0.85, 0.592)
        make_ell(f"{side_name} headlamp amber corner", (ax, ay + 0.018, 0.592), (0.020, 0.034, 0.020), role=13, segs=10, rings=6)

    # 6. Rounded 4615 mm Rear End, Flush L-Shaped Tail Lights, Bumper Seams, Reflectors & BMW Badge
    def rear_base_xy(u, z):
        au = abs(u)
        # Rounded tail profile in BOTH plan view AND side elevation (converging to Y=+2.430 -> 4615 mm exact!)
        z_curve = -0.045 * ((z - 0.58) / 0.36) ** 2  # rounds upper trunk & lower valance inward!
        y = 2.430 + z_curve - 0.145 * (au ** 2.15)
        w_qtr = abs(side_pt(2.28, max(0.255, min(prof(2.28)[1], z)), 1)[0])
        x = math.copysign(w_qtr * (sin(au * pi * 0.5) ** 0.86), u)
        return x, y

    rb_rows = []
    for zi in range(16):
        fz = zi / 15.0
        row = []
        for ui in range(nu_f + 1):
            u = -1.0 + 2.0 * ui / nu_f
            z_top = top_pt(2.34, u)[2]
            z = 0.215 + (z_top - 0.215) * fz
            x, y = rear_base_xy(u, z)
            if abs(u) < 0.26 and 0.65 < z < 0.80:
                m_u = 1.0 - smoothstep(0.20, 0.26, abs(u))
                m_z = smoothstep(0.65, 0.68, z) * (1.0 - smoothstep(0.77, 0.80, z))
                y -= 0.020 * m_u * m_z
            row.append((x, y, z))
        rb_rows.append(row)
    make_grid("rear bumper", rb_rows, role=1, thick=0.006, smooth=True)

    # Flush L-Shaped Tail Lights contoured directly onto rounded rear body surface (+3 mm flush!)
    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        # Outer quarter section (u = 0.68..1.00, Z = 0.72..0.855) + Inner trunk L-bar (u = 0.42..0.70, Z = 0.77..0.850)
        outer_grid = []
        for z in seq(0.725, 0.855, 4):
            row = []
            for u in seq(0.68, 1.00, 6):
                rx, ry = rear_base_xy(s * u, z)
                row.append((rx + s * 0.002, ry + 0.004, z))
            # Wrap slightly onto rear quarter side panel
            row.append((side_pt(2.19, z, s)[0] + s * 0.004, 2.19, z))
            outer_grid.append(row)
        make_grid(f"{side_name} tail lens outer", outer_grid, role=9, thick=0.003, smooth=True)

        inner_grid = []
        for z in seq(0.775, 0.850, 3):
            row = [(rear_base_xy(s * u, z)[0], rear_base_xy(s * u, z)[1] + 0.004, z) for u in seq(0.42, 0.70, 5)]
            inner_grid.append(row)
        make_grid(f"{side_name} tail lens inner", inner_grid, role=9, thick=0.003, smooth=True)

        rev_grid = []
        for z in seq(0.745, 0.775, 2):
            row = [(rear_base_xy(s * u, z)[0], rear_base_xy(s * u, z)[1] + 0.005, z) for u in seq(0.43, 0.68, 4)]
            rev_grid.append(row)
        make_grid(f"{side_name} tail reverse lens", rev_grid, role=2, thick=0.003, smooth=True)

        # Horizontal LED light-guide bars flush on lens
        for zbar in (0.798, 0.830):
            pts = [(rear_base_xy(s * u, zbar)[0], rear_base_xy(s * u, zbar)[1] + 0.007, zbar) for u in seq(0.44, 1.00, 8)]
            pts.append((side_pt(2.20, zbar, s)[0] + s * 0.006, 2.20, zbar))
            make_tube(f"{side_name} tail LED bar", pts, 0.0038, role=9, sides=6)

        # Lower rear bumper red reflector (flush!)
        ref_g = [[(rear_base_xy(s * u, z)[0], rear_base_xy(s * u, z)[1] + 0.004, z) for u in seq(0.72, 0.90, 4)] for z in seq(0.415, 0.442, 2)]
        make_grid(f"{side_name} rear reflector", ref_g, role=9, thick=0.003, smooth=False)

        # Rear bumper-to-quarter shut seam
        make_tube(
            f"{side_name} rear bumper seam",
            [(side_pt(y, 0.65, s)[0] + s * 0.002, y, 0.65 + 0.06 * smoothstep(2.00, 2.28, y)) for y in seq(1.98, 2.28, 8)],
            0.0025, role=5, sides=6
        )

    # Trunk lid horizontal + U-shaped shut seam & centered BMW Rear Roundel Badge
    trunk_seam = (
        [(rear_base_xy(u, 0.62)[0], rear_base_xy(u, 0.62)[1] + 0.004, 0.62) for u in seq(-0.62, 0.62, 16)]
    )
    make_tube("rear trunk lower seam", trunk_seam, 0.0028, role=5, sides=6)
    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        make_tube(
            f"{side_name} trunk vertical seam",
            [(rear_base_xy(s * 0.62, z)[0], rear_base_xy(s * 0.62, z)[1] + 0.004, z) for z in seq(0.62, 0.92, 8)],
            0.0028, role=5, sides=6
        )
    bx, by = rear_base_xy(0.0, 0.855)
    make_ell("rear badge ring",  (bx, by + 0.005, 0.855), (0.038, 0.008, 0.038), role=6, segs=18, rings=6)
    make_ell("rear badge inner", (bx, by + 0.009, 0.855), (0.031, 0.005, 0.031), role=3, segs=16, rings=6)
    make_ell("rear badge core",  (bx, by + 0.011, 0.855), (0.020, 0.004, 0.020), role=8, segs=14, rings=6)

    # Sculpted dark rear diffuser & enlarged inboard quad exhaust (flush with 4615 mm tail)
    make_box("rear diffuser", (0.0, 2.360, 0.275), (0.98, 0.11, 0.145), role=19, bevel=0.020)
    make_box("rear diffuser center arch", (0.0, 2.382, 0.320), (0.58, 0.06, 0.055), role=16, bevel=0.010)
    for s in (-1, 1):
        side_name = "L" if s > 0 else "R"
        for idx, ex in enumerate((0.250, 0.360)):
            px = s * ex
            make_tube(f"{side_name} exhaust tip {idx+1}", [(px, 2.24, 0.255), (px, 2.430, 0.255)], 0.045, role=6, sides=22 if lod == "near" else 12)
            make_ell(f"{side_name} exhaust bore {idx+1}", (px, 2.431, 0.255), (0.036, 0.005, 0.036), role=16, segs=14, rings=6)

    # 7. Blueprint-Aligned E92 Coupe Greenhouse, Door Gaps, Hofmeister Kink & Chrome Surrounds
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

        # Blueprint-aligned door glass & raked B-pillar (door rear edge at Y=0.58!)
        d_rows = []
        for t in seq(0.03, 0.97, 8):
            b_y = 0.56 + 0.11 * t
            row = [tuple(Vector(lower(-0.65 + (b_y + 0.65) * u)).lerp(Vector(upper(-0.65 + (b_y + 0.65) * u)), t)) for u in seq(0.0, 1.0, max(8, N // 3))]
            d_rows.append(row)
        make_grid(f"{side_name} door glass", d_rows, role=2, thick=0.004)

        # Blueprint-aligned BMW Hofmeister Kink (crisp forward hook at Y~1.33 over rear axle)
        def kink_rear_y(t):
            return 1.24 + 0.145 * sin(min(1.0, t / 0.36) * pi * 0.5) - 0.36 * (max(0.0, t - 0.30) / 0.70) ** 1.32

        q_rows = []
        for t in seq(0.03, 0.97, 8):
            b_y = 0.62 + 0.11 * t
            ky = kink_rear_y(t)
            row = [tuple(Vector(lower(b_y + (ky - b_y) * u)).lerp(Vector(upper(b_y + (ky - b_y) * u)), t)) for u in seq(0.0, 1.0, max(6, N // 4))]
            q_rows.append(row)
        make_grid(f"{side_name} quarter glass", q_rows, role=2, thick=0.004)

        make_grid(
            f"{side_name} A pillar",
            [[tuple(Vector(lower(y)).lerp(Vector(upper(y)), t)) for t in seq(0.0, 1.0, 8)] for y in seq(-0.78, -0.64, 6)],
            role=1, thick=0.009
        )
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

        # Blueprint-aligned door shut lines (front -0.775, rear +0.58)
        for y in (-0.775, 0.58):
            make_tube(f"{side_name} shut line", [(side_pt(y, z, s)[0] + s * 0.001, y, z) for z in seq(0.28, prof(y)[1] - 0.01, 10)], 0.0025, role=5, sides=6)

        # Door handle aligned on blueprint waist crease just ahead of Y=0.58 door gap!
        hz = 0.255 + 0.81 * (prof(0.36)[1] - 0.255)
        hx = abs(side_pt(0.36, hz, s)[0]) + 0.008
        make_box(f"{side_name} door handle", (s * hx, 0.36, hz), (0.024, 0.148, 0.026), role=1, bevel=0.008)
        make_box(f"{side_name} door handle recess", (s * (hx - 0.010), 0.36, hz), (0.012, 0.130, 0.032), role=3, bevel=0.004)

        # Flush M Side Gill on front fender
        gz = 0.255 + 0.79 * (prof(-0.95)[1] - 0.255)
        gx = abs(side_pt(-0.95, gz, s)[0]) - 0.002
        make_box(f"{side_name} M fender gill recess", (s * gx, -0.95, gz), (0.018, 0.175, 0.044), role=16, bevel=0.006)
        make_box(f"{side_name} M fender gill chrome bar", (s * (gx + 0.008), -0.95, gz + 0.004), (0.010, 0.165, 0.009), role=6, bevel=0.002)
        make_box(f"{side_name} M fender gill indicator", (s * (gx + 0.009), -0.91, gz + 0.004), (0.010, 0.052, 0.008), role=8, bevel=0.002)

        # E92 M3 Aerodynamic Double-Stalk Mirror
        for dy, dz in ((-0.022, -0.010), (0.034, 0.012)):
            make_tube(
                f"{side_name} mirror stalk",
                [(s * 0.755, -0.54 + dy, 0.968 + dz), (s * 0.875, -0.50 + dy * 0.6, 1.022 + dz * 0.4)],
                0.010, role=1, sides=8
            )
        make_ell(f"{side_name} mirror housing", (s * 0.915, -0.505, 1.030), (0.052, 0.088, 0.042), role=1, segs=18, rings=10)
        make_ell(f"{side_name} mirror glass",   (s * 0.918, -0.426, 1.030), (0.044, 0.007, 0.033), role=6, segs=14, rings=8)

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
    """Build two-tone diamond-cut 19" Style 220M wheels with exact 245/35R19 & 265/35R19 tyres."""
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
        make_ell(f"{pref} wheel hub", (c[0] + x_face - s * 0.018, cy, r), (0.026, 0.062, 0.062), role=11, group=g, segs=18, rings=8)
        make_ell(f"{pref} center cap", (c[0] + x_face + s * 0.004, cy, r), (0.008, 0.032, 0.032), role=3, group=g, segs=16, rings=6)

        dark_v, dark_f, face_v, face_f = [], [], [], []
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
    """Single-sided role-28 front & rear plates (8 verts / 4 tris total), ZERO clip."""
    specs = [
        ("front plate", -0.150, 0.150, -2.198, 0.350, 0.440, True),
        ("rear plate",  -0.150, 0.150,  2.425, 0.675, 0.770, False),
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
