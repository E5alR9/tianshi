#!/usr/bin/env python3
"""BRUTE GTX v5 full verification:
1. 4-column Ackermann collision sweep: baseline / v3 / v4.1 / v5
   (near & far x RF/LF/RR/LR x static/real80/univ220 x tire_body / wheel_caliper / other_rotating_body).
2. Mesh-density-independent 2nd physical metric:
   - max_pen_mm: maximum vertical penetration depth (mm) of analytical tire solid above wheelhouse/fender mesh
   - pen_vol_cm3: 3D voxelized penetration volume (cm^3) of analytical tire solid penetrating above wheelhouse/fender mesh
3. Exterior arch contour profile & overlays:
   - near vs baseline near (must be <= 1 mm)
   - far vs baseline near (must be <= 1 mm) AND vs baseline far (documenting baseline far's -11.05 mm rear drop)
4. Saves CSV/JSON + PNG overlays under candidates/brute-gtx/{data,renders}/.
"""
import csv, json, math, subprocess, tempfile, hashlib
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
import qa
import self_check_v3 as sc

ROOT = qa.ROOT
GIT = ROOT.parent.parent
COMMITS = {"v3": "c33602f", "v4.1": "8e80f7b"}

def query(tree, A):
    return tree.query(A, dist=True)

def steering(command, hub):
    if command == 0:
        return 0.0
    sign = 1.0 if command > 0 else -1.0
    t = math.tan(command)
    rack = math.atan(t / (1.0 + sign * abs(hub[0]) * t / sc.WHEELBASE))
    return qa.ack(rack, hub[0], sc.WHEELBASE)

def run_sweep(path):
    M, G = sc.load_tris_by_group(path)
    unknown = sorted(set(int(x) for x in np.unique(M["g"])) - set(range(9)))
    if unknown:
        raise RuntimeError(f"Unknown groups: {unknown}")
    body = sc.Tree(G[0])
    fg = M["g"][M["I"][:, 0]]
    out = []
    spins = [math.radians(a) for a in range(0, 360, 45)]
    for gid, (wn, hub, front, cg) in sc.HUBS.items():
        W = G[gid]; C = G[cg]
        roles = M["m"][M["I"][fg == gid, 0]]
        tire = W[roles == 10]; rim = W[roles != 10]
        cal = sc.Tree(C)
        trees = {"tire_body": body, "wheel_caliper": cal, "other_rotating_body": body}
        for rng in ("static", "real80", "univ220"):
            if rng == "static":
                bumps = [0]; commands = [0.0]; spins_here = [0.0]
            else:
                amp = 80 if rng == "real80" else 220
                bumps = [-amp, -amp / 2, 0, amp / 2, amp]
                commands = [-.52, -.26, 0.0, .26, .52] if front else [0.0]
                spins_here = spins
            acc = {k: [0, 999.0] for k in list(trees) + ["whole_wheel_body"]}
            def add(k, tree, A):
                h, d = query(tree, A)
                acc[k][0] = max(acc[k][0], int(h))
                acc[k][1] = min(acc[k][1], float(d) * 1000)
            for sp in spins_here:
                add("wheel_caliper", cal, qa.transform(W, hub, spin=sp))
            for b in bumps:
                for cmd in commands:
                    yaw = steering(cmd, hub) if front else 0.0
                    for sp in spins_here:
                        kw = dict(yaw=yaw, bump=b / 1000, spin=sp)
                        add("tire_body", body, qa.transform(tire, hub, **kw))
                        add("other_rotating_body", body, qa.transform(rim, hub, **kw))
                        add("whole_wheel_body", body, qa.transform(W, hub, **kw))
            out.append(dict(
                lod="", wheel=wn, range=rng,
                **{k: acc[k][0] for k in acc},
                **{k + "_mm": round(acc[k][1], 2) for k in acc},
                poses=len(bumps) * len(commands) * len(spins_here)
            ))
        del cal
    return out, M, G

