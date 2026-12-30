#!/usr/bin/env python3
"""BRUTE GTX v6 full verification against live origin/main (v1) baseline:
- 3-column comparison: main_v1_baseline (47,985/57,008 near; 9,893/17,104 far) / v5 (85c4742) / v6 (current).
- Primary criterion: contact counts (triangle pairs), per-pose comparison (every pose v6 <= baseline), and min clearance (mm).
- Auxiliary physical metric: max_pen_mm & pen_vol_cm3 (analytical tire solid, 12mm voxels).
- Arch contour profile & overlays (near & far vs main_v1_baseline near & far).
"""
import csv, json, math, subprocess, tempfile, hashlib
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
import qa
import self_check_v3 as sc

ROOT = qa.ROOT
GIT = ROOT.parent.parent
MAIN_DIR = ROOT / "extracted_main_v1"
V5_COMMIT = "85c4742"

def steering(command, hub):
    if command == 0:
        return 0.0
    sign = 1.0 if command > 0 else -1.0
    t = math.tan(command)
    rack = math.atan(t / (1.0 + sign * abs(hub[0]) * t / sc.WHEELBASE))
    return qa.ack(rack, hub[0], sc.WHEELBASE)

def run_sweep_per_pose(path):
    M, G = sc.load_tris_by_group(path)
    unknown = sorted(set(int(x) for x in np.unique(M["g"])) - set(range(9)))
    if unknown:
        raise RuntimeError(f"Unknown groups: {unknown}")
    body = sc.Tree(G[0])
    fg = M["g"][M["I"][:, 0]]
    spins = [math.radians(a) for a in range(0, 360, 45)]
    poses = {}
    for gid, (wn, hub, front, cg) in sc.HUBS.items():
        W = G[gid]; C = G[cg]
        roles = M["m"][M["I"][fg == gid, 0]]
        tire = W[roles == 10]; rim = W[roles != 10]
        cal = sc.Tree(C)
        for rng in ("static", "real80", "univ220"):
            if rng == "static":
                bumps = [0]; cmds = [0.0]; sps = [0.0]
            else:
                amp = 80 if rng == "real80" else 220
                bumps = [-amp, -amp // 2, 0, amp // 2, amp]
                cmds = [-.52, -.26, 0.0, .26, .52] if front else [0.0]
                sps = spins
            for b in bumps:
                for cmd in cmds:
                    yaw = steering(cmd, hub) if front else 0.0
                    for sp in sps:
                        kw = dict(yaw=yaw, bump=b / 1000.0, spin=sp)
                        ht, dt = body.query(qa.transform(tire, hub, **kw), dist=True)
                        hr, dr = body.query(qa.transform(rim, hub, **kw), dist=True)
                        hc, dc = cal.query(qa.transform(W, hub, spin=sp), dist=True)
                        poses[(wn, rng, b, cmd, int(round(math.degrees(sp))))] = dict(
                            tire_body=int(ht), tire_body_mm=round(float(dt) * 1000, 2),
                            other_rotating_body=int(hr), other_rotating_body_mm=round(float(dr) * 1000, 2),
                            wheel_caliper=int(hc), wheel_caliper_mm=round(float(dc) * 1000, 2),
                        )
        del cal
    return poses, M, G

# Auxiliary physical penetration metric
def build_tire_voxels(R=0.37525, half_w=0.153, step=0.012):
    xs = np.arange(-half_w + step/2, half_w, step)
    ys = np.arange(-R + step/2, R, step)
    zs = np.arange(-R + step/2, R, step)
    XX, YY, ZZ = np.meshgrid(xs, ys, zs, indexing="ij")
    mask = (YY**2 + ZZ**2) <= R**2
    return np.stack([XX[mask], YY[mask], ZZ[mask]], axis=-1), (step * 100.0) ** 3

TIRE_VOX, VOX_CM3 = build_tire_voxels()

def compute_physical_penetration(body_tris, hub, front, rng):
    if rng == "static":
        return 0.0, 0.0
    amp = 0.080 if rng == "real80" else 0.220
    hx, hy, hz = hub
    sx = 1.0 if hx > 0 else -1.0
    tri_min = body_tris.min(axis=1); tri_max = body_tris.max(axis=1)
    keep = (tri_max[:, 0] * sx > 0.50) & (tri_min[:, 1] < hy + 0.65) & (tri_max[:, 1] > hy - 0.65) & (tri_max[:, 2] > 0.38) & (tri_min[:, 2] < 1.05)
    bt = body_tris[keep]
    if len(bt) == 0:
        return 0.0, 0.0
    A, B, C = bt[:, 0, :], bt[:, 1, :], bt[:, 2, :]
    v0 = C[:, :2] - A[:, :2]; v1 = B[:, :2] - A[:, :2]
    dot00 = (v0 * v0).sum(axis=1); dot01 = (v0 * v1).sum(axis=1); dot11 = (v1 * v1).sum(axis=1)
    denom = dot00 * dot11 - dot01 * dot01
    valid = np.abs(denom) > 1e-10
    A, B, C, v0, v1 = A[valid], B[valid], C[valid], v0[valid], v1[valid]
    dot00, dot01, dot11, denom = dot00[valid], dot01[valid], dot11[valid], denom[valid]
    inv_denom = 1.0 / denom
    tx0 = np.minimum(np.minimum(A[:, 0], B[:, 0]), C[:, 0]); tx1 = np.maximum(np.maximum(A[:, 0], B[:, 0]), C[:, 0])
    ty0 = np.minimum(np.minimum(A[:, 1], B[:, 1]), C[:, 1]); ty1 = np.maximum(np.maximum(A[:, 1], B[:, 1]), C[:, 1])
    gx = np.arange(min(hx - 0.38, hx + 0.38), max(hx - 0.38, hx + 0.38) + 0.001, 0.012)
    gy = np.arange(hy - 0.50, hy + 0.50 + 0.001, 0.012)
    GX, GY = np.meshgrid(gx, gy, indexing="ij")
    px, py = GX.ravel(), GY.ravel()
    z_min_map = np.full(px.shape, 99.0, dtype=np.float64)
    for i in range(len(A)):
        m = (px >= tx0[i]) & (px <= tx1[i]) & (py >= ty0[i]) & (py <= ty1[i])
        if not np.any(m): continue
        idx = np.nonzero(m)[0]
        v2x = px[idx] - A[i, 0]; v2y = py[idx] - A[i, 1]
        dot02 = v0[i, 0] * v2x + v0[i, 1] * v2y; dot12 = v1[i, 0] * v2x + v1[i, 1] * v2y
        u = (dot11[i] * dot02 - dot01[i] * dot12) * inv_denom[i]
        v = (dot00[i] * dot12 - dot01[i] * dot02) * inv_denom[i]
        inside = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1.0 + 1e-6)
        if not np.any(inside): continue
        j = idx[inside]
        zb = A[i, 2] + u[inside] * (C[i, 2] - A[i, 2]) + v[inside] * (B[i, 2] - A[i, 2])
        good = zb >= 0.38
        if np.any(good):
            z_min_map[j[good]] = np.minimum(z_min_map[j[good]], zb[good])
    z_grid = z_min_map.reshape(GX.shape)
    x0, y0 = gx[0], gy[0]; nx, ny = len(gx), len(gy)
    worst_d, worst_v = 0.0, 0.0
    for cmd in ([-0.52, 0.0, 0.52] if front else [0.0]):
        yaw = steering(cmd, hub) if front else 0.0
        cy, sy_ = math.cos(yaw), math.sin(yaw)
        wx = TIRE_VOX[:, 0] * cy - TIRE_VOX[:, 1] * sy_ + hx
        wy = TIRE_VOX[:, 0] * sy_ + TIRE_VOX[:, 1] * cy + hy
        wz = TIRE_VOX[:, 2] + hz + amp
        ix = np.rint((wx - x0) / 0.012).astype(np.int32)
        iy = np.rint((wy - y0) / 0.012).astype(np.int32)
        ok = (ix >= 0) & (ix < nx) & (iy >= 0) & (iy < ny)
        zb = np.full(len(wz), 99.0); zb[ok] = z_grid[ix[ok], iy[ok]]
        pen = wz - zb; hit = pen > 0.0
        if np.any(hit):
            worst_d = max(worst_d, float(pen[hit].max()) * 1000.0)
            worst_v = max(worst_v, float(np.count_nonzero(hit)) * VOX_CM3)
    return round(worst_d, 2), round(worst_v, 1)

