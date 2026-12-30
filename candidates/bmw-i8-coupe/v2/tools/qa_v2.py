"""Full geometric, mechanical, envelope, binary, and collision QA for BMW i8 Coupe (2014) v2.
Compares v2 against v1 (candidates/bmw-i8-coupe/measure/) using the identical C kernel (cyl.c).
Usage: python3 qa_v2.py <v2_dir> <measure_dir>
"""
import csv, json, math, struct, sys, tempfile
from pathlib import Path
import numpy as np

V2 = Path(sys.argv[1]).resolve()
MEAS = Path(sys.argv[2]).resolve()
sys.path.insert(0, str(MEAS / 'tools'))

from glb_io import read_glb, load as glb_load
from measure import Kernel, combine, ack, RACKS, NOMINAL, limits, LODS

# ── Load GLB in engine axes (v2 GLBs are ALREADY in engine axes: +X left, -Y forward, +Z up)
def load_v2_glb(path):
    m = glb_load(path, engine=False)
    for pt in m['parts']:
        name = pt['name']
        if pt['susp'] is None:
            for w in ('FL', 'FR', 'RL', 'RR'):
                if f'_{w}' in name or name.endswith(w):
                    pt['susp'] = w
                    if 'Caliper' not in name:
                        pt['wheel'] = w
    return m

def seg_tri_clearance_radial_axial(cal_v, disc_v, rim_v, hub):
    """Compute exact min radial and axial clearance (mm) between caliper and disc/rim in wheel-local frame."""
    def local(V):
        d = V - hub
        r = np.hypot(d[:, 1], d[:, 2])
        x = d[:, 0]
        ang = np.arctan2(d[:, 2], d[:, 1])
        return x, r, ang
    cx, cr, ca = local(cal_v)
    dx, dr, da = local(disc_v)
    rx, rr, ra = local(rim_v)

    # 1. Caliper vs Disc:
    # A U-shaped caliper straddles the disc:
    # - bridge sits outside disc outer radius (cr_bridge > dr_max)
    # - inner/outer pads sit axially outside disc faces (|cx - disc_x_mid| > disc_half_thick)
    # Compute exact point-to-AABB-in-(x,r) penetration:
    # For each caliper vertex, check if it lies inside disc radial band [dr_min, dr_max] AND axial band [dx_min, dx_max].
    dx0, dx1 = float(dx.min()), float(dx.max())
    dr0, dr1 = float(dr.min()), float(dr.max())
    # Signed distance of each caliper vertex outside the disc cylinder (x in [dx0,dx1], r in [dr0,dr1]):
    # positive = outside (clearance), negative = penetrating!
    sd_x = np.maximum(dx0 - cx, cx - dx1)
    sd_r = np.maximum(dr0 - cr, cr - dr1)
    # If either sd_x > 0 or sd_r > 0, point is outside disc; distance is hypot of positive parts
    outside_disc = (sd_x > 0) | (sd_r > 0)
    dist_outside = np.hypot(np.maximum(sd_x, 0.0), np.maximum(sd_r, 0.0))
    depth_inside = np.minimum(-sd_x, -sd_r)  # positive when inside
    sd_cal_disc = np.where(outside_disc, dist_outside, -depth_inside)
    min_cal_disc_mm = float(sd_cal_disc.min() * 1000.0)
    n_cal_disc_pen = int((sd_cal_disc < -1e-5).sum())

    # 2. Caliper vs Rim/Spokes:
    # Compute exact min Euclidean distance between caliper vertices and rim vertices (plus angular sector check)
    # Rim barrel is a revolution around wheel axis; spokes occupy outer axial region.
    # For exact 3D vertex-to-vertex + cylindrical-envelope check:
    # Distance in (x, r) between caliper and rim barrel (outer spoke/barrel):
    # Separate rim into barrel (r > 0.21) and hub/spokes:
    # Exact 3D pairwise min distance (caliper has ~72 verts, rim has ~3000 verts -> fast!)
    diff = cal_v[:, None, :] - rim_v[None, :, :]
    d3 = np.linalg.norm(diff, axis=2)
    min_cal_rim_3d_mm = float(d3.min() * 1000.0)

    # Also check radial clearance of caliper outer radius vs rim inner barrel radius in the caliper axial band:
    c_xmin, c_xmax = float(cx.min()), float(cx.max())
    # Rim points in caliper axial range (with 5mm margin) and r > 0.16 (excluding center hub)
    rim_barrel = rr[(rx >= c_xmin - 0.005) & (rx <= c_xmax + 0.005) & (rr > 0.16)]
    if len(rim_barrel):
        barrel_r_min = float(rim_barrel.min())
        cal_r_max = float(cr.max())
        radial_gap_mm = (barrel_r_min - cal_r_max) * 1000.0
    else:
        radial_gap_mm = min_cal_rim_3d_mm

    return dict(
        cal_vs_disc_min_mm=round(min_cal_disc_mm, 2),
        cal_vs_disc_pen_verts=n_cal_disc_pen,
        cal_vs_rim_radial_mm=round(radial_gap_mm, 2),
        cal_vs_rim_3d_mm=round(min_cal_rim_3d_mm, 2),
    )

