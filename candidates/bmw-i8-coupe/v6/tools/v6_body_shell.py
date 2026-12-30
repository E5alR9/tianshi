"""BMW i8 Coupe (2014) v6 Stage 1 — From-scratch quad-topology body shell & closed cabin placeholder.

Engine coordinates: +X driver left, -Y forward, +Z up.
Aligned to 2014 BMW i8 Coupe official specs & v4 wheel/arch references:
  Length: 4.689 m (Y in [-2.3445, +2.3445])
  Width:  1.942 m excl. mirrors (rear quarter half-width 0.9705 m)
  Height: 1.293 m (Z in [0.000, 1.293])
  Wheelbase: 2.800 m (front axle Y = -1.400, rear axle Y = +1.400)
  Front outer arch: center (Y=-1.400, Z=0.35150), R = 0.4165 m
  Rear outer arch:  center (Y=+1.400, Z=0.35075), R = 0.3958 m
"""
import math
import bpy
import bmesh
from mathutils import Vector

def interp1d(x, xs, ys):
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    lo, hi = 0, len(xs) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if xs[mid] <= x:
            lo = mid
        else:
            hi = mid
    t = (x - xs[lo]) / (xs[hi] - xs[lo])
    n = len(xs)
    def slope(i):
        if i == 0:
            return (ys[1] - ys[0]) / (xs[1] - xs[0])
        if i == n - 1:
            return (ys[-1] - ys[-2]) / (xs[-1] - xs[-2])
        m0 = (ys[i] - ys[i - 1]) / (xs[i] - xs[i - 1])
        m1 = (ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i])
        if m0 * m1 <= 0.0:
            return 0.0
        return 2.0 * m0 * m1 / (m0 + m1)
    dx = xs[hi] - xs[lo]
    m0 = slope(lo) * dx
    m1 = slope(hi) * dx
    t2 = t * t
    t3 = t2 * t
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

# Planform half-width W(y) (exact from 4-view blueprint, excl. mirrors)
_W_YS = [-2.3445, -2.30, -2.20, -2.05, -1.85, -1.65, -1.40, -1.00, -0.50, 0.00, 0.50, 0.90, 1.15, 1.40, 1.65, 1.85, 2.05, 2.22, 2.31, 2.3445]
_W_XS = [ 0.000,   0.48,  0.72,  0.865, 0.922, 0.938, 0.946, 0.942, 0.946, 0.952, 0.956, 0.963, 0.968, 0.9705, 0.968, 0.954, 0.875, 0.720, 0.520, 0.000]

# Outer shoulder / beltline Z
_BELT_YS = [-2.3445, -2.25, -2.05, -1.80, -1.40, -1.00, -0.50, 0.00, 0.50, 0.95, 1.25, 1.50, 1.80, 2.05, 2.25, 2.3445]
_BELT_ZS = [ 0.525,   0.605, 0.700, 0.785, 0.856, 0.875, 0.885, 0.898, 0.915, 0.932, 0.948, 0.940, 0.915, 0.905, 0.885, 0.860]

# Centerline hood Z
_CENTER_YS = [-2.3445, -2.20, -1.95, -1.65, -1.35, -1.00, -0.90]
_CENTER_ZS = [ 0.545,   0.648, 0.742, 0.815, 0.860, 0.884, 0.894]

# Lower sill / body bottom Z
_BOT_YS = [-2.3445, -2.22, -1.95, -1.75, -1.00, -0.50, 0.00, 0.50, 1.00, 1.75, 1.95, 2.15, 2.30, 2.3445]
_BOT_ZS = [ 0.178,   0.156, 0.145, 0.138, 0.132, 0.132, 0.132, 0.134, 0.136, 0.156, 0.195, 0.252, 0.295, 0.315]

# Cabin roofline centerline Z (blueprint side view, peak 1.293 m)
_ROOF_YS = [-1.05, -0.88, -0.68, -0.45, -0.22,  0.00,  0.22,  0.45,  0.70,  0.98,  1.25,  1.52,  1.78,  2.02]
_ROOF_ZS = [ 0.884, 0.968, 1.062, 1.162, 1.246, 1.286, 1.293, 1.290, 1.275, 1.226, 1.158, 1.088, 1.022, 0.955]

# Sleek pinched coupe roof-edge half-width
_ROOF_W_YS = [-1.05, -0.75, -0.40,  0.00,  0.35,  0.70,  1.05,  1.40,  1.75,  2.02]
_ROOF_W_XS = [ 0.690, 0.640, 0.595, 0.558, 0.548, 0.538, 0.518, 0.490, 0.455, 0.415]

# Cabin base (greenhouse sill) half-width
_CAB_BASE_YS = [-1.05, -0.75, -0.35,  0.10,  0.55,  0.95,  1.35,  1.75,  2.02]
_CAB_BASE_XS = [ 0.775, 0.800, 0.808, 0.800, 0.782, 0.748, 0.698, 0.630, 0.545]

def body_half_w(y): return interp1d(y, _W_YS, _W_XS)
def belt_z(y): return interp1d(y, _BELT_YS, _BELT_ZS)
def center_hood_z(y): return interp1d(y, _CENTER_YS, _CENTER_ZS)
def bot_z(y): return interp1d(y, _BOT_YS, _BOT_ZS)
def roof_z(y): return interp1d(y, _ROOF_YS, _ROOF_ZS)
def roof_half_w(y): return interp1d(y, _ROOF_W_YS, _ROOF_W_XS)
def cabin_base_half_w(y): return interp1d(y, _CAB_BASE_YS, _CAB_BASE_XS)


