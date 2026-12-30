"""BMW i8 Coupe (2014) v6 Stage 2 — Sculpted 3D quad-topology body shell & exterior details.

Engine coordinates: +X driver left, -Y forward, +Z up.
Strict alignment preserved from Stage 1 / v4:
  Length: 4.689 m (Y in [-2.3445, +2.3445])
  Width:  1.942 m excl. mirrors (rear quarter half-width 0.9705 m)
  Height: 1.293 m (Z in [0.000, 1.293])
  Wheelbase: 2.800 m (front axle Y = -1.400, rear axle Y = +1.400)
  Front outer arch: center (Y=-1.400, Z=0.35150), R = 0.4165 m (unchanged!)
  Rear outer arch:  center (Y=+1.400, Z=0.35075), R = 0.3958 m (unchanged!)
"""
import math
import bpy
import bmesh
from mathutils import Vector

def interp1d(x, xs, ys):
    if x <= xs[0]: return ys[0]
    if x >= xs[-1]: return ys[-1]
    lo, hi = 0, len(xs) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if xs[mid] <= x: lo = mid
        else: hi = mid
    t = (x - xs[lo]) / (xs[hi] - xs[lo])
    n = len(xs)
    def slope(i):
        if i == 0: return (ys[1] - ys[0]) / (xs[1] - xs[0])
        if i == n - 1: return (ys[-1] - ys[-2]) / (xs[-1] - xs[-2])
        m0 = (ys[i] - ys[i - 1]) / (xs[i] - xs[i - 1])
        m1 = (ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i])
        return 0.0 if m0 * m1 <= 0.0 else 2.0 * m0 * m1 / (m0 + m1)
    dx = xs[hi] - xs[lo]
    m0, m1 = slope(lo) * dx, slope(hi) * dx
    t2 = t * t; t3 = t2 * t
    return ((2*t3 - 3*t2 + 1)*ys[lo] + (t3 - 2*t2 + t)*m0 +
            (-2*t3 + 3*t2)*ys[hi] + (t3 - t2)*m1)

def smoothstep(edge0, edge1, x):
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)

def clamp(x, a, b):
    return max(a, min(b, x))

# ---------------------------------------------------------------------------
# Master Blueprint Curves (2014 BMW i8 Coupe, meters, engine coords)
# ---------------------------------------------------------------------------
FA_Y, FA_Z, FA_R = -1.4000, 0.35150, 0.4165
RA_Y, RA_Z, RA_R = +1.4000, 0.35075, 0.3958

_W_YS = [-2.3445, -2.30, -2.20, -2.05, -1.85, -1.65, -1.40, -1.00, -0.50, 0.00, 0.50, 0.90, 1.15, 1.40, 1.65, 1.85, 2.05, 2.22, 2.31, 2.3445]
_W_XS = [ 0.000,   0.46,  0.70,  0.850, 0.918, 0.938, 0.946, 0.942, 0.946, 0.952, 0.956, 0.963, 0.968, 0.9705, 0.968, 0.954, 0.875, 0.720, 0.520, 0.000]

_BELT_YS = [-2.3445, -2.25, -2.05, -1.80, -1.40, -1.00, -0.50, 0.00, 0.50, 0.95, 1.25, 1.50, 1.80, 2.05, 2.25, 2.3445]
_BELT_ZS = [ 0.525,   0.605, 0.700, 0.785, 0.856, 0.875, 0.885, 0.898, 0.915, 0.932, 0.948, 0.940, 0.915, 0.905, 0.885, 0.860]

_CENTER_YS = [-2.3445, -2.20, -1.95, -1.65, -1.35, -1.00, -0.90]
_CENTER_ZS = [ 0.545,   0.648, 0.742, 0.815, 0.860, 0.884, 0.894]

_BOT_YS = [-2.3445, -2.22, -1.95, -1.75, -1.00, -0.50, 0.00, 0.50, 1.00, 1.75, 1.95, 2.15, 2.30, 2.3445]
_BOT_ZS = [ 0.178,   0.156, 0.145, 0.138, 0.132, 0.132, 0.132, 0.134, 0.136, 0.156, 0.195, 0.252, 0.295, 0.315]

# Cabin roofline (max 1.286 on roof centerline so shark-fin & double-bubble domes stay <= 1.293 m!)
_ROOF_YS = [-1.05, -0.88, -0.68, -0.45, -0.22,  0.00,  0.22,  0.45,  0.70,  0.98,  1.25,  1.52,  1.78,  2.02]
_ROOF_ZS = [ 0.884, 0.968, 1.062, 1.162, 1.244, 1.280, 1.286, 1.284, 1.268, 1.222, 1.156, 1.086, 1.020, 0.955]

_ROOF_W_YS = [-1.05, -0.75, -0.40,  0.00,  0.35,  0.70,  1.05,  1.40,  1.75,  2.02]
_ROOF_W_XS = [ 0.690, 0.640, 0.595, 0.556, 0.546, 0.536, 0.516, 0.488, 0.454, 0.415]

_CAB_BASE_YS = [-1.05, -0.75, -0.35,  0.10,  0.55,  0.95,  1.35,  1.75,  2.02]
_CAB_BASE_XS = [ 0.775, 0.800, 0.808, 0.800, 0.782, 0.748, 0.698, 0.630, 0.545]

def body_half_w(y): return interp1d(y, _W_YS, _W_XS)
def belt_z(y): return interp1d(y, _BELT_YS, _BELT_ZS)
def center_hood_z(y): return interp1d(y, _CENTER_YS, _CENTER_ZS)
def bot_z(y): return interp1d(y, _BOT_YS, _BOT_ZS)
def roof_z(y): return interp1d(y, _ROOF_YS, _ROOF_ZS)
def roof_half_w(y): return interp1d(y, _ROOF_W_YS, _ROOF_W_XS)
def cabin_base_half_w(y): return interp1d(y, _CAB_BASE_YS, _CAB_BASE_XS)


def front_wrap_y_base(x, z):
    """Smooth rounded BMW i8 nose planform (rounder corners than Stage 1!)."""
    x_max = 0.922
    u = clamp(abs(x) / x_max, 0.0, 1.0)
    # Rounder front nose wrap (exponent 2.25 instead of 2.65 -> gracefully rounded outer cheeks!)
    y_plan = -2.334 + 0.518 * (u ** 2.25)
    zb = bot_z(y_plan)
    zt = belt_z(y_plan)
    v = clamp((z - zb) / max(zt - zb, 0.05), 0.0, 1.0)
    # Shark-nose rake + subtle lower chin tuck
    rake = 0.032 * ((1.0 - v) ** 1.55) - 0.012 * math.sin(v * math.pi)
    return max(-2.335, y_plan + rake * (1.0 - 0.45 * u))