# --- Mesh-density-independent 2nd physical metric: analytical tire solid voxel penetration ---
def build_tire_voxels(R=0.37525, half_w=0.153, step=0.012):
    xs = np.arange(-half_w + step/2, half_w, step)
    ys = np.arange(-R + step/2, R, step)
    zs = np.arange(-R + step/2, R, step)
    XX, YY, ZZ = np.meshgrid(xs, ys, zs, indexing="ij")
    mask = (YY**2 + ZZ**2) <= R**2
    pts = np.stack([XX[mask], YY[mask], ZZ[mask]], axis=-1)  # local coords centered at (0,0,0)
    vol_cm3_per_vox = (step * 100.0) ** 3
    return pts, vol_cm3_per_vox

TIRE_VOX, VOX_CM3 = build_tire_voxels()

def compute_physical_penetration(body_tris, hub, front, rng):
    """For the given range, compute worst-pose max vertical penetration (mm) and penetrated volume (cm^3)
    of the fixed analytical tire solid above the body wheelhouse/fender mesh (z_body >= 0.38)."""
    if rng == "static":
        return 0.0, 0.0
    amp = 0.080 if rng == "real80" else 0.220
    # Filter body tris to wheelhouse bounding box
    hx, hy, hz = hub
    sx = 1.0 if hx > 0 else -1.0
    tri_min = body_tris.min(axis=1)
    tri_max = body_tris.max(axis=1)
    keep = (
        (tri_max[:, 0] * sx > 0.50) &
        (tri_min[:, 1] < hy + 0.65) & (tri_max[:, 1] > hy - 0.65) &
        (tri_max[:, 2] > 0.38) & (tri_min[:, 2] < 1.05)
    )
    bt = body_tris[keep]
    if len(bt) == 0:
        return 0.0, 0.0

    # Precompute 2D XY triangle data for fast vectorized point-in-triangle + Z interpolation
    A = bt[:, 0, :]; B = bt[:, 1, :]; C = bt[:, 2, :]
    v0 = C[:, :2] - A[:, :2]
    v1 = B[:, :2] - A[:, :2]
    dot00 = (v0 * v0).sum(axis=1)
    dot01 = (v0 * v1).sum(axis=1)
    dot11 = (v1 * v1).sum(axis=1)
    denom = dot00 * dot11 - dot01 * dot01
    valid = np.abs(denom) > 1e-10
    A, B, C = A[valid], B[valid], C[valid]
    v0, v1 = v0[valid], v1[valid]
    dot00, dot01, dot11, denom = dot00[valid], dot01[valid], dot11[valid], denom[valid]
    inv_denom = 1.0 / denom
    tx0 = np.minimum(np.minimum(A[:, 0], B[:, 0]), C[:, 0])
    tx1 = np.maximum(np.maximum(A[:, 0], B[:, 0]), C[:, 0])
    ty0 = np.minimum(np.minimum(A[:, 1], B[:, 1]), C[:, 1])
    ty1 = np.maximum(np.maximum(A[:, 1], B[:, 1]), C[:, 1])

    # Build a 2D XY ceiling-height map (lowest body Z >= 0.38 at each XY column) on a 12 mm grid
    gx = np.arange(min(hx - 0.38, hx + 0.38), max(hx - 0.38, hx + 0.38) + 0.001, 0.012)
    gy = np.arange(hy - 0.50, hy + 0.50 + 0.001, 0.012)
    GX, GY = np.meshgrid(gx, gy, indexing="ij")
    px = GX.ravel(); py = GY.ravel()
    z_min_map = np.full(px.shape, 99.0, dtype=np.float64)

    for i in range(len(A)):
        m = (px >= tx0[i]) & (px <= tx1[i]) & (py >= ty0[i]) & (py <= ty1[i])
        if not np.any(m):
            continue
        idx = np.nonzero(m)[0]
        v2x = px[idx] - A[i, 0]
        v2y = py[idx] - A[i, 1]
        dot02 = v0[i, 0] * v2x + v0[i, 1] * v2y
        dot12 = v1[i, 0] * v2x + v1[i, 1] * v2y
        u = (dot11[i] * dot02 - dot01[i] * dot12) * inv_denom[i]
        v = (dot00[i] * dot12 - dot01[i] * dot02) * inv_denom[i]
        inside = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1.0 + 1e-6)
        if not np.any(inside):
            continue
        j = idx[inside]
        zb = A[i, 2] + u[inside] * (C[i, 2] - A[i, 2]) + v[inside] * (B[i, 2] - A[i, 2])
        good = zb >= 0.38
        if np.any(good):
            jg = j[good]
            z_min_map[jg] = np.minimum(z_min_map[jg], zb[good])

    z_grid = z_min_map.reshape(GX.shape)
    x0, y0 = gx[0], gy[0]
    nx, ny = len(gx), len(gy)

    commands = [-0.52, 0.0, 0.52] if front else [0.0]
    worst_depth = 0.0
    worst_vol = 0.0
    for cmd in commands:
        yaw = steering(cmd, hub) if front else 0.0
        cy, sy_ = math.cos(yaw), math.sin(yaw)
        # Rotate TIRE_VOX around Z by yaw, translate to (hx, hy, hz + amp)
        wx = TIRE_VOX[:, 0] * cy - TIRE_VOX[:, 1] * sy_ + hx
        wy = TIRE_VOX[:, 0] * sy_ + TIRE_VOX[:, 1] * cy + hy
        wz = TIRE_VOX[:, 2] + hz + amp
        ix = np.rint((wx - x0) / 0.012).astype(np.int32)
        iy = np.rint((wy - y0) / 0.012).astype(np.int32)
        ok = (ix >= 0) & (ix < nx) & (iy >= 0) & (iy < ny)
        zb = np.full(len(wz), 99.0)
        zb[ok] = z_grid[ix[ok], iy[ok]]
        pen = wz - zb
        hit = pen > 0.0
        if np.any(hit):
            worst_depth = max(worst_depth, float(pen[hit].max()) * 1000.0)
            worst_vol = max(worst_vol, float(np.count_nonzero(hit)) * VOX_CM3)
    return round(worst_depth, 2), round(worst_vol, 1)

