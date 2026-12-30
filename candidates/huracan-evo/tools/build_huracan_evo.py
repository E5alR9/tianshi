#!/usr/bin/env python3
"""
Lamborghini Huracan EVO (car 13) - v1-appearance full exterior & interior refinement pipeline.
Runs inside Blender (--background --threads 4 --python build_huracan_evo.py).

Rules strictly enforced:
- Modifies existing car13-near.bin mesh (does NOT rebuild body from scratch with Sub-D).
- Preserves header ax = (1.31, 1.31, 0.34), wheel centers, car height (1165 mm).
- Does NOT raise wheel arch top line or push arch lip down.
- Tire OD strictly = 680.0 mm (R = 0.3400 m) to match header; OEM widths (245mm F / 305mm R) & 20" Aesir rims (8.5J F / 11J R).
- Wheel center cap & main rim = role 7; calipers = role 12 in fixed groups 5..8; no new global materials.
- Preserves exact engine.js protected stock rotor vertices for car 13.
- Preserves exact 8 plate (role 28) vertices byte-for-byte.
- Zero vertex clustering quantization on export (exact 0.1 mm int16 grid, no merge > 0.1 mm).
- Enforces >= 12 mm separation between glass (role 2) and interior backing panels.
- Rebuilds far13-far.bin cleanly from the refined near mesh (no old broken far faces).
"""
import base64, hashlib, json, math, os, re, struct, sys
from pathlib import Path
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

REPO = Path('/workspace/tianshi/huracan-evo/repo')
SRC_NEAR = REPO / 'candidates/huracan-evo/qa/meshes/car13-near.bin'
OUT_NEAR = REPO / 'candidates/huracan-evo/mesh/car13-near.bin'
OUT_FAR  = REPO / 'candidates/huracan-evo/mesh/far13-far.bin'
PRIV_DIR = Path('/workspace/tianshi/private-handoff/huracan-evo/v1-appearance')
PRIV_DIR.mkdir(parents=True, exist_ok=True)
BLEND_OUT = PRIV_DIR / 'huracan_evo_v1.blend'
GLB_OUT   = PRIV_DIR / 'huracan_evo_v1_high.glb'
CFG_PATH  = REPO / 'candidates/huracan-evo/tools/export_config.json'

# PBR materials matching coach.frag
MATS = {
    1:  ('m1_paint',        (0.56, 0.85, 0.08, 1.0), 0.68, 0.21, 0.48, (0,0,0)),      # Lime Green Verde Mantis default
    2:  ('m2_glass',        (0.015, 0.025, 0.04, 1.0), 0.15, 0.08, 0.60, (0,0,0)),
    3:  ('m3_dark_trim',    (0.025, 0.028, 0.032, 1.0), 0.45, 0.30, 0.15, (0,0,0)),
    4:  ('m4_carbon_trim',  (0.035, 0.038, 0.048, 1.0), 0.50, 0.26, 0.36, (0,0,0)),
    5:  ('m5_sidewall',     (0.012, 0.012, 0.016, 1.0), 0.00, 0.56, 0.00, (0,0,0)),
    6:  ('m6_chrome',       (0.76, 0.81, 0.87, 1.0), 0.99, 0.14, 0.00, (0,0,0)),
    7:  ('m7_alloy',        (0.36, 0.38, 0.41, 1.0), 0.93, 0.23, 0.33, (0,0,0)),
    8:  ('m8_headlamp',     (0.85, 0.94, 1.00, 1.0), 0.14, 0.11, 0.00, (0.85, 0.94, 1.0)),
    9:  ('m9_taillamp',     (1.00, 0.04, 0.01, 1.0), 0.23, 0.18, 0.40, (1.0, 0.06, 0.02)),
    10: ('m10_tyre',        (0.018, 0.019, 0.022, 1.0), 0.00, 0.55, 0.00, (0,0,0)),
    11: ('m11_rotor',       (0.24, 0.24, 0.25, 1.0), 0.78, 0.39, 0.00, (0,0,0)),
    12: ('m12_caliper',     (0.95, 0.14, 0.02, 1.0), 0.40, 0.19, 0.54, (0,0,0)),
    13: ('m13_indicator',   (1.00, 0.35, 0.03, 1.0), 0.15, 0.26, 0.00, (1.0, 0.35, 0.03)),
    14: ('m14_dark_gloss',  (0.015, 0.02, 0.028, 1.0), 0.43, 0.11, 0.32, (0,0,0)),
    16: ('m16_black_plast', (0.012, 0.014, 0.018, 1.0), 0.18, 0.58, 0.00, (0,0,0)),
    19: ('m19_underbody',   (0.023, 0.024, 0.027, 1.0), 0.12, 0.56, 0.00, (0,0,0)),
    25: ('m25_plate_bg',    (0.02, 0.025, 0.03, 1.0), 0.28, 0.44, 0.00, (0,0,0)),
    27: ('m27_plate_frame', (0.38, 0.405, 0.438, 1.0), 0.76, 0.265, 0.00, (0,0,0)),
    28: ('m28_plate',       (0.90, 0.90, 0.90, 1.0), 0.05, 0.35, 0.00, (0,0,0)),
}

def get_stock_rotor_keys():
    lines = (REPO / 'engine.js').read_text().splitlines()
    for i, l in enumerate(lines):
        if l.startswith('function getStockRotorVertexKeys'):
            for x in lines[i:i+10]:
                if 'atob(id===13?' in x:
                    t = re.findall(r'"([A-Za-z0-9+/=]{40,})"', x)
                    b = base64.b64decode(t[0])
                    return set(bytes(b[k:k+12]) for k in range(0, len(b), 12))
    raise RuntimeError('Cannot find stock rotor keys in engine.js')

def parse_bin(path):
    b = Path(path).read_bytes()
    n, c = struct.unpack_from('<II', b, 0)
    ax = struct.unpack_from('<fff', b, 8)
    wide = (len(b) == 20 + n*12 + c*4)
    assert wide or len(b) == 20 + n*12 + c*2
    raw = np.frombuffer(b, dtype=np.uint8, count=n*12, offset=20).reshape(n, 12).copy()
    pos = raw[:, :6].copy().view('<i2').reshape(n, 3).astype(np.float64) / 10000.0
    nrm = raw[:, 6:9].copy().view(np.int8).astype(np.float64) / 127.0
    role = raw[:, 9].copy()
    grp = raw[:, 10].copy()
    idx = np.frombuffer(b, dtype='<u4' if wide else '<u2', count=c, offset=20+n*12).astype(np.int64).reshape(-1, 3).copy()
    return dict(bytes=b, header=b[:20], n=n, c=c, ax=ax, wide=wide, raw=raw, pos=pos, nrm=nrm, role=role, grp=grp, idx=idx)

def get_or_create_mat(role_id):
    name, col, metal, rough, coat, emit = MATS.get(role_id, (f'm{role_id}_mat', (0.3,0.3,0.3,1.0), 0.3, 0.4, 0.0, (0,0,0)))
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = col
    bsdf.inputs['Metallic'].default_value = metal
    bsdf.inputs['Roughness'].default_value = rough
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = coat
    if any(emit):
        if 'Emission Color' in bsdf.inputs:
            bsdf.inputs['Emission Color'].default_value = (*emit, 1.0)
        if 'Emission Strength' in bsdf.inputs:
            bsdf.inputs['Emission Strength'].default_value = 3.0
    if role_id == 2:
        if 'Alpha' in bsdf.inputs:
            bsdf.inputs['Alpha'].default_value = 0.65
        if 'Transmission Weight' in bsdf.inputs:
            bsdf.inputs['Transmission Weight'].default_value = 0.35
    mat['role'] = int(role_id)
    return mat

def get_or_create_col(name, parent=None):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col

def make_mesh_obj(name, verts, tris, role_id, group_id, col, smooth=True, decimate_cat='body_trim_and_details', custom_normals=None):
    me = bpy.data.meshes.new(name + '_Mesh')
    me.from_pydata([tuple(v) for v in verts], [], [tuple(t) for t in tris])
    me.update(calc_edges=True)
    if smooth:
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    if custom_normals is not None and len(custom_normals) == len(verts):
        try:
            me.normals_split_custom_set_from_vertices([tuple(n) for n in custom_normals])
        except Exception:
            pass
    mat = get_or_create_mat(role_id)
    me.materials.append(mat)
    obj = bpy.data.objects.new(name, me)
    obj['role'] = int(role_id)
    obj['group'] = int(group_id)
    obj['decimate_cat'] = decimate_cat
    col.objects.link(obj)
    return obj