# Front wrap-around planform: given |X| in [0, x_max], return front bumper Y in [-2.3445, -1.8165]
def front_wrap_y(x, z):
    """Smooth super-elliptical BMW i8 nose planform Y(x, z)."""
    x_max = 0.925
    u = clamp(abs(x) / x_max, 0.0, 1.0)
    # Rounded wide nose: flat-ish across kidneys, curves back smoothly at headlights & corners
    y_plan = -2.3335 + 0.517 * (u ** 2.65)
    # Subtle shark-nose rake: upper nose lip slightly forward, lower splitter tucked slightly back
    zb = bot_z(y_plan)
    zt = belt_z(y_plan)
    v = clamp((z - zb) / max(zt - zb, 0.05), 0.0, 1.0)
    rake = 0.026 * ((1.0 - v) ** 1.5) - 0.010 * math.sin(v * math.pi)
    return max(-2.3345, y_plan + rake * (1.0 - 0.5 * u))

# Rear wrap-around planform: given |X| in [0, x_max], return rear bumper Y in [1.7958, 2.3445]
def rear_wrap_y(x, z):
    """Smooth layered BMW i8 rear planform Y(x, z)."""
    x_max = 0.960
    u = clamp(abs(x) / x_max, 0.0, 1.0)
    y_plan = 2.3445 - 0.548 * (u ** 3.1)
    zb = bot_z(y_plan)
    zt = belt_z(y_plan)
    v = clamp((z - zb) / max(zt - zb, 0.05), 0.0, 1.0)
    # Lower diffuser undercut + subtle central license bay recess
    undercut = 0.035 * ((1.0 - v) ** 1.6)
    recess = 0.020 * math.sin(clamp((v - 0.22) / 0.55, 0.0, 1.0) * math.pi) * (1.0 - smoothstep(0.68, 0.88, u))
    return min(2.3445, y_plan - undercut - recess)


def side_x_profile(y, z):
    """Sculpted side-wall |X|(y, z) with wheel flares, tumblehome & teardrop door scoop."""
    w_max = body_half_w(y)
    zb = bot_z(y)
    zt = belt_z(y)
    t = clamp((z - zb) / max(zt - zb, 0.05), 0.0, 1.0)
    if t < 0.18:
        u = t / 0.18
        sec = 0.920 + 0.072 * math.sin(u * math.pi * 0.5)
    elif t < 0.78:
        u = (t - 0.18) / 0.60
        sec = 0.992 + 0.008 * math.sin(u * math.pi)
    else:
        u = (t - 0.78) / 0.22
        sec = 0.992 - 0.062 * (u * u)

    x = w_max * sec

    # Signature BMW i8 teardrop concave scoop on door (Y in [-0.96, +1.06])
    if -0.98 < y < 1.10:
        env_y = smoothstep(-0.95, -0.52, y) * (1.0 - smoothstep(0.65, 1.06, y))
        z_scoop_c = 0.36 + 0.16 * smoothstep(-0.85, 0.95, y)
        half_h = 0.16 + 0.06 * smoothstep(-0.85, 0.75, y)
        dz = abs(z - z_scoop_c) / half_h
        if dz < 1.0:
            x -= 0.068 * env_y * ((1.0 - dz * dz) ** 1.5)

    # Rear haunch (clamped to 0.9705 m)
    if 0.85 < y < 1.85:
        fy = math.exp(-((y - 1.40) / 0.36) ** 2)
        fz = smoothstep(0.45, 0.78, z) * (1.0 - smoothstep(0.84, 0.96, z))
        x = min(0.9705, x + 0.014 * fy * fz)

    # Front fender flare (clamped to 0.950 m)
    if -1.85 < y < -0.95:
        fy = math.exp(-((y + 1.40) / 0.36) ** 2)
        fz = smoothstep(0.45, 0.78, z) * (1.0 - smoothstep(0.82, 0.90, z))
        x = min(0.950, x + 0.010 * fy * fz)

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
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-4)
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
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(ob.data); bm.free(); ob.data.update()
    return ob

def weld_objects_into_one(name, obs, mat):
    """Join multiple quad-grid objects into ONE welded seamless mesh with averaged smooth normals."""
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
    # Weld boundary vertices shared across zones!
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=2.5e-3)
    bad = [f for f in bm.faces if len(f.verts) < 3 or f.calc_area() < 1e-8]
    if bad:
        bmesh.ops.delete(bm, geom=bad, context='FACES')
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(ob.data)
    bm.free()
    for p in ob.data.polygons:
        p.use_smooth = True
    ob.data.update()
    return ob


