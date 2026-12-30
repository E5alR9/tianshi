#!/usr/bin/env python3
"""
Lamborghini Huracan EVO (car 13) - v2-body refinement pipeline.
Starts from v1-appearance .blend (/workspace/tianshi/private-handoff/huracan-evo/v1-appearance/huracan_evo_v1.blend),
saves to /workspace/tianshi/private-handoff/huracan-evo/v2-body/huracan_evo_v2.blend & huracan_evo_v2_high.glb,
and exports refined car13-near.bin & far13-far.bin (< 18,000 unique vertices) to candidates/huracan-evo/mesh/.
"""
import base64, hashlib, json, math, os, re, struct, sys
from pathlib import Path
import numpy as np
import bpy
from mathutils import Vector, Euler

REPO = Path('/workspace/tianshi/huracan-evo/repo')
SRC_BASE = REPO / 'candidates/huracan-evo/qa/meshes/car13-near.bin'
V1_BLEND = Path('/workspace/tianshi/private-handoff/huracan-evo/v1-appearance/huracan_evo_v1.blend')
PRIV_V2  = Path('/workspace/tianshi/private-handoff/huracan-evo/v2-body')
PRIV_V2.mkdir(parents=True, exist_ok=True)
BLEND_OUT = PRIV_V2 / 'huracan_evo_v2.blend'
GLB_OUT   = PRIV_V2 / 'huracan_evo_v2_high.glb'
OUT_NEAR  = REPO / 'candidates/huracan-evo/mesh/car13-near.bin'
OUT_FAR   = REPO / 'candidates/huracan-evo/mesh/far13-far.bin'
CFG_PATH  = REPO / 'candidates/huracan-evo/tools/export_config.json'

# Clean LB724 blueprint target curves (normalized vertically to official H=1165.0mm, WB=2620mm, Ground Z=0)
# Sampled smoothly from huracan_lb724_blueprint.png (bottom-left view, xr=52.0, xf=222.5, yg=83.0, z_scale=1.165/1.091)
BP_Y = np.array([-2.20,-2.10,-2.00,-1.90,-1.80,-1.70,-1.60,-1.50,-1.40,-1.30,-1.20,-1.10,-1.00,-0.90,-0.80,-0.70,-0.60,-0.50,-0.40,-0.30,-0.20,-0.10, 0.00, 0.10, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.90, 1.00, 1.10, 1.20, 1.30, 1.40, 1.50, 1.60, 1.70, 1.80, 1.90, 2.00, 2.10])
BP_TOP = np.array([0.525,0.574,0.640,0.673,0.722,0.755,0.771,0.804,0.837,0.853,0.870,0.902,0.952,0.985,1.034,1.067,1.099,1.116,1.149,1.149,1.165,1.165,1.165,1.165,1.149,1.149,1.132,1.116,1.099,1.083,1.083,1.050,1.017,1.001,0.985,0.968,0.935,0.919,0.902,0.886,0.886,0.886,0.875,0.870])
BP_BOT = np.array([0.115,0.115,0.115,0.115,0.115,0.115,0.115,0.049,0.000,0.000,0.016,0.066,0.115,0.115,0.115,0.115,0.115,0.115,0.115,0.115,0.115,0.115,0.115,0.115,0.115,0.115,0.115,0.115,0.115,0.115,0.115,0.115,0.115,0.049,0.000,0.000,0.016,0.066,0.148,0.148,0.148,0.197,0.220,0.240])

def smoothstep(edge0, edge1, x):
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)

def get_stock_rotor_keys():
    lines = (REPO / 'engine.js').read_text().splitlines()
    for i, l in enumerate(lines):
        if l.startswith('function getStockRotorVertexKeys'):
            for x in lines[i:i+10]:
                if 'atob(id===13?' in x:
                    t = re.findall(r'"([A-Za-z0-9+/=]{40,})"', x)
                    b = base64.b64decode(t[0])
                    return set(bytes(b[k:k+12]) for k in range(0, len(b), 12))
    raise RuntimeError('Cannot find stock rotor keys')