def front_wrap_y_sculpted(x, z):
    """Front bumper surface Y(x, z) WITH genuine 3D recessed cavities for:
       - Lower U-shaped central intake (+68 mm recess)
       - Side vertical air-curtain ducts (+55 mm recess)
       - Swept-back laser headlight housings (+36 mm recess)
       - Twin BMW kidney openings (+28 mm recess)
    """
    ax = abs(x)
    y = front_wrap_y_base(ax, z)

    # 1. Lower U-shaped central intake recess (|X| < 0.64, Z < 0.37 - 0.17*(x/0.64)^1.8)
    if ax < 0.68 and z < 0.40:
        u = ax / 0.64
        zt_mouth = 0.372 - 0.175 * (min(1.0, u) ** 1.85)
        mx = 1.0 - smoothstep(0.56, 0.66, ax)
        mz = smoothstep(0.165, 0.195, z) * (1.0 - smoothstep(zt_mouth - 0.030, zt_mouth + 0.010, z))
        y += 0.068 * mx * mz

    # 2. Vertical side air-curtain recessed ducts (|X| in [0.66, 0.85], Z in [0.17, 0.42])
    if 0.62 < ax < 0.88 and 0.15 < z < 0.45:
        ax_m = smoothstep(0.65, 0.69, ax) * (1.0 - smoothstep(0.81, 0.86, ax))
        az_m = smoothstep(0.17, 0.21, z) * (1.0 - smoothstep(0.37, 0.43, z))
        y += 0.055 * ax_m * az_m

    # 3. Recessed laser headlight cavity (|X| in [0.41, 0.86], Z sweeping 0.455->0.550)
    if 0.38 < ax < 0.89 and 0.42 < z < 0.65:
        uh = clamp((ax - 0.41) / 0.45, 0.0, 1.0)
        z_lo = 0.455 + 0.092 * (uh ** 1.1)
        z_hi = 0.535 + 0.088 * (uh ** 1.1)
        hx = smoothstep(0.39, 0.43, ax) * (1.0 - smoothstep(0.83, 0.88, ax))
        hz = smoothstep(z_lo - 0.012, z_lo + 0.014, z) * (1.0 - smoothstep(z_hi - 0.014, z_hi + 0.012, z))
        y += 0.038 * hx * hz

    # 4. Recessed twin kidney cavities (|X| in [0.04, 0.38], Z in [0.44, 0.54])
    if 0.02 < ax < 0.40 and 0.42 < z < 0.56:
        kx = smoothstep(0.035, 0.065, ax) * (1.0 - smoothstep(0.35, 0.385, ax))
        kz = smoothstep(0.438, 0.458, z) * (1.0 - smoothstep(0.522, 0.542, z))
        y += 0.030 * kx * kz

    return y


def rear_wrap_y_base(x, z):
    x_max = 0.960
    u = clamp(abs(x) / x_max, 0.0, 1.0)
    y_plan = 2.3445 - 0.548 * (u ** 3.1)
    zb = bot_z(y_plan); zt = belt_z(y_plan)
    v = clamp((z - zb) / max(zt - zb, 0.05), 0.0, 1.0)
    undercut = 0.035 * ((1.0 - v) ** 1.6)
    recess = 0.020 * math.sin(clamp((v - 0.22) / 0.55, 0.0, 1.0) * math.pi) * (1.0 - smoothstep(0.68, 0.88, u))
    return min(2.3445, y_plan - undercut - recess)


def rear_wrap_y_sculpted(x, z):
    """Rear fascia Y(x, z) WITH genuine 3D recessed taillight cavities (-42 mm into -Y)."""
    ax = abs(x)
    y = rear_wrap_y_base(ax, z)
    if 0.33 < ax < 0.86 and 0.73 < z < 0.91:
        ut = clamp((ax - 0.36) / 0.48, 0.0, 1.0)
        z_lo = 0.758 + 0.032 * ut
        z_hi = 0.858 + 0.034 * ut
        tx = smoothstep(0.34, 0.38, ax) * (1.0 - smoothstep(0.81, 0.85, ax))
        tz = smoothstep(z_lo - 0.012, z_lo + 0.014, z) * (1.0 - smoothstep(z_hi - 0.014, z_hi + 0.012, z))
        y -= 0.042 * tx * tz
    return y


def side_x_profile(y, z):
    """C2-continuous sculpted side-wall |X|(y, z) across ALL zones (no seam slope jumps!)."""
    w_max = body_half_w(y)
    zb = bot_z(y)
    zt = belt_z(y)
    t = clamp((z - zb) / max(zt - zb, 0.05), 0.0, 1.0)
    if t < 0.20:
        u = t / 0.20
        sec = 0.915 + 0.077 * math.sin(u * math.pi * 0.5)
    elif t < 0.78:
        u = (t - 0.20) / 0.58
        sec = 0.992 + 0.008 * math.sin(u * math.pi)
    else:
        u = (t - 0.78) / 0.22
        sec = 0.992 - 0.062 * (u * u)

    x = w_max * sec

    # Signature teardrop concave door scoop
    if -0.98 < y < 1.10:
        env_y = smoothstep(-0.95, -0.52, y) * (1.0 - smoothstep(0.65, 1.06, y))
        z_scoop_c = 0.36 + 0.16 * smoothstep(-0.85, 0.95, y)
        half_h = 0.16 + 0.06 * smoothstep(-0.85, 0.75, y)
        dz = abs(z - z_scoop_c) / half_h
        if dz < 1.0:
            x -= 0.068 * env_y * ((1.0 - dz * dz) ** 1.5)

    # Smooth rear haunch flare (max 0.9705 m)
    if 0.80 < y < 1.90:
        fy = math.exp(-((y - 1.40) / 0.38) ** 2)
        fz = smoothstep(0.42, 0.76, z) * (1.0 - smoothstep(0.84, 0.96, z))
        x = min(0.9705, x + 0.014 * fy * fz)

    # Smooth front fender flare (max 0.950 m)
    if -1.90 < y < -0.90:
        fy = math.exp(-((y + 1.40) / 0.38) ** 2)
        fz = smoothstep(0.42, 0.76, z) * (1.0 - smoothstep(0.82, 0.90, z))
        x = min(0.950, x + 0.010 * fy * fz)

    # Smooth wheel-arch lip blend (C2 continuous, eliminates any radial-to-linear normal crease!)
    df = math.hypot(y - FA_Y, z - FA_Z)
    if df < FA_R + 0.14:
        w = 1.0 - smoothstep(FA_R, FA_R + 0.14, df)
        th = math.atan2(z - FA_Z, -(y - FA_Y))
        x_lip = clamp(0.892 + 0.032 * math.sin(clamp(th, 0.0, math.pi)), 0.0, 0.948)
        x = x * (1.0 - w) + max(x, x_lip) * w

    dr = math.hypot(y - RA_Y, z - RA_Z)
    if dr < RA_R + 0.14:
        w = 1.0 - smoothstep(RA_R, RA_R + 0.14, dr)
        th = math.atan2(z - RA_Z, -(y - RA_Y))
        x_lip = clamp(0.948 + 0.0225 * math.sin(clamp(th, 0.0, math.pi)), 0.0, 0.9705)
        x = x * (1.0 - w) + max(x, x_lip) * w

    return clamp(x, 0.0, 0.9705)


# ---------------------------------------------------------------------------
# Mesh builders
# ---------------------------------------------------------------------------
def build_obj_from_grid(name, grid, mat, smooth=True, mirror_x=True, flip=False):
    nu, nv = len(grid), len(grid[0])
    verts, faces = [], []
    def add_half(sign):
        base = len(verts)
        for i in range(nu):
            for j in range(nv):
                x, y, z = grid[i][j]
                verts.append((sign * x, y, z))
        for i in range(nu - 1):
            for j in range(nv - 1):
                a = base + i * nv + j
                b = base + (i + 1) * nv + j
                c = base + (i + 1) * nv + (j + 1)
                d = base + i * nv + (j + 1)
                faces.append((a, d, c, b) if ((sign < 0) ^ flip) else (a, b, c, d))
    add_half(+1.0)
    if mirror_x:
        add_half(-1.0)
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    ob.data.materials.append(mat)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=5e-5)
    bad = [f for f in bm.faces if len(f.verts) < 3 or f.calc_area() < 1e-8]
    if bad:
        bmesh.ops.delete(bm, geom=bad, context='FACES')
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(ob.data); bm.free(); ob.data.update()
    return ob

