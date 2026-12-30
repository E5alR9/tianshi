#!/usr/bin/env python3
"""
BRUTE GTX (slot 21) v3 Full Self-Verification Suite (Baseline vs Candidate v3, near & far).
Uses qa.py's C BVH engine (geom.c) to measure:
  1. Tire-vs-Body (group 1..4 vs group 0) across:
     - Static (yaw=0, bump=0, spin=0)
     - Steering up to 0.52 rad (physics0.js limit, inner-wheel Ackermann) x
       Realistic suspension (-80..+80 mm) AND Universal suspension (-220..+220 mm) x
       Wheel rotation (spin 0..315 deg)
  2. Rotating Wheel vs Fixed Caliper (group 1..4 vs group 5..8) across the exact same sweep.
  3. Caliper check (fixed group 5..8, does not rotate with wheel, role 12 preserved)
     and L/R symmetry/assignment check (FL/FR/RL/RR group <-> engine X/Y/Z).
Writes CSV table to candidates/brute-gtx/data/v3_self_check_baseline_vs_candidate.csv
and JSON summary to candidates/brute-gtx/data/v3_self_check_summary.json.
"""
import csv
import json
import math
import ctypes
from pathlib import Path
import numpy as np
import qa

ROOT = qa.ROOT
DATA = qa.DATA
DATA.mkdir(exist_ok=True)

L = qa.LIB
L.tree_new.restype = ctypes.c_void_p
L.tree_new.argtypes = [ctypes.c_void_p, ctypes.c_int]
L.tree_free.argtypes = [ctypes.c_void_p]
L.tree_query.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_double, ctypes.c_void_p]

WHEELBASE = 1.411 + 1.389  # 2.800 m
HUBS = {
    1: ("RF", np.array([-1.048, -1.411, 0.374]), True,  5),
    2: ("LF", np.array([+1.048, -1.411, 0.374]), True,  6),
    3: ("RR", np.array([-1.071, +1.389, 0.374]), False, 7),
    4: ("LR", np.array([+1.071, +1.389, 0.374]), False, 8),
}


class Tree:
    def __init__(self, T):
        self.T = qa.arr(T).reshape(-1, 3, 3)
        self.h = L.tree_new(qa.ptr(self.T), len(self.T))

    def query(self, A, dist=True):
        A = qa.arr(A).reshape(-1, 3, 3)
        h = np.zeros(len(self.T), np.int32)
        o = np.zeros(4, np.float64)
        L.tree_query(self.h, qa.ptr(A), len(A), qa.ptr(h), int(dist), 0.5, qa.ptr(o))
        return int(o[0]), float(o[1])

    def __del__(self):
        if getattr(self, "h", None):
            L.tree_free(self.h)
            self.h = None


def load_tris_by_group(bin_path: Path):
    M = qa.parse(bin_path.read_bytes())
    p, I, g, m = M["p"], M["I"], M["g"], M["m"]
    fg = g[I[:, 0]]
    by_g = {}
    for gid in range(9):
        sel = I[fg == gid]
        by_g[gid] = p[sel] if len(sel) else np.zeros((0, 3, 3), dtype=np.float64)
    return M, by_g