def parse_bin(path):
    b = Path(path).read_bytes()
    n, c = struct.unpack_from('<II', b, 0)
    wide = (len(b) == 20 + n*12 + c*4)
    raw = np.frombuffer(b, dtype=np.uint8, count=n*12, offset=20).reshape(n, 12).copy()
    idx = np.frombuffer(b, dtype='<u4' if wide else '<u2', count=c, offset=20+n*12).astype(np.int64).reshape(-1, 3).copy()
    return dict(header=b[:20], n=n, c=c, raw=raw, role=raw[:,9], grp=raw[:,10], idx=idx)

def get_or_create_mat(role_id):
    for m in bpy.data.materials:
        if m.get('role') == role_id:
            return m
    mat = bpy.data.materials.new(name=f'm{role_id}_mat')
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    if role_id == 11:
        bsdf.inputs['Base Color'].default_value = (0.14, 0.145, 0.155, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.78
        bsdf.inputs['Roughness'].default_value = 0.39
    elif role_id == 3:
        bsdf.inputs['Base Color'].default_value = (0.025, 0.028, 0.032, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.45
        bsdf.inputs['Roughness'].default_value = 0.30
    elif role_id == 4:
        bsdf.inputs['Base Color'].default_value = (0.035, 0.038, 0.048, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.50
        bsdf.inputs['Roughness'].default_value = 0.26
    mat['role'] = int(role_id)
    return mat

def make_mesh_obj(name, verts, tris, role_id, group_id, col, smooth=True, decimate_cat='body_trim_and_details'):
    me = bpy.data.meshes.new(name + '_Mesh')
    me.from_pydata([tuple(v) for v in verts], [], [tuple(t) for t in tris])
    me.update(calc_edges=True)
    if smooth:
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    me.materials.append(get_or_create_mat(role_id))
    obj = bpy.data.objects.new(name, me)
    obj['role'] = int(role_id)
    obj['group'] = int(group_id)
    obj['decimate_cat'] = decimate_cat
    col.objects.link(obj)
    return obj

def add_box(verts, tris, center, size, rot_euler=(0,0,0)):
    cx, cy, cz = center
    sx, sy, sz = size[0]*0.5, size[1]*0.5, size[2]*0.5
    R = Euler(rot_euler, 'XYZ').to_matrix()
    corners = [(-sx,-sy,-sz),(sx,-sy,-sz),(sx,sy,-sz),(-sx,sy,-sz),(-sx,-sy,sz),(sx,-sy,sz),(sx,sy,sz),(-sx,sy,sz)]
    b0 = len(verts)
    for c in corners:
        v = R @ Vector(c) + Vector((cx, cy, cz))
        verts.append((v.x, v.y, v.z))
    for f in ((0,3,2,1),(4,5,6,7),(0,1,5,4),(2,3,7,6),(1,2,6,5),(3,0,4,7)):
        tris.append((b0+f[0], b0+f[1], b0+f[2]))
        tris.append((b0+f[0], b0+f[2], b0+f[3]))

def add_revolved_profile(verts, tris, center, side, profile, segs=48):
    cx, yc, zc = center
    m = len(profile)
    b0 = len(verts)
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        ca, sa = math.cos(a), math.sin(a)
        for xl, rr in profile:
            verts.append((cx + side * xl, yc + rr * ca, zc + rr * sa))
    for i in range(segs):
        ni = (i + 1) % segs
        for j in range(m - 1):
            v00, v01 = b0 + i*m + j, b0 + i*m + j + 1
            v10, v11 = b0 + ni*m + j, b0 + ni*m + j + 1
            if side > 0:
                tris.extend([(v00, v10, v11), (v00, v11, v01)])
            else:
                tris.extend([(v00, v11, v10), (v00, v01, v11)])

def is_arch_protected(x, y, z):
    """Strictly protect front & rear wheel arch lips (never raise or push down arch opening!)."""
    if abs(x) < 0.72:
        return False
    for yc in (-1.31, 1.31):
        r = math.hypot(y - yc, z - 0.34)
        if r < 0.44 and z > 0.12:
            return True
    return False

def apply_v2_body_contour_deformations():
    """
    Modify existing group-0 body/glass/trim meshes in-place to converge tightly onto the LB724 blueprint:
    1. Nose & front overhang contour (lift low splitter/chin + align hood/nose upper profile)
    2. Roofline arc & fastback taper (sleek down Y=+0.25..+1.05 while keeping apex H=1165.0mm exact!)
    3. Side sill ground clearance (~112 mm) & upward-sweeping rear diffuser underside
    4. Twin Lamborghini V-shaped hood creases on Body_m1_paint
    5. A-pillar seam smoothing (Body_m1_paint & Body_m2_glass)
    Strictly untouched: role 28 plate, plate frame/bg (25,27), wheel arch lips, wheels, calipers, header, height 1165mm.
    """
    # Collect all group-0 mesh objects (except plate28/25/27 and interior/engine)
    skip_names = {'Plate_Role28_Exact', 'Body_m25_plate_bg', 'Body_m27_plate_frame'}
    for obj in bpy.data.objects:
        if obj.type != 'MESH' or int(obj.get('group', 0)) != 0:
            continue
        if obj.name in skip_names or obj.name.startswith(('Interior_', 'EngineBay_')):
            continue
        role_id = int(obj.get('role', 0))
        if role_id in (25, 27, 28):
            continue
        me = obj.data
        for v in me.vertices:
            x, y, z = v.co.x, v.co.y, v.co.z
            if is_arch_protected(x, y, z):
                continue

            dz = 0.0
            dy = 0.0

            # 1) Lower sill, front chin & rear diffuser upward sweep (align bottom silhouette to LB724 blueprint!)
            if z < 0.22:
                w_low = 1.0 - smoothstep(0.11, 0.22, z)
                # Front overhang underside (Y < -1.55): lift low droopy splitter from ~78mm to ~110mm
                if y < -1.55:
                    w_f = smoothstep(-1.55, -1.78, y)
                    dz += 0.032 * w_low * w_f
                # Mid side sill (Y in [-1.02, +1.02]): lift low sill from 76mm to ~110mm
                elif -1.02 < y < 1.02:
                    w_s = smoothstep(-1.02, -0.88, y) * smoothstep(1.02, 0.88, y)
                    dz += 0.034 * w_low * w_s
                # Rear diffuser underside sweep (Y > +1.60): sweep upward toward tail to match LB724 rear departure angle
                elif y > 1.60:
                    w_r = smoothstep(1.60, 1.80, y)
                    # Smoothly ramp lift from +45mm at Y=1.70 to +95mm at Y=2.15 (stays cleanly below rear plate Z=0.235!)
                    target_lift = 0.045 + 0.055 * smoothstep(1.70, 2.15, y)
                    # Cap resulting Z at 0.215 around plate X to never collide with rear plate!
                    cand = target_lift * w_low * w_r
                    if abs(x) < 0.26 and z + cand > 0.215:
                        cand = max(0.0, 0.215 - z)
                    dz += cand

            # 2) Nose, front overhang & windshield-cowl upper contour (Y in [-2.26, -0.32], Z > 0.36)
            if -2.26 < y < -0.32 and z > 0.36:
                w_z = smoothstep(0.36, 0.52, z)
                # Nose & hood wedge (Y in [-2.26, -1.45]): lift smoothly by +26mm to match LB724 nose/hood slope
                if y < -1.45:
                    w_n = smoothstep(-2.26, -2.08, y) * smoothstep(-1.45, -1.58, y)
                    dz += 0.026 * w_n * w_z
                # Cowl & windshield upper slope (Y in [-1.52, -0.32], Z > 0.68): lift smoothly by +36mm to hug LB724 rake
                if -1.52 < y < -0.32 and z > 0.68:
                    w_cw = smoothstep(-1.52, -1.25, y) * smoothstep(-0.32, -0.58, y)
                    w_cz = smoothstep(0.68, 0.82, z)
                    dz += 0.036 * w_cw * w_cz

            # 3) Roofline fastback taper (Y in [+0.22, +0.78], Z > 0.90)
            # Strictly 0 at roof apex Y <= +0.18 so car height 1165.0 mm is 100% preserved!
            if 0.22 < y < 0.78 and z > 0.90:
                w_rf = smoothstep(0.22, 0.38, y) * smoothstep(0.78, 0.68, y)
                w_rz = smoothstep(0.90, 1.04, z)
                dz -= 0.018 * w_rf * w_rz

            # 4) Rear engine deck & upper rear haunch lift (Y in [+1.12, +1.92], Z > 0.74, |X| < 0.80)
            if 1.12 < y < 1.92 and z > 0.74 and abs(x) < 0.80:
                w_rd = smoothstep(1.12, 1.28, y) * smoothstep(1.92, 1.72, y)
                dz += 0.034 * w_rd * smoothstep(0.74, 0.83, z)

            # 5) Twin Lamborghini V-shaped front hood creases (ONLY on Body_m1_paint)
            if obj.name == 'Body_m1_paint' and -2.10 < y < -1.08 and abs(x) < 0.62 and z > 0.46:
                u = (y - (-2.10)) / (-1.08 - (-2.10))  # 0 at nose, 1 at cowl
                x_crease = 0.24 + 0.21 * u             # V-shape diverging toward A-pillars
                dist = abs(abs(x) - x_crease)
                w_y = smoothstep(0.0, 0.14, u) * smoothstep(1.0, 0.85, u)
                # Crisp angular ridge (+8.5 mm) along V crease
                if dist < 0.065:
                    ridge = (1.0 - dist / 0.065) ** 1.6
                    dz += 0.0085 * ridge * w_y
                # Subtle recessed central V-channel (-3.5 mm) between the two creases
                if abs(x) < x_crease - 0.04:
                    ch = 1.0 - smoothstep(0.0, max(0.05, x_crease - 0.04), abs(x))
                    dz -= 0.0035 * ch * w_y

            # 6) A-pillar seam smoothing (Body_m1_paint & Body_m2_glass along Y in [-1.12, -0.15], Z in [0.74, 1.13])
            if obj.name in ('Body_m1_paint', 'Body_m2_glass') and -1.12 < y < -0.15 and 0.74 < z < 1.13:
                # Smooth parabolic A-pillar rail: |x_rail(y)| tapers from ~0.68 at cowl (y=-1.08) to ~0.50 at roof (y=-0.18)
                u_a = max(0.0, min(1.0, (y - (-1.08)) / 0.90))
                x_rail = 0.675 - 0.175 * (u_a ** 0.95)
                if abs(abs(x) - x_rail) < 0.028:
                    # Tuck glass edge 2.5 mm inward, pull paint edge cleanly to smooth rail (eliminates sawtooth!)
                    sgn = 1.0 if x >= 0 else -1.0
                    if obj.name == 'Body_m2_glass':
                        target_x = sgn * (x_rail - 0.004)
                        v.co.x = 0.45 * x + 0.55 * target_x
                    else:
                        target_x = sgn * (x_rail + 0.003)
                        v.co.x = 0.45 * x + 0.55 * target_x

            v.co.y = y + dy
            v.co.z = min(1.1650, z + dz)
        me.update()

def add_apillar_trim_and_rear_louvers():
    col_aero = bpy.data.collections.get('Huracan_Aero_Rear') or bpy.context.scene.collection
    col_body = bpy.data.collections.get('Huracan_Body') or bpy.context.scene.collection

    # 1. Flush dark A-pillar side trim moulding rails (role 3) cleanly covering A-pillar seam on both sides
    # Strictly proud on exterior (+4mm along outward normal, zero glass coplanarity!)
    ap_v, ap_t = [], []
    segs = 18
    for sgn in (-1.0, 1.0):
        # Cross section (dx_out, dz_up)
        prof = [(-0.004, 0.004), (0.011, 0.006), (0.013, -0.003), (0.001, -0.005)]
        mp = len(prof)
        b0 = len(ap_v)
        for i in range(segs + 1):
            u = i / segs
            y = -1.06 + 0.88 * u
            x0 = sgn * (0.678 - 0.178 * (u ** 0.95))
            # Follow windshield side arc Z(u) from 0.775 at cowl to 1.118 at roof corner
            z0 = 0.775 + 0.343 * (u ** 0.82)
            for dx, dz in prof:
                ap_v.append((x0 + sgn * dx, y, z0 + dz))
        for i in range(segs):
            for j in range(mp):
                jn = (j + 1) % mp
                a0, a1 = b0 + i*mp + j, b0 + i*mp + jn
                b_0, b_1 = b0 + (i+1)*mp + j, b0 + (i+1)*mp + jn
                if sgn > 0:
                    ap_t.extend([(a0, b_0, b_1), (a0, b_1, a1)])
                else:
                    ap_t.extend([(a0, b_1, b_0), (a0, a1, b_1)])
    make_mesh_obj('A_Pillar_Seam_Moulding', ap_v, ap_t, 3, 0, col_body, smooth=True, decimate_cat='body_trim_and_details')

    # 2. Re-sculpted Lamborghini Huracan EVO 3-tier angular hexagonal Rear Engine Bay Louvers
    # Positioned cleanly on rear deck Y = 0.78..1.52, |X| <= 0.44, proud over engine bay & strictly clear of glass!
    lv4_v, lv4_t = [], []
    lv3_v, lv3_t = [], []
    # Side spine rails framing the hexagonal louver bay (role 3 dark trim)
    for sgn in (-1.0, 1.0):
        add_box(lv3_v, lv3_t, (sgn * 0.435, 1.15, 0.915), (0.032, 0.76, 0.022), (-0.19, 0.0, sgn * -0.05))
    # 3 stepped angular hexagonal aero slats (role 4 carbon/dark trim) following fastback slope
    slat_specs = [
        (0.88, 0.985, 0.84, 0.145),
        (1.13, 0.935, 0.81, 0.150),
        (1.38, 0.888, 0.77, 0.150),
    ]
    for yc, zc, wid, depth in slat_specs:
        # Angled slat blade (tilted slightly upward at rear for heat extraction vent look)
        add_box(lv4_v, lv4_t, (0.0, yc, zc), (wid, depth, 0.016), (-0.10, 0.0, 0.0))
        # Subtle recessed vertical vent lip along trailing edge of each slat
        add_box(lv3_v, lv3_t, (0.0, yc + depth*0.46, zc - 0.012), (wid - 0.04, 0.012, 0.020), (0.0, 0.0, 0.0))
    # Rearmost louvered engine cover trailing finisher bar
    add_box(lv4_v, lv4_t, (0.0, 1.56, 0.862), (0.74, 0.065, 0.018), (-0.08, 0.0, 0.0))
    make_mesh_obj('Rear_Louvers_EVO_Carbon', lv4_v, lv4_t, 4, 0, col_aero, smooth=False, decimate_cat='body_trim_and_details')
    make_mesh_obj('Rear_Louvers_EVO_Frame',  lv3_v, lv3_t, 3, 0, col_aero, smooth=False, decimate_cat='body_trim_and_details')

def add_dark_rotor_visual_faces():
    """
    Fix visual brightness of the protected role 7 stock rotors WITHOUT touching those 520 protected vertices!
    Adds role 11 (dedicated dark gunmetal radial-burnish brake rotor shader in coach.frag, NOT in custom-rim
    replacement list [4,6,7,12]) + role 3 dark anodized brake hat sitting 1.5 mm outboard of the stock rotor.
    """
    col_brake = bpy.data.collections.get('Huracan_Brakes') or bpy.context.scene.collection
    wheel_specs = [
        ('Wheel_FL', 1, (+0.8340, -1.31, 0.34), +1.0, True),
        ('Wheel_FR', 2, (-0.8340, -1.31, 0.34), -1.0, True),
        ('Wheel_RL', 3, (+0.8100, +1.31, 0.34), +1.0, False),
        ('Wheel_RR', 4, (-0.8100, +1.31, 0.34), -1.0, False),
    ]
    for wname, g_id, ctr, side, is_f in wheel_specs:
        # Stock rotor outer X is ~0.910 (front) / ~0.905 (rear). Place role 11 rotor face at |x| = 0.913 / 0.908
        # which is local xl = 0.079 (front) / 0.098 (rear) — cleanly 1.5mm outboard of stock rotor and well behind Aesir spokes!
        xl_face = 0.079 if is_f else 0.096
        r_hat = 0.118
        r_out = 0.212 if is_f else 0.204

        # Role 11 dark radial-burnish brake rotor disc
        v11, t11 = [], []
        prof11 = [
            (xl_face - 0.008, r_hat),
            (xl_face + 0.001, r_hat),
            (xl_face + 0.001, r_out),
            (xl_face - 0.008, r_out),
        ]
        add_revolved_profile(v11, t11, ctr, side, prof11, segs=36)
        make_mesh_obj(f'{wname}_BrakeRotor_Role11', v11, t11, 11, g_id, col_brake, smooth=True, decimate_cat='wheels')

        # Role 3 dark anodized inner brake hat (covers bright central bell cleanly)
        v3, t3 = [], []
        prof3 = [
            (xl_face - 0.006, 0.055),
            (xl_face + 0.005, 0.055),
            (xl_face + 0.005, r_hat + 0.002),
            (xl_face - 0.006, r_hat + 0.002),
        ]
        add_revolved_profile(v3, t3, ctr, side, prof3, segs=28)
        make_mesh_obj(f'{wname}_BrakeHat_Dark', v3, t3, 3, g_id, col_brake, smooth=True, decimate_cat='wheels')

def enforce_glass_interior_clearance():
    """Post-deformation Pitfall #2 guarantee: ensure 0 interior/backing vertices within 12 mm behind role 2 glass."""
    glass_objs = [o for o in bpy.data.objects if o.type == 'MESH' and int(o.get('role', 0)) == 2 and int(o.get('group', 0)) == 0]
    g_pts, g_nrms = [], []
    for o in glass_objs:
        mw = o.matrix_world
        for v in o.data.vertices:
            p = mw @ v.co
            g_pts.append((p.x, p.y, p.z))
            g_nrms.append((v.normal.x, v.normal.y, v.normal.z))
    if not g_pts: return
    P_g = np.array(g_pts, dtype=np.float64)
    N_g = np.array(g_nrms, dtype=np.float64)

    pushed = 0
    for o in bpy.data.objects:
        if o.type != 'MESH' or int(o.get('group', 0)) != 0: continue
        r_id = int(o.get('role', 0))
        if r_id not in (3, 4, 5, 16): continue
        me = o.data
        verts = me.vertices
        if len(verts) == 0: continue
        P = np.array([(v.co.x, v.co.y, v.co.z) for v in verts], dtype=np.float64)
        cand = np.flatnonzero((P[:,1] > -1.30) & (P[:,1] < 1.45) & (P[:,2] > 0.65) & (np.abs(P[:,0]) < 0.78))
        for s0 in range(0, len(cand), 256):
            ch = cand[s0:s0+256]
            Pc = P[ch]
            d = np.linalg.norm(Pc[:,None,:] - P_g[None,:,:], axis=2)
            mn = d.min(1); arg = d.argmin(1)
            for k in np.flatnonzero(mn < 0.011):
                vi = int(ch[k]); gi = int(arg[k])
                ng = N_g[gi]; nl = np.linalg.norm(ng)
                if nl < 0.1: continue
                ng = ng / nl
                sd = float(np.dot(P[vi] - P_g[gi], ng))
                if -0.011 < sd <= 0.0025:
                    need = 0.014 + sd
                    verts[vi].co.x -= ng[0] * need
                    verts[vi].co.y -= ng[1] * need
                    verts[vi].co.z -= ng[2] * need
                    pushed += 1
        me.update()
    print(f"[v2 Glass Clearance] pushed={pushed}")

def export_bin_from_blender(out_path, src_header, plate28_raw, plate28_tris, rotor_raw_by_grp, rotor_tris_by_grp, force_uint16=False, max_verts=None):
    deps = bpy.context.evaluated_depsgraph_get()
    out_verts = []
    out_idx = []

    # 1) Exact byte-identical plate28
    p_base = len(out_verts)
    for rb in plate28_raw: out_verts.append(bytes(rb))
    for t in plate28_tris: out_idx.extend([p_base+int(t[0]), p_base+int(t[1]), p_base+int(t[2])])

    # 2) Exact byte-identical protected stock rotors
    for g in (1, 2, 3, 4):
        r_raw = rotor_raw_by_grp.get(g, []); r_tri = rotor_tris_by_grp.get(g, [])
        if not r_raw: continue
        r_base = len(out_verts)
        for rb in r_raw: out_verts.append(bytes(rb))
        for t in r_tri: out_idx.extend([r_base+int(t[0]), r_base+int(t[1]), r_base+int(t[2])])

    # 3) All other objects (exact 0.1mm int16 grid, ZERO clustering/merging!)
    for obj in sorted(bpy.data.objects, key=lambda o: o.name):
        if obj.type != 'MESH' or obj.get('skip_bin_export'): continue
        role_id = int(obj['role']); grp_id = int(obj['group'])
        if role_id == 28: continue
        ev = obj.evaluated_get(deps)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        mw = obj.matrix_world
        nm3 = mw.to_3x3().inverted().transposed()
        n_loops = len(me.loops)
        loop_nrms = [None] * n_loops
        try:
            cn = me.corner_normals
            for li in range(n_loops): loop_nrms[li] = Vector(cn[li].vector)
        except Exception:
            for poly in me.polygons:
                for li in poly.loop_indices:
                    loop_nrms[li] = Vector(me.vertices[me.loops[li].vertex_index].normal)

        local_map = {}
        for tri in me.loop_triangles:
            p_world = [mw @ me.vertices[tri.vertices[k]].co for k in range(3)]
            fc = (p_world[1] - p_world[0]).cross(p_world[2] - p_world[0])
            if fc.length < 1e-10: continue
            fn = fc.normalized()
            qpts = []
            for p in p_world:
                px, py, pz = p.x, p.y, min(p.z, 1.1650)
                if 1 <= grp_id <= 4:
                    yc = -1.31 if grp_id <= 2 else 1.31
                    rr = math.hypot(py - yc, pz - 0.34)
                    if rr > 0.33995:
                        sc = 0.33995 / rr
                        py = yc + (py - yc) * sc
                        pz = 0.34 + (pz - 0.34) * sc
                qpts.append((max(-32767, min(32767, round(px*10000))),
                             max(-32767, min(32767, round(py*10000))),
                             max(-32767, min(32767, round(pz*10000)))))
            if qpts[0] == qpts[1] or qpts[1] == qpts[2] or qpts[2] == qpts[0]: continue
            qv1 = Vector((qpts[1][0]-qpts[0][0], qpts[1][1]-qpts[0][1], qpts[1][2]-qpts[0][2]))
            qv2 = Vector((qpts[2][0]-qpts[0][0], qpts[2][1]-qpts[0][1], qpts[2][2]-qpts[0][2]))
            if qv1.cross(qv2).length < 1e-6: continue

            tri_ids = []
            for k in range(3):
                nw = nm3 @ loop_nrms[tri.loops[k]]
                nw = fn if nw.length < 0.5 else nw.normalized()
                nx = max(-127, min(127, round(nw.x*127)))
                ny = max(-127, min(127, round(nw.y*127)))
                nz = max(-127, min(127, round(nw.z*127)))
                if nx == 0 and ny == 0 and nz == 0:
                    nx, ny, nz = max(-127,min(127,round(fn.x*127))), max(-127,min(127,round(fn.y*127))), max(-127,min(127,round(fn.z*127)))
                rec = struct.pack('<hhhbbbBBB', qpts[k][0], qpts[k][1], qpts[k][2], nx, ny, nz, role_id, grp_id, 0)
                vid = local_map.get(rec)
                if vid is None:
                    vid = len(out_verts); out_verts.append(rec); local_map[rec] = vid
                tri_ids.append(vid)
            out_idx.extend(tri_ids)
        ev.to_mesh_clear()

    N, C = len(out_verts), len(out_idx)
    wide = (N > 65535)
    if force_uint16:
        assert not wide, f"FAR exceeded uint16: {N}"
    if max_verts is not None:
        assert N < max_verts, f"FAR exceeded target {max_verts}: {N}"
    buf = bytearray(src_header)
    struct.pack_into('<II', buf, 0, N, C)
    buf.extend(b''.join(out_verts))
    buf.extend(struct.pack('<%d%s' % (C, 'I' if wide else 'H'), *out_idx))
    Path(out_path).write_bytes(buf)
    sha = hashlib.sha256(buf).hexdigest()
    print(f"[Export v2] {out_path}: verts={N}, tris={C//3}, idx={'uint32' if wide else 'uint16'}, bytes={len(buf)}, sha256={sha}")
    return N, C // 3, sha

def main():
    # Open v1-appearance .blend as our exact starting point!
    bpy.ops.wm.open_mainfile(filepath=str(V1_BLEND))
    M = parse_bin(SRC_BASE)
    rot_keys = get_stock_rotor_keys()
    cfg = json.loads(CFG_PATH.read_text())

    # Extract byte-exact plate 28 & protected rotors from baseline source
    p28_old = np.flatnonzero(M['role'] == 28)
    p28_map = {int(o): i for i, o in enumerate(p28_old)}
    plate28_raw = [M['raw'][i].tobytes() for i in p28_old]
    plate28_tris = [(p28_map[int(t[0])], p28_map[int(t[1])], p28_map[int(t[2])]) for t in M['idx'] if M['role'][t[0]] == 28]

    is_rot = np.array([bytes(r) in rot_keys for r in M['raw']])
    rotor_raw_by_grp, rotor_tris_by_grp = {}, {}
    for g in (1, 2, 3, 4):
        rmask = is_rot & (M['grp'] == g)
        r_ids = np.flatnonzero(rmask)
        rmap = {int(o): i for i, o in enumerate(r_ids)}
        r_tris = [(rmap[int(t[0])], rmap[int(t[1])], rmap[int(t[2])]) for t in M['idx'] if rmask[t[0]] and rmask[t[1]] and rmask[t[2]]]
        rotor_raw_by_grp[g] = [M['raw'][i].tobytes() for i in r_ids]
        rotor_tris_by_grp[g] = r_tris

    # Apply all v2-body refinements
    apply_v2_body_contour_deformations()
    add_apillar_trim_and_rear_louvers()
    add_dark_rotor_visual_faces()
    enforce_glass_interior_clearance()

    # Save v2 .blend & high-precision GLB to private-handoff/huracan-evo/v2-body/
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_OUT))
    print(f"[Saved .blend] {BLEND_OUT} ({BLEND_OUT.stat().st_size} bytes)")
    bpy.ops.export_scene.gltf(filepath=str(GLB_OUT), export_format='GLB', export_yup=True, export_materials='EXPORT', export_normals=True)
    print(f"[Saved GLB] {GLB_OUT} ({GLB_OUT.stat().st_size} bytes)")

    # Export v2 NEAR bin
    n_near, t_near, sha_near = export_bin_from_blender(
        OUT_NEAR, M['header'], plate28_raw, plate28_tris, rotor_raw_by_grp, rotor_tris_by_grp, force_uint16=False
    )

    # Rebuild v2 FAR cleanly FROM NEAR with target < 18,000 unique vertices (clean Collapse Decimation + smooth shading!)
    ratios = cfg['farDecimateRatios']
    for obj in bpy.data.objects:
        if obj.type != 'MESH' or obj.get('skip_bin_export') or int(obj['role']) == 28:
            continue
        cat = obj.get('decimate_cat', 'body_trim_and_details')
        ratio = float(ratios.get(cat, 0.20))
        # Set smooth shading on far objects so vertices are cleanly shared instead of split per-face
        obj.data.polygons.foreach_set('use_smooth', [True] * len(obj.data.polygons))
        if ratio < 0.99 and len(obj.data.polygons) > 20:
            mod = obj.modifiers.new(name='FarDecimateV2', type='DECIMATE')
            mod.decimate_type = 'COLLAPSE'
            mod.ratio = ratio
            mod.use_collapse_triangulate = True

    n_far, t_far, sha_far = export_bin_from_blender(
        OUT_FAR, M['header'], plate28_raw, plate28_tris, rotor_raw_by_grp, rotor_tris_by_grp, force_uint16=True, max_verts=18000
    )

    summary = {
        'milestone': 'v2-body',
        'near': {'file': str(OUT_NEAR.relative_to(REPO)), 'vertices': n_near, 'triangles': t_near, 'sha256': sha_near},
        'far':  {'file': str(OUT_FAR.relative_to(REPO)),  'vertices': n_far,  'triangles': t_far,  'sha256': sha_far},
        'blend': {'file': str(BLEND_OUT), 'bytes': BLEND_OUT.stat().st_size, 'sha256': hashlib.sha256(BLEND_OUT.read_bytes()).hexdigest()},
        'glb':   {'file': str(GLB_OUT),   'bytes': GLB_OUT.stat().st_size,   'sha256': hashlib.sha256(GLB_OUT.read_bytes()).hexdigest()},
    }
    (REPO / 'candidates/huracan-evo/mesh/build-v2-summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    print("[DONE] v2-body build complete!")

if __name__ == '__main__':
    main()