def build_closed_tube_strip(name, rings, mat, smooth=True, mirror_x=True, cap_ends=True):
    nr, ns = len(rings), len(rings[0])
    verts, faces = [], []
    def add_half(sign):
        base = len(verts)
        for r in range(nr):
            for s in range(ns):
                x, y, z = rings[r][s]
                verts.append((sign * x, y, z))
        for r in range(nr - 1):
            for s in range(ns):
                s2 = (s + 1) % ns
                a = base + r * ns + s; b = base + (r + 1) * ns + s
                c = base + (r + 1) * ns + s2; d = base + r * ns + s2
                faces.append((a, d, c, b) if sign < 0 else (a, b, c, d))
        if cap_ends and ns >= 3:
            c0 = [base + s for s in range(ns)]
            c1 = [base + (nr - 1) * ns + s for s in range(ns)]
            faces.append(tuple(c0 if sign < 0 else c0[::-1]))
            faces.append(tuple(c1[::-1] if sign < 0 else c1))
    add_half(+1.0)
    if mirror_x:
        add_half(-1.0)
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    ob.data.materials.append(mat)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=5e-5)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(ob.data); bm.free(); ob.data.update()
    return ob

def weld_and_smooth_main_shell(name, obs, mat):
    """Weld all silver shell zones into ONE seamless mesh and run gentle interior
    Laplacian smoothing around wheel-arch transitions while STRICTLY LOCKING
    all boundary/arch-lip vertices and 0.9705 m rear quarter width!"""
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.join()
    ob = obs[0]
    ob.name = name
    ob.data.materials.clear()
    ob.data.materials.append(mat)

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=5e-5)
    bad = [f for f in bm.faces if len(f.verts) < 3 or f.calc_area() < 1e-8]
    if bad:
        bmesh.ops.delete(bm, geom=bad, context='FACES')

    # Gentle normal-crease removal ONLY on interior side transition verts near arch boundaries
    # NEVER touch boundary verts, wheel-arch lip verts (within 25 mm of arch circle), or front sculpted cavities!
    smooth_verts = []
    for v in bm.verts:
        if v.is_boundary:
            continue
        x, y, z = v.co.x, v.co.y, v.co.z
        if abs(x) < 0.72:
            continue  # preserve sculpted front/rear cavities & hood
        df = math.hypot(y - FA_Y, z - FA_Z)
        dr = math.hypot(y - RA_Y, z - RA_Z)
        if df < FA_R + 0.025 or dr < RA_R + 0.025:
            continue  # lock exact wheel-arch lips!
        # Smooth only in the transition bands around f_yf, f_yr, r_yf, r_yr
        if (abs(y + 1.81) < 0.14 or abs(y + 0.99) < 0.14 or
            abs(y - 1.01) < 0.14 or abs(y - 1.79) < 0.14):
            smooth_verts.append(v)

    if smooth_verts:
        for _ in range(3):
            bmesh.ops.smooth_vert(bm, verts=smooth_verts, factor=0.35, use_axis_x=True, use_axis_y=False, use_axis_z=False)

    # Re-clamp rear quarter max |X| to exact 0.9705 m
    for v in bm.verts:
        if abs(v.co.x) > 0.9705:
            v.co.x = math.copysign(0.9705, v.co.x)

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(ob.data)
    bm.free()
    for p in ob.data.polygons:
        p.use_smooth = True
    ob.data.update()
    return ob


