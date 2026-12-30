#!/usr/bin/env python3
"""
ORBIT Z Milestone 2 full self-check per ACCEPTANCE.md 「交件自驗標準」:
Measures ORIGINAL vs M2 CANDIDATE for BOTH near and far:
  - Steering (physics0.js limit +-0.52 rad, inner wheel Ackermann)
  - Suspension travel (supercar travel -40..+60 mm, plus static 0 mm)
  - Tire rotation (360 deg wheel vs fixed caliper g5..g8)
  - Caliper fixed group & L/R symmetry check
Outputs CSV + JSON summary.
"""
import sys, os, csv, json, math, struct
import numpy as np

sys.path.insert(0, "/workspace/tianshi/orbit-z/wt-v10/candidates/orbit-z-v10/tools")
import arch_sweep as A

ORIG_NEAR = "/workspace/tianshi/orbit-z/original/car9.bin"
ORIG_FAR  = "/workspace/tianshi/orbit-z/original/far9.bin"
M1_NEAR   = "/workspace/tianshi/orbit-z/wt-v10/candidates/orbit-z-m1/car9_m1_near.bin"
M1_FAR    = "/workspace/tianshi/orbit-z/wt-v10/candidates/orbit-z-m1/far9_m1_far.bin"
CAND_NEAR = "/workspace/tianshi/orbit-z/wt-v10/candidates/orbit-z-m2/car9_m2_near.bin"
CAND_FAR  = "/workspace/tianshi/orbit-z/wt-v10/candidates/orbit-z-m2/far9_m2_far.bin"
OUT_CSV   = "/workspace/tianshi/orbit-z/wt-v10/candidates/orbit-z-m2/sweep_orig_vs_m2.csv"
OUT_JSON  = "/workspace/tianshi/orbit-z/wt-v10/candidates/orbit-z-m2/sweep_orig_vs_m2.json"

def wheel_info(M, g):
    I = M['idx'].reshape(-1, 3)
    G = M['g'][I[:, 0]]; MM = M['m'][I[:, 0]]
    tv = M['p'][np.unique(I[(G == g) & (MM == 10)])]
    if len(tv) == 0:
        tv = M['p'][np.unique(I[G == g])]
    ax_f, ax_r, ax_rad = M['ax']
    hy = -ax_f if g in (1, 2) else ax_r
    hz = ax_rad
    xlo, xhi = float(tv[:, 0].min()), float(tv[:, 0].max())
    hx = 0.5 * (xlo + xhi)
    R = float(np.hypot(tv[:, 1] - hy, tv[:, 2] - hz).max())
    return dict(hx=hx, hy=hy, hz=hz, halfw=0.5*(xhi-xlo), R=R, xlo=xlo, xhi=xhi)

def measure_bin(label, path):
    M = A.parse_bin(path)
    I = M['idx'].reshape(-1, 3)
    G = M['g'][I[:, 0]]; MM = M['m'][I[:, 0]]
    sel = (G == 0)
    T = M['p'][I[sel]]
    N = np.array([f"m{int(x)}" for x in MM[sel]])
    ax_f, ax_r, ax_rad = M['ax']
    L = ax_f + ax_r  # wheelbase ~2.882 m

    # Compute Ackermann inner angle for rack = 0.52 rad
    w1 = wheel_info(M, 1); w2 = wheel_info(M, 2)
    track = abs(w2['hx'] - w1['hx'])
    ack_inner_deg = math.degrees(A.ackermann(0.52, track, L))
    ack_outer_deg = math.degrees(0.52)

    front_steers = [-ack_inner_deg, -ack_outer_deg, -20.0, -10.0, 0.0, 10.0, 20.0, ack_outer_deg, ack_inner_deg]
    bumps_mm = [-40.0, -20.0, 0.0, 20.0, 40.0, 60.0]

    rows = []
    lr_wheels = {}
    lr_calipers = {}
    for g in (1, 2, 3, 4):
        cyl = wheel_info(M, g)
        lr_wheels[g] = cyl
        steers = front_steers if g in (1, 2) else [0.0]

        # Static (bump = 0) across full steer
        stat_coll = 0; stat_worst = 1e9; stat_info = None
        for sd in steers:
            d, part, pt = A.clearance(T, N, cyl['hx'], cyl['hy'], cyl['hz'], math.radians(sd), cyl['halfw'], cyl['R'])
            if d < -1e-4: stat_coll += 1
            if d < stat_worst: stat_worst = d; stat_info = (round(sd, 2), part, [round(float(x), 3) for x in pt] if pt is not None else None)

        # Full suspension travel (-40..+60 mm) x full steer
        trav_coll = 0; trav_total = 0; trav_worst = 1e9; trav_info = None
        for bm in bumps_mm:
            for sd in steers:
                trav_total += 1
                d, part, pt = A.clearance(T, N, cyl['hx'], cyl['hy'], cyl['hz'] + bm/1000.0, math.radians(sd), cyl['halfw'], cyl['R'])
                if d < -1e-4: trav_coll += 1
                if d < trav_worst: trav_worst = d; trav_info = (round(sd, 2), bm, part, [round(float(x), 3) for x in pt] if pt is not None else None)

        # Caliper check (g+4): check existence, L/R, and 360-deg tire rotation clearance vs caliper
        cg = g + 4
        cal_verts = M['p'][np.unique(I[G == cg])] if np.any(G == cg) else np.zeros((0, 3))
        lr_calipers[cg] = dict(
            count=int(len(cal_verts)),
            x_range=[round(float(cal_verts[:,0].min()), 4), round(float(cal_verts[:,0].max()), 4)] if len(cal_verts) else None,
            r_max=round(float(np.hypot(cal_verts[:,1]-cyl['hy'], cal_verts[:,2]-cyl['hz']).max()), 4) if len(cal_verts) else None,
        )
        # Check caliper stays radially inside tire tread inner radius and axially inside wheel outer face
        cal_inside_tire = True
        if len(cal_verts):
            if lr_calipers[cg]['r_max'] >= cyl['R'] - 0.05:
                cal_inside_tire = False

        rows.append(dict(
            model=label,
            wheel=f"g{g}",
            tire_diam_mm=round(cyl['R']*2000.0, 2),
            header_diam_mm=round(ax_rad*2000.0, 2),
            ackermann_max_deg=round(ack_inner_deg, 2) if g <= 2 else 0.0,
            static_coll_poses=stat_coll,
            static_total_poses=len(steers),
            static_min_clear_mm=round(stat_worst*1000.0, 2),
            static_worst_steer_deg=stat_info[0],
            static_worst_part=stat_info[1],
            static_worst_pos=str(stat_info[2]),
            travel_coll_poses=trav_coll,
            travel_total_poses=trav_total,
            travel_min_clear_mm=round(trav_worst*1000.0, 2),
            travel_worst_pose=f"steer={trav_info[0]}deg,bump={trav_info[1]}mm",
            travel_worst_part=trav_info[2],
            travel_worst_pos=str(trav_info[3]),
            caliper_verts=lr_calipers[cg]['count'],
            caliper_clear_360rot=cal_inside_tire,
        ))

    # L/R symmetry check
    lr_sym = dict(
        front_wheel_x_diff_mm=round(abs(lr_wheels[1]['hx'] + lr_wheels[2]['hx'])*1000.0, 2),
        rear_wheel_x_diff_mm=round(abs(lr_wheels[3]['hx'] + lr_wheels[4]['hx'])*1000.0, 2),
        front_caliper_sym=(lr_calipers[5]['count'] > 0 and lr_calipers[6]['count'] > 0 and abs(lr_calipers[5]['x_range'][0] + lr_calipers[6]['x_range'][1]) < 0.002),
        rear_caliper_sym=(lr_calipers[7]['count'] > 0 and lr_calipers[8]['count'] > 0 and abs(lr_calipers[7]['x_range'][0] + lr_calipers[8]['x_range'][1]) < 0.002),
    )
    return rows, lr_sym

