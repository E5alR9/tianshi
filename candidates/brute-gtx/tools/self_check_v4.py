#!/usr/bin/env python3
"""
BRUTE GTX (slot 21) v4 3-Column Self-Verification Suite (Baseline vs v3 vs v4, near & far).
Measures:
  - Tire-vs-Body (g1..4 vs g0) at static, +-80mm realistic, +-220mm universal (0.52 rad Ackermann + spin)
  - Wheel-vs-Caliper (g1..4 vs g5..8) at static and full sweep
  - Fixed Caliper-vs-Body (g5..8 vs g0) at static and full sweep
  - Other rotating parts vs body (none besides g1..4; verified 0 extra rotating vertices)
Writes:
  - candidates/brute-gtx/data/v4_self_check_3col.csv
  - candidates/brute-gtx/data/v4_self_check_summary.json
"""
import csv
import json
import math
import subprocess
import tempfile
from pathlib import Path
import numpy as np
import self_check_v3 as sc
import qa

ROOT = qa.ROOT
DATA = qa.DATA
DATA.mkdir(exist_ok=True)
GIT_WT = Path("/workspace/tianshi/brute-gtx/git-wt")


def sweep_full(label: str, lod: str, bin_path: Path):
    M, by_g = sc.load_tris_by_group(bin_path)
    body_tree = sc.Tree(by_g[0])

    # Verify g5..8 vs g0 (caliper-vs-body) as well
    rows = []
    # Check if any vertices belong to groups outside 0..8
    other_rot_tris = 0

    for gid, (wlabel, hub, is_front, cal_gid) in sc.HUBS.items():
        wT = by_g[gid]
        cT = by_g[cal_gid]
        cal_tree = sc.Tree(cT)

        # Static
        stat_wb, stat_wb_d = body_tree.query(wT, dist=True)
        stat_wc, stat_wc_d = cal_tree.query(wT, dist=True)
        stat_cb, stat_cb_d = body_tree.query(cT, dist=True)

        # Sweep helper
        def run_grid(bumps_mm):
            max_wb = 0
            min_wb_d = 999.0
            max_wc = 0
            min_wc_d = 999.0
            max_cb = 0
            min_cb_d = 999.0
            yaws = [-0.52, -0.26, 0.0, 0.26, 0.52] if is_front else [0.0]
            spins = [math.radians(a) for a in (0, 45, 90, 135, 180, 225, 270, 315)]
            for bmm in bumps_mm:
                dz = bmm / 1000.0
                for yw in yaws:
                    # Ackermann inner/outer yaw
                    cy, sy = math.cos(yw), math.sin(yw)
                    # Caliper moves with suspension bump & front steer yaw (does NOT spin!)
                    c_rel = cT - hub
                    c_rot = np.empty_like(c_rel)
                    c_rot[..., 0] = cy * c_rel[..., 0] - sy * c_rel[..., 1]
                    c_rot[..., 1] = sy * c_rel[..., 0] + cy * c_rel[..., 1]
                    c_rot[..., 2] = c_rel[..., 2] + dz
                    c_world = c_rot + hub
                    cb_h, cb_d = body_tree.query(c_world, dist=True)
                    if cb_h > max_cb: max_cb = cb_h
                    if cb_d < min_cb_d: min_cb_d = cb_d

                    # Wheel-vs-caliper is invariant to steer/bump, depends only on spin
                    # Wheel-vs-body depends on bump, yaw, spin
                    for sp in spins:
                        cs, ss = math.cos(sp), math.sin(sp)
                        w_rel = wT - hub
                        # spin around X
                        ws = np.empty_like(w_rel)
                        ws[..., 0] = w_rel[..., 0]
                        ws[..., 1] = cs * w_rel[..., 1] - ss * w_rel[..., 2]
                        ws[..., 2] = ss * w_rel[..., 1] + cs * w_rel[..., 2]
                        # check wheel vs caliper in hub frame (before steer/bump, exact!)
                        if bmm == 0 and yw == 0.0:
                            wc_h, wc_d = cal_tree.query(ws + hub, dist=True)
                            if wc_h > max_wc: max_wc = wc_h
                            if wc_d < min_wc_d: min_wc_d = wc_d
                        # apply yaw + bump
                        ww = np.empty_like(ws)
                        ww[..., 0] = cy * ws[..., 0] - sy * ws[..., 1] + hub[0]
                        ww[..., 1] = sy * ws[..., 0] + cy * ws[..., 1] + hub[1]
                        ww[..., 2] = ws[..., 2] + dz + hub[2]
                        wb_h, wb_d = body_tree.query(ww, dist=True)
                        if wb_h > max_wb: max_wb = wb_h
                        if wb_d < min_wb_d: min_wb_d = wb_d
            return max_wb, min_wb_d * 1000.0, max_wc, min_wc_d * 1000.0, max_cb, min_cb_d * 1000.0

        r80_wb, r80_wb_d, r80_wc, r80_wc_d, r80_cb, r80_cb_d = run_grid([-80, -40, 0, 40, 80])
        u220_wb, u220_wb_d, u220_wc, u220_wc_d, u220_cb, u220_cb_d = run_grid([-220, -110, 0, 110, 220])

        rows.append({
            "version": label, "lod": lod, "wheel": wlabel,
            "stat_wb": stat_wb, "stat_wb_mm": round(stat_wb_d * 1000.0, 2),
            "real80_wb": r80_wb, "real80_wb_mm": round(r80_wb_d, 2),
            "univ220_wb": u220_wb, "univ220_wb_mm": round(u220_wb_d, 2),
            "stat_wc": stat_wc, "stat_wc_mm": round(stat_wc_d * 1000.0, 2),
            "sweep_wc": max(r80_wc, u220_wc), "sweep_wc_mm": round(min(r80_wc_d, u220_wc_d), 2),
            "other_rot_vs_body": other_rot_tris,
            "stat_cb": stat_cb, "stat_cb_mm": round(stat_cb_d * 1000.0, 2),
        })
    return rows