# ---------------------------------------------------------------------------
# 1. Unified Continuous Body Shell (Rounded 3D Nose + Smooth Arches + Door + Rear)
# ---------------------------------------------------------------------------
def build_unified_main_shell(mats, lod_scale=1.0):
    nz = max(8, int(round(14 * lod_scale)))
    na = max(18, int(round(32 * lod_scale)))
    nr = max(4, int(round(6 * lod_scale)))
    na_f = nz; na_r = nz
    na_t = max(8, na - na_f - na_r)
    na = na_f + na_t + na_r

    def arch_bounds(cy, cz, r):
        zb_f = bot_z(cy - r); zb_r = bot_z(cy + r)
        th0 = -math.asin(clamp((cz - zb_f) / r, 0.0, 0.92))
        th1 = math.pi + math.asin(clamp((cz - zb_r) / r, 0.0, 0.92))
        return th0, th1, cy - r * math.cos(th0), cy - r * math.cos(th1)

    f_th0, f_th1, f_yf, f_yr = arch_bounds(FA_Y, FA_Z, FA_R)
    r_th0, r_th1, r_yf, r_yr = arch_bounds(RA_Y, RA_Z, RA_R)

    silver_parts = []
    other_parts = []

    # --- Zone 1: Rounded 3D Sculpted Front Wrap (true recessed U-mouth, air curtains, headlights & kidneys!) ---
    nfw = max(18, int(round(32 * lod_scale)))
    front_grid = []
    for i in range(nfw + 1):
        u = i / nfw
        x_nom = 0.922 * math.sin(u * math.pi * 0.5)
        y_nom = f_yf if i == nfw else front_wrap_y_base(x_nom, 0.45)
        zb = bot_z(y_nom)
        zt = center_hood_z(y_nom) * ((1.0 - u) ** 2) + belt_z(y_nom) * (1.0 - (1.0 - u) ** 2)
        col = []
        for j in range(nz + 1):
            v = j / nz
            z = zb + (zt - zb) * v
            if i == nfw:
                x = side_x_profile(f_yf, z)
                y = f_yf
            else:
                x_s = side_x_profile(y_nom, z)
                x = x_nom * (1.0 - u * u) + x_s * (u * u) if u > 0.5 else x_nom
                # Round off lower outer corners so front view is sleek, NOT boxy!
                lower_tuck = 1.0 - 0.065 * ((1.0 - v) ** 2.0) * math.sin(u * math.pi)
                top_tuck = 0.955 + 0.045 * math.sin(v * math.pi)
                x *= (lower_tuck * top_tuck) if u < 0.96 else 1.0
                # Use 3D sculpted Y with real recessed cavities!
                y = front_wrap_y_sculpted(x, z)
                blend = smoothstep(0.86, 1.0, u)
                y = y * (1.0 - blend) + f_yf * blend
            col.append((x, y, z))
        front_grid.append(col)
    silver_parts.append(build_obj_from_grid("_tmp_front_wrap", front_grid, mats['Ionic silver white'], smooth=True, mirror_x=True))

    # --- Radial Wheel-Arch Helper (exact C2 continuity via side_x_profile!) ---
    def make_arch(tag, cy, cz, r, th0, th1, y_front, y_rear):
        inner_pts, outer_pts = [], []
        for k in range(na + 1):
            s = k / na
            th = th0 + (th1 - th0) * s
            yi = cy - r * math.cos(th)
            zi = cz + r * math.sin(th)
            xi = side_x_profile(yi, zi)
            inner_pts.append((xi, yi, zi))

            if k <= na_f:
                v = k / na_f; yo = y_front
                zo = bot_z(yo) + (belt_z(yo) - bot_z(yo)) * v
            elif k <= na_f + na_t:
                v = (k - na_f) / na_t
                yo = y_front + (y_rear - y_front) * v
                zo = belt_z(yo)
            else:
                v = (k - na_f - na_t) / na_r; yo = y_rear
                zo = belt_z(yo) * (1.0 - v) + bot_z(yo) * v
            outer_pts.append((side_x_profile(yo, zo), yo, zo))

        grid = []
        for k in range(na + 1):
            xi, yi, zi = inner_pts[k]
            xo, yo, zo = outer_pts[k]
            col = []
            for j in range(nr + 1):
                t = j / nr
                y = yi + (yo - yi) * t
                z = zi + (zo - zi) * t
                # Evaluate directly from C2 side_x_profile -> zero slope jump at arch boundaries!
                x = side_x_profile(y, z)
                col.append((x, y, z))
            grid.append(col)
        silver_parts.append(build_obj_from_grid(f"_tmp_arch_{tag}", grid, mats['Ionic silver white'], smooth=True, mirror_x=True))

        lip_g = [[(xi, yi, zi), (xi - 0.014, yi, zi + 0.010), (xi - 0.032, yi, zi + 0.026)] for (xi, yi, zi) in inner_pts]
        other_parts.append(build_obj_from_grid(f"V6_BODY_{tag}Arch_ReturnLip", lip_g, mats['Satin exposed carbon'], smooth=True, mirror_x=True, flip=True))

        x_in = 0.50 if cy < 0 else 0.52
        tub_g = []
        for k, (xi, yi, zi) in enumerate(inner_pts):
            th = th0 + (th1 - th0) * (k / na)
            yt = cy - (r + 0.045) * math.cos(th)
            zt = cz + (r + 0.045) * math.sin(th)
            tub_g.append([(xi - 0.032, yi, zi + 0.026), (xi - 0.060, yt, zt), (x_in, yt, zt), (x_in, cy, cz)])
        other_parts.append(build_obj_from_grid(f"V6_BODY_{tag}Arch_Wheelhouse", tub_g, mats['Recessed intake'], smooth=False, mirror_x=True, flip=True))

    make_arch("Front", FA_Y, FA_Z, FA_R, f_th0, f_th1, f_yf, f_yr)

    # --- Zone 3: Mid-Body Door & Teardrop Scoop ---
    ny_mid = max(14, int(round(24 * lod_scale)))
    mid_grid = []
    for i in range(ny_mid + 1):
        y = f_yr + (r_yf - f_yr) * (i / ny_mid)
        zb, zt = bot_z(y), belt_z(y)
        mid_grid.append([(side_x_profile(y, zb + (zt - zb) * (j / nz)), y, zb + (zt - zb) * (j / nz)) for j in range(nz + 1)])
    silver_parts.append(build_obj_from_grid("_tmp_mid_door", mid_grid, mats['Ionic silver white'], smooth=True, mirror_x=True))

    make_arch("Rear", RA_Y, RA_Z, RA_R, r_th0, r_th1, r_yf, r_yr)

    # --- Zone 5: Rear Overhang Wrap (silver outer quarter panel) ---
    nrw = max(8, int(round(14 * lod_scale)))
    rear_outer_g = []
    for i in range(nrw + 1):
        u = i / nrw
        x_t = 0.960 * (1.0 - u) + 0.760 * u
        y_nom = r_yr if i == 0 else rear_wrap_y_base(x_t, 0.55)
        zb, zt = bot_z(y_nom), belt_z(y_nom)
        col = []
        for j in range(nz + 1):
            v = j / nz
            z = zb + (zt - zb) * v
            if i == 0:
                col.append((side_x_profile(r_yr, z), r_yr, z))
            else:
                x = x_t * (0.94 + 0.06 * math.sin(v * math.pi))
                y = rear_wrap_y_sculpted(x, z)
                b = smoothstep(0.0, 0.22, u)
                y = r_yr * (1.0 - b) + y * b
                col.append((x, y, z))
        rear_outer_g.append(col)
    silver_parts.append(build_obj_from_grid("_tmp_rear_outer", rear_outer_g, mats['Ionic silver white'], smooth=True, mirror_x=True))

    # --- Front Hood Outer Silver Deck & Black-Belt U-Scoop ---
    ny_h = max(12, int(round(20 * lod_scale)))
    nx_h = max(6, int(round(10 * lod_scale)))
    def scoop_hw(y):
        return 0.23 + 0.33 * (smoothstep(-2.22, -0.95, y) ** 0.75)

    hood_outer, hood_center = [], []
    for i in range(ny_h + 1):
        u = i / ny_h
        y = -2.330 + (-0.95 - (-2.330)) * u
        xw_edge = side_x_profile(y, belt_z(y)) if y >= f_yf else min(0.922, 0.922 * (max(0.0, (y + 2.334) / 0.518) ** (1.0 / 2.25)) * 0.95)
        xs_edge = min(scoop_hw(y), xw_edge * 0.85)
        zc, zb = center_hood_z(y), belt_z(y)
        vent_y = smoothstep(-1.82, -1.68, y) * (1.0 - smoothstep(-1.42, -1.26, y))

        nxc = max(4, nx_h // 2)
        hood_center.append([(xs_edge*(j/nxc), y, zc - 0.008*(j/nxc)**2 - 0.036*vent_y*(1.0 - smoothstep(0.18, 0.34, xs_edge*(j/nxc)))) for j in range(nxc + 1)])
        hood_outer.append([(xs_edge + (xw_edge - xs_edge)*(j/nx_h), y,
                            (zc - 0.008)*(1 - j/nx_h) + zb*(j/nx_h) + 0.018*math.sin((j/nx_h)*math.pi)*math.exp(-((y+1.45)/0.45)**2))
                           for j in range(nx_h + 1)])

    silver_parts.append(build_obj_from_grid("_tmp_hood_silver", hood_outer, mats['Ionic silver white'], smooth=True, mirror_x=True, flip=True))
    other_parts.append(build_obj_from_grid("V6_BODY_Hood_BlackCenter", hood_center, mats['Satin exposed carbon'], smooth=True, mirror_x=True, flip=True))

    main_shell = weld_and_smooth_main_shell("V6_BODY_MainShell", silver_parts, mats['Ionic silver white'])
    return [main_shell] + other_parts


# ---------------------------------------------------------------------------
# 2. 3D Sculpted Front Fascia: Kidneys + Slats + Roundel, Recessed Headlights, Dual-Layer Splitter
# ---------------------------------------------------------------------------
def build_front_details(mats, lod_scale=1.0):
    obs = []

    # 2A. Twin BMW Kidney Grilles (Blue Surround + Deep Cavity + 8 Vertical Slats per side!)
    nk = max(16, int(round(24 * lod_scale)))
    cx, cz = 0.205, 0.490
    rx, rz = 0.168, 0.050
    ring_out, ring_in, ring_back = [], [], []
    for k in range(nk + 1):
        th = k * 2.0 * math.pi / nk
        ct, st = math.cos(th), math.sin(th)
        sx = math.copysign(abs(ct) ** 0.58, ct)
        sz = math.copysign(abs(st) ** 0.58, st)
        dx = rx * sx; dz = rz * sz * (1.0 - 0.10 * sx)
        x = cx + dx; z = cz + dz
        ys = front_wrap_y_base(x, z)
        ring_out.append((x, ys - 0.006, z))
        ring_in.append((cx + dx * 0.87, ys - 0.008, cz + dz * 0.78))
        ring_back.append((cx + dx * 0.84, ys + 0.026, cz + dz * 0.74))
    obs.append(build_obj_from_grid("V6_BODY_Kidney_BlueFrame", [ring_out, ring_in, ring_back], mats['Electric blue accent'], smooth=True, mirror_x=True))

    # Deep dark kidney cavity backing
    kb_g = []
    for i in range(7):
        x = (cx - rx * 0.85) + (2.0 * rx * 0.85) * (i / 6.0)
        zb, zt = cz - rz * 0.76, cz + rz * 0.76
        kb_g.append([(x, front_wrap_y_base(x, zb) + 0.024, zb), (x, front_wrap_y_base(x, zt) + 0.024, zt)])
    obs.append(build_obj_from_grid("V6_BODY_Kidney_Intake", kb_g, mats['Recessed intake'], smooth=False, mirror_x=True))

    # 8 Vertical Kidney Grille Slats per side (直瀑格柵葉片!)
    n_slats = 8 if lod_scale >= 0.6 else 5
    for si in range(n_slats):
        u = (si + 0.5) / n_slats
        sx = (cx - rx * 0.76) + (2.0 * rx * 0.76) * u
        h_frac = math.sqrt(max(0.15, 1.0 - ((sx - cx) / rx) ** 2))
        zb = cz - rz * 0.74 * h_frac
        zt = cz + rz * 0.74 * h_frac
        yf = front_wrap_y_base(sx, cz) - 0.002
        yb = yf + 0.024
        slat_rings = [
            [(sx - 0.0045, yf, zb), (sx + 0.0045, yf, zb), (sx + 0.0045, yb, zb), (sx - 0.0045, yb, zb)],
            [(sx - 0.0045, yf, zt), (sx + 0.0045, yf, zt), (sx + 0.0045, yb, zt), (sx - 0.0045, yb, zt)],
        ]
        obs.append(build_closed_tube_strip(f"V6_BODY_Kidney_Slat_{si}", slat_rings, mats['Satin exposed carbon'], smooth=False, mirror_x=True, cap_ends=True))

    # BMW Hood Roundel Badge Seat (廠徽位置: X=0, Y=-2.245, Z=0.605)
    nr_b = 16
    r_b = 0.042
    by_c, bz_c = -2.238, center_hood_z(-2.238) + 0.002
    tilt_h = math.atan2(center_hood_z(-2.18) - center_hood_z(-2.29), 0.11)
    b_outer, b_inner = [], []
    for k in range(nr_b + 1):
        th = k * 2.0 * math.pi / nr_b
        lx = r_b * math.cos(th); ly = r_b * math.sin(th)
        wy = by_c + ly * math.cos(tilt_h)
        wz = bz_c + ly * math.sin(tilt_h)
        b_outer.append((lx, wy, wz + 0.003))
        b_inner.append((lx * 0.78, wy, wz + 0.004))
    obs.append(build_obj_from_grid("V6_BODY_FrontRoundel_Bezel", [b_outer, b_inner], mats['Machined metal'], smooth=True, mirror_x=False, flip=True))
    # Inner blue/dark badge disc
    b_core = [[(0.0, by_c, bz_c + 0.0045) for _ in range(nr_b + 1)], b_inner]
    obs.append(build_obj_from_grid("V6_BODY_FrontRoundel_Disc", b_core, mats['Electric blue accent'], smooth=True, mirror_x=False, flip=True))

    # 2B. 3D Recessed Laser Headlights (Dark Cavity + Dual Optics + U-LED Blades + Flush Transparent Lens)
    nh = max(8, int(round(14 * lod_scale)))
    hl_back, hl_led_lo, hl_led_up, hl_lens = [], [], [], []
    for i in range(nh + 1):
        u = i / nh
        x = 0.405 + 0.460 * u
        zb = 0.455 + 0.092 * (u ** 1.1)
        zt = 0.535 + 0.088 * (u ** 1.1)
        yb_base = front_wrap_y_base(x, zb)
        yt_base = front_wrap_y_base(x, zt)
        # Deep cavity back wall (+36 mm behind outer lens!)
        hl_back.append([(x, yb_base + 0.034, zb), (x, yt_base + 0.034, zt)])
        # Lower & inner U-shaped Cool White LED light guide inside cavity (+10 mm behind lens)
        zl0 = zb + 0.008; zl1 = zb + 0.026
        hl_led_lo.append([(x, front_wrap_y_base(x, zl0) + 0.008, zl0), (x, front_wrap_y_base(x, zl1) + 0.008, zl1)])
        # Thin upper accent LED
        zu0 = zt - 0.016; zu1 = zt - 0.006
        hl_led_up.append([(x, front_wrap_y_base(x, zu0) + 0.012, zu0), (x, front_wrap_y_base(x, zu1) + 0.012, zu1)])
        # Flush transparent outer cover lens (sits right on front_wrap_y_base!)
        hl_lens.append([(x, yb_base - 0.002, zb), (x, yt_base - 0.002, zt)])
    obs.append(build_obj_from_grid("V6_BODY_Headlight_CavityBack", hl_back, mats['Recessed intake'], smooth=False, mirror_x=True))
    obs.append(build_obj_from_grid("V6_BODY_Headlight_LED_Lower", hl_led_lo, mats['Cool white LED'], smooth=True, mirror_x=True))
    obs.append(build_obj_from_grid("V6_BODY_Headlight_LED_Upper", hl_led_up, mats['Cool white LED'], smooth=True, mirror_x=True))
    obs.append(build_obj_from_grid("V6_BODY_Headlight_OuterLens", hl_lens, mats['Dark laminated glass'], smooth=True, mirror_x=True))

    # Dual 3D laser projector lenses inside each headlight cavity
    for pi, px in enumerate((0.52, 0.68)):
        uh = (px - 0.405) / 0.460
        pz = 0.495 + 0.090 * (uh ** 1.1)
        py = front_wrap_y_base(px, pz) + 0.020
        pr = 0.022
        p_ring = [[(px + pr*math.cos(k*2*math.pi/10), py - 0.006, pz + pr*math.sin(k*2*math.pi/10)) for k in range(10)],
                  [(px + pr*math.cos(k*2*math.pi/10), py + 0.012, pz + pr*math.sin(k*2*math.pi/10)) for k in range(10)]]
        obs.append(build_closed_tube_strip(f"V6_BODY_Headlight_Projector_{pi}", p_ring, mats['Machined metal'], smooth=True, mirror_x=True, cap_ends=True))

    # 2C. Deep 3D Recessed Lower U-Intake + Horizontal Slats + Dual-Layer Front Splitter (雙層下擾流!)
    ni = max(12, int(round(18 * lod_scale)))
    intake_back, split_upper, split_lower, split_blue = [], [], [], []
    for i in range(ni + 1):
        u = i / ni
        x = 0.68 * u
        zt = 0.372 - 0.175 * (min(1.0, x / 0.64) ** 1.85)
        zb = 0.174 - 0.016 * u
        yb = front_wrap_y_base(x, zb)
        yt = front_wrap_y_base(x, zt)
        # Deep recessed intake mesh wall (+62 mm inside bumper!)
        intake_back.append([(x, yb + 0.062, zb), (x, yt + 0.062, zt)])
        # Upper layer of dual-layer splitter (protruding blade at Z = zb + 0.022)
        split_upper.append([(x, yb - 0.006, zb + 0.024), (x, yb + 0.060, zb + 0.020)])
        # Lower layer of dual-layer front chin splitter (protruding carbon wing at Z = zb - 0.008)
        split_lower.append([(x, yb - 0.010, zb - 0.004), (x, yb + 0.085, zb - 0.018)])
        # Subtle electric blue lower lip accent on outer air-curtain transition (|X| in [0.46, 0.72])
        if x >= 0.44:
            split_blue.append([(x, yb - 0.008, zb + 0.006), (x, yb - 0.005, zb + 0.018)])

    obs.append(build_obj_from_grid("V6_BODY_Front_LowerIntakeBack", intake_back, mats['Recessed intake'], smooth=False, mirror_x=True))
    # Smooth 3D U-shaped intake surround frame (eliminates rectangular-grid stair-stepping along the diagonal U-arch!)
    bezel_rings = []
    for i in range(ni + 1):
        u = i / ni
        x = 0.67 * u
        zt = 0.378 - 0.178 * (min(1.0, x / 0.64) ** 1.85)
        yt = front_wrap_y_base(x, zt)
        bezel_rings.append([
            (x, yt - 0.005, zt + 0.014),
            (x, yt - 0.005, zt - 0.016),
            (x, yt + 0.064, zt - 0.018),
            (x, yt + 0.064, zt + 0.012),
        ])
    obs.append(build_closed_tube_strip("V6_BODY_Front_LowerMouthBezel", bezel_rings, mats['Satin exposed carbon'], smooth=True, mirror_x=True, cap_ends=True))
    obs.append(build_obj_from_grid("V6_BODY_Front_SplitterUpper", split_upper, mats['Satin exposed carbon'], smooth=True, mirror_x=True))
    obs.append(build_obj_from_grid("V6_BODY_Front_SplitterLower", split_lower, mats['Satin exposed carbon'], smooth=True, mirror_x=True))
    if len(split_blue) >= 2:
        obs.append(build_obj_from_grid("V6_BODY_Front_AirCurtainBlueLip", split_blue, mats['Electric blue accent'], smooth=True, mirror_x=True))

    # 2D. 3D Recessed Vertical Side Air-Curtain Ducts (inner dark duct lining + aero vane!)
    ac_back, ac_vane = [], []
    for i in range(6):
        u = i / 5.0
        x = 0.67 + 0.16 * u
        zb, zt = 0.172, 0.395 + 0.035 * u
        yb, yt = front_wrap_y_base(x, zb), front_wrap_y_base(x, zt)
        ac_back.append([(x, yb + 0.052, zb), (x, yt + 0.052, zt)])
    obs.append(build_obj_from_grid("V6_BODY_Front_AirCurtainDuct", ac_back, mats['Recessed intake'], smooth=False, mirror_x=True))
    # Crisp 3D surround frame for vertical side air-curtain duct (eliminates stair-stepping!)
    ac_frame_pts = [(0.665, 0.170), (0.835, 0.170), (0.840, 0.425), (0.675, 0.395), (0.665, 0.170)]
    ac_out, ac_in, ac_deep = [], [], []
    cx_ac, cz_ac = 0.752, 0.290
    for fx, fz in ac_frame_pts:
        yf = front_wrap_y_base(fx, fz)
        ac_out.append((fx, yf - 0.005, fz))
        ix = cx_ac + (fx - cx_ac) * 0.84; iz = cz_ac + (fz - cz_ac) * 0.88
        ac_in.append((ix, yf - 0.005, iz))
        ac_deep.append((ix, yf + 0.054, iz))
    obs.append(build_obj_from_grid("V6_BODY_Front_AirCurtainBezel", [ac_out, ac_in, ac_deep], mats['Satin exposed carbon'], smooth=False, mirror_x=True))
    # Horizontal aero guide vane inside each side air curtain
    for vz in (0.255, 0.330):
        vg = [[(0.67, front_wrap_y_base(0.67, vz) + 0.005, vz), (0.67, front_wrap_y_base(0.67, vz) + 0.052, vz)],
              [(0.83, front_wrap_y_base(0.83, vz) + 0.005, vz), (0.83, front_wrap_y_base(0.83, vz) + 0.052, vz)]]
        obs.append(build_obj_from_grid(f"V6_BODY_Front_AirCurtainVane_{int(vz*100)}", vg, mats['Satin exposed carbon'], smooth=False, mirror_x=True))
    return obs


# ---------------------------------------------------------------------------
# 3. Side Black Curtain, Blue Sill, Butterfly Shutlines & Flush Door Handle Recesses
# ---------------------------------------------------------------------------
def build_side_accents_and_handles(mats, lod_scale=1.0):
    obs = []
    ns = max(12, int(round(20 * lod_scale)))
    curtain_g, blue_g = [], []
    for i in range(ns + 1):
        u = i / ns
        y = -0.94 + (0.98 - (-0.94)) * u
        zb = bot_z(y)
        zt_c = 0.255 + 0.285 * (smoothstep(0.25, 0.98, u) ** 1.4)
        curtain_g.append([(side_x_profile(y, zb + (zt_c - zb) * (j / 4.0)) + 0.005, y, zb + (zt_c - zb) * (j / 4.0)) for j in range(5)])
        zb_b = zb + 0.018 + 0.032 * math.sin(u * math.pi)
        zt_b = zb_b + 0.030 + 0.016 * smoothstep(0.15, 0.85, u)
        blue_g.append([(side_x_profile(y, zb_b) + 0.008, y, zb_b), (side_x_profile(y, zt_b) + 0.008, y, zt_b)])
    obs.append(build_obj_from_grid("V6_BODY_Side_BlackCurtain", curtain_g, mats['Satin exposed carbon'], smooth=True, mirror_x=True))
    obs.append(build_obj_from_grid("V6_BODY_Side_BlueSill", blue_g, mats['Electric blue accent'], smooth=True, mirror_x=True))

    def make_shutline(name, pts_yz, width=0.006):
        g = [[(side_x_profile(y, z) + 0.006, y - width*0.5, z), (side_x_profile(y, z) + 0.006, y + width*0.5, z)] for (y, z) in pts_yz]
        return build_obj_from_grid(name, g, mats['Painted panel gap'], smooth=False, mirror_x=True)

    obs.append(make_shutline("V6_BODY_Shutline_FrontDoor", [(-0.92 + 0.04*(k/8.0), 0.24 + 0.62*(k/8.0)) for k in range(9)]))
    obs.append(make_shutline("V6_BODY_Shutline_RearDoor",  [(0.38 + 0.44*(k/10.0), 0.26 + 0.64*(k/10.0)) for k in range(11)]))

    # Flush Door Handle Recess (隱藏式門把凹槽: Y in [0.42, 0.58], Z in [0.71, 0.76])
    h_recess = []
    h_blade = []
    for i in range(6):
        u = i / 5.0
        y = 0.42 + 0.16 * u
        zb, zt = 0.710 + 0.015 * u, 0.758 + 0.015 * u
        xs = side_x_profile(y, 0.5*(zb+zt))
        h_recess.append([(xs + 0.004, y, zb), (xs - 0.014, y, 0.5*(zb+zt)), (xs + 0.004, y, zt)])
        h_blade.append([(xs + 0.006, y, zb + 0.012), (xs + 0.006, y, zt - 0.012)])
    obs.append(build_obj_from_grid("V6_BODY_DoorHandle_Recess", h_recess, mats['Recessed intake'], smooth=False, mirror_x=True))
    obs.append(build_obj_from_grid("V6_BODY_DoorHandle_Blade", h_blade, mats['Satin exposed carbon'], smooth=True, mirror_x=True))
    return obs


# ---------------------------------------------------------------------------
# 4. Floating C-Pillar Buttress Wings & Open Aero Channels
# ---------------------------------------------------------------------------
def build_floating_buttress(mats, lod_scale=1.0):
    """Floating C-pillar wing. The rear third stays a thick blade and continues
    rearward as a brow above the outer taillight, instead of flattening onto the deck."""
    nb = max(18, int(round(32 * lod_scale)))
    rings = []
    y_end = 2.205
    for i in range(nb + 1):
        u = i / nb
        y = 0.68 + (y_end - 0.68) * u
        # Front and mid wing: same rise as the earlier outboard path, evaluated by y.
        u_ref = min(1.0, (y - 0.68) / (2.05 - 0.68))
        z_top = roof_z(y) * (1.0 - 0.35 * u_ref) + (belt_z(y) + 0.032) * (0.35 * u_ref)
        max_x = side_x_profile(min(y, 2.05), belt_z(min(y, 2.05))) - 0.025
        x_out = min(0.545 + 0.315 * smoothstep(0.0, 0.72, u_ref) - 0.020 * smoothstep(0.72, 1.0, u_ref), max_x)
        chord = 0.130 + 0.035 * math.sin(u_ref * math.pi) - 0.020 * u_ref
        thick = 0.036 - 0.012 * u_ref
        brow = smoothstep(1.70, 2.205, y)
        # Follow the rear shoulder, then sweep inward so the trailing blade
        # becomes a brow across the top of the outer taillight.
        x_shoulder = interp1d(y, [1.70, 1.90, 2.05, 2.14, 2.205], [0.850, 0.843, 0.830, 0.808, 0.778])
        x_out = x_out * (1.0 - brow) + x_shoulder * brow
        chord_brow = interp1d(y, [1.70, 1.92, 2.08, 2.205], [0.148, 0.188, 0.228, 0.236])
        chord = chord + brow * (chord_brow - chord)
        # Drop gently toward the lamp while staying above the deck crown.
        z_brow = interp1d(y, [1.70, 1.92, 2.08, 2.205], [1.000, 0.984, 0.964, 0.942])
        z_top = z_top * (1.0 - brow) + z_brow * brow
        thick = thick * (1.0 - brow) + 0.034 * brow
        # Thin only the last few centimetres so the end cap is a short lip.
        # Do not rake the ring: a Y offset twists the trailing edge into a hook.
        tip = smoothstep(2.05, 2.205, y)
        chord = chord * (1.0 - 0.86 * tip)
        thick = thick * (1.0 - 0.82 * tip)
        rings.append([
            (x_out, y, z_top),
            (x_out - chord * 0.45, y, z_top + 0.006),
            (x_out - chord, y, z_top - 0.003),
            (x_out - chord * 0.88, y, z_top - thick),
            (x_out - chord * 0.32, y, z_top - thick * 0.92),
            (x_out - 0.006, y, z_top - thick * 0.45),
        ])
    ob_wing = build_closed_tube_strip("V6_BODY_FlyingButtress_Wing", rings, mats['Ionic silver white'], smooth=True, mirror_x=True, cap_ends=True)

    ch_g = []
    for i in range(nb + 1):
        u = i / nb
        y = 0.85 + (2.16 - 0.85) * u
        x_in = cabin_base_half_w(y) - 0.02; x_out = side_x_profile(y, belt_z(y))
        z_out = belt_z(y); z_in = z_out - 0.055 * math.sin(u * math.pi) - 0.018
        ch_g.append([(x_in, y, z_in), (0.5*(x_in+x_out), y, z_in - 0.016), (x_out, y, z_out)])
    ob_ch = build_obj_from_grid("V6_BODY_Buttress_AeroChannel", ch_g, mats['Satin exposed carbon'], smooth=True, mirror_x=True, flip=True)

    return [ob_wing, ob_ch]


# ---------------------------------------------------------------------------
# 5. Layered Rear Fascia, 3D Recessed Taillights + Transparent Lens, Blue C-Brackets & Diffuser
# ---------------------------------------------------------------------------
def build_rear_fascia_and_diffuser(mats, lod_scale=1.0):
    obs = []
    nrx = max(14, int(round(22 * lod_scale)))
    nrz = max(8, int(round(12 * lod_scale)))

    # Rear deck top lid
    deck_g = []
    for i in range(6):
        u = i / 5.0
        y = 1.95 + (2.34 - 1.95) * u
        xw = min(0.88, side_x_profile(y, belt_z(y)))
        z_c = 0.955 - 0.085 * u; z_e = belt_z(y)
        deck_g.append([(xw*(j/7.0), y, z_c*(1-(j/7.0)**2) + z_e*((j/7.0)**2)) for j in range(8)])
    obs.append(build_obj_from_grid("V6_BODY_Rear_DeckLid", deck_g, mats['Ionic silver white'], smooth=True, mirror_x=True, flip=True))

    # Full-width Black-Belt Central Rear Fascia WITH 3D recessed taillight cavities!
    rear_black = []
    for i in range(nrx + 1):
        u = i / nrx
        x_nom = 0.770 * u
        y_nom = rear_wrap_y_base(x_nom, 0.55)
        zb, zt = bot_z(y_nom), 0.875 * (1.0 - 0.2 * u * u) + belt_z(y_nom) * (0.2 * u * u)
        col = []
        for j in range(nrz + 1):
            v = j / nrz
            z = zb + (zt - zb) * v
            x = x_nom * (0.94 + 0.06 * math.sin(v * math.pi)) if u > 0.7 else x_nom
            y = rear_wrap_y_sculpted(x, z)
            col.append((x, y, z))
        rear_black.append(col)
    obs.append(build_obj_from_grid("V6_BODY_RearFascia_BlackCenter", rear_black, mats['Ionic silver white'], smooth=True, mirror_x=True, flip=True))

    # Rear BMW Roundel Badge Seat (X=0, Y=2.33, Z=0.775)
    nr_b = 14; r_b = 0.042
    ry_c = rear_wrap_y_base(0.0, 0.775) + 0.004
    rb_out = [(r_b*math.cos(k*2*math.pi/nr_b), ry_c, 0.775 + r_b*math.sin(k*2*math.pi/nr_b)) for k in range(nr_b + 1)]
    rb_in  = [(r_b*0.76*math.cos(k*2*math.pi/nr_b), ry_c + 0.002, 0.775 + r_b*0.76*math.sin(k*2*math.pi/nr_b)) for k in range(nr_b + 1)]
    obs.append(build_obj_from_grid("V6_BODY_RearRoundel_Bezel", [rb_out, rb_in], mats['Machined metal'], smooth=True, mirror_x=False, flip=True))
    obs.append(build_obj_from_grid("V6_BODY_RearRoundel_Disc", [[(0.0, ry_c + 0.003, 0.775) for _ in range(nr_b + 1)], rb_in], mats['Electric blue accent'], smooth=True, mirror_x=False, flip=True))

    # 3D Recessed U-Shaped Taillight Cavities + Floating Red LED Tubes + Transparent Outer Lenses!
    nt = max(10, int(round(16 * lod_scale)))
    tl_back, tl_low, tl_up, tl_lens = [], [], [], []
    for i in range(nt + 1):
        u = i / nt
        x = 0.36 + 0.48 * u
        zb = 0.760 + 0.032 * u
        zt = 0.855 + 0.035 * u
        yb = rear_wrap_y_base(x, zb)
        yt = rear_wrap_y_base(x, zt)
        tl_back.append([(x, yb - 0.038, zb), (x, yt - 0.038, zt)])
        z0 = zb + 0.010 + 0.038 * (u ** 2.6); z1 = z0 + 0.026
        tl_low.append([(x, rear_wrap_y_base(x, z0) - 0.006, z0), (x, rear_wrap_y_base(x, z1) - 0.006, z1)])
        zu0 = zt - 0.020; zu1 = zt - 0.005
        tl_up.append([(x, rear_wrap_y_base(x, zu0) - 0.008, zu0), (x, rear_wrap_y_base(x, zu1) - 0.008, zu1)])
        # Flush transparent outer taillight lens cover!
        tl_lens.append([(x, yb + 0.002, zb), (x, yt + 0.002, zt)])
    obs.append(build_obj_from_grid("V6_BODY_Taillight_CavityBack", tl_back, mats['Recessed intake'], smooth=False, mirror_x=True, flip=True))
    obs.append(build_obj_from_grid("V6_BODY_Taillight_ULedLower", tl_low, mats['Brake & rear light'], smooth=True, mirror_x=True, flip=True))
    obs.append(build_obj_from_grid("V6_BODY_Taillight_ULedUpper", tl_up, mats['Brake & rear light'], smooth=True, mirror_x=True, flip=True))
    obs.append(build_obj_from_grid("V6_BODY_Taillight_OuterLens", tl_lens, mats['Dark laminated glass'], smooth=True, mirror_x=True, flip=True))

    # Rear Electric Blue layered U-trim: upper arm beneath the taillight, rounded outer
    # corner, lower arm sweeping inward and down toward the diffuser (real i8 layout).
    def bez(p0, p1, p2, p3, n):
        out = []
        for k in range(n + 1):
            t = k / n
            x = (1-t)**3*p0[0] + 3*(1-t)**2*t*p1[0] + 3*(1-t)*t*t*p2[0] + t**3*p3[0]
            z = (1-t)**3*p0[1] + 3*(1-t)**2*t*p1[1] + 3*(1-t)*t*t*p2[1] + t**3*p3[1]
            out.append((x, z))
        return out
    nu_b = max(8, int(round(12 * lod_scale)))
    upper = bez((0.47, 0.705), (0.62, 0.700), (0.75, 0.690), (0.775, 0.600), nu_b)
    outer = bez((0.775, 0.600), (0.790, 0.520), (0.775, 0.440), (0.720, 0.385), nu_b)[1:]
    lower = bez((0.720, 0.385), (0.640, 0.310), (0.520, 0.250), (0.400, 0.205), nu_b)[1:]
    path = upper + outer + lower
    for layer, (half_w, proud) in enumerate(((0.015, 0.006), (0.006, 0.010))):
        rings = []
        for x, z in path:
            yc = rear_wrap_y_base(x, z)
            rings.append([(x - half_w, yc + proud, z - half_w), (x + half_w, yc + proud, z - half_w),
                          (x + half_w, yc + proud - 0.010, z + half_w), (x - half_w, yc + proud - 0.010, z + half_w)])
        nm = "V6_BODY_Rear_BlueUTrim" if layer == 0 else "V6_BODY_Rear_BlueUTrim_Inner"
        obs.append(build_closed_tube_strip(nm, rings, mats['Electric blue accent'], smooth=True, mirror_x=True, cap_ends=True))

    # Diffuser & Strakes
    nd = max(6, int(round(10 * lod_scale)))
    diff_g = [[(0.68*(i/nd), 1.82, 0.145), (0.68*(i/nd), 2.08, 0.195), (0.68*(i/nd), rear_wrap_y_base(0.68*(i/nd), 0.285), 0.285)] for i in range(nd + 1)]
    obs.append(build_obj_from_grid("V6_BODY_Rear_Diffuser", diff_g, mats['Recessed intake'], smooth=False, mirror_x=True))
    # Diffuser strakes removed: even recessed, the vertical plates read as
    # stair-stepped blocks under the bumper from rear 3/4. The diffuser stays a smooth lower band.

    # Body-color lower valance. The diffuser is a downward-facing ramp, so from
    # the rear it reads as a wide black slab. This skirt continues the silver
    # bumper down over that ramp and closes the square black wheelhouse corners.
    nvx = max(12, int(round(20 * lod_scale)))
    val_g = []
    for i in range(nvx + 1):
        u = i / nvx
        x = 0.875 * u
        z_top = 0.312 - 0.070 * smoothstep(0.42, 1.0, u)
        z_bot = 0.172 - 0.018 * smoothstep(0.62, 1.0, u)
        col = []
        for tz, proud in ((0.0, -0.006), (0.48, -0.008), (1.0, -0.016)):
            z = z_top * (1.0 - tz) + z_bot * tz
            y = min(2.342, rear_wrap_y_base(min(x, 0.92), z) + proud)
            col.append((x, y, z))
        val_g.append(col)
    obs.append(build_obj_from_grid("V6_BODY_Rear_LowerValance", val_g, mats['Ionic silver white'], smooth=True, mirror_x=True, flip=True))
    return obs


# ---------------------------------------------------------------------------
# 6. Flat Undertray & Dual-Post Aerodynamic Side Mirrors (後視鏡雙柱底座!)
# ---------------------------------------------------------------------------
def build_undertray_and_mirrors(mats, lod_scale=1.0):
    obs = []
    u_ys = [-2.25, -1.95, -1.80, -1.00, -0.85, 0.00, 0.85, 1.00, 1.80, 1.90]
    u_xs = [ 0.45,  0.46,  0.46,  0.46,  0.78, 0.78, 0.78, 0.48, 0.48, 0.50]
    obs.append(build_obj_from_grid("V6_BODY_Undertray", [[(0.0, y, bot_z(y)), (xw, y, bot_z(y))] for y, xw in zip(u_ys, u_xs)], mats['Satin exposed carbon'], smooth=False, mirror_x=True))

    # Dual-post aerodynamic mirror stalks (upper & lower carbon struts anchored cleanly on door shoulder!)
    for idx, (y0, z0, y1, z1) in enumerate([
        (-0.56, 0.875, -0.50, 0.935),  # front/upper post
        (-0.46, 0.872, -0.45, 0.922),  # rear/lower post
    ]):
        s_rings = []
        for k in range(5):
            t = k / 4.0
            sx = 0.805 + 0.095 * t
            sy = y0 + (y1 - y0) * t
            sz = z0 + (z1 - z0) * t
            s_rings.append([(sx, sy - 0.014, sz - 0.007), (sx, sy + 0.014, sz - 0.007),
                            (sx, sy + 0.014, sz + 0.007), (sx, sy - 0.014, sz + 0.007)])
        obs.append(build_closed_tube_strip(f"V6_BODY_MirrorStalk_{idx}", s_rings, mats['Satin exposed carbon'], smooth=True, mirror_x=True, cap_ends=True))

    # Sleek aerodynamic mirror housing cap (|X| out to 1.035 m)
    nm = max(6, int(round(10 * lod_scale)))
    m_rings = []
    for i in range(nm + 1):
        u = i / nm
        x = 0.885 + 0.150 * u
        y_c = -0.495 + 0.055 * u
        z_c = 0.928 + 0.030 * u
        ry = 0.052 * (0.38 + 0.62 * math.sin(u * math.pi * 0.85))
        rz = 0.042 * (0.38 + 0.62 * math.sin(u * math.pi * 0.85))
        m_rings.append([(x, y_c + ry*math.cos(k*2*math.pi/8), z_c + rz*math.sin(k*2*math.pi/8)) for k in range(8)])
    obs.append(build_closed_tube_strip("V6_BODY_SideMirrors", m_rings, mats['Ionic silver white'], smooth=True, mirror_x=True, cap_ends=True))
    return obs


def build_all_v6_body(mats, lod_name='near'):
    lod_scale = {'near': 1.0, 'mid': 0.70, 'far': 0.45}[lod_name]
    obs = []
    obs.extend(build_unified_main_shell(mats, lod_scale=lod_scale))
    obs.extend(build_front_details(mats, lod_scale=lod_scale))
    obs.extend(build_side_accents_and_handles(mats, lod_scale=lod_scale))
    obs.extend(build_floating_buttress(mats, lod_scale=lod_scale))
    obs.extend(build_rear_fascia_and_diffuser(mats, lod_scale=lod_scale))
    obs.extend(build_undertray_and_mirrors(mats, lod_scale=lod_scale))
    # Strictly clamp exterior Y to official 4.689 m envelope [-2.3445, +2.3445]
    for ob in obs:
        if ob.type != 'MESH': continue
        for v in ob.data.vertices:
            if v.co.y < -2.3445: v.co.y = -2.3445
            elif v.co.y > 2.3445: v.co.y = 2.3445
        ob.data.update()
    return obs