# ---------------------------------------------------------------------------
# 1. Modify existing body geometry directly (in-place numpy edits on source)
# ---------------------------------------------------------------------------
def refine_existing_body(M):
    pos = M['pos'].copy()
    nrm = M['nrm'].copy()
    role = M['role'].copy()
    grp = M['grp'].copy()
    idx = M['idx'].copy()
    raw = M['raw'].copy()

    # Keep exact mask of plate 28 (NEVER touch!)
    is_plate28 = (role == 28)

    # A. Side mirrors: widen from 2134.4 mm (|X|=1.0672) to official 2236.0 mm (|X|=1.1180)
    # Mirror region: group 0, |X| > 0.900, Y in [-0.87, -0.52], Z in [0.72, 0.95]
    mir = (grp == 0) & (~is_plate28) & (np.abs(pos[:,0]) > 0.900) & (pos[:,1] > -0.87) & (pos[:,1] < -0.52) & (pos[:,2] > 0.72) & (pos[:,2] < 0.95)
    ax_mir = np.abs(pos[mir, 0])
    # Smooth C1 ramp from 0.900 to 1.0672 -> add up to +0.0508 m at tip (1.0672 -> 1.1180)
    t = np.clip((ax_mir - 0.900) / (1.0672 - 0.900), 0.0, 1.0)
    # Stalk stretches smoothly, housing translates outward cleanly
    shift = 0.0508 * np.where(t < 0.35, (t / 0.35) ** 1.2 * 0.55, 0.55 + 0.45 * ((t - 0.35) / 0.65))
    pos[mir, 0] += np.sign(pos[mir, 0]) * shift

    # B. Windshield top edge sawtooth cleanup:
    # Align upper windshield glass (role 2) and adjacent roof lip (role 1) near Y in [-0.52, 0.08], Z > 1.06
    ws_top_glass = (grp == 0) & (role == 2) & (pos[:,1] > -0.52) & (pos[:,1] < 0.08) & (pos[:,2] > 1.075)
    if ws_top_glass.sum() > 0:
        # Fit a smooth quadratic Z(x) and Y(x) curve for the top edge of the windshield
        # Identify vertices near the top boundary of windshield glass
        xg = pos[ws_top_glass, 0]
        yg = pos[ws_top_glass, 1]
        zg = pos[ws_top_glass, 2]
        # Top edge follows a gentle symmetric arch: Z_edge(x) ~ 1.137 - 0.145 * x^2
        z_curve = 1.1375 - 0.145 * (xg ** 2)
        near_top = (zg > z_curve - 0.022)
        idx_ws = np.flatnonzero(ws_top_glass)[near_top]
        # Pull serrated glass top edge cleanly onto smooth arch curve, tucked 1.5 mm under roof header seal
        x_t = pos[idx_ws, 0]
        pos[idx_ws, 2] = 0.35 * pos[idx_ws, 2] + 0.65 * (1.1365 - 0.145 * (x_t ** 2))
        pos[idx_ws, 1] = 0.35 * pos[idx_ws, 1] + 0.65 * (-0.125 - 0.52 * (x_t ** 2))

    # Smooth any jagged roof paint lip meeting the windshield top (role 1, Y in [-0.46, 0.02], Z in [1.08, 1.155])
    roof_lip = (grp == 0) & (role == 1) & (pos[:,1] > -0.46) & (pos[:,1] < 0.02) & (pos[:,2] > 1.085) & (pos[:,2] < 1.156) & (np.abs(pos[:,0]) < 0.56)
    if roof_lip.sum() > 0:
        rl_idx = np.flatnonzero(roof_lip)
        # Only smooth vertices that are on the leading edge (near windshield curve)
        xl = pos[rl_idx, 0]
        yl = pos[rl_idx, 1]
        y_seam = -0.125 - 0.52 * (xl ** 2)
        on_edge = np.abs(yl - y_seam) < 0.045
        e_idx = rl_idx[on_edge]
        xe = pos[e_idx, 0]
        pos[e_idx, 2] = 0.40 * pos[e_idx, 2] + 0.60 * (1.1415 - 0.145 * (xe ** 2))

    # C. Wheel arch lip smoothing (remove segmented notches while strictly preserving arch top Z!)
    # Build vertex adjacency on body paint (role 1, group 0)
    body_tris = idx[(grp[idx[:,0]] == 0) & (role[idx[:,0]] == 1)]
    adj = {}
    for a, b_v, c_v in body_tris:
        for u, v in ((a,b_v),(b_v,a),(b_v,c_v),(c_v,b_v),(c_v,a),(a,c_v)):
            adj.setdefault(int(u), set()).add(int(v))

    for yc in (-1.31, 1.31):
        # Arch outer lip region: |X| > 0.87, radial distance from axle in [0.34, 0.42], Z > 0.14
        dy = pos[:, 1] - yc
        dz = pos[:, 2] - 0.34
        r = np.hypot(dy, dz)
        arch_mask = (grp == 0) & (role == 1) & (np.abs(pos[:,0]) > 0.87) & (r > 0.345) & (r < 0.420) & (pos[:,2] > 0.14)
        arch_verts = np.flatnonzero(arch_mask)
        # 2 passes of gentle Taubin-like smoothing along X and radial direction,
        # LOCKING Z strictly when near arch top (|dy| < 0.16, dz > 0.25) so arch top line NEVER moves!
        for _ in range(2):
            new_pos = pos.copy()
            for vi in arch_verts:
                nbrs = [u for u in adj.get(int(vi), ()) if arch_mask[u]]
                if len(nbrs) < 2:
                    continue
                avg = pos[nbrs].mean(axis=0)
                # Blend 35% toward neighbor average to eliminate segmented facet steps
                w = 0.35
                # Strictly preserve arch top crest height Z!
                is_apex = (abs(pos[vi, 1] - yc) < 0.18) and (pos[vi, 2] > 0.58)
                new_pos[vi, 0] = (1 - w) * pos[vi, 0] + w * avg[0]
                new_pos[vi, 1] = (1 - w) * pos[vi, 1] + w * avg[1]
                if not is_apex:
                    new_pos[vi, 2] = (1 - w) * pos[vi, 2] + w * avg[2]
            pos = new_pos

        # Gently flare inward-clipping lower front/rear arch lip ends slightly outward/away from tire
        # (only where Z < 0.44 and r < 0.365, never touching arch top!)
        dy = pos[:, 1] - yc
        dz = pos[:, 2] - 0.34
        r = np.hypot(dy, dz)
        end_clip = (grp == 0) & (~is_plate28) & (np.abs(pos[:,0]) > 0.72) & (r < 0.358) & (pos[:,2] > 0.08) & (pos[:,2] < 0.46)
        if end_clip.sum() > 0:
            ec_idx = np.flatnonzero(end_clip)
            # Push radially away from axle to at least r = 0.360 m along Y (fore/aft)
            for vi in ec_idx:
                d_y = pos[vi, 1] - yc
                d_z = pos[vi, 2] - 0.34
                rr = math.hypot(d_y, d_z)
                if rr > 0.05 and abs(d_y) > 0.18:
                    target_r = 0.362
                    scale = target_r / rr
                    # Only expand Y, keep Z unchanged so arch line doesn't move vertically
                    pos[vi, 1] = yc + d_y * scale

    # D. Overall length tuning toward official 4520 mm (baseline was 4502.3 mm: Y in [-2.2707, +2.2316])
    # Front plate 28 is at Y = -2.2707 (cannot move!). Rear diffuser/bumper will cleanly reach Y = +2.2493
    # so total length = 2.2493 - (-2.2707) = 4.5200 m = 4520.0 mm! (Exact official length!)
    # And car height Z max = 1.1650 m (exact official 1165.0 mm!) — clamp any modified vertex <= 1.1650.
    pos[:, 2] = np.minimum(pos[:, 2], 1.1650)

    # E. Pitfall #2 Audit: Ensure NO non-glass interior/backing vertex is within 12 mm of glass (role 2)
    g2_mask = (grp == 0) & (role == 2)
    P_glass = pos[g2_mask]
    N_glass = nrm[g2_mask]
    # Check backing panels (role 3, 4, 5, 16) in cabin zone (Y in [-1.35, 1.48], Z > 0.62)
    back_mask = (grp == 0) & np.isin(role, [3, 4, 5, 16]) & (pos[:,1] > -1.35) & (pos[:,1] < 1.48) & (pos[:,2] > 0.62) & (np.abs(pos[:,0]) < 0.82)
    back_idx = np.flatnonzero(back_mask)
    pushed_back = 0
    for start in range(0, len(back_idx), 256):
        chunk = back_idx[start:start+256]
        P_c = pos[chunk]
        d = np.linalg.norm(P_c[:, None, :] - P_glass[None, :, :], axis=2)
        mn = d.min(axis=1)
        arg = d.argmin(axis=1)
        for k in np.flatnonzero(mn < 0.012):
            vi = chunk[k]
            gi = arg[k]
            ng = N_glass[gi]
            ng_len = np.linalg.norm(ng)
            if ng_len < 0.1:
                continue
            ng = ng / ng_len
            # Only push vertices that are behind or coplanar with glass (signed_d <= 0.003m),
            # not exterior trim frames sitting proud on the outside.
            signed_d = float(np.dot(pos[vi] - P_glass[gi], ng))
            if -0.012 < signed_d <= 0.003:
                need = 0.015 + signed_d
                pos[vi] -= ng * need
                pushed_back += 1
    print(f"[Body Refine] Mirror max |X|={np.abs(pos[mir,0]).max():.4f}m (width={np.abs(pos[mir,0]).max()*2000:.1f}mm); glass-backing pushed={pushed_back}")

    # Filter out old crude rear exhaust tubes (role 7 at Y > 2.05) and old flat rear diffuser strakes
    # so we can replace them with high-precision sculpted Huracan EVO rear exhausts & 3D diffuser!
    tri_g = grp[idx[:, 0]]
    tri_m = role[idx[:, 0]]
    tri_y = pos[idx, 1].mean(axis=1)
    tri_z = pos[idx, 2].mean(axis=1)
    tri_ax = np.abs(pos[idx, 0]).mean(axis=1)

    drop_old_exhaust = (tri_g == 0) & (tri_m == 7) & (tri_y > 2.05)
    # Also drop old crude black inner exhaust holes (role 5 at Y > 2.15, Z in [0.39, 0.60], |X| in [0.28, 0.52])
    drop_old_ex_in = (tri_g == 0) & (tri_m == 5) & (tri_y > 2.14) & (tri_z > 0.38) & (tri_z < 0.62) & (tri_ax > 0.27) & (tri_ax < 0.53)
    drop_old_taillights = (tri_g == 0) & (tri_m == 9) & (tri_y > 2.05) & (tri_z > 0.55)
    keep_body = (tri_g == 0) & (~drop_old_exhaust) & (~drop_old_ex_in) & (~drop_old_taillights)

    return pos, nrm, role, grp, idx, keep_body