# --- Arch contour extraction (exact outer silhouette profile around each wheel hub) ---
def extract_arch_profile(body_tris, hub, angles_deg=np.linspace(0, 180, 37)):
    """Exact radial ray-cast from wheel center across outer arch band (matching v4.1 arch_profile method)."""
    hx, hy, hz = hub
    sx = 1.0 if hx > 0 else -1.0
    # Cast rays across outer visible arch lip band (|x| from 1.12 to 1.28 in 5mm steps) and take min hit radius
    xs = np.linspace(1.12, 1.28, 33) * sx
    O = []
    D = []
    for a in angles_deg:
        rad = math.radians(a)
        dy, dz = math.cos(rad), math.sin(rad)
        for x in xs:
            O.append([x, hy, hz])
            D.append([0.0, dy, dz])
    dist, hit = qa.rays(body_tris, np.asarray(O, dtype=np.float64), np.asarray(D, dtype=np.float64))
    dist = dist.reshape(len(angles_deg), len(xs))
    hit = hit.reshape(len(angles_deg), len(xs))
    dist = np.where((hit >= 0) & (dist > 0.25) & (dist < 0.70), dist, np.nan)
    prof = np.nanmin(dist, axis=1)
    # 90-deg index is exact arch top
    i90 = int(np.argmin(np.abs(angles_deg - 90.0)))
    top_z = float(hz + prof[i90]) if not math.isnan(prof[i90]) else float("nan")
    return prof, top_z