# ── Load v1 editable GLB for v1 before-fix baseline
v1_glb_files = {
    'near': MEAS / 'source' / LODS['near'],
    'mid':  MEAS / 'source' / LODS['mid'],
    'far':  MEAS / 'source' / LODS['far'],
}
v2_glb_files = {
    'near': V2 / 'out' / 'BMW-i8-v2-near.glb',
    'mid':  V2 / 'out' / 'BMW-i8-v2-mid.glb',
    'far':  V2 / 'out' / 'BMW-i8-v2-far.glb',
}

# Hubs in engine space (exact i8 specs: track F=1.644 -> +-0.822, R=1.721 -> +-0.8605; WB=2.800 -> +-1.400)
HUBS = {
    'FL': np.array([ 0.8220, -1.400, 0.35150]),
    'FR': np.array([-0.8220, -1.400, 0.35150]),
    'RL': np.array([ 0.8605,  1.400, 0.35075]),
    'RR': np.array([-0.8605,  1.400, 0.35075]),
}
WHEELBASE = 2.800

# 1. Interference check on v2 (and compare against v1)
from measure import load as load_v1_glb

interf_rows = []
for lod in ('near', 'mid', 'far'):
    m1 = load_v1_glb(v1_glb_files[lod])
    m2 = load_v2_glb(v2_glb_files[lod])
    for w in ('FL', 'FR', 'RL', 'RR'):
        h = HUBS[w]
        # v1 parts
        c1 = [p for p in m1['parts'] if p['susp'] == w and ('Caliper' in p['material'] or 'Caliper' in p['name'])]
        d1 = [p for p in m1['parts'] if p['wheel'] == w and ('Brake' in p['material'] or 'Disc' in p['material'] or 'Brake' in p['name'] or 'Disc' in p['name'])]
        r1 = [p for p in m1['parts'] if p['wheel'] == w and p not in d1 and 'Tyre' not in p['material'] and 'Tyre' not in p['name']]
        v1_res = seg_tri_clearance_radial_axial(
            np.concatenate([p['vertices'] for p in c1]),
            np.concatenate([p['vertices'] for p in d1]),
            np.concatenate([p['vertices'] for p in r1]),
            h
        )
        # v2 parts
        c2 = [p for p in m2['parts'] if p['susp'] == w and ('Caliper' in p['name'] or 'Caliper' in p['material'])]
        d2 = [p for p in m2['parts'] if p['wheel'] == w and ('Disc' in p['name'] or 'brake' in p['material'].lower())]
        r2 = [p for p in m2['parts'] if p['wheel'] == w and p not in d2 and 'Tyre' not in p['material'] and 'Tyre' not in p['name']]
        v2_res = seg_tri_clearance_radial_axial(
            np.concatenate([p['vertices'] for p in c2]),
            np.concatenate([p['vertices'] for p in d2]),
            np.concatenate([p['vertices'] for p in r2]),
            h
        )
        interf_rows.append(dict(
            lod=lod, wheel=w,
            v1_cal_disc_mm=v1_res['cal_vs_disc_min_mm'],
            v2_cal_disc_mm=v2_res['cal_vs_disc_min_mm'],
            v1_cal_disc_pen_verts=v1_res['cal_vs_disc_pen_verts'],
            v2_cal_disc_pen_verts=v2_res['cal_vs_disc_pen_verts'],
            v1_cal_rim_radial_mm=v1_res['cal_vs_rim_radial_mm'],
            v2_cal_rim_radial_mm=v2_res['cal_vs_rim_radial_mm'],
            v2_cal_rim_3d_mm=v2_res['cal_vs_rim_3d_mm'],
        ))

with (V2 / 'data' / 'interference_comparison.csv').open('w', newline='') as f:
    wcsv = csv.DictWriter(f, fieldnames=list(interf_rows[0].keys()))
    wcsv.writeheader(); wcsv.writerows(interf_rows)

# 2. Dynamic wheel-arch envelope sweep on v2 (near, mid, far) using C kernel
v1_dyn = {}
with (MEAS / 'data' / 'dynamic_envelope.csv').open() as f:
    for row in csv.DictReader(f):
        key = (row['lod'], row['wheel'])
        val = float(row['compression_contact_mm'])
        if key not in v1_dyn or val < v1_dyn[key]:
            v1_dyn[key] = val

LOD_MAP_V1 = {'near': 'near', 'mid': 'mid', 'far': 'far'}

dyn_rows = []
dyn_sum = []
arch_pres = []