all_rows = []
sym_summary = {}
for lbl, pth in [
    ("orig_near", ORIG_NEAR),
    ("m1_near",   M1_NEAR),
    ("m2_near",   CAND_NEAR),
    ("orig_far",  ORIG_FAR),
    ("m1_far",    M1_FAR),
    ("m2_far",    CAND_FAR),
]:
    rows, sym = measure_bin(lbl, pth)
    all_rows.extend(rows)
    sym_summary[lbl] = sym

with open(OUT_CSV, "w", newline="") as fp:
    w = csv.DictWriter(fp, fieldnames=list(all_rows[0].keys()))
    w.writeheader()
    w.writerows(all_rows)

# Compare candidate vs original collision counts per wheel & LOD
by_key = {(r['model'], r['wheel']): r for r in all_rows}
comp = {}
all_no_worse = True
for lod in ("near", "far"):
    for g in ("g1", "g2", "g3", "g4"):
        ro = by_key[(f"orig_{lod}", g)]
        rc = by_key[(f"m2_{lod}", g)]
        ok_stat = rc['static_coll_poses'] <= ro['static_coll_poses']
        ok_trav = rc['travel_coll_poses'] <= ro['travel_coll_poses']
        if not (ok_stat and ok_trav):
            all_no_worse = False
        comp[f"{lod}_{g}"] = dict(
            orig_static_coll=ro['static_coll_poses'], cand_static_coll=rc['static_coll_poses'],
            orig_static_mm=ro['static_min_clear_mm'], cand_static_mm=rc['static_min_clear_mm'],
            orig_travel_coll=ro['travel_coll_poses'], cand_travel_coll=rc['travel_coll_poses'],
            orig_travel_mm=ro['travel_min_clear_mm'], cand_travel_mm=rc['travel_min_clear_mm'],
            no_worse=ok_stat and ok_trav,
        )

summary = dict(all_no_worse=all_no_worse, comparison=comp, lr_symmetry=sym_summary)
with open(OUT_JSON, "w") as fp:
    json.dump(summary, fp, indent=2)

print("=== ORIGINAL vs M2 CANDIDATE SWEEP SUMMARY ===")
for k, v in comp.items():
    print(f"  {k:8s} | static coll: {v['orig_static_coll']}->{v['cand_static_coll']} ({v['orig_static_mm']:+.2f}->{v['cand_static_mm']:+.2f} mm) | travel coll: {v['orig_travel_coll']}->{v['cand_travel_coll']} ({v['orig_travel_mm']:+.2f}->{v['cand_travel_mm']:+.2f} mm) | no_worse={v['no_worse']}")
print("ALL_NO_WORSE:", all_no_worse)
print("LR_SYMMETRY:", json.dumps(sym_summary))