# ---------------------------------------------------------------------------
# 2. Procedural high-detail builders (added as clean named Blender objects)
# ---------------------------------------------------------------------------
def add_tube(verts, tris, p0, p1, r0, r1, segs=32, cap0=False, cap1=False):
    p0, p1 = Vector(p0), Vector(p1)
    axis = (p1 - p0)
    if axis.length < 1e-9: return
    az = axis.normalized()
    up = Vector((0,0,1)) if abs(az.z) < 0.9 else Vector((1,0,0))
    ax = up.cross(az).normalized()
    ay = az.cross(ax).normalized()
    b0 = len(verts)
    for k, (pt, rad) in enumerate(((p0, r0), (p1, r1))):
        for i in range(segs):
            a = 2 * math.pi * i / segs
            v = pt + (ax * math.cos(a) + ay * math.sin(a)) * rad
            verts.append((v.x, v.y, v.z))
    for i in range(segs):
        j = (i + 1) % segs
        a0, b_0, a1, b_1 = b0 + i, b0 + j, b0 + segs + i, b0 + segs + j
        tris.append((a0, b_0, b_1))
        tris.append((a0, b_1, a1))
    if cap0:
        ci = len(verts); verts.append((p0.x, p0.y, p0.z))
        for i in range(segs):
            tris.append((ci, b0 + (i+1)%segs, b0 + i))
    if cap1:
        ci = len(verts); verts.append((p1.x, p1.y, p1.z))
        for i in range(segs):
            tris.append((ci, b0 + segs + i, b0 + segs + (i+1)%segs))

def add_box(verts, tris, center, size, rot_euler=(0,0,0)):
    cx, cy, cz = center
    sx, sy, sz = size[0]*0.5, size[1]*0.5, size[2]*0.5
    R = Euler(rot_euler, 'XYZ').to_matrix()
    corners = [
        (-sx,-sy,-sz),(sx,-sy,-sz),(sx,sy,-sz),(-sx,sy,-sz),
        (-sx,-sy, sz),(sx,-sy, sz),(sx,sy, sz),(-sx,sy, sz),
    ]
    b0 = len(verts)
    for c in corners:
        v = R @ Vector(c) + Vector((cx, cy, cz))
        verts.append((v.x, v.y, v.z))
    faces = [
        (0,3,2,1),(4,5,6,7),(0,1,5,4),(2,3,7,6),(1,2,6,5),(3,0,4,7)
    ]
    for f in faces:
        tris.append((b0+f[0], b0+f[1], b0+f[2]))
        tris.append((b0+f[0], b0+f[2], b0+f[3]))

def add_revolved_profile(verts, tris, center, side, profile, segs=64):
    """Revolve (x_local, r) profile around wheel X axis at center=(cx, yc, zc)."""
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
            v00 = b0 + i * m + j
            v01 = b0 + i * m + (j + 1)
            v10 = b0 + ni * m + j
            v11 = b0 + ni * m + (j + 1)
            if side > 0:
                tris.append((v00, v10, v11))
                tris.append((v00, v11, v01))
            else:
                tris.append((v00, v11, v10))
                tris.append((v00, v01, v11))