# ---------------------------------------------------------------------------
# 1. Unified Continuous Body Shell (Front Wrap + Arches + Door + Rear Wrap)
# ---------------------------------------------------------------------------
def build_unified_main_shell(mats, lod_scale=1.0):
    """Builds the entire silver exterior body shell as ONE seamlessly welded
    Class-A quad mesh (no vertical seam creases between zones!), plus dark inner
    wheel-arch return flanges and wheelhouse tubs."""
    nz = max(6, int(round(12 * lod_scale)))
    na = max(16, int(round(28 * lod_scale)))
    nr = max(4, int(round(6 * lod_scale)))
    # Ensure na_f == nz and na_r == nz so arch zone vertical boundaries weld 1-to-1 with adjacent zones!
    na_f = nz
    na_r = nz
    na_t = max(8, na - na_f - na_r)
    na = na_f + na_t + na_r

    def arch_bounds(cy, cz, r):
        zb_f = bot_z(cy - r)
        zb_r = bot_z(cy + r)
        th0 = -math.asin(clamp((cz - zb_f) / r, 0.0, 0.92))
        th1 = math.pi + math.asin(clamp((cz - zb_r) / r, 0.0, 0.92))
        return th0, th1, cy - r * math.cos(th0), cy - r * math.cos(th1)

    f_th0, f_th1, f_yf, f_yr = arch_bounds(FA_Y, FA_Z, FA_R)
    r_th0, r_th1, r_yf, r_yr = arch_bounds(RA_Y, RA_Z, RA_R)

    silver_parts = []
    other_parts = []

    # --- Zone 1: Unified Front Wrap-Around Nose & Front Overhang (X=0..front arch y=f_yf) ---
    nfw = max(12, int(round(22 * lod_scale)))
    front_grid = []
    for i in range(nfw + 1):
        u = i / nfw  # 0 = nose centerline (X=0, Y=-2.3445), 1 = front arch edge (Y=f_yf)
        # Smooth wrap parameter
        x_nom = 0.925 * math.sin(u * math.pi * 0.5)
        y_nom = front_wrap_y(x_nom, 0.45)
        if i == nfw:
            y_nom = f_yf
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
                # Smoothly blend wrap X with sculpted side X near outer corner
                x_s = side_x_profile(y_nom, z)
                x = x_nom * (1.0 - u * u) + x_s * (u * u) if u > 0.5 else x_nom
                # Subtle tumblehome at top/bottom of front corner
                x *= (0.94 + 0.06 * math.sin(v * math.pi)) if u < 0.95 else 1.0
                y = front_wrap_y(x, z)
                # Blend y to exact f_yf at u -> 1
                y = y * (1.0 - smoothstep(0.85, 1.0, u)) + f_yf * smoothstep(0.85, 1.0, u)
            col.append((x, y, z))
        front_grid.append(col)
    silver_parts.append(build_obj_from_grid("_tmp_front_wrap", front_grid, mats['Ionic silver white'], smooth=True, mirror_x=True))

    # --- Helper for Radial Wheel-Arch Surround (welds 1-to-1 with nz vertical rows!) ---
    def make_arch(tag, cy, cz, r, th0, th1, y_front, y_rear):
        inner_pts, outer_pts = [], []
        for k in range(na + 1):
            s = k / na
            th = th0 + (th1 - th0) * s
            yi = cy - r * math.cos(th)
            zi = cz + r * math.sin(th)
            xi = side_x_profile(yi, zi)
            if cy > 0:
                xi = clamp(max(xi, 0.948 + 0.0225 * math.sin(clamp(th, 0.0, math.pi))), 0.0, 0.9705)
            else:
                xi = clamp(max(xi, 0.892 + 0.032 * math.sin(clamp(th, 0.0, math.pi))), 0.0, 0.948)
            inner_pts.append((xi, yi, zi))

            if k <= na_f:
                v = k / na_f
                yo = y_front
                zo = bot_z(yo) + (belt_z(yo) - bot_z(yo)) * v
            elif k <= na_f + na_t:
                v = (k - na_f) / na_t
                yo = y_front + (y_rear - y_front) * v
                zo = belt_z(yo)
            else:
                v = (k - na_f - na_t) / na_r
                yo = y_rear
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
                x_sc = side_x_profile(y, z)
                x = xi * (1.0 - t) + xo * t
                x = (0.55 * x + 0.45 * x_sc + 0.006 * math.sin(t * math.pi)) if 0 < j < nr else x
                x = min(x, 0.9705 if cy > 0 else 0.950)
                col.append((x, y, z))
            grid.append(col)
        silver_parts.append(build_obj_from_grid(f"_tmp_arch_{tag}", grid, mats['Ionic silver white'], smooth=True, mirror_x=True))

        # Upward-folded inner return flange
        lip_g = [[(xi, yi, zi), (xi - 0.014, yi, zi + 0.010), (xi - 0.032, yi, zi + 0.026)] for (xi, yi, zi) in inner_pts]
        other_parts.append(build_obj_from_grid(f"V6_BODY_{tag}Arch_ReturnLip", lip_g, mats['Satin exposed carbon'], smooth=True, mirror_x=True, flip=True))

        # Closed dark wheelhouse tub
        x_in = 0.50 if cy < 0 else 0.52
        tub_g = []
        for k, (xi, yi, zi) in enumerate(inner_pts):
            th = th0 + (th1 - th0) * (k / na)
            yt = cy - (r + 0.045) * math.cos(th)
            zt = cz + (r + 0.045) * math.sin(th)
            tub_g.append([(xi - 0.032, yi, zi + 0.026), (xi - 0.060, yt, zt), (x_in, yt, zt), (x_in, cy, cz)])
        other_parts.append(build_obj_from_grid(f"V6_BODY_{tag}Arch_Wheelhouse", tub_g, mats['Recessed intake'], smooth=False, mirror_x=True, flip=True))

    # --- Zone 2: Front Wheel Arch ---
    make_arch("Front", FA_Y, FA_Z, FA_R, f_th0, f_th1, f_yf, f_yr)

    # --- Zone 3: Mid-Body Door & Teardrop Scoop ---
    ny_mid = max(14, int(round(24 * lod_scale)))
    mid_grid = []
    for i in range(ny_mid + 1):
        y = f_yr + (r_yf - f_yr) * (i / ny_mid)
        zb, zt = bot_z(y), belt_z(y)
        mid_grid.append([(side_x_profile(y, zb + (zt - zb) * (j / nz)), y, zb + (zt - zb) * (j / nz)) for j in range(nz + 1)])
    silver_parts.append(build_obj_from_grid("_tmp_mid_door", mid_grid, mats['Ionic silver white'], smooth=True, mirror_x=True))

    # --- Zone 4: Rear Wheel Arch (0.9705 m haunch) ---
    make_arch("Rear", RA_Y, RA_Z, RA_R, r_th0, r_th1, r_yf, r_yr)

    # --- Zone 5: Rear Overhang Wrap (silver outer quarter panel from y=r_yr around to |X|=0.76) ---
    nrw = max(8, int(round(14 * lod_scale)))
    rear_outer_g = []
    for i in range(nrw + 1):
        u = i / nrw  # 0 at rear arch edge (y=r_yr), 1 at rear black-belt boundary (|X|=0.76)
        x_t = 0.960 * (1.0 - u) + 0.760 * u
        y_nom = r_yr if i == 0 else rear_wrap_y(x_t, 0.55)
        zb, zt = bot_z(y_nom), belt_z(y_nom)
        col = []
        for j in range(nz + 1):
            v = j / nz
            z = zb + (zt - zb) * v
            if i == 0:
                col.append((side_x_profile(r_yr, z), r_yr, z))
            else:
                x = x_t * (0.94 + 0.06 * math.sin(v * math.pi))
                y = rear_wrap_y(x, z)
                y = r_yr * (1.0 - smoothstep(0.0, 0.18, u)) + y * smoothstep(0.0, 0.18, u)
                col.append((x, y, z))
        rear_outer_g.append(col)
    silver_parts.append(build_obj_from_grid("_tmp_rear_outer", rear_outer_g, mats['Ionic silver white'], smooth=True, mirror_x=True))

    # --- Front Hood Outer Silver Deck (welds along beltline!) ---
    ny_h = max(10, int(round(18 * lod_scale)))
    nx_h = max(6, int(round(10 * lod_scale)))
    def scoop_hw(y):
        return 0.24 + 0.32 * (smoothstep(-2.22, -0.95, y) ** 0.75)

    hood_outer = []
    hood_center = []
    for i in range(ny_h + 1):
        u = i / ny_h
        y = -2.335 + (-0.95 - (-2.335)) * u
        # Outer edge matches front wrap / side beltline
        xw_edge = side_x_profile(y, belt_z(y)) if y >= f_yf else min(0.925, 0.925 * (max(0.0, (y + 2.3445) / 0.528) ** (1.0 / 2.65)) * 0.95)
        xs_edge = min(scoop_hw(y), xw_edge * 0.85)
        zc = center_hood_z(y)
        zb = belt_z(y)
        vent_y = smoothstep(-1.82, -1.68, y) * (1.0 - smoothstep(-1.42, -1.26, y))

        col_c = []
        nxc = max(4, nx_h // 2)
        for j in range(nxc + 1):
            v = j / nxc
            x = xs_edge * v
            vent_x = 1.0 - smoothstep(0.18, 0.34, x)
            z = zc - 0.008 * (v * v) - 0.032 * vent_y * vent_x
            col_c.append((x, y, z))
        hood_center.append(col_c)

        col_o = []
        for j in range(nx_h + 1):
            v = j / nx_h
            x = xs_edge + (xw_edge - xs_edge) * v
            fender_crown = 0.018 * math.sin(v * math.pi) * math.exp(-((y + 1.45) / 0.45) ** 2)
            z = (zc - 0.008) * (1.0 - v) + zb * v + fender_crown
            col_o.append((x, y, z))
        hood_outer.append(col_o)

    silver_parts.append(build_obj_from_grid("_tmp_hood_silver", hood_outer, mats['Ionic silver white'], smooth=True, mirror_x=True, flip=True))
    other_parts.append(build_obj_from_grid("V6_BODY_Hood_BlackCenter", hood_center, mats['Satin exposed carbon'], smooth=True, mirror_x=True, flip=True))

    # Weld ALL silver body shell pieces into ONE seamless Class-A mesh!
    main_shell = weld_objects_into_one("V6_BODY_MainShell", silver_parts, mats['Ionic silver white'])
    return [main_shell] + other_parts


# ---------------------------------------------------------------------------
# 2. Front U-Fascia Details: Twin Kidneys, Slim Laser Headlights, Lower U-Intake
# ---------------------------------------------------------------------------
def build_front_details(mats, lod_scale=1.0):
    obs = []

    # 2A. Authentic Wide BMW i8 Twin Kidney Grilles (rounded rectangular, |X| in [0.028, 0.39], Z in [0.435, 0.540])
    nk = max(16, int(round(24 * lod_scale)))
    cx, cz = 0.208, 0.490
    rx, rz = 0.172, 0.050
    ring_out, ring_in, ring_back = [], [], []
    for k in range(nk + 1):
        th = k * 2.0 * math.pi / nk
        # Superellipse (n=3.5) for crisp BMW kidney silhouette!
        ct, st = math.cos(th), math.sin(th)
        sx = math.copysign(abs(ct) ** 0.58, ct)
        sz = math.copysign(abs(st) ** 0.58, st)
        dx = rx * sx
        dz = rz * sz * (1.0 - 0.10 * sx)
        x = cx + dx
        z = cz + dz
        ys = front_wrap_y(x, z)
        ring_out.append((x, ys - 0.008, z))
        ring_in.append((cx + dx * 0.87, ys - 0.010, cz + dz * 0.78))
        ring_back.append((cx + dx * 0.84, ys + 0.014, cz + dz * 0.74))
    obs.append(build_obj_from_grid("V6_BODY_Kidney_BlueFrame", [ring_out, ring_in, ring_back], mats['Electric blue accent'], smooth=True, mirror_x=True))

    # Dark recessed kidney mesh backing (conforms to front_wrap_y)
    kb_g = []
    for i in range(7):
        u = i / 6.0
        x = (cx - rx * 0.85) + (2.0 * rx * 0.85) * u
        zb = cz - rz * 0.76
        zt = cz + rz * 0.76
        kb_g.append([(x, front_wrap_y(x, zb) - 0.002, zb), (x, front_wrap_y(x, zt) - 0.002, zt)])
    obs.append(build_obj_from_grid("V6_BODY_Kidney_Intake", kb_g, mats['Recessed intake'], smooth=False, mirror_x=True))

    # 2B. Swept-Back Slim Laser Headlights (100% flush-proud on front_wrap_y!)
    nh = max(8, int(round(14 * lod_scale)))
    hl_back, hl_led, hl_lens = [], [], []
    for i in range(nh + 1):
        u = i / nh
        x = 0.405 + 0.465 * u  # 0.405 to 0.870 m!
        zb = 0.455 + 0.095 * (u ** 1.1)
        zt = 0.535 + 0.090 * (u ** 1.1)
        yb = front_wrap_y(x, zb)
        yt = front_wrap_y(x, zt)
        hl_back.append([(x, yb - 0.004, zb), (x, yt - 0.004, zt)])
        # Crisp U-shaped Cool White LED blade
        zl0 = zb + 0.010
        zl1 = zb + 0.028
        hl_lens.append([(x, yb - 0.008, zb), (x, yt - 0.008, zt)])
        hl_led.append([(x, front_wrap_y(x, zl0) - 0.011, zl0), (x, front_wrap_y(x, zl1) - 0.011, zl1)])
    obs.append(build_obj_from_grid("V6_BODY_Headlight_Housing", hl_back, mats['Recessed intake'], smooth=False, mirror_x=True))
    obs.append(build_obj_from_grid("V6_BODY_Headlight_LED", hl_led, mats['Cool white LED'], smooth=True, mirror_x=True))
    obs.append(build_obj_from_grid("V6_BODY_Headlight_Lens", hl_lens, mats['Dark laminated glass'], smooth=True, mirror_x=True))

    # 2C. Lower U-Shaped Front Bumper Intake & Black Splitter (conforms cleanly to front_wrap_y!)
    ni = max(10, int(round(16 * lod_scale)))
    intake_g, splitter_g = [], []
    for i in range(ni + 1):
        u = i / ni
        x = 0.72 * u
        # Inverted-V / U-shape: higher in center (0.37), sweeps down & out to splitter corner (0.19)
        zt = 0.375 - 0.180 * (u ** 1.9)
        zb = 0.172 - 0.018 * u
        yb = front_wrap_y(x, zb)
        yt = front_wrap_y(x, zt)
        intake_g.append([(x, yb - 0.005, zb), (x, yt - 0.005, zt)])
        splitter_g.append([(x, yb - 0.008, zb + 0.006), (x, yb + 0.065, zb - 0.012)])
    obs.append(build_obj_from_grid("V6_BODY_Front_LowerIntake", intake_g, mats['Recessed intake'], smooth=False, mirror_x=True))
    obs.append(build_obj_from_grid("V6_BODY_Front_Splitter", splitter_g, mats['Satin exposed carbon'], smooth=True, mirror_x=True))

    # 2D. Side Air-Curtain Vertical Slits (flush on curved front corners, |X| in [0.68, 0.85])
    ac_g = []
    for i in range(5):
        u = i / 4.0
        x = 0.69 + 0.15 * u
        zb = 0.168
        zt = 0.390 + 0.045 * u
        ac_g.append([(x, front_wrap_y(x, zb) - 0.006, zb), (x, front_wrap_y(x, zt) - 0.006, zt)])
    obs.append(build_obj_from_grid("V6_BODY_Front_AirCurtain", ac_g, mats['Satin exposed carbon'], smooth=True, mirror_x=True))
    return obs


# ---------------------------------------------------------------------------
# 3. Side Black Air-Curtain Sill, Electric Blue Accent & Butterfly Door Shutlines
# ---------------------------------------------------------------------------
def build_side_accents_and_shutlines(mats, lod_scale=1.0):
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
        blue_g.append([
            (side_x_profile(y, zb_b) + 0.008, y, zb_b),
            (side_x_profile(y, zt_b) + 0.008, y, zt_b),
        ])
    obs.append(build_obj_from_grid("V6_BODY_Side_BlackCurtain", curtain_g, mats['Satin exposed carbon'], smooth=True, mirror_x=True))
    obs.append(build_obj_from_grid("V6_BODY_Side_BlueSill", blue_g, mats['Electric blue accent'], smooth=True, mirror_x=True))

    def make_shutline(name, pts_yz, width=0.006):
        g = [[(side_x_profile(y, z) + 0.006, y - width*0.5, z), (side_x_profile(y, z) + 0.006, y + width*0.5, z)] for (y, z) in pts_yz]
        return build_obj_from_grid(name, g, mats['Painted panel gap'], smooth=False, mirror_x=True)

    obs.append(make_shutline("V6_BODY_Shutline_FrontDoor", [(-0.92 + 0.04*(k/8.0), 0.24 + 0.62*(k/8.0)) for k in range(9)]))
    obs.append(make_shutline("V6_BODY_Shutline_RearDoor",  [(0.38 + 0.44*(k/10.0), 0.26 + 0.64*(k/10.0)) for k in range(11)]))
    return obs


# ---------------------------------------------------------------------------
# 4. Floating C-Pillar Buttress Wings & Open Aerodynamic Air Channels (Tucked!)
# ---------------------------------------------------------------------------
def build_floating_buttress(mats, lod_scale=1.0):
    nb = max(12, int(round(20 * lod_scale)))
    rings = []
    for i in range(nb + 1):
        u = i / nb  # 0 at roof rail (Y=+0.68), 1 at floating tail lip (Y=+2.18)
        y = 0.68 + (2.18 - 0.68) * u
        # Smoothly tracks roofline down to just above the taillight lip (Z~0.905)
        z_top = roof_z(y) * (1.0 - 0.35 * u) + (belt_z(y) + 0.032) * (0.35 * u)
        # Strictly tucked inside rear fender envelope (never pokes out in front/rear views!)
        max_x = side_x_profile(y, belt_z(y)) - 0.025
        x_raw = 0.545 + 0.315 * smoothstep(0.0, 0.72, u) - 0.060 * smoothstep(0.72, 1.0, u)
        x_out = min(x_raw, max_x)
        chord = 0.130 + 0.035 * math.sin(u * math.pi) - 0.040 * u
        thick = 0.036 - 0.012 * u
        rings.append([
            (x_out,                  y, z_top),
            (x_out - chord * 0.45,   y, z_top + 0.008),
            (x_out - chord,          y, z_top - 0.006),
            (x_out - chord * 0.85,   y, z_top - thick),
            (x_out - chord * 0.30,   y, z_top - thick * 0.90),
            (x_out - 0.006,          y, z_top - thick * 0.45),
        ])
    ob_wing = build_closed_tube_strip("V6_BODY_FlyingButtress_Wing", rings, mats['Ionic silver white'], smooth=True, mirror_x=True, cap_ends=True)

    # Dark open aero channel floor underneath the floating wing
    ch_g = []
    for i in range(nb + 1):
        u = i / nb
        y = 0.85 + (2.08 - 0.85) * u
        x_in = cabin_base_half_w(y) - 0.02
        x_out = side_x_profile(y, belt_z(y))
        z_out = belt_z(y)
        z_in = z_out - 0.055 * math.sin(u * math.pi) - 0.018
        ch_g.append([(x_in, y, z_in), (0.5*(x_in+x_out), y, z_in - 0.016), (x_out, y, z_out)])
    ob_ch = build_obj_from_grid("V6_BODY_Buttress_AeroChannel", ch_g, mats['Satin exposed carbon'], smooth=True, mirror_x=True, flip=True)
    return [ob_wing, ob_ch]


# ---------------------------------------------------------------------------
# 5. Full-Width Black-Belt Layered Rear Fascia, U-Taillights, Blue C-Brackets & Diffuser
# ---------------------------------------------------------------------------
def build_rear_fascia_and_diffuser(mats, lod_scale=1.0):
    obs = []
    nrx = max(12, int(round(20 * lod_scale)))
    nrz = max(6, int(round(10 * lod_scale)))

    # 5A. Rear deck top lid (Y in [1.95, 2.34])
    deck_g = []
    for i in range(6):
        u = i / 5.0
        y = 1.95 + (2.34 - 1.95) * u
        xw = min(0.88, side_x_profile(y, belt_z(y)))
        z_c = 0.955 - 0.085 * u
        z_e = belt_z(y)
        deck_g.append([(xw * (j / 7.0), y, z_c * (1.0 - (j/7.0)**2) + z_e * ((j/7.0)**2)) for j in range(8)])
    obs.append(build_obj_from_grid("V6_BODY_Rear_DeckLid", deck_g, mats['Satin exposed carbon'], smooth=True, mirror_x=True, flip=True))

    # 5B. Full-width Black-Belt Central Rear Fascia (|X| from 0 to 0.77, welds seamlessly with silver rear outer corner!)
    rear_black = []
    for i in range(nrx + 1):
        u = i / nrx
        x_nom = 0.770 * u
        y_nom = rear_wrap_y(x_nom, 0.55)
        zb, zt = bot_z(y_nom), 0.875 * (1.0 - 0.2 * u * u) + belt_z(y_nom) * (0.2 * u * u)
        col = []
        for j in range(nrz + 1):
            v = j / nrz
            z = zb + (zt - zb) * v
            x = x_nom * (0.94 + 0.06 * math.sin(v * math.pi)) if u > 0.7 else x_nom
            y = rear_wrap_y(x, z)
            col.append((x, y, z))
        rear_black.append(col)
    obs.append(build_obj_from_grid("V6_BODY_RearFascia_BlackCenter", rear_black, mats['Satin exposed carbon'], smooth=True, mirror_x=True, flip=True))

    # 5C. Layered U-Shaped Red LED Taillights (conforms cleanly to rear_wrap_y!)
    nt = max(10, int(round(16 * lod_scale)))
    tl_back, tl_low, tl_up = [], [], []
    for i in range(nt + 1):
        u = i / nt  # 0 inner, 1 outer corner
        x = 0.36 + 0.48 * u
        zb = 0.760 + 0.032 * u
        zt = 0.855 + 0.035 * u
        yb = rear_wrap_y(x, zb)
        yt = rear_wrap_y(x, zt)
        tl_back.append([(x, yb + 0.002, zb), (x, yt + 0.002, zt)])
        # Lower glowing red U-blade (sweeps up cleanly at outer edge)
        z0 = zb + 0.010 + 0.038 * (u ** 2.6)
        z1 = z0 + 0.026
        tl_low.append([(x, rear_wrap_y(x, z0) + 0.009, z0), (x, rear_wrap_y(x, z1) + 0.009, z1)])
        # Upper thin red accent bar completing the C/U light signature
        zu0 = zt - 0.020
        zu1 = zt - 0.005
        tl_up.append([(x, rear_wrap_y(x, zu0) + 0.009, zu0), (x, rear_wrap_y(x, zu1) + 0.009, zu1)])
    obs.append(build_obj_from_grid("V6_BODY_Taillight_Housing", tl_back, mats['Recessed intake'], smooth=False, mirror_x=True, flip=True))
    obs.append(build_obj_from_grid("V6_BODY_Taillight_ULedLower", tl_low, mats['Brake & rear light'], smooth=True, mirror_x=True, flip=True))
    obs.append(build_obj_from_grid("V6_BODY_Taillight_ULedUpper", tl_up, mats['Brake & rear light'], smooth=True, mirror_x=True, flip=True))

    # 5D. Iconic Rear Electric Blue C-Bracket Trim (100% flush on rear_wrap_y, ZERO floating!)
    c_xz = [
        (0.42, 0.325), (0.64, 0.365), (0.74, 0.435),
        (0.76, 0.545), (0.73, 0.655), (0.64, 0.705), (0.46, 0.710),
    ]
    c_rings = []
    for x, z in c_xz:
        yc = rear_wrap_y(x, z) + 0.007
        c_rings.append([
            (x - 0.016, yc + 0.006, z - 0.014),
            (x + 0.016, yc + 0.006, z - 0.014),
            (x + 0.016, yc - 0.008, z + 0.014),
            (x - 0.016, yc - 0.008, z + 0.014),
        ])
    obs.append(build_closed_tube_strip("V6_BODY_Rear_BlueCBracket", c_rings, mats['Electric blue accent'], smooth=True, mirror_x=True, cap_ends=True))

    # 5E. Rear Underbody Diffuser & Strakes
    nd = max(6, int(round(10 * lod_scale)))
    diff_g = [[(0.68*(i/nd), 1.82, 0.145), (0.68*(i/nd), 2.08, 0.195), (0.68*(i/nd), rear_wrap_y(0.68*(i/nd), 0.285), 0.285)] for i in range(nd + 1)]
    obs.append(build_obj_from_grid("V6_BODY_Rear_Diffuser", diff_g, mats['Recessed intake'], smooth=False, mirror_x=True))
    for fi, fx in enumerate((0.18, 0.38, 0.56)):
        y_end = rear_wrap_y(fx, 0.26)
        fin_g = [
            [(fx - 0.008, 1.88, 0.155), (fx - 0.008, y_end, 0.275)],
            [(fx + 0.008, 1.88, 0.155), (fx + 0.008, y_end, 0.275)],
            [(fx + 0.008, 1.88, 0.130), (fx + 0.008, y_end, 0.220)],
            [(fx - 0.008, 1.88, 0.130), (fx - 0.008, y_end, 0.220)],
        ]
        obs.append(build_obj_from_grid(f"V6_BODY_DiffuserFin_{fi}", fin_g, mats['Satin exposed carbon'], smooth=False, mirror_x=True))
    return obs


# ---------------------------------------------------------------------------
# 6. Flat Undertray & Side Mirrors
# ---------------------------------------------------------------------------
def build_undertray_and_mirrors(mats, lod_scale=1.0):
    obs = []
    u_ys = [-2.25, -1.95, -1.80, -1.00, -0.85, 0.00, 0.85, 1.00, 1.80, 1.95, 2.20]
    u_xs = [ 0.45,  0.46,  0.46,  0.46,  0.78, 0.78, 0.78, 0.48, 0.48, 0.52, 0.48]
    u_g = [[(0.0, y, bot_z(y)), (xw, y, bot_z(y))] for y, xw in zip(u_ys, u_xs)]
    obs.append(build_obj_from_grid("V6_BODY_Undertray", u_g, mats['Satin exposed carbon'], smooth=False, mirror_x=True))

    # Sleek door-mounted aerodynamic side mirrors (Z=0.91..0.97, |X| out to 1.035 m)
    nm = max(6, int(round(10 * lod_scale)))
    m_rings = []
    for i in range(nm + 1):
        u = i / nm
        x = 0.81 + 0.225 * u
        y_c = -0.52 + 0.07 * u
        z_c = 0.895 + 0.055 * u
        ry = 0.052 * (0.28 + 0.72 * math.sin(u * math.pi * 0.85))
        rz = 0.042 * (0.28 + 0.72 * math.sin(u * math.pi * 0.85))
        m_rings.append([(x, y_c + ry * math.cos(k*2*math.pi/8), z_c + rz * math.sin(k*2*math.pi/8)) for k in range(8)])
    obs.append(build_closed_tube_strip("V6_BODY_SideMirrors", m_rings, mats['Ionic silver white'], smooth=True, mirror_x=True, cap_ends=True))
    return obs


# ---------------------------------------------------------------------------
# 7. Separate Temporary Closed-Roof Cabin Placeholder
# ---------------------------------------------------------------------------
def build_cabin_placeholder(mats, lod_scale=1.0):
    obs = []
    ny = max(14, int(round(24 * lod_scale)))
    nx = max(6, int(round(10 * lod_scale)))

    # Closed glossy-black roof panel
    roof_g = []
    for i in range(ny // 2 + 1):
        u = i / (ny // 2)
        y = -0.15 + (1.05 - (-0.15)) * u
        zr, wr = roof_z(y), roof_half_w(y)
        roof_g.append([(wr*(j/nx), y, zr - 0.022*(j/nx)**2) for j in range(nx + 1)])
    obs.append(build_obj_from_grid("V6_CABIN_ClosedRoof", roof_g, mats['Satin exposed carbon'], smooth=True, mirror_x=True, flip=True))

    # Raked windshield glass
    ws_g = []
    for i in range(ny // 2 + 1):
        u = i / (ny // 2)
        y = -1.05 + (-0.15 - (-1.05)) * u
        zr = roof_z(y)
        wr = cabin_base_half_w(y) * (1.0 - u) + roof_half_w(y) * u
        ws_g.append([(wr*(j/nx), y + 0.055*((j/nx)**2)*(1.0 - 0.4*u), zr - 0.024*(j/nx)**2) for j in range(nx + 1)])
    obs.append(build_obj_from_grid("V6_CABIN_WindshieldGlass", ws_g, mats['Dark laminated glass'], smooth=True, mirror_x=True, flip=True))

    # Fastback rear hatch glass
    rg_g = []
    for i in range(ny // 2 + 1):
        u = i / (ny // 2)
        y = 1.05 + (2.02 - 1.05) * u
        zr, wr = roof_z(y), roof_half_w(y)
        rg_g.append([(wr*(j/nx), y, zr - 0.022*(j/nx)**2) for j in range(nx + 1)])
    obs.append(build_obj_from_grid("V6_CABIN_RearHatchGlass", rg_g, mats['Dark laminated glass'], smooth=True, mirror_x=True, flip=True))

    # Flush side greenhouse glass
    sw_g = []
    for i in range(ny + 1):
        u = i / ny
        y = -1.00 + (1.85 - (-1.00)) * u
        z_bot, z_top = belt_z(y) - 0.015, roof_z(y) - 0.022
        x_bot = min(cabin_base_half_w(y), side_x_profile(y, belt_z(y)) - 0.015)
        x_top = roof_half_w(y)
        sw_g.append([(x_bot*(1-j/4.0) + x_top*(j/4.0) + 0.022*math.sin((j/4.0)*math.pi), y, z_bot + (z_top-z_bot)*(j/4.0)) for j in range(5)])
    obs.append(build_obj_from_grid("V6_CABIN_SideGlass", sw_g, mats['Dark laminated glass'], smooth=True, mirror_x=True))

    # A-pillar structural frame
    ap_rings = []
    for i in range(10):
        u = i / 9.0
        y = -1.02 + (-0.12 - (-1.02)) * u
        z = roof_z(y) - 0.020
        x = (cabin_base_half_w(y)*(1-u) + roof_half_w(y)*u) + 0.004
        yc = y + 0.050*(1.0 - 0.4*u)
        ap_rings.append([(x+0.014, yc, z+0.010), (x-0.022, yc, z+0.014), (x-0.026, yc+0.025, z-0.014), (x+0.010, yc+0.025, z-0.016)])
    obs.append(build_closed_tube_strip("V6_CABIN_APillar", ap_rings, mats['Satin exposed carbon'], smooth=True, mirror_x=True, cap_ends=True))

    # Dark interior backing tub
    tub_g = []
    for i in range(12):
        y = -0.92 + (1.75 - (-0.92)) * (i / 11.0)
        xw = cabin_base_half_w(y) - 0.09
        tub_g.append([(0.0, y, 0.25), (xw, y, 0.25), (xw*0.85, y, roof_z(y) - 0.08), (0.0, y, roof_z(y) - 0.08)])
    obs.append(build_obj_from_grid("V6_CABIN_InteriorTub", tub_g, mats['Cockpit charcoal upholstery'], smooth=False, mirror_x=True, flip=True))

    # Minimal LHD steering wheel placeholder on +X
    sw_v, sw_f = [], []
    ns_r, ns_t = 16, 6
    R_sw, r_sw = 0.165, 0.018
    cx, cy, cz, tilt = +0.34, -0.34, 0.78, math.radians(22.0)
    for i in range(ns_r):
        th = i * 2.0 * math.pi / ns_r
        for j in range(ns_t):
            ph = j * 2.0 * math.pi / ns_t
            rad = R_sw + r_sw * math.cos(ph)
            lx, lz, ly = rad * math.cos(th), rad * math.sin(th), r_sw * math.sin(ph)
            sw_v.append((cx + lx, cy + ly*math.cos(tilt) - lz*math.sin(tilt), cz + ly*math.sin(tilt) + lz*math.cos(tilt)))
    for i in range(ns_r):
        i2 = (i + 1) % ns_r
        for j in range(ns_t):
            j2 = (j + 1) % ns_t
            sw_f.append((i*ns_t+j, i2*ns_t+j, i2*ns_t+j2, i*ns_t+j2))
    me = bpy.data.meshes.new("V6_CABIN_SteeringPlaceholder_LHD")
    me.from_pydata(sw_v, [], sw_f); me.update()
    ob_sw = bpy.data.objects.new("V6_CABIN_SteeringPlaceholder_LHD", me)
    bpy.context.collection.objects.link(ob_sw)
    ob_sw.data.materials.append(mats['Cockpit charcoal upholstery'])
    for p in me.polygons: p.use_smooth = True
    obs.append(ob_sw)
    return obs


def build_all_v6_stage1(mats, lod_name='near'):
    lod_scale = {'near': 1.0, 'mid': 0.70, 'far': 0.45}[lod_name]
    obs = []
    obs.extend(build_unified_main_shell(mats, lod_scale=lod_scale))
    obs.extend(build_front_details(mats, lod_scale=lod_scale))
    obs.extend(build_side_accents_and_shutlines(mats, lod_scale=lod_scale))
    obs.extend(build_floating_buttress(mats, lod_scale=lod_scale))
    obs.extend(build_rear_fascia_and_diffuser(mats, lod_scale=lod_scale))
    obs.extend(build_undertray_and_mirrors(mats, lod_scale=lod_scale))
    obs.extend(build_cabin_placeholder(mats, lod_scale=lod_scale))
    for ob in obs:
        if ob.type != 'MESH': continue
        for v in ob.data.vertices:
            if v.co.y < -2.3445: v.co.y = -2.3445
            elif v.co.y > 2.3445: v.co.y = 2.3445
        ob.data.update()
    return obs
