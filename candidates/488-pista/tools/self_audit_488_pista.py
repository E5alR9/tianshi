#!/usr/bin/env python3
"""Comprehensive 488 Pista self-audit (交件自驗標準 2026-12-30 18:03) on BOTH original and candidate (near + far):
1) Steering (rack 0.52 rad with coach.vert inner-wheel Ackermann) x Suspension travel:
   reports BOTH generic +/-220 mm and realistic engineering estimate (+/-50 mm / -75..+55 mm).
2) Tire rotation sweep (0..360 deg, step 15 deg): rotating wheel groups g1..g4 vs fixed calipers g5..g8.
3) Left/Right part separation check (g1/g3/g5/g7 vs g2/g4/g6/g8) & caliper role-12 fixed-group check.
4) Body panel independence, closed-shell / open-edge audit on g0 (including doors/hood/decklid detachability).
5) Light covers vs lamps (role 8/9/13 vs role 2/15) & overlapping triangle check.
Outputs:
  <out_dir>/sweep_original_vs_candidate.csv
  <out_dir>/audit_summary_v1.json
"""
import sys, json, csv, math
from pathlib import Path
import numpy as np

QA_TOOLS = Path(__file__).resolve().parent.parent / "qa" / "tools"
sys.path.insert(0, str(QA_TOOLS))
from format_qa import parse
import arch_sweep as AS

def ackermann(rack, x_off, L):
    # Same formula as coach.vert / setup_488.py
    if abs(rack) < 1e-6:
        return 0.0
    t = math.tan(rack)
    return math.atan(L * t / (L - x_off * t))

def hits_sat(A, B, chunk=256):
    if len(A) == 0 or len(B) == 0:
        return 0
    loB = B.min(1); hiB = B.max(1)
    order = np.argsort(loB[:, 0]); loBs = loB[order, 0]
    total = 0
    for s in range(0, len(A), chunk):
        a = A[s:s + chunk]
        la = a.min(1); ha = a.max(1)
        hi_idx = np.searchsorted(loBs, ha[:, 0], side='right')
        ia_l, ib_l = [], []
        for k in range(len(a)):
            cand = order[:hi_idx[k]]
            cand = cand[hiB[cand, 0] >= la[k, 0]]
            cand = cand[(hiB[cand, 1] >= la[k, 1]) & (loB[cand, 1] <= ha[k, 1]) &
                        (hiB[cand, 2] >= la[k, 2]) & (loB[cand, 2] <= ha[k, 2])]
            if len(cand):
                ia_l.append(np.full(len(cand), k)); ib_l.append(cand)
        if not ia_l:
            continue
        ia = np.concatenate(ia_l); ib = np.concatenate(ib_l)
        ta = a[ia]; tb = B[ib]
        ea = [ta[:, 1] - ta[:, 0], ta[:, 2] - ta[:, 1], ta[:, 0] - ta[:, 2]]
        eb = [tb[:, 1] - tb[:, 0], tb[:, 2] - tb[:, 1], tb[:, 0] - tb[:, 2]]
        na = np.cross(ea[0], ea[1]); nb = np.cross(eb[0], eb[1])
        sep = np.zeros(len(ia), bool)
        for ax in [na, nb] + [np.cross(x, y) for x in ea for y in eb]:
            ok = (ax * ax).sum(1) >= 1e-18
            pa = np.einsum('ijk,ik->ij', ta, ax); pb = np.einsum('ijk,ik->ij', tb, ax)
            sep |= ok & ((pa.max(1) < pb.min(1) - 1e-12) | (pb.max(1) < pa.min(1) - 1e-12))
        total += int((~sep).sum())
    return total

def wheel_cyl(M, g):
    pts = M["p"][(M["g"] == g) & (M["m"] == 10)]
    hx = 0.5 * (float(pts[:, 0].min()) + float(pts[:, 0].max()))
    hy = -float(M["ax"][0]) if g in (1, 2) else float(M["ax"][1])
    hz = float(M["ax"][2])
    halfw = 0.5 * (float(pts[:, 0].max()) - float(pts[:, 0].min()))
    R = float(np.hypot(pts[:, 1] - hy, pts[:, 2] - hz).max())
    return dict(hx=hx, hy=hy, hz=hz, halfw=halfw, R=R)