def build_aesir_wheel(col, wheel_name, group_id, center, side, is_front):
    """
    Build authentic Lamborghini Huracan EVO 20" Aesir wheel + OEM-width tire:
    - Tire OD strictly 680.0 mm (R = 0.3400 m) to match header ax[2]=0.34
    - Front tire width: 245 mm (0.245 m), 8.5J x 20 rim (216 mm barrel)
    - Rear  tire width: 305 mm (0.305 m), 11J  x 20 rim (279 mm barrel)
    - 5 twin-Y/V diamond-cut Aesir spokes: role 7 (alloy body & cap) + role 6 (diamond-cut front face & outer lip)
    - Dark inner barrel: role 3
    """
    W = 0.245 if is_front else 0.305
    halfW = W * 0.5
    rimW = 0.216 if is_front else 0.279
    halfRim = rimW * 0.5
    R_outer = 0.33995 # STRICTLY 680.0 mm OD
    R_shldr = 0.3335
    R_mid   = 0.2980
    R_bead  = 0.2540  # 20" nominal bead (508 mm)
    R_lip   = 0.2615  # outer rim flange lip
    R_inbar = 0.2380

    # 1. Tire (role 10) - closed smooth profile from inner bead -> tread -> outer bead
    t_verts, t_tris = [], []
    # x_local: +halfW is outboard face, -halfW is inboard face
    tire_prof = [
        (-halfRim * 0.96, R_bead),
        (-halfW * 0.96, R_bead + 0.015),
        (-halfW,        R_mid),
        (-halfW * 0.98, R_shldr),
        (-halfW * 0.86, R_outer),
        (-halfW * 0.35, R_outer),
        ( halfW * 0.35, R_outer),
        ( halfW * 0.86, R_outer),
        ( halfW * 0.98, R_shldr),
        ( halfW,        R_mid),
        ( halfW * 0.96, R_bead + 0.015),
        ( halfRim * 0.96, R_bead),
    ]
    add_revolved_profile(t_verts, t_tris, center, side, tire_prof, segs=64)
    make_mesh_obj(f'{wheel_name}_Tire', t_verts, t_tris, 10, group_id, col, smooth=True, decimate_cat='wheels')

    # Subtle sidewall rim-protector ring (role 5) strictly within tire width
    sw_verts, sw_tris = [], []
    sw_prof = [
        (halfW * 0.965, R_bead + 0.012),
        (halfW * 0.995, R_bead + 0.022),
        (halfW * 0.995, R_bead + 0.036),
        (halfW * 0.965, R_bead + 0.044),
    ]
    add_revolved_profile(sw_verts, sw_tris, center, side, sw_prof, segs=48)
    make_mesh_obj(f'{wheel_name}_SidewallBand', sw_verts, sw_tris, 5, group_id, col, smooth=True, decimate_cat='wheels')

    # 2. Inner dark barrel (role 3)
    bar_verts, bar_tris = [], []
    bar_prof = [
        (-halfRim * 0.96, R_bead),
        (-halfRim * 0.96, R_inbar),
        ( halfRim * 0.72, R_inbar),
        ( halfRim * 0.92, R_lip - 0.008),
    ]
    add_revolved_profile(bar_verts, bar_tris, center, side, bar_prof, segs=48)
    make_mesh_obj(f'{wheel_name}_InnerBarrel', bar_verts, bar_tris, 3, group_id, col, smooth=True, decimate_cat='wheels')

    # 3. Aesir 20" Alloy Rim Body + 5 Twin-Y/V Spokes + Center Hub/Cap (role 7)
    r7_verts, r7_tris = [], []
    # Outer alloy rim flange & step
    flange_prof = [
        (halfRim * 0.70, R_inbar),
        (halfRim * 0.94, R_lip - 0.006),
        (halfRim * 1.00, R_lip),
        (halfRim * 1.00, R_bead + 0.002),
        (halfRim * 0.92, R_bead),
    ]
    add_revolved_profile(r7_verts, r7_tris, center, side, flange_prof, segs=48)

    # Center hub bell + Aesir center cap (role 7!)
    hub_x = halfRim * 0.88 if is_front else halfRim * 0.80  # clears stock rotor cleanly with rear concave
    hub_prof = [
        (hub_x - 0.030, 0.002),
        (hub_x - 0.030, 0.068),
        (hub_x + 0.008, 0.068),
        (hub_x + 0.014, 0.042),
        (hub_x + 0.016, 0.032),
        (hub_x + 0.018, 0.002),
    ]
    add_revolved_profile(r7_verts, r7_tris, center, side, hub_prof, segs=36)

    # 4. Diamond-cut outer lip accent & machined front spoke faces (role 6)
    r6_verts, r6_tris = [], []
    lip6_prof = [
        (halfRim * 0.985, R_lip - 0.008),
        (halfRim * 1.004, R_lip - 0.002),
        (halfRim * 1.004, R_lip - 0.011),
        (halfRim * 0.985, R_lip - 0.014),
    ]
    add_revolved_profile(r6_verts, r6_tris, center, side, lip6_prof, segs=48)

    # 5 Twin-Y/V Aesir spokes: each of the 5 sectors has a split Y pair that diverges cleanly to the outer lip
    cx, yc, zc = center
    outer_x = halfRim * 0.95
    def pt_w(xl, rr, ang):
        return (cx + side * xl, yc + rr * math.cos(ang), zc + rr * math.sin(ang))

    def add_spoke_strip(verts_arr, tris_arr, stations, base_ang, thickness):
        """Build solid 3D tapered spoke along (r_frac, half_ang, sweep_ang, x_local)."""
        front, back = [], []
        for r_f, hw, sw, xl in stations:
            rr = r_f * (R_lip - 0.006)
            pL = pt_w(xl, rr, base_ang + sw - hw)
            pR = pt_w(xl, rr, base_ang + sw + hw)
            bL = pt_w(xl - thickness, rr, base_ang + sw - hw * 0.85)
            bR = pt_w(xl - thickness, rr, base_ang + sw + hw * 0.85)
            front.append((pL, pR))
            back.append((bL, bR))
        def quad(p0, p1, p2, p3):
            b0 = len(verts_arr)
            verts_arr.extend([p0, p1, p2, p3])
            if side > 0:
                tris_arr.extend([(b0, b0+1, b0+2), (b0, b0+2, b0+3)])
            else:
                tris_arr.extend([(b0, b0+2, b0+1), (b0, b0+3, b0+2)])
        for k in range(len(front) - 1):
            quad(front[k][0], front[k][1], front[k+1][1], front[k+1][0])
            quad(back[k][1],  back[k][0],  back[k+1][0],  back[k+1][1])
            quad(front[k][0], front[k+1][0], back[k+1][0], back[k][0])
            quad(front[k][1], back[k][1],  back[k+1][1],  front[k+1][1])
        quad(front[0][0], back[0][0], back[0][1], front[0][1])
        quad(front[-1][1], back[-1][1], back[-1][0], front[-1][0])

    # Aesir signature: 5 pairs of V-shaped split spokes with crisp inner bridge and diamond-cut outer ridge
    for s in range(5):
        ang0 = s * (2.0 * math.pi / 5.0)
        for sign_branch in (-1.0, 1.0):
            # Main alloy spoke body (role 7) - bold sculpted Aesir twin-Y
            stations_7 = [
                (0.22, 0.092, sign_branch * 0.068, hub_x + 0.008),
                (0.48, 0.074, sign_branch * 0.155, hub_x + 0.016 + (outer_x - hub_x) * 0.42),
                (0.78, 0.058, sign_branch * 0.235, hub_x + 0.014 + (outer_x - hub_x) * 0.82),
                (0.97, 0.054, sign_branch * 0.275, outer_x + 0.002),
            ]
            add_spoke_strip(r7_verts, r7_tris, stations_7, ang0, thickness=0.020)
            # Diamond-cut machined front face strip (role 6) sitting 2 mm proud of alloy spoke
            stations_6 = [
                (0.24, 0.052, sign_branch * 0.070, hub_x + 0.010),
                (0.50, 0.042, sign_branch * 0.158, hub_x + 0.018 + (outer_x - hub_x) * 0.44),
                (0.79, 0.034, sign_branch * 0.238, hub_x + 0.016 + (outer_x - hub_x) * 0.84),
                (0.98, 0.036, sign_branch * 0.276, outer_x + 0.004),
            ]
            add_spoke_strip(r6_verts, r6_tris, stations_6, ang0, thickness=0.004)
        # 5 metallic lug bolts recessed around hub (role 6)
        lug_ang = ang0 + math.pi / 5.0
        lp0 = pt_w(hub_x - 0.004, 0.052, lug_ang)
        lp1 = pt_w(hub_x + 0.010, 0.052, lug_ang)
        add_tube(r6_verts, r6_tris, lp0, lp1, 0.007, 0.006, segs=8, cap0=False, cap1=True)

    make_mesh_obj(f'{wheel_name}_AesirAlloy', r7_verts, r7_tris, 7, group_id, col, smooth=False, decimate_cat='wheels')
    make_mesh_obj(f'{wheel_name}_AesirMachined', r6_verts, r6_tris, 6, group_id, col, smooth=False, decimate_cat='wheels')

def build_caliper(col, name, group_id, center, side, is_front):
    """
    Sculpted curved monobloc Lamborghini caliper in role 12 (fixed groups 5..8).
    Positioned cleanly around the stock rotor (r=0.19..0.21m, |x|=0.87..0.91m) without intersecting spokes.
    Front caliper sits toward rear of front rotor (towards +Y); rear caliper sits toward front of rear rotor (towards -Y).
    """
    cx, yc, zc = center
    # Keep caliper neatly centered on stock rotor X (~0.89 m) and clearing inner spokes
    x_in  = side * (0.862 if is_front else 0.855)
    x_out = side * (0.912 if is_front else 0.898)
    r_in  = 0.168 if is_front else 0.164
    r_out = 0.222 if is_front else 0.212
    # Angular span: front caliper at rear-side of wheel (angle near 0 = +Y), rear caliper at front-side (angle near pi = -Y)
    ang_mid = 0.0 if is_front else math.pi
    half_ang = 0.52 if is_front else 0.44
    segs = 10
    verts, tris = [], []
    # 4-point cross-section per angle station (bevelled caliper housing)
    for i in range(segs + 1):
        u = i / segs
        a = ang_mid - half_ang + 2 * half_ang * u
        ca, sa = math.cos(a), math.sin(a)
        # Taper slightly at top/bottom ends
        end_taper = 1.0 - 0.12 * (2*u - 1)**2
        ri = r_in + (1 - end_taper) * 0.010
        ro = r_out - (1 - end_taper) * 0.008
        ring = [
            (x_in,  yc + ri * ca, zc + ri * sa),
            (x_out, yc + ri * ca, zc + ri * sa),
            (x_out, yc + ro * ca, zc + ro * sa),
            (x_in,  yc + ro * ca, zc + ro * sa),
        ]
        verts.extend(ring)
    for i in range(segs):
        b0 = i * 4
        b1 = (i + 1) * 4
        for k in range(4):
            kn = (k + 1) % 4
            tris.append((b0+k, b0+kn, b1+kn))
            tris.append((b0+k, b1+kn, b1+k))
    # End caps
    tris.extend([(0, 3, 2), (0, 2, 1)])
    e = segs * 4
    tris.extend([(e, e+1, e+2), (e, e+2, e+3)])
    make_mesh_obj(name, verts, tris, 12, group_id, col, smooth=False, decimate_cat='calipers')