def main():
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        data = {}; hashes = {}; body_tris_map = {}; tri_counts = {}
        for lod in ("near", "far"):
            paths = {"baseline": ROOT / f"extracted/{lod}.bin"}
            for ver, commit in COMMITS.items():
                p = td / f"{ver}_{lod}.bin"
                p.write_bytes(subprocess.check_output(["git", "-C", str(GIT), "show", f"{commit}:candidates/brute-gtx/mesh/{lod}.bin"]))
                paths[ver] = p
            paths["v5"] = ROOT / f"mesh/{lod}.bin"
            for ver, p in paths.items():
                print(f"Sweeping {ver:8s} {lod}...", flush=True)
                hashes[f"{ver}_{lod}"] = hashlib.sha256(p.read_bytes()).hexdigest()
                res, M, G = run_sweep(p)
                body_tris_map[(ver, lod)] = G[0]
                tri_counts[f"{ver}_{lod}"] = dict(verts=int(len(M["g"])), tris=int(len(M["I"])), body_tris=int(len(G[0])))
                for r in res:
                    r["lod"] = lod
                    data[(ver, lod, r["wheel"], r["range"])] = r

        pen_map = {}
        for lod in ("near", "far"):
            for ver in ("baseline", "v3", "v4.1", "v5"):
                bt = body_tris_map[(ver, lod)]
                for gid, (wn, hub, front, _) in sc.HUBS.items():
                    for rng in ("static", "real80", "univ220"):
                        pen_map[(ver, lod, wn, rng)] = compute_physical_penetration(bt, hub, front, rng)

        rows = []
        for lod in ("near", "far"):
            for gid, (wn, _, __, ___) in sc.HUBS.items():
                for rng in ("static", "real80", "univ220"):
                    for metric in ("tire_body", "wheel_caliper", "other_rotating_body", "whole_wheel_body"):
                        row = dict(lod=lod, wheel=wn, range=rng, metric=metric)
                        for ver in ("baseline", "v3", "v4.1", "v5"):
                            r = data[(ver, lod, wn, rng)]
                            row[ver + "_hits"] = r[metric]
                            row[ver + "_min_mm"] = r[metric + "_mm"]
                        row["v5_le_baseline"] = row["v5_hits"] <= row["baseline_hits"]
                        if metric == "tire_body":
                            for ver in ("baseline", "v4.1", "v5"):
                                dmm, vcm3 = pen_map[(ver, lod, wn, rng)]
                                row[ver + "_max_pen_mm"] = dmm
                                row[ver + "_pen_vol_cm3"] = vcm3
                        else:
                            for ver in ("baseline", "v4.1", "v5"):
                                row[ver + "_max_pen_mm"] = ""
                                row[ver + "_pen_vol_cm3"] = ""
                        row["poses"] = data[("baseline", lod, wn, rng)]["poses"]
                        rows.append(row)

        with (ROOT / "data/v5_sweep_comparison.csv").open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

        angles = np.linspace(0, 180, 37)
        arch_rows = []
        base_near_prof = {}
        for gid, (wn, hub, _, __) in sc.HUBS.items():
            base_near_prof[wn] = extract_arch_profile(body_tris_map[("baseline", "near")], hub, angles)

        def draw_arch_overlay(lod):
            W, H = 1400, 960
            img = Image.new("RGB", (W, H), (255, 255, 255))
            dr = ImageDraw.Draw(img)
            dr.text((24, 14), f"BRUTE GTX v5 Arch Contour Overlay ({lod.upper()} LOD) — baseline / v3 / v4.1 / v5", fill=(20, 20, 20))
            colors = {
                "baseline": (30, 30, 30),
                "v3": (31, 119, 180),
                "v4.1": (255, 127, 14),
                "v5": (44, 160, 44),
                "baseline_near": (214, 39, 40),
            }
            for idx, (gid, (wn, hub, _, __)) in enumerate(sc.HUBS.items()):
                col_i = idx % 2; row_i = idx // 2
                x0 = 70 + col_i * 680; y0 = 60 + row_i * 440
                pw, ph = 590, 360
                dr.rectangle([x0, y0, x0 + pw, y0 + ph], outline=(160, 160, 160), width=1)
                # grid
                r_min, r_max = 370.0, 470.0
                for rv in range(380, 470, 20):
                    gy = y0 + ph - int((rv - r_min) / (r_max - r_min) * ph)
                    dr.line([(x0, gy), (x0 + pw, gy)], fill=(230, 230, 230), width=1)
                    dr.text((x0 - 46, gy - 6), f"{rv}", fill=(100, 100, 100))
                for av in range(30, 165, 30):
                    gx = x0 + int((av - 15.0) / 150.0 * pw)
                    dr.line([(gx, y0), (gx, y0 + ph)], fill=(230, 230, 230), width=1)
                    dr.text((gx - 10, y0 + ph + 4), f"{av}d", fill=(100, 100, 100))
                bn_p, bn_z = base_near_prof[wn]
                bf_p, bf_z = extract_arch_profile(body_tris_map[("baseline", lod)], hub, angles)
                dr.text((x0 + 8, y0 - 18), f"{wn} ({'Front' if idx < 2 else 'Rear'})", fill=(20, 20, 20))
                leg_y = y0 + 8
                series = [("baseline", body_tris_map[("baseline", lod)]), ("v3", body_tris_map[("v3", lod)]),
                          ("v4.1", body_tris_map[("v4.1", lod)]), ("v5", body_tris_map[("v5", lod)])]
                for ver, bt in series:
                    p, tz = extract_arch_profile(bt, hub, angles)
                    d_bn = (tz - bn_z) * 1000.0
                    d_bl = (tz - bf_z) * 1000.0
                    diff_rad_bn = np.abs(p - bn_p) * 1000.0
                    arch_rows.append(dict(
                        lod=lod, wheel=wn, model=f"{ver}_{lod}",
                        top_z_mm=round(tz * 1000.0, 2),
                        delta_vs_base_near_mm=round(d_bn, 2),
                        delta_vs_base_same_lod_mm=round(d_bl, 2),
                        max_abs_radial_vs_base_near_mm=round(float(np.nanmax(diff_rad_bn)), 2),
                        mean_abs_radial_vs_base_near_mm=round(float(np.nanmean(diff_rad_bn)), 2),
                    ))
                    pts = []
                    for a, rv in zip(angles, p * 1000.0):
                        if math.isnan(rv):
                            continue
                        px = x0 + int((a - 15.0) / 150.0 * pw)
                        py = y0 + ph - int((max(r_min, min(r_max, rv)) - r_min) / (r_max - r_min) * ph)
                        pts.append((px, py))
                    if len(pts) >= 2:
                        dr.line(pts, fill=colors[ver], width=3 if ver in ("baseline", "v5") else 2)
                    dr.line([(x0 + pw - 210, leg_y + 6), (x0 + pw - 185, leg_y + 6)], fill=colors[ver], width=3)
                    dr.text((x0 + pw - 180, leg_y), f"{ver}: top={tz*1000:.2f}mm (vs bn {d_bn:+.2f})", fill=colors[ver])
                    leg_y += 16
                if lod == "far":
                    pts = []
                    for a, rv in zip(angles, bn_p * 1000.0):
                        if math.isnan(rv):
                            continue
                        px = x0 + int((a - 15.0) / 150.0 * pw)
                        py = y0 + ph - int((max(r_min, min(r_max, rv)) - r_min) / (r_max - r_min) * ph)
                        pts.append((px, py))
                    if len(pts) >= 2:
                        dr.line(pts, fill=colors["baseline_near"], width=2)
                    dr.line([(x0 + pw - 210, leg_y + 6), (x0 + pw - 185, leg_y + 6)], fill=colors["baseline_near"], width=2)
                    dr.text((x0 + pw - 180, leg_y), f"base_near: {bn_z*1000:.2f}mm", fill=colors["baseline_near"])
            img.save(ROOT / f"renders/v5_arch_overlay_{lod}.png")

        for lod in ("near", "far"):
            draw_arch_overlay(lod)

        with (ROOT / "data/v5_arch_summary.csv").open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(arch_rows[0])); w.writeheader(); w.writerows(arch_rows)

        # Far side-silhouette comparison vs baseline far
        W, H = 1400, 560
        img = Image.new("RGB", (W, H), (255, 255, 255))
        dr = ImageDraw.Draw(img)
        dr.text((24, 14), "BRUTE GTX Far LOD Side Silhouette: baseline far (left) vs v5 far (right)", fill=(20, 20, 20))
        for pi, (title, ver, col) in enumerate([("baseline far", "baseline", (40, 40, 40)), ("v5 far", "v5", (31, 119, 180))]):
            x0 = 40 + pi * 680; y0 = 55; pw, ph = 640, 460
            dr.rectangle([x0, y0, x0 + pw, y0 + ph], outline=(160, 160, 160), width=1)
            dr.text((x0 + 8, y0 - 18), f"{title} ({tri_counts[ver + '_far']['tris']} tris, {tri_counts[ver + '_far']['verts']} verts)", fill=(20, 20, 20))
            pts = body_tris_map[(ver, "far")].reshape(-1, 3)
            pts = pts[pts[:, 0] > 0.15]
            for yv, zv in zip(pts[:, 1], pts[:, 2]):
                px = x0 + int((yv + 2.6) / 5.2 * pw)
                py = y0 + ph - int((zv + 0.05) / 1.65 * ph)
                if x0 <= px < x0 + pw and y0 <= py < y0 + ph:
                    img.putpixel((px, py), col)
        img.save(ROOT / "renders/v5_far_compare_baseline.png")

        # Summary JSON
        core_rows = [r for r in rows if r["metric"] in ("tire_body", "wheel_caliper", "other_rotating_body")]
        failures = [r for r in core_rows if not r["v5_le_baseline"]]
        summary = dict(
            hashes=hashes,
            tri_counts=tri_counts,
            sampling=dict(
                bumpsMm={"static": [0], "real80": [-80, -40, 0, 40, 80], "univ220": [-220, -110, 0, 110, 220]},
                innerSteeringRad=[-.52, -.26, 0, .26, .52], rearSteeringRad=[0],
                spinDeg=[0, 45, 90, 135, 180, 225, 270, 315], ackermann=True
            ),
            arch_summary=arch_rows,
            core_total=len(core_rows),
            core_pass=len(core_rows) - len(failures),
            core_above_baseline=len(failures),
            rows=rows,
            failures=failures,
        )
        (ROOT / "data/v5_sweep_comparison.json").write_text(json.dumps(summary, indent=2) + "\n")

        print(f"\n=== V5 COMPLETE: {len(core_rows) - len(failures)}/{len(core_rows)} core cells <= baseline ===")
        print("\n--- TRIANGLE COUNTS ---")
        for k, v in tri_counts.items():
            print(f"  {k:14s}: verts={v['verts']:6d}, tris={v['tris']:6d}, body_tris={v['body_tris']:6d}")
        print("\n--- TIRE_BODY WITH 2ND PHYSICAL METRIC (baseline / v4.1 / v5) ---")
        for r in rows:
            if r["metric"] == "tire_body" and r["range"] != "static":
                ok = "PASS" if r["v5_le_baseline"] else "OVER"
                print(
                    f"  {r['lod']:4s} {r['wheel']} {r['range']:7s} [{ok}] "
                    f"hits: {r['baseline_hits']:4d}/{r['v3_hits']:4d}/{r['v4.1_hits']:4d}/{r['v5_hits']:4d} | "
                    f"max_pen_mm: {r['baseline_max_pen_mm']:6.1f}/{r['v4.1_max_pen_mm']:6.1f}/{r['v5_max_pen_mm']:6.1f} | "
                    f"pen_vol_cm3: {r['baseline_pen_vol_cm3']:7.1f}/{r['v4.1_pen_vol_cm3']:7.1f}/{r['v5_pen_vol_cm3']:7.1f}"
                )
        print("\n--- ARCH TOP Z (v5 vs baseline_near & baseline_same_lod) ---")
        for a in arch_rows:
            if a["model"].startswith("v5_"):
                print(f"  {a['model']:8s} {a['wheel']}: top={a['top_z_mm']:.2f}mm, vs_base_near={a['delta_vs_base_near_mm']:+.2f}mm, vs_base_same_lod={a['delta_vs_base_same_lod_mm']:+.2f}mm")

if __name__ == "__main__":
    main()