def extract_arch_profile(body_tris, hub, angles_deg=np.linspace(0, 180, 37)):
    hx, hy, hz = hub
    sx = 1.0 if hx > 0 else -1.0
    xs = np.linspace(1.12, 1.28, 33) * sx
    O, D = [], []
    for a in angles_deg:
        rad = math.radians(a)
        dy, dz = math.cos(rad), math.sin(rad)
        for x in xs:
            O.append([x, hy, hz]); D.append([0.0, dy, dz])
    dist, hit = qa.rays(body_tris, np.asarray(O, dtype=np.float64), np.asarray(D, dtype=np.float64))
    dist = dist.reshape(len(angles_deg), len(xs)); hit = hit.reshape(len(angles_deg), len(xs))
    dist = np.where((hit >= 0) & (dist > 0.25) & (dist < 0.70), dist, np.nan)
    prof = np.nanmin(dist, axis=1)
    i90 = int(np.argmin(np.abs(angles_deg - 90.0)))
    top_z = float(hz + prof[i90]) if not math.isnan(prof[i90]) else float("nan")
    return prof, top_z

def main():
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        pose_data = {}; hashes = {}; body_tris_map = {}; tri_counts = {}
        for lod in ("near", "far"):
            p_v5 = td / f"v5_{lod}.bin"
            p_v5.write_bytes(subprocess.check_output(["git", "-C", str(GIT), "show", f"{V5_COMMIT}:candidates/brute-gtx/mesh/{lod}.bin"]))
            paths = {"main_v1": MAIN_DIR / f"{lod}.bin", "v5": p_v5, "v6": ROOT / f"mesh/{lod}.bin"}
            for ver, p in paths.items():
                print(f"Sweeping {ver:8s} {lod}...", flush=True)
                hashes[f"{ver}_{lod}"] = hashlib.sha256(p.read_bytes()).hexdigest()
                poses, M, G = run_sweep_per_pose(p)
                pose_data[(ver, lod)] = poses
                body_tris_map[(ver, lod)] = G[0]
                tri_counts[f"{ver}_{lod}"] = dict(verts=int(len(M["g"])), tris=int(len(M["I"])), body_tris=int(len(G[0])))

        # Auxiliary penetration metric
        pen_map = {}
        for lod in ("near", "far"):
            for ver in ("main_v1", "v5", "v6"):
                bt = body_tris_map[(ver, lod)]
                for gid, (wn, hub, front, _) in sc.HUBS.items():
                    for rng in ("static", "real80", "univ220"):
                        pen_map[(ver, lod, wn, rng)] = compute_physical_penetration(bt, hub, front, rng)

        # Summary rows (cell-level + per-pose pass/fail count!) + detailed per-pose over-baseline CSV
        rows = []
        over_pose_rows = []
        for lod in ("near", "far"):
            pb = pose_data[("main_v1", lod)]
            p5 = pose_data[("v5", lod)]
            p6 = pose_data[("v6", lod)]
            for gid, (wn, _, __, ___) in sc.HUBS.items():
                for rng in ("static", "real80", "univ220"):
                    keys = sorted(k for k in pb if k[0] == wn and k[1] == rng)
                    for metric in ("tire_body", "wheel_caliper", "other_rotating_body"):
                        over_keys = [k for k in keys if p6[k][metric] > pb[k][metric]]
                        for k in over_keys:
                            over_pose_rows.append(dict(
                                lod=lod, wheel=wn, range=rng, metric=metric,
                                bump_mm=k[2], steer_cmd_rad=k[3], spin_deg=k[4],
                                main_v1_hits=pb[k][metric], v5_hits=p5[k][metric], v6_hits=p6[k][metric],
                                delta_v6_minus_base=p6[k][metric] - pb[k][metric]
                            ))
                        row = dict(
                            lod=lod, wheel=wn, range=rng, metric=metric,
                            poses=len(keys),
                            poses_v6_gt_base=len(over_keys),
                            per_pose_all_le_base=(len(over_keys) == 0),
                            main_v1_max_hits=max(pb[k][metric] for k in keys),
                            main_v1_min_mm=min(pb[k][metric + "_mm"] for k in keys),
                            v5_max_hits=max(p5[k][metric] for k in keys),
                            v5_min_mm=min(p5[k][metric + "_mm"] for k in keys),
                            v6_max_hits=max(p6[k][metric] for k in keys),
                            v6_min_mm=min(p6[k][metric + "_mm"] for k in keys),
                            v6_max_le_base=(max(p6[k][metric] for k in keys) <= max(pb[k][metric] for k in keys)),
                        )
                        if metric == "tire_body":
                            for ver in ("main_v1", "v5", "v6"):
                                dmm, vcm3 = pen_map[(ver, lod, wn, rng)]
                                row[ver + "_max_pen_mm"] = dmm
                                row[ver + "_pen_vol_cm3"] = vcm3
                        else:
                            for ver in ("main_v1", "v5", "v6"):
                                row[ver + "_max_pen_mm"] = ""
                                row[ver + "_pen_vol_cm3"] = ""
                        rows.append(row)

        with (ROOT / "data/v6_sweep_comparison.csv").open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
        if over_pose_rows:
            with (ROOT / "data/v6_per_pose_over_baseline.csv").open("w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(over_pose_rows[0])); w.writeheader(); w.writerows(over_pose_rows)

        # Arch overlays & CSV
        angles = np.linspace(0, 180, 37)
        arch_rows = []
        bn_prof = {wn: extract_arch_profile(body_tris_map[("main_v1", "near")], hub, angles) for _, (wn, hub, _, __) in sc.HUBS.items()}
        for lod in ("near", "far"):
            W, H = 1400, 960
            img = Image.new("RGB", (W, H), (255, 255, 255))
            dr = ImageDraw.Draw(img)
            dr.text((24, 14), f"BRUTE GTX v6 Arch Contour Overlay ({lod.upper()} LOD) — main_v1 / v5 / v6", fill=(20, 20, 20))
            cols = {"main_v1": (30, 30, 30), "v5": (255, 127, 14), "v6": (44, 160, 44), "main_v1_near": (214, 39, 40)}
            for idx, (gid, (wn, hub, _, __)) in enumerate(sc.HUBS.items()):
                col_i, row_i = idx % 2, idx // 2
                x0, y0, pw, ph = 70 + col_i * 680, 60 + row_i * 440, 590, 360
                dr.rectangle([x0, y0, x0 + pw, y0 + ph], outline=(160, 160, 160), width=1)
                r_min, r_max = 370.0, 470.0
                for rv in range(380, 470, 20):
                    gy = y0 + ph - int((rv - r_min) / (r_max - r_min) * ph)
                    dr.line([(x0, gy), (x0 + pw, gy)], fill=(230, 230, 230), width=1)
                    dr.text((x0 - 46, gy - 6), f"{rv}", fill=(100, 100, 100))
                bn_p, bn_z = bn_prof[wn]
                bl_p, bl_z = extract_arch_profile(body_tris_map[("main_v1", lod)], hub, angles)
                dr.text((x0 + 8, y0 - 18), f"{wn} ({'Front' if idx < 2 else 'Rear'})", fill=(20, 20, 20))
                leg_y = y0 + 8
                for ver in ("main_v1", "v5", "v6"):
                    p, tz = extract_arch_profile(body_tris_map[(ver, lod)], hub, angles)
                    d_bn = (tz - bn_z) * 1000.0; d_bl = (tz - bl_z) * 1000.0
                    arch_rows.append(dict(
                        lod=lod, wheel=wn, model=f"{ver}_{lod}",
                        top_z_mm=round(tz * 1000.0, 2),
                        delta_vs_main_near_mm=round(d_bn, 2),
                        delta_vs_main_same_lod_mm=round(d_bl, 2),
                    ))
                    pts = [(x0 + int(a / 180.0 * pw), y0 + ph - int((max(r_min, min(r_max, rv)) - r_min) / (r_max - r_min) * ph))
                           for a, rv in zip(angles, p * 1000.0) if not math.isnan(rv)]
                    if len(pts) >= 2:
                        dr.line(pts, fill=cols[ver], width=3 if ver in ("main_v1", "v6") else 2)
                    dr.line([(x0 + pw - 220, leg_y + 6), (x0 + pw - 195, leg_y + 6)], fill=cols[ver], width=3)
                    dr.text((x0 + pw - 190, leg_y), f"{ver}: {tz*1000:.2f}mm (vs mn {d_bn:+.2f})", fill=cols[ver])
                    leg_y += 16
            img.save(ROOT / f"renders/v6_arch_overlay_{lod}.png")

        with (ROOT / "data/v6_arch_summary.csv").open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(arch_rows[0])); w.writeheader(); w.writerows(arch_rows)

        summary = dict(
            main_commit="3d798b886dd037ef7f928f187d3d46895de29063",
            hashes=hashes, tri_counts=tri_counts, arch_summary=arch_rows,
            rows=rows, total_over_pose_records=len(over_pose_rows)
        )
        (ROOT / "data/v6_sweep_comparison.json").write_text(json.dumps(summary, indent=2) + "\n")

        print("=== V6 ARCH TOP Z (vs main_v1_near & main_v1_same_lod) ===")
        for a in arch_rows:
            if a["model"].startswith("v6_"):
                print(f"  {a['model']:8s} {a['wheel']}: top={a['top_z_mm']:.2f}mm, vs_main_near={a['delta_vs_main_near_mm']:+.2f}mm, vs_main_same={a['delta_vs_main_same_lod_mm']:+.2f}mm")
        print("\n=== V6 PER-POSE SUMMARY (cells with >0 poses over main_v1_baseline) ===")
        for r in rows:
            if r["poses_v6_gt_base"] > 0:
                print(f"  {r['lod']:4s} {r['wheel']} {r['range']:7s} {r['metric']:20s}: over {r['poses_v6_gt_base']:3d}/{r['poses']:3d} poses | max {r['main_v1_max_hits']:4d} -> {r['v6_max_hits']:4d}")

if __name__ == "__main__":
    main()