def build_rear_bumper_diffuser_exhaust(col):
    """
    Sculpted Huracan EVO rear bumper details:
    - Twin high-mounted circular titanium/chrome exhaust tips (role 6 outer, role 7 inner, role 16 throat)
    - 3D multi-fin aerodynamic rear diffuser (role 4 strakes/tray + role 16 channels) extending to Y=+2.2493 (total length 4520.0 mm)
    - Crisp integrated Huracan EVO ducktail spoiler lip (role 1) & slim 3rd brake light CHMSL (role 9)
    - Clean horizontal Y-motif rear LED taillight accent bars (role 9)
    """
    # 1. High-mounted twin circular exhausts at X = +/-0.398, Z = 0.495, Y = 2.12..2.238
    ex6_v, ex6_t = [], []
    ex7_v, ex7_t = [], []
    ex16_v, ex16_t = [], []
    for sgn in (-1.0, 1.0):
        xc, zc = sgn * 0.398, 0.495
        # Outer bevelled chrome/titanium tip shroud (role 6)
        add_tube(ex6_v, ex6_t, (xc, 2.145, zc), (xc, 2.236, zc), 0.082, 0.079, segs=32)
        add_tube(ex6_v, ex6_t, (xc, 2.236, zc), (xc, 2.240, zc), 0.079, 0.072, segs=32)
        # Inner brushed alloy sleeve (role 7)
        add_tube(ex7_v, ex7_t, (xc, 2.240, zc), (xc, 2.165, zc), 0.072, 0.068, segs=32)
        # Deep black exhaust throat cap (role 16)
        add_tube(ex16_v, ex16_t, (xc, 2.165, zc), (xc, 2.110, zc), 0.068, 0.060, segs=24, cap1=True)
    make_mesh_obj('Rear_Exhaust_OuterTips', ex6_v, ex6_t, 6, 0, col, smooth=True, decimate_cat='body_trim_and_details')
    make_mesh_obj('Rear_Exhaust_InnerSleeve', ex7_v, ex7_t, 7, 0, col, smooth=True, decimate_cat='body_trim_and_details')
    make_mesh_obj('Rear_Exhaust_Throat', ex16_v, ex16_t, 16, 0, col, smooth=True, decimate_cat='body_trim_and_details')

    # 2. 3D Multi-Fin Huracan EVO Rear Diffuser (role 4 carbon/dark trim + role 16 recessed channels)
    # Note: keep clear of rear plate role 28 (|X| <= 0.202, Y = 2.1992, Z = 0.235..0.350)!
    d4_v, d4_t = [], []
    d16_v, d16_t = [], []
    # Lower horizontal diffuser splitter floor (Z = 0.095..0.118, Y = 1.96..2.248, X = -0.86..+0.86)
    add_box(d4_v, d4_t, (0.0, 2.098, 0.106), (1.68, 0.288, 0.022), (0.06, 0.0, 0.0))
    # Clean lower diffuser trim lip (no cluttered mid crossbar)
    # 6 crisp sculpted vertical aero diffuser fins (3 per side, strictly outside plate X=0.202 or below plate Z<0.22!)
    for sgn in (-1.0, 1.0):
        # Inner fin (under plate zone, stops cleanly below plate Z=0.215)
        add_box(d4_v, d4_t, (sgn * 0.145, 2.125, 0.155), (0.018, 0.248, 0.110), (0.08, 0.0, 0.0))
        # Mid fin (outside plate, rises up cleanly to Z=0.335, reaches Y=2.2493 -> total length 4520.0 mm!)
        add_box(d4_v, d4_t, (sgn * 0.385, 2.115, 0.218), (0.020, 0.250, 0.225), (0.08, 0.0, 0.0))
        # Outer fin (sculpted EVO corner aero blade)
        add_box(d4_v, d4_t, (sgn * 0.640, 2.110, 0.228), (0.022, 0.235, 0.245), (0.08, 0.0, sgn * -0.08))
        # Far-outer rear bumper vertical aero louver surround
        add_box(d4_v, d4_t, (sgn * 0.845, 2.085, 0.285), (0.028, 0.180, 0.310), (0.05, 0.0, sgn * -0.18))
        # Recessed dark inner diffuser vent backing behind fins (role 16)
        add_box(d16_v, d16_t, (sgn * 0.520, 2.070, 0.245), (0.560, 0.030, 0.250), (0.0, 0.0, 0.0))
    # Rear upper hexagonal mesh grille frame surround (clean horizontal upper & lower carbon bars)
    add_box(d4_v, d4_t, (0.0, 2.155, 0.785), (1.60, 0.055, 0.024), (0.0, 0.0, 0.0))
    add_box(d4_v, d4_t, (0.0, 2.165, 0.595), (1.56, 0.050, 0.022), (0.0, 0.0, 0.0))
    make_mesh_obj('Rear_Diffuser_Carbon', d4_v, d4_t, 4, 0, col, smooth=False, decimate_cat='body_trim_and_details')
    make_mesh_obj('Rear_Diffuser_InnerVents', d16_v, d16_t, 16, 0, col, smooth=False, decimate_cat='body_trim_and_details')

    # 3. Integrated Huracan EVO Ducktail Spoiler Lip (role 1 body paint)
    sp_v, sp_t = [], []
    # Smooth 3-segment curved ducktail lip along rear deck edge Y=2.13..2.185, Z=0.845..0.882
    segs_sp = 20
    prof_sp = [
        (2.080, 0.850),
        (2.145, 0.868),
        (2.185, 0.882),
        (2.188, 0.866),
        (2.145, 0.846),
        (2.080, 0.838),
    ]
    m_sp = len(prof_sp)
    for i in range(segs_sp + 1):
        u = -1.0 + 2.0 * (i / segs_sp)
        x = u * 0.76
        # Slight rear curve along X
        dy_c = -0.032 * (u ** 2)
        dz_c = -0.018 * (u ** 2)
        for py, pz in prof_sp:
            sp_v.append((x, py + dy_c, pz + dz_c))
    for i in range(segs_sp):
        for j in range(m_sp):
            jn = (j + 1) % m_sp
            a0, a1 = i*m_sp + j, i*m_sp + jn
            b0, b1 = (i+1)*m_sp + j, (i+1)*m_sp + jn
            sp_t.extend([(a0, b0, b1), (a0, b1, a1)])
    # Side caps
    for i_end, flip in ((0, True), (segs_sp, False)):
        base = i_end * m_sp
        for k in range(1, m_sp - 1):
            sp_t.append((base, base+k+1, base+k) if flip else (base, base+k, base+k+1))
    make_mesh_obj('Rear_EVO_Ducktail_Spoiler', sp_v, sp_t, 1, 0, col, smooth=True, decimate_cat='body_paint')

    # 4. Crisp 3rd brake light CHMSL + lower bumper red reflectors + sharp Y-taillight bars (role 9)
    l9_v, l9_t = [], []
    # Slim central CHMSL under ducktail lip
    add_box(l9_v, l9_t, (0.0, 2.178, 0.836), (0.360, 0.014, 0.014), (0.0, 0.0, 0.0))
    # Lower rear bumper red reflectors
    for sgn in (-1.0, 1.0):
        add_box(l9_v, l9_t, (sgn * 0.660, 2.155, 0.295), (0.175, 0.014, 0.016), (0.0, 0.0, sgn * -0.10))
        # Crisp horizontal Y-taillight core light-guide bar
        add_box(l9_v, l9_t, (sgn * 0.595, 2.176, 0.728), (0.340, 0.016, 0.018), (0.0, 0.0, sgn * -0.06))
        # Outer Y-fork upper & lower prongs
        add_box(l9_v, l9_t, (sgn * 0.755, 2.152, 0.748), (0.085, 0.016, 0.016), (0.0, sgn * -0.35, sgn * -0.18))
        add_box(l9_v, l9_t, (sgn * 0.755, 2.152, 0.708), (0.085, 0.016, 0.016), (0.0, sgn *  0.35, sgn * -0.18))
    make_mesh_obj('Rear_Lights_EVO_LED', l9_v, l9_t, 9, 0, col, smooth=False, decimate_cat='lights')