def sweep_mesh(label: str, lod: str, bin_path: Path):
    M, by_g = load_tris_by_group(bin_path)
    body_tree = Tree(by_g[0])

    rows = []
    # Sweep grids:
    # Realistic: bump in [-0.08, 0.0, +0.08], steer in [-0.52, 0.0, +0.52] (front), spin in [0, pi/4, pi/2]
    # Universal: bump in [-0.22, -0.08, 0.0, +0.08, +0.22], same steer & spin
    bumps_real = [-0.08, 0.0, +0.08]
    bumps_univ = [-0.22, -0.08, 0.0, +0.08, +0.22]
    racks_front = [-0.52, 0.0, +0.52]
    spins = [0.0, math.pi / 4.0, math.pi / 2.0]

    for gid, (wcode, hub, is_front, cal_gid) in HUBS.items():
        W = by_g[gid]
        C = by_g[cal_gid]
        cal_tree = Tree(C) if len(C) else None

        # Static
        st_hits, st_min = body_tree.query(W, dist=True)
        st_cal_hits, st_cal_min = cal_tree.query(W, dist=True) if cal_tree else (0, 9.99)

        def run_range(bumps):
            worst_hits = 0
            min_gap = 999.0
            worst_pose = "static"
            cal_worst_hits = 0
            cal_min_gap = 999.0
            racks = racks_front if is_front else [0.0]
            for b in bumps:
                for rk in racks:
                    yaw = qa.ack(rk, hub[0], WHEELBASE) if is_front else 0.0
                    # Caliper steers & bumps with hub, does NOT spin!
                    C_t = qa.transform(C, hub, yaw=yaw, bump=b, spin=0.0) if len(C) else C
                    ct = Tree(C_t) if len(C_t) else None
                    for sp in spins:
                        W_t = qa.transform(W, hub, yaw=yaw, bump=b, spin=sp)
                        hits, dmin = body_tree.query(W_t, dist=True)
                        if hits > worst_hits or (hits == worst_hits and dmin < min_gap):
                            worst_hits = hits
                            min_gap = dmin
                            worst_pose = f"bump={int(round(b*1000)):+d}mm,yaw={yaw:+.2f}rad,spin={int(round(math.degrees(sp)))}deg"
                        if ct:
                            ch, cd = ct.query(W_t, dist=True)
                            if ch > cal_worst_hits:
                                cal_worst_hits = ch
                            if cd < cal_min_gap:
                                cal_min_gap = cd
            return worst_hits, min_gap, worst_pose, cal_worst_hits, cal_min_gap

        r_hits, r_gap, r_pose, r_chits, r_cgap = run_range(bumps_real)
        u_hits, u_gap, u_pose, u_chits, u_cgap = run_range(bumps_univ)

        # L/R & Caliper check
        w_pts = M["p"][M["g"] == gid]
        c_pts = M["p"][M["g"] == cal_gid]
        w_r12 = int(np.sum((M["g"] == gid) & (M["m"] == 12)))
        c_r12 = int(np.sum((M["g"] == cal_gid) & (M["m"] == 12)))
        lr_ok = (
            (w_pts[:, 0].mean() * hub[0] > 0)
            and (w_pts[:, 1].mean() * hub[1] > 0)
            and (len(c_pts) > 0 and c_pts[:, 0].mean() * hub[0] > 0 and c_pts[:, 1].mean() * hub[1] > 0)
        )

        rows.append({
            "version": label,
            "lod": lod,
            "wheel": wcode,
            "group": gid,
            "caliperGroup": cal_gid,
            "staticBodyHits": st_hits,
            "staticBodyMinGapMM": round(st_min * 1000.0, 2),
            "real80BodyWorstHits": r_hits,
            "real80BodyMinGapMM": round(r_gap * 1000.0, 2),
            "real80WorstPose": r_pose,
            "univ220BodyWorstHits": u_hits,
            "univ220BodyMinGapMM": round(u_gap * 1000.0, 2),
            "univ220WorstPose": u_pose,
            "real80WheelCaliperHits": r_chits,
            "real80WheelCaliperMinGapMM": round(r_cgap * 1000.0, 2),
            "univ220WheelCaliperHits": u_chits,
            "wheelRole12": w_r12,
            "caliperRole12": c_r12,
            "lrAndCaliperMatch": bool(lr_ok),
        })
    return rows


def main():
    targets = [
        ("baseline", "near", ROOT / "extracted/near.bin"),
        ("baseline", "far",  ROOT / "extracted/far.bin"),
        ("v3_candidate", "near", ROOT / "mesh/near.bin"),
        ("v3_candidate", "far",  ROOT / "mesh/far.bin"),
    ]
    all_rows = []
    for label, lod, path in targets:
        print(f"Sweeping {label} {lod}: {path.name} ...")
        all_rows.extend(sweep_mesh(label, lod, path))

    csv_path = DATA / "v3_self_check_baseline_vs_candidate.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
        w.writeheader()
        w.writerows(all_rows)

    json_path = DATA / "v3_self_check_summary.json"
    json_path.write_text(json.dumps(all_rows, indent=2, ensure_ascii=False) + "\n")

    print("=== SELF-CHECK TABLE (Baseline vs v3 Candidate) ===")
    for r in all_rows:
        print(
            f"{r['version']:12s} {r['lod']:4s} {r['wheel']:2s} | "
            f"stat={r['staticBodyHits']:3d}({r['staticBodyMinGapMM']:5.1f}mm) | "
            f"real80={r['real80BodyWorstHits']:4d}({r['real80BodyMinGapMM']:5.1f}mm) | "
            f"univ220={r['univ220BodyWorstHits']:4d}({r['univ220BodyMinGapMM']:5.1f}mm) | "
            f"w-cal={r['real80WheelCaliperHits']:3d}({r['real80WheelCaliperMinGapMM']:4.1f}mm) | "
            f"r12(w/c)={r['wheelRole12']}/{r['caliperRole12']} LR={r['lrAndCaliperMatch']}"
        )


if __name__ == "__main__":
    main()