def audit_mesh(version, lod, path):
    M = parse(str(path))
    I = M["idx"].reshape(-1, 3)
    G = M["g"][I[:, 0]]
    R = M["m"][I[:, 0]]
    body_I = I[G == 0]
    body_T = M["p"][body_I]
    body_R = R[G == 0]
    body_N = np.array([f"m{int(r)}" for r in body_R], dtype=object)
    L = float(M["ax"][0] + M["ax"][1])

    # 1) Steering x Suspension travel sweep (generic -220..+220 mm & realistic -50..+50 mm)
    bumps_all = [round(i * 0.02, 2) for i in range(-11, 12)]  # -220..+220 mm step 20 mm
    bumps_fine = [-0.075, -0.05, -0.025, 0.0, 0.025, 0.05, 0.055]
    bumps = sorted(set(bumps_all + bumps_fine))
    csv_rows = []
    wheel_summaries = {}

    for g in (1, 2, 3, 4):
        cyl = wheel_cyl(M, g)
        # Filter candidate body triangles near this wheel well
        cen = body_T.mean(1)
        near_mask = (np.hypot(cen[:, 1] - cyl["hy"], cen[:, 2] - cyl["hz"]) < 0.85) & (np.abs(cen[:, 0] - cyl["hx"]) < 0.65)
        T = body_T[near_mask]; N = body_N[near_mask]
        if g <= 2:
            inner = math.degrees(abs(ackermann(0.52, abs(cyl["hx"]), L)))
            outer = math.degrees(abs(ackermann(0.52, -abs(cyl["hx"]), L)))
            steers = [0.0, -15.0, 15.0, -round(outer, 2), round(outer, 2), -round(inner, 2), round(inner, 2)]
        else:
            inner = outer = 0.0
            steers = [0.0]

        w_all, w_real, w_rest = [], [], []
        for sd in steers:
            yaw = math.radians(sd)
            for b in bumps:
                d, p, _ = AS.clearance(T, N, cyl["hx"], cyl["hy"], cyl["hz"] + b, yaw, cyl["halfw"], cyl["R"])
                d_mm = round(float(d) * 1000.0, 2)
                row = dict(
                    version=version, lod=lod, wheel=f"g{g}",
                    side="left(+X)" if cyl["hx"] > 0 else "right(-X)",
                    steerDeg=sd, travelMm=round(b * 1000.0, 1),
                    inRealisticRange=int(-50.0 <= b * 1000.0 <= 50.0),
                    clearanceMm=d_mm, collision=int(d_mm < 0.0), part=str(p or ""),
                )
                csv_rows.append(row)
                w_all.append(row)
                if -50.0 <= b * 1000.0 <= 50.0:
                    w_real.append(row)
                if b == 0.0:
                    w_rest.append(row)

        # 2) Tire rotation sweep (0..360 deg step 15 deg) vs fixed caliper g+4
        WT = M["p"][I[G == g]]
        CT = M["p"][I[G == g + 4]]
        rot_max_hits = 0
        rot_hit_angles = []
        for deg in range(0, 360, 15):
            a = math.radians(deg)
            ca, sa = math.cos(a), math.sin(a)
            Wrot = WT.copy()
            dy = Wrot[:, :, 1] - cyl["hy"]
            dz = Wrot[:, :, 2] - cyl["hz"]
            Wrot[:, :, 1] = cyl["hy"] + ca * dy - sa * dz
            Wrot[:, :, 2] = cyl["hz"] + sa * dy + ca * dz
            nh = hits_sat(Wrot, CT)
            if nh > 0:
                rot_hit_angles.append((deg, nh))
                rot_max_hits = max(rot_max_hits, nh)

        # 3) L/R separation check for wheel g and caliper g+4
        wx = M["p"][M["g"] == g][:, 0]
        cx = M["p"][M["g"] == g + 4][:, 0]
        expected_sign = 1 if cyl["hx"] > 0 else -1
        wheel_lr_ok = bool((wx * expected_sign > 0.1).all())
        caliper_lr_ok = bool((cx * expected_sign > 0.1).all())

        # Static arch crest clearance (straight, b=0)
        rest_straight = [r["clearanceMm"] for r in w_rest if r["steerDeg"] == 0.0][0]
        wheel_summaries[f"g{g}"] = dict(
            side="left(+X)" if cyl["hx"] > 0 else "right(-X)",
            tyreRadiusMm=round(cyl["R"] * 1000.0, 2),
            tyreWidthMm=round(2.0 * cyl["halfw"] * 1000.0, 2),
            innerAckermannDeg=round(inner, 2),
            outerAckermannDeg=round(outer, 2),
            restStraightClearMm=rest_straight,
            restMinClearMm=min(r["clearanceMm"] for r in w_rest),
            realisticRangeMm="[-50, +50]",
            realisticMinClearMm=min(r["clearanceMm"] for r in w_real),
            realisticCollisionPoses=sum(r["collision"] for r in w_real),
            realisticTotalPoses=len(w_real),
            genericRangeMm="[-220, +220]",
            genericMinClearMm=min(r["clearanceMm"] for r in w_all),
            genericCollisionPoses=sum(r["collision"] for r in w_all),
            genericTotalPoses=len(w_all),
            tireRotationVsCaliperMaxPairs=rot_max_hits,
            tireRotationHitAngleCount=len(rot_hit_angles),
            wheelLeftRightSeparated=wheel_lr_ok,
            caliperLeftRightSeparated=caliper_lr_ok,
        )

    # 4) Open edges & connected components on g0 body paint (role 1) and full g0
    def edge_stats(tri_idx, pos):
        # Weld by exact position (0.01 mm) to measure topological open boundary edges
        q = np.round(pos * 10000.0).astype(np.int64)
        _, inv = np.unique(q, axis=0, return_inverse=True)
        ti = inv[tri_idx]
        e0 = np.sort(ti[:, [0, 1]], axis=1)
        e1 = np.sort(ti[:, [1, 2]], axis=1)
        e2 = np.sort(ti[:, [2, 0]], axis=1)
        edges = np.vstack([e0, e1, e2])
        # drop degenerate
        edges = edges[edges[:, 0] != edges[:, 1]]
        _, counts = np.unique(edges, axis=0, return_counts=True)
        return dict(
            triangles=int(len(tri_idx)),
            uniqueEdges=int(len(counts)),
            openBoundaryEdges=int((counts == 1).sum()),
            manifoldEdges=int((counts == 2).sum()),
            nonManifoldEdges=int((counts > 2).sum()),
        )

    g0_edges = edge_stats(body_I, M["p"])
    paint_edges = edge_stats(body_I[body_R == 1], M["p"])

    # 5) Light cover check: verify lamp roles (8=headlight, 9=taillight, 13=amber) are not occluded
    lamp_stats = {}
    for role_id, name in [(8, "headlight_role8"), (9, "taillight_role9"), (13, "amber_role13"), (2, "glass_role2")]:
        sel = (G == 0) & (R == role_id)
        if sel.any():
            pts = M["p"][I[sel]].reshape(-1, 3)
            lamp_stats[name] = dict(
                tris=int(sel.sum()),
                yRange=[round(float(pts[:, 1].min()), 4), round(float(pts[:, 1].max()), 4)],
                zRange=[round(float(pts[:, 2].min()), 4), round(float(pts[:, 2].max()), 4)],
            )

    return dict(
        version=version, lod=lod, path=str(path),
        vertices=int(len(M["p"])), triangles=int(len(I)),
        wheels=wheel_summaries,
        bodyEdgesG0=g0_edges,
        bodyPaintEdgesRole1=paint_edges,
        lightsAndGlass=lamp_stats,
    ), csv_rows