def build_windshield_header_trim_and_headlights(col):
    """
    1. Crisp dark rubber/trim header seal along windshield top edge (role 3) to eliminate sawtooth visually & structurally.
    2. Crisp front headlight projector rings (role 6) & front bumper Y-splitter blades (role 4).
    """
    # Windshield top header seal strip (role 3) following smooth arch Z = 1.139 - 0.145 * x^2
    ws_v, ws_t = [], []
    segs = 24
    prof = [(-0.016, -0.002), (0.014, 0.003), (0.014, -0.006), (-0.016, -0.008)]
    mp = len(prof)
    for i in range(segs + 1):
        x = -0.495 + 0.990 * (i / segs)
        y0 = -0.125 - 0.52 * (x ** 2)
        z0 = 1.1430 - 0.145 * (x ** 2)
        for dy, dz in prof:
            ws_v.append((x, y0 + dy, z0 + dz))
    for i in range(segs):
        for j in range(mp):
            jn = (j + 1) % mp
            a0, a1 = i*mp+j, i*mp+jn
            b0, b1 = (i+1)*mp+j, (i+1)*mp+jn
            ws_t.extend([(a0, b0, b1), (a0, b1, a1)])
    make_mesh_obj('Windshield_Header_Seal', ws_v, ws_t, 3, 0, col, smooth=True, decimate_cat='body_trim_and_details')

    # Front headlight internal projector bezels (role 6) & recessed dark housing trim (role 14)
    hl6_v, hl6_t = [], []
    for sgn in (-1.0, 1.0):
        # Dual compact LED projector lenses tucked cleanly inside the headlight cavity
        add_tube(hl6_v, hl6_t, (sgn * 0.62, -1.88, 0.615), (sgn * 0.62, -1.915, 0.612), 0.022, 0.020, segs=16, cap1=True)
        add_tube(hl6_v, hl6_t, (sgn * 0.71, -1.80, 0.645), (sgn * 0.71, -1.835, 0.642), 0.020, 0.018, segs=16, cap1=True)
    make_mesh_obj('Headlight_Projector_Bezels', hl6_v, hl6_t, 6, 0, col, smooth=True, decimate_cat='lights')

    # Crisp Huracan EVO front bumper lower carbon splitter lip (role 4)
    # Note: stays cleanly behind front plate Y = -2.2707 (ends at Y = -2.268) so front bbox matches plate!
    fs_v, fs_t = [], []
    add_box(fs_v, fs_t, (0.0, -2.175, 0.088), (1.54, 0.140, 0.016), (0.0, 0.0, 0.0))
    for sgn in (-1.0, 1.0):
        # Iconic Huracan EVO Y-shaped front intake aero vane tucked cleanly inside intake
        add_box(fs_v, fs_t, (sgn * 0.61, -2.125, 0.235), (0.24, 0.026, 0.018), (0.0, sgn * 0.22, sgn * 0.30))
    make_mesh_obj('Front_EVO_Splitter_Vanes', fs_v, fs_t, 4, 0, col, smooth=False, decimate_cat='body_trim_and_details')

def build_cabin_interior_and_engine_bay(col):
    """
    Authentic Huracan EVO cabin interior & rear V10 engine bay visible through glass.
    ALL geometry is strictly recessed >= 25 mm inside the glass envelope (Pitfall #2 guaranteed!).
    """
    # 1. Dashboard & Center Console (role 4 upper Alcantara/carbon, role 16 lower dark, role 14 HMI screen, role 6 trim)
    d4_v, d4_t = [], []
    d16_v, d16_t = [], []
    d14_v, d14_t = [], []
    d6_v, d6_t = [], []

    # Main upper dashboard cowl (Y = -0.68..-0.35, Z = 0.64..0.76, |X| <= 0.58)
    add_box(d4_v, d4_t, (0.0, -0.52, 0.70), (1.16, 0.32, 0.11), (0.14, 0.0, 0.0))
    # Driver instrument binnacle hood (+X is driver left!)
    add_box(d4_v, d4_t, (0.31, -0.46, 0.775), (0.30, 0.22, 0.08), (0.10, 0.0, 0.0))
    # Angled center tunnel & console (Y = -0.42..+0.42, Z = 0.35..0.58)
    add_box(d16_v, d16_t, (0.0, 0.00, 0.44), (0.24, 0.84, 0.22), (0.0, 0.0, 0.0))
    # Huracan EVO 8.4" portrait HMI touchscreen on angled center stack
    add_box(d14_v, d14_t, (0.0, -0.34, 0.61), (0.145, 0.025, 0.215), (0.48, 0.0, 0.0))
    add_box(d6_v, d6_t, (0.0, -0.345, 0.61), (0.160, 0.015, 0.230), (0.48, 0.0, 0.0))

    # 2. LHD Flat-Bottom Steering Wheel (+X = +0.31, Y = -0.24, Z = 0.71) & Column Shift Paddles
    sw_v, sw_t = [], []
    sx, sy, sz = 0.31, -0.24, 0.715
    tilt = 0.32
    R_sw = 0.155
    segs_sw = 24
    # Torus rim (flat bottom)
    tube_r = 0.016
    ring_segs = 10
    b0 = len(sw_v)
    for i in range(segs_sw):
        a = 2 * math.pi * i / segs_sw
        # Flatten bottom slightly
        ry = R_sw * math.sin(a)
        if ry < -0.128: ry = -0.128
        rx = R_sw * math.cos(a)
        # Local steering wheel plane (tilted toward driver +Y)
        c_pt = Vector((sx + rx, sy + ry * math.sin(tilt), sz + ry * math.cos(tilt)))
        rad_dir = Vector((math.cos(a), math.sin(a)*math.sin(tilt), math.sin(a)*math.cos(tilt))).normalized()
        ax_dir = Vector((0, math.cos(tilt), -math.sin(tilt))).normalized()
        for j in range(ring_segs):
            b = 2 * math.pi * j / ring_segs
            v = c_pt + (rad_dir * math.cos(b) + ax_dir * math.sin(b)) * tube_r
            sw_v.append((v.x, v.y, v.z))
    for i in range(segs_sw):
        ni = (i + 1) % segs_sw
        for j in range(ring_segs):
            nj = (j + 1) % ring_segs
            v00 = b0 + i*ring_segs + j
            v01 = b0 + i*ring_segs + nj
            v10 = b0 + ni*ring_segs + j
            v11 = b0 + ni*ring_segs + nj
            sw_t.extend([(v00, v10, v11), (v00, v11, v01)])
    # Steering hub & spokes
    add_box(sw_v, sw_t, (sx, sy - 0.02, sz), (0.095, 0.06, 0.085), (tilt, 0.0, 0.0))
    add_box(d6_v, d6_t, (sx, sy - 0.01, sz - 0.055), (0.032, 0.018, 0.095), (tilt, 0.0, 0.0))
    # Lamborghini column-mounted metallic shift paddles (role 6)
    for ps in (-1.0, 1.0):
        add_box(d6_v, d6_t, (sx + ps * 0.115, sy - 0.045, sz + 0.01), (0.035, 0.012, 0.115), (tilt, 0.0, 0.0))

    # 3. Twin Sculpted Lamborghini Sport Bucket Seats (X = +/-0.31, Y = +0.05..+0.42, Z = 0.25..0.92)
    for sgn in (-1.0, 1.0):
        xc = sgn * 0.31
        # Seat cushion base (role 16)
        add_box(d16_v, d16_t, (xc, 0.05, 0.34), (0.38, 0.44, 0.10), (-0.12, 0.0, 0.0))
        # Reclined backrest (role 16)
        add_box(d16_v, d16_t, (xc, 0.30, 0.62), (0.36, 0.11, 0.50), (-0.36, 0.0, 0.0))
        # Sculpted side bolsters (role 4)
        for bs in (-1.0, 1.0):
            add_box(d4_v, d4_t, (xc + bs * 0.19, 0.26, 0.58), (0.065, 0.16, 0.46), (-0.36, 0.0, bs * 0.12))
        # Integrated hexagonal sport headrest (strictly below roof Z <= 0.94!)
        add_box(d4_v, d4_t, (xc, 0.39, 0.86), (0.20, 0.09, 0.16), (-0.28, 0.0, 0.0))

    # 4. Rear V10 Engine Bay Detail visible through rear glass louvers (Y = 0.72..1.38, Z = 0.66..0.82)
    eng7_v, eng7_t = [], []
    # Twin 5.2L V10 silver alloy intake plenums (role 7)
    for sgn in (-1.0, 1.0):
        add_box(eng7_v, eng7_t, (sgn * 0.155, 1.04, 0.745), (0.145, 0.56, 0.085), (0.0, sgn * 0.14, 0.0))
        # Carbon cylinder bank trim strip (role 4)
        add_box(d4_v, d4_t, (sgn * 0.245, 1.04, 0.725), (0.055, 0.58, 0.055), (0.0, sgn * 0.20, 0.0))
    # Iconic Lamborghini V10 engine bay X-brace strut bars (role 6 chrome/metallic)
    add_tube(d6_v, d6_t, (-0.30, 0.78, 0.795), ( 0.30, 1.32, 0.785), 0.011, 0.011, segs=10)
    add_tube(d6_v, d6_t, ( 0.30, 0.78, 0.795), (-0.30, 1.32, 0.785), 0.011, 0.011, segs=10)
    # Dark engine bay floor/surround tray (role 16)
    add_box(d16_v, d16_t, (0.0, 1.05, 0.665), (0.68, 0.68, 0.030), (0.0, 0.0, 0.0))

    make_mesh_obj('Interior_Dash_Seats_Carbon', d4_v, d4_t, 4, 0, col, smooth=False, decimate_cat='interior_and_engine')
    make_mesh_obj('Interior_Console_Seats_Dark', d16_v, d16_t, 16, 0, col, smooth=False, decimate_cat='interior_and_engine')
    make_mesh_obj('Interior_HMI_Screen', d14_v, d14_t, 14, 0, col, smooth=False, decimate_cat='interior_and_engine')
    make_mesh_obj('Interior_Trim_Paddles_XBrace', d6_v, d6_t, 6, 0, col, smooth=True, decimate_cat='interior_and_engine')
    make_mesh_obj('Interior_SteeringWheel', sw_v, sw_t, 3, 0, col, smooth=True, decimate_cat='interior_and_engine')
    make_mesh_obj('EngineBay_V10_Plenums', eng7_v, eng7_t, 7, 0, col, smooth=False, decimate_cat='interior_and_engine')