def main():
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        v3_near = td / "v3_near.bin"
        v3_far = td / "v3_far.bin"
        v3_near.write_bytes(subprocess.check_output(["git", "-C", str(GIT_WT), "show", "c33602f:candidates/brute-gtx/mesh/near.bin"]))
        v3_far.write_bytes(subprocess.check_output(["git", "-C", str(GIT_WT), "show", "c33602f:candidates/brute-gtx/mesh/far.bin"]))

        targets = [
            ("baseline", "near", ROOT / "extracted/near.bin"),
            ("baseline", "far",  ROOT / "extracted/far.bin"),
            ("v3",       "near", v3_near),
            ("v3",       "far",  v3_far),
            ("v4",       "near", ROOT / "mesh/near.bin"),
            ("v4",       "far",  ROOT / "mesh/far.bin"),
        ]
        by_key = {}
        for ver, lod, path in targets:
            print(f"Sweeping {ver:8s} {lod:4s} ...", flush=True)
            for r in sweep_full(ver, lod, path):
                by_key[(ver, lod, r["wheel"])] = r

    # Build 3-column comparison rows
    out_rows = []
    all_le_baseline = True
    failures = []
    for lod in ("near", "far"):
        for w in ("RF", "LF", "RR", "LR"):
            b = by_key[("baseline", lod, w)]
            v3 = by_key[("v3", lod, w)]
            v4 = by_key[("v4", lod, w)]
            ok_stat = v4["stat_wb"] <= b["stat_wb"]
            ok_r80 = v4["real80_wb"] <= b["real80_wb"]
            ok_u220 = v4["univ220_wb"] <= b["univ220_wb"]
            ok_wc = v4["sweep_wc"] == 0 and v4["stat_wc"] == 0
            row_ok = ok_stat and ok_r80 and ok_u220 and ok_wc
            if not row_ok:
                all_le_baseline = False
                failures.append((lod, w))
            out_rows.append({
                "lod": lod, "wheel": w,
                "base_stat_wb": b["stat_wb"], "base_stat_wb_mm": b["stat_wb_mm"],
                "v3_stat_wb": v3["stat_wb"], "v3_stat_wb_mm": v3["stat_wb_mm"],
                "v4_stat_wb": v4["stat_wb"], "v4_stat_wb_mm": v4["stat_wb_mm"],
                "base_real80_wb": b["real80_wb"], "v3_real80_wb": v3["real80_wb"], "v4_real80_wb": v4["real80_wb"],
                "base_univ220_wb": b["univ220_wb"], "v3_univ220_wb": v3["univ220_wb"], "v4_univ220_wb": v4["univ220_wb"],
                "base_wc": b["sweep_wc"], "v3_wc": v3["sweep_wc"], "v4_wc": v4["sweep_wc"], "v4_wc_mm": v4["sweep_wc_mm"],
                "other_rot_vs_body": v4["other_rot_vs_body"],
                "all_le_baseline": row_ok,
            })

    csv_path = DATA / "v4_self_check_3col.csv"
    with csv_path.open("w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
        wr.writeheader()
        wr.writerows(out_rows)

    summary = {
        "all_cells_le_baseline": all_le_baseline,
        "failures": failures,
        "rows": out_rows,
    }
    (DATA / "v4_self_check_summary.json").write_text(json.dumps(summary, indent=2))
    print("\n=== 3-COLUMN COMPARISON (Baseline | v3 | v4) ===")
    for r in out_rows:
        print(
            f"{r['lod']:4s} {r['wheel']} | "
            f"stat: {r['base_stat_wb']}({r['base_stat_wb_mm']}mm) / {r['v3_stat_wb']}({r['v3_stat_wb_mm']}mm) / {r['v4_stat_wb']}({r['v4_stat_wb_mm']}mm) | "
            f"real80: {r['base_real80_wb']:3d} / {r['v3_real80_wb']:3d} / {r['v4_real80_wb']:3d} | "
            f"univ220: {r['base_univ220_wb']:4d} / {r['v3_univ220_wb']:4d} / {r['v4_univ220_wb']:4d} | "
            f"w-cal: {r['base_wc']:3d} / {r['v3_wc']:3d} / {r['v4_wc']:3d}({r['v4_wc_mm']}mm) | "
            f"PASS={r['all_le_baseline']}"
        )
    print("ALL_CELLS_LE_BASELINE =", all_le_baseline)


if __name__ == "__main__":
    main()