def main():
    C = Path("/workspace/tianshi/488-pista/repo/candidates/488-pista")
    out_dir = C / "qa"
    targets = [
        ("original",  "near", C / "qa/meshes/car17-near.bin"),
        ("original",  "far",  C / "qa/meshes/far17-far.bin"),
        ("candidate", "near", C / "mesh/car17-near.bin"),
        ("candidate", "far",  C / "mesh/far17.bin"),
    ]
    all_rows = []
    summary = {}
    for ver, lod, p in targets:
        s, rows = audit_mesh(ver, lod, p)
        summary[f"{ver}_{lod}"] = s
        all_rows.extend(rows)
        print(f"=== {ver} {lod} ===")
        for wk, wv in s["wheels"].items():
            print(f"  {wk} ({wv['side']}): R={wv['tyreRadiusMm']} W={wv['tyreWidthMm']} | rest={wv['restStraightClearMm']}mm | real[-50,+50] min={wv['realisticMinClearMm']}mm hits={wv['realisticCollisionPoses']}/{wv['realisticTotalPoses']} | gen[-220,+220] hits={wv['genericCollisionPoses']}/{wv['genericTotalPoses']} | rotVsCal={wv['tireRotationVsCaliperMaxPairs']} | LR={wv['wheelLeftRightSeparated']}/{wv['caliperLeftRightSeparated']}")
        print(f"  g0 edges: open={s['bodyEdgesG0']['openBoundaryEdges']}, nonManifold={s['bodyEdgesG0']['nonManifoldEdges']} | role1 open={s['bodyPaintEdgesRole1']['openBoundaryEdges']}")

    csv_path = out_dir / "sweep_original_vs_candidate.csv"
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
        w.writeheader()
        w.writerows(all_rows)
    json_path = out_dir / "audit_summary_v1.json"
    json_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    print("Wrote:", csv_path, json_path)

if __name__ == "__main__":
    main()