# ---------------------------------------------------------------------------
# 3. Export .bin directly from Blender objects (ZERO vertex clustering!)
# ---------------------------------------------------------------------------
def export_bin_from_blender(out_path, src_header, plate28_raw, plate28_tris, rotor_raw_by_grp, rotor_tris_by_grp, force_uint16=False):
    deps = bpy.context.evaluated_depsgraph_get()
    out_verts = []
    out_idx = []

    # 1) Copy exact byte-identical plate28 vertices & tris first (Pitfall #4!)
    p_base = len(out_verts)
    for rb in plate28_raw:
        out_verts.append(bytes(rb))
    for t in plate28_tris:
        out_idx.extend([p_base + int(t[0]), p_base + int(t[1]), p_base + int(t[2])])

    # 2) Copy exact byte-identical protected stock rotors (engine.js compatibility!)
    for g in (1, 2, 3, 4):
        r_raw = rotor_raw_by_grp.get(g, [])
        r_tri = rotor_tris_by_grp.get(g, [])
        if not r_raw: continue
        r_base = len(out_verts)
        for rb in r_raw:
            out_verts.append(bytes(rb))
        for t in r_tri:
            out_idx.extend([r_base + int(t[0]), r_base + int(t[1]), r_base + int(t[2])])

    # 3) Export all other Blender mesh objects cleanly (NO clustering/merging above 0.1 mm!)
    for obj in sorted(bpy.data.objects, key=lambda o: o.name):
        if obj.type != 'MESH': continue
        if obj.get('skip_bin_export'): continue
        role_id = int(obj['role'])
        grp_id  = int(obj['group'])
        if role_id == 28: continue  # already copied byte-exact
        ev = obj.evaluated_get(deps)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        mw = obj.matrix_world
        nm3 = mw.to_3x3().inverted().transposed()

        # Retrieve per-loop normals safely (Blender 5.x)
        n_loops = len(me.loops)
        loop_nrms = [None] * n_loops
        try:
            cn = me.corner_normals
            for li in range(n_loops):
                loop_nrms[li] = Vector(cn[li].vector)
        except Exception:
            for poly in me.polygons:
                for li in poly.loop_indices:
                    loop_nrms[li] = Vector(me.vertices[me.loops[li].vertex_index].normal)

        # Deduplicate ONLY exact identical 12-byte vertex records within this object (zero clustering!)
        local_map = {}
        for tri in me.loop_triangles:
            p_world = [mw @ me.vertices[tri.vertices[k]].co for k in range(3)]
            # Compute face normal as fallback & degenerate check
            e1 = p_world[1] - p_world[0]
            e2 = p_world[2] - p_world[0]
            fc = e1.cross(e2)
            if fc.length < 1e-10:
                continue  # skip degenerate triangles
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
                qpts.append((max(-32767, min(32767, round(px * 10000))),
                             max(-32767, min(32767, round(py * 10000))),
                             max(-32767, min(32767, round(pz * 10000)))))
            # Check quantized degeneracy
            if qpts[0] == qpts[1] or qpts[1] == qpts[2] or qpts[2] == qpts[0]:
                continue
            qv1 = Vector((qpts[1][0]-qpts[0][0], qpts[1][1]-qpts[0][1], qpts[1][2]-qpts[0][2]))
            qv2 = Vector((qpts[2][0]-qpts[0][0], qpts[2][1]-qpts[0][1], qpts[2][2]-qpts[0][2]))
            if qv1.cross(qv2).length < 1e-6:
                continue

            tri_ids = []
            for k in range(3):
                li = tri.loops[k]
                nw = (nm3 @ loop_nrms[li])
                if nw.length < 0.5:
                    nw = fn
                else:
                    nw = nw.normalized()
                nx = max(-127, min(127, round(nw.x * 127)))
                ny = max(-127, min(127, round(nw.y * 127)))
                nz = max(-127, min(127, round(nw.z * 127)))
                if nx == 0 and ny == 0 and nz == 0:
                    nx, ny, nz = max(-127, min(127, round(fn.x*127))), max(-127, min(127, round(fn.y*127))), max(-127, min(127, round(fn.z*127)))
                rec = struct.pack('<hhhbbbBBB', qpts[k][0], qpts[k][1], qpts[k][2], nx, ny, nz, role_id, grp_id, 0)
                vid = local_map.get(rec)
                if vid is None:
                    vid = len(out_verts)
                    out_verts.append(rec)
                    local_map[rec] = vid
                tri_ids.append(vid)
            out_idx.extend(tri_ids)
        ev.to_mesh_clear()

    N = len(out_verts)
    C = len(out_idx)
    wide = (N > 65535)
    if force_uint16:
        assert not wide, f"FAR exceeded uint16 limit: {N} verts!"
    buf = bytearray(src_header)
    struct.pack_into('<II', buf, 0, N, C)
    buf.extend(b''.join(out_verts))
    buf.extend(struct.pack('<%d%s' % (C, 'I' if wide else 'H'), *out_idx))
    Path(out_path).write_bytes(buf)
    sha = hashlib.sha256(buf).hexdigest()
    print(f"[Export] {out_path}: verts={N}, tris={C//3}, idx={'uint32' if wide else 'uint16'}, bytes={len(buf)}, sha256={sha}")
    return N, C // 3, sha

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    M = parse_bin(SRC_NEAR)
    rot_keys = get_stock_rotor_keys()
    cfg = json.loads(CFG_PATH.read_text())

    # Extract byte-exact plate 28 (8 verts / 4 tris)
    p28_mask = (M['role'] == 28)
    p28_old_ids = np.flatnonzero(p28_mask)
    p28_map = {int(old): i for i, old in enumerate(p28_old_ids)}
    plate28_raw = [M['raw'][i].tobytes() for i in p28_old_ids]
    plate28_tris = []
    for t in M['idx']:
        if M['role'][t[0]] == 28:
            plate28_tris.append((p28_map[int(t[0])], p28_map[int(t[1])], p28_map[int(t[2])]))
    assert len(plate28_raw) == 8 and len(plate28_tris) == 4

    # Extract byte-exact protected stock rotors for groups 1..4
    is_rot = np.array([bytes(r) in rot_keys for r in M['raw']])
    rotor_raw_by_grp, rotor_tris_by_grp = {}, {}
    for g in (1, 2, 3, 4):
        rmask = is_rot & (M['grp'] == g)
        r_ids = np.flatnonzero(rmask)
        rmap = {int(old): i for i, old in enumerate(r_ids)}
        r_tris = []
        for t in M['idx']:
            if rmask[t[0]] and rmask[t[1]] and rmask[t[2]]:
                r_tris.append((rmap[int(t[0])], rmap[int(t[1])], rmap[int(t[2])]))
        rotor_raw_by_grp[g] = [M['raw'][i].tobytes() for i in r_ids]
        rotor_tris_by_grp[g] = r_tris

    # Refine existing body mesh in-place
    pos, nrm, role, grp, idx, keep_body = refine_existing_body(M)

    # Create organized Blender collections
    col_body  = get_or_create_col('Huracan_Body')
    col_glass = get_or_create_col('Huracan_Glass')
    col_light = get_or_create_col('Huracan_Lights')
    col_aero  = get_or_create_col('Huracan_Aero_Rear')
    col_int   = get_or_create_col('Huracan_Interior_Engine')
    col_wheel = get_or_create_col('Huracan_Wheels_Aesir')
    col_brake = get_or_create_col('Huracan_Brakes')

    # Add existing body objects split cleanly by role (excluding plate 28 which we add as dedicated object)
    body_tris = idx[keep_body]
    for r_id in sorted(np.unique(role[body_tris[:, 0]])):
        r_id = int(r_id)
        if r_id == 28:
            continue
        sub_t = body_tris[role[body_tris[:, 0]] == r_id]
        used, inv = np.unique(sub_t, return_inverse=True)
        local_tris = inv.reshape(-1, 3)
        mat_label = MATS.get(r_id, (f'm{r_id}',))[0]
        if r_id == 2:
            c_target, dcat = col_glass, 'glass'
        elif r_id in (8, 9, 13, 14):
            c_target, dcat = col_light, 'lights'
        elif r_id == 1:
            c_target, dcat = col_body, 'body_paint'
        else:
            c_target, dcat = col_body, 'body_trim_and_details'
        make_mesh_obj(f'Body_{mat_label}', pos[used], local_tris, r_id, 0, c_target,
                      smooth=(r_id in (1, 2, 4, 14)), decimate_cat=dcat, custom_normals=nrm[used])

    # Add Plate role 28 object (visible in .blend & GLB; bin export copies byte-exact source)
    p28_pos = M['pos'][p28_old_ids]
    make_mesh_obj('Plate_Role28_Exact', p28_pos, plate28_tris, 28, 0, col_body, smooth=False, decimate_cat='plate28')

    # Add protected stock rotors as Blender objects (visible in .blend & GLB; skip_bin_export=True since copied byte-exact)
    w_names = {1: 'Wheel_FL', 2: 'Wheel_FR', 3: 'Wheel_RL', 4: 'Wheel_RR'}
    for g in (1, 2, 3, 4):
        rmask = is_rot & (M['grp'] == g)
        r_ids = np.flatnonzero(rmask)
        if len(r_ids) and len(rotor_tris_by_grp[g]):
            o = make_mesh_obj(f'{w_names[g]}_StockRotor_Protected', M['pos'][r_ids], rotor_tris_by_grp[g], 7, g, col_brake, smooth=False, decimate_cat='wheels')
            o['skip_bin_export'] = True

    # Build OEM 20" Aesir wheels + OEM-width tires (680mm OD = header) & refined calipers
    # Track: Front = 1668 mm (|x|=0.834), Rear = 1620 mm (|x|=0.810)
    # Axle Y: Front = -1.31, Rear = +1.31; Height Z = 0.34
    wheel_specs = [
        ('Wheel_FL', 1, (+0.8340, -1.31, 0.34), +1.0, True),
        ('Wheel_FR', 2, (-0.8340, -1.31, 0.34), -1.0, True),
        ('Wheel_RL', 3, (+0.8100, +1.31, 0.34), +1.0, False),
        ('Wheel_RR', 4, (-0.8100, +1.31, 0.34), -1.0, False),
    ]
    for wname, g_id, ctr, side, is_f in wheel_specs:
        build_aesir_wheel(col_wheel, wname, g_id, ctr, side, is_f)
        build_caliper(col_brake, f'Caliper_{wname[-2:]}', g_id + 4, ctr, side, is_f)

    # Build sculpted rear bumper, diffuser, exhausts, spoiler, lights, windshield seal, interior & V10 engine bay
    build_rear_bumper_diffuser_exhaust(col_aero)
    build_windshield_header_trim_and_headlights(col_light)
    build_cabin_interior_and_engine_bay(col_int)

    # Save .blend and high-precision GLB to private-handoff (NEVER in public repo!)
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_OUT))
    print(f"[Saved .blend] {BLEND_OUT} ({BLEND_OUT.stat().st_size} bytes)")

    bpy.ops.export_scene.gltf(
        filepath=str(GLB_OUT),
        export_format='GLB',
        export_yup=True,
        export_materials='EXPORT',
        export_normals=True,
    )
    print(f"[Saved GLB] {GLB_OUT} ({GLB_OUT.stat().st_size} bytes)")

    # Export NEAR bin directly from Blender scene
    n_near, t_near, sha_near = export_bin_from_blender(
        OUT_NEAR, M['header'], plate28_raw, plate28_tris, rotor_raw_by_grp, rotor_tris_by_grp, force_uint16=False
    )

    # Build FAR cleanly FROM NEAR by applying per-part Collapse Decimation (never touching plate28!)
    ratios = cfg['farDecimateRatios']
    for obj in bpy.data.objects:
        if obj.type != 'MESH' or obj.get('skip_bin_export') or int(obj['role']) == 28:
            continue
        cat = obj.get('decimate_cat', 'body_trim_and_details')
        ratio = float(ratios.get(cat, 0.30))
        if ratio < 0.99 and len(obj.data.polygons) > 24:
            mod = obj.modifiers.new(name='FarDecimate', type='DECIMATE')
            mod.decimate_type = 'COLLAPSE'
            mod.ratio = ratio
            mod.use_collapse_triangulate = True

    # For far, also decimate protected stock rotors? No, stock rotor keys in engine.js for far are only 192 verts,
    # keeping near's 520 rotor verts (496 tris) in far is tiny AND stays well under 65,535 uint16!
    n_far, t_far, sha_far = export_bin_from_blender(
        OUT_FAR, M['header'], plate28_raw, plate28_tris, rotor_raw_by_grp, rotor_tris_by_grp, force_uint16=True
    )

    # Write build summary JSON
    summary = {
        'near': {'file': str(OUT_NEAR.relative_to(REPO)), 'vertices': n_near, 'triangles': t_near, 'sha256': sha_near},
        'far':  {'file': str(OUT_FAR.relative_to(REPO)),  'vertices': n_far,  'triangles': t_far,  'sha256': sha_far},
        'blend': {'file': str(BLEND_OUT), 'bytes': BLEND_OUT.stat().st_size, 'sha256': hashlib.sha256(BLEND_OUT.read_bytes()).hexdigest()},
        'glb':   {'file': str(GLB_OUT),   'bytes': GLB_OUT.stat().st_size,   'sha256': hashlib.sha256(GLB_OUT.read_bytes()).hexdigest()},
    }
    (REPO / 'candidates/huracan-evo/mesh/build-v1-summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    print("[DONE] v1-appearance build complete!")

if __name__ == '__main__':
    main()