# Load v1 static_profile outer band for arch preservation verification
v1_outer = {}
with (MEAS / 'data' / 'static_profile.csv').open() as f:
    for row in csv.DictReader(f):
        if row['band'] == 'outer' and row['lod'] == 'near':
            v1_outer[(row['wheel'], int(float(row['angle_deg'])))] = float(row['gap_mm'])

with tempfile.TemporaryDirectory() as tmp:
    k = Kernel(tmp)
    for lod in ('near', 'mid', 'far'):
        m2 = load_v2_glb(v2_glb_files[lod])
        body_parts = [p for p in m2['parts'] if p['susp'] is None]
        T, N, M = combine(body_parts)

        # Arch preservation check (outer visible arch line, painted A_SIDE)
        painted = [p for p in body_parts if 'Ionic' in p['material']]
        Tp, _, _ = combine(painted)
        for w in ('FL', 'RL'):
            h = HUBS[w]
            R0, W0 = NOMINAL[w[0]]
            angles = np.arange(30, 151, 10, dtype=float)
            rad, _ = k.projected(Tp, h, 1.0 if h[0] > 0 else -1.0, np.radians(angles))
            diffs = []
            for a, r in zip(angles, rad):
                gap_v2 = (float(r) - R0) * 1000.0
                gap_v1 = v1_outer.get((w, int(a)), gap_v2)
                diffs.append(abs(gap_v2 - gap_v1))
            arch_pres.append(dict(
                lod=lod, wheel=w,
                max_outer_arch_drift_mm=round(max(diffs), 3),
                mean_outer_arch_drift_mm=round(float(np.mean(diffs)), 3),
                gap_90deg_v1_mm=round(v1_outer.get((w, 90), 0.0), 2),
                gap_90deg_v2_mm=round((float(rad[list(angles).index(90.0)]) - R0) * 1000.0, 2),
            ))

        # Dynamic sweep for all 4 wheels
        for w in ('FL', 'FR', 'RL', 'RR'):
            h = HUBS[w]
            tyre_parts = [p for p in m2['parts'] if p['wheel'] == w and ('Tyre' in p['material'] or 'Tyre' in p['name'])]
            tv = np.concatenate([p['vertices'] for p in tyre_parts], axis=0)
            R0, W0 = NOMINAL[w[0]]
            actual_R = float(np.hypot(tv[:, 1] - h[1], tv[:, 2] - h[2]).max())
            alo = float(tv[:, 0].min() - h[0]); ahi = float(tv[:, 0].max() - h[0])
            # Conservative envelope = max(nominal, actual) just like v1 measure.py
            R = max(R0, actual_R)
            lo = min(-W0 / 2.0, alo)
            hi = max( W0 / 2.0, ahi)

            worst_up = (1e9, 0.0, '')
            worst_dn = (-1e9, 0.0, '')
            for rack in (RACKS if w[0] == 'F' else [0.0]):
                yaw = ack(rack, float(h[0]), WHEELBASE) if w[0] == 'F' else 0.0
                iv, _ = k.intervals(T, h, yaw, lo, hi, R)
                lim = limits(iv)
                up_mm = float(lim['up'] * 1000.0)
                dn_mm = float(lim['down'] * 1000.0)
                up_part = str(N[lim['up_i']]) if lim['up_i'] >= 0 else 'NONE'
                dn_part = str(N[lim['down_i']]) if lim['down_i'] >= 0 else 'NONE'
                dyn_rows.append(dict(
                    lod=lod, wheel=w, rack_rad=round(rack, 4),
                    steer_deg=round(math.degrees(yaw), 2),
                    compression_mm=round(up_mm, 2), droop_mm=round(dn_mm, 2),
                    up_part=up_part, down_part=dn_part,
                ))
                if up_mm < worst_up[0]:
                    worst_up = (up_mm, math.degrees(yaw), up_part)
                if dn_mm > worst_dn[0]:
                    worst_dn = (dn_mm, math.degrees(yaw), dn_part)

            old_mm = v1_dyn.get((LOD_MAP_V1[lod], w), 0.0)
            dyn_sum.append(dict(
                lod=lod, wheel=w,
                v1_min_compression_mm=round(old_mm, 2),
                v2_min_compression_mm=round(worst_up[0], 2),
                gain_mm=round(worst_up[0] - old_mm, 2),
                worst_steer_deg=round(worst_up[1], 2),
                limiting_part=worst_up[2],
                v2_worst_droop_mm=round(worst_dn[0], 2),
                droop_part=worst_dn[2],
            ))

with (V2 / 'data' / 'v2_dynamic_envelope.csv').open('w', newline='') as f:
    wcsv = csv.DictWriter(f, fieldnames=list(dyn_rows[0].keys()))
    wcsv.writeheader(); wcsv.writerows(dyn_rows)

with (V2 / 'data' / 'v2_envelope_comparison.csv').open('w', newline='') as f:
    wcsv = csv.DictWriter(f, fieldnames=list(dyn_sum[0].keys()))
    wcsv.writeheader(); wcsv.writerows(dyn_sum)

with (V2 / 'data' / 'arch_preservation.csv').open('w', newline='') as f:
    wcsv = csv.DictWriter(f, fieldnames=list(arch_pres[0].keys()))
    wcsv.writeheader(); wcsv.writerows(arch_pres)

# 3. Coordinate, LHD, PBR, Binary, Collision summary JSON
near_parts = json.loads((V2 / 'out' / 'near' / 'parts.json').read_text())
sw_verts = [np.array(p['vertices']) for p in near_parts if 'steering' in p['name'].lower()]
sw_x = float(np.concatenate(sw_verts)[:, 0].mean()) if sw_verts else 0.0

pbr_check = {}
for lod in ('near', 'mid', 'far'):
    j, _ = read_glb(v2_glb_files[lod])
    mats = j.get('materials', [])
    n_pbr = sum(1 for m in mats if 'pbrMetallicRoughness' in m)
    pbr_check[lod] = dict(materials=len(mats), pbr_materials=n_pbr)

bin_qa = json.loads((V2 / 'data' / 'binary-qa.json').read_text())
col_qa = json.loads((V2 / 'out' / 'BMW-i8-v2-collision.json').read_text())

summary = dict(
    fleet_id='待分配',
    lhd_steering_wheel_x_m=round(sw_x, 4),
    lhd_pass=(sw_x > 0.25),
    pbr_check=pbr_check,
    all_cal_disc_clear=all(r['v2_cal_disc_mm'] > 0 and r['v2_cal_disc_pen_verts'] == 0 for r in interf_rows),
    all_cal_rim_clear=all(r['v2_cal_rim_radial_mm'] > 0 and r['v2_cal_rim_3d_mm'] > 0 for r in interf_rows),
    max_outer_arch_drift_mm=max(r['max_outer_arch_drift_mm'] for r in arch_pres),
    collision_pieces=col_qa['pieceCount'],
    collision_intruding=col_qa['intrudingPieces'],
    binary_all_clean=all(
        v['degenerate_tris'] == 0 and v['zero_normals'] == 0 and
        v['index_type'] == 'uint16' and v.get('role12_tris_rotating_wheels', 1) == 0 and v.get('role12_tris_calipers', 0) > 0 and v.get('registration_vertices', 0) > 0 and
        v['groups'] == list(range(9))
        for v in bin_qa.values()
    ),
    envelope_summary=dyn_sum,
    arch_preservation=arch_pres,
    interference=interf_rows,
)
(V2 / 'data' / 'v2_qa_summary.json').write_text(json.dumps(summary, indent=1, ensure_ascii=False) + '\n')

print("=== INTERFERENCE (v1 -> v2) ===")
for r in interf_rows:
    if r['wheel'] in ('FL', 'RL'):
        print(f"  {r['lod']:4s} {r['wheel']}: cal-disc {r['v1_cal_disc_mm']:+6.2f} -> {r['v2_cal_disc_mm']:+6.2f} mm (pen {r['v1_cal_disc_pen_verts']}->{r['v2_cal_disc_pen_verts']}), cal-rim radial {r['v1_cal_rim_radial_mm']:+6.2f} -> {r['v2_cal_rim_radial_mm']:+6.2f} mm (3D {r['v2_cal_rim_3d_mm']:.2f} mm)")

print("=== ENVELOPE (v1 -> v2) ===")
for r in dyn_sum:
    if r['wheel'] in ('FL', 'RL'):
        print(f"  {r['lod']:4s} {r['wheel']}: comp {r['v1_min_compression_mm']:5.2f} -> {r['v2_min_compression_mm']:5.2f} mm ({r['gain_mm']:+5.2f} mm) @ {r['worst_steer_deg']:+6.2f} deg, limit={r['limiting_part']}, droop={r['v2_worst_droop_mm']:.2f} mm")

print("=== OUTER ARCH PRESERVATION ===")
for r in arch_pres:
    print(f"  {r['lod']:4s} {r['wheel']}: max_drift={r['max_outer_arch_drift_mm']:.3f} mm, 90deg v1={r['gap_90deg_v1_mm']:.2f} -> v2={r['gap_90deg_v2_mm']:.2f} mm")

print(f"=== CHECKS: LHD_X={sw_x:.4f} ({summary['lhd_pass']}), cal_disc_clear={summary['all_cal_disc_clear']}, cal_rim_clear={summary['all_cal_rim_clear']}, bin_clean={summary['binary_all_clean']}, col={col_qa['pieceCount']}pcs/{col_qa['intrudingPieces']}intr ===")
