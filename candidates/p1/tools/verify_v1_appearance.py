#!/usr/bin/env python3
"""Minimum ACCEPTANCE verification (items 1, 2, role 12, 7, 8) + Before/After & 4-View Blueprint Overlay for P1 v1-appearance."""
import hashlib
import json
import math
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent.parent
HANDOFF = Path("/workspace/tianshi/private-handoff/p1/v1-appearance")
RENDERS = ROOT / "renders"
DATA = ROOT / "data"
sys.path.insert(0, str(ROOT / "tools"))
import qa

BP_PATH = Path("/tmp/p1-research/ref/bp_2016.png")


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def parse_bin(path: Path):
    b = path.read_bytes()
    M = qa.parse(b)
    M["bytes"] = b
    I = M["I"]
    M["G"] = M["g"][I[:, 0]]
    M["R"] = M["m"][I[:, 0]]
    return M


def render_panel(M, view, title, hide_body=False, size=(760, 420)):
    W, H = size
    p = M["p"]
    I = M["I"]
    G = M["G"]
    R = M["R"]
    T = p[I].copy()
    L = sum(M["ax"][:2])
    if view == "side":
        cam = np.array([1.0, 0.0, 0.0]); center = np.array([0.0, -0.05, 0.58]); scale = 148
    elif view == "front34":
        cam = np.array([0.65, -0.72, 0.28]); center = np.array([0.0, -0.05, 0.52]); scale = 138
    elif view == "rear34":
        cam = np.array([-0.65, 0.72, 0.28]); center = np.array([0.0, -0.05, 0.52]); scale = 138
    elif view == "wheel_fl":
        cam = np.array([0.92, -0.35, 0.14]); center = np.array([0.82, -L / 2.0, 0.35]); scale = 470
    elif view == "wheel_rl":
        cam = np.array([0.92, 0.35, 0.14]); center = np.array([0.80, L / 2.0, 0.35]); scale = 470
    else:
        raise ValueError(view)
    cam = cam / np.linalg.norm(cam)
    right = np.cross([0.0, 0.0, 1.0], cam)
    right /= np.linalg.norm(right)
    up = np.cross(cam, right)

    keep = (G != 0) if hide_body else np.ones(len(T), bool)
    T = T[keep]; rr = R[keep]
    # Use vertex normals averaged per triangle so smooth shading improvement is visible!
    raw_n = M["raw"][:, 6:9].view(np.int8).astype(float) / 127.0
    n = raw_n[I[keep]].mean(axis=1)
    nl = np.linalg.norm(n, axis=1, keepdims=True)
    fn = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    fnl = np.linalg.norm(fn, axis=1, keepdims=True)
    n = np.where(nl > 1e-6, n / np.maximum(nl, 1e-6), fn / np.maximum(fnl, 1e-12))

    palette = {
        1: [255, 174, 1], 2: [42, 72, 102], 3: [55, 56, 60], 4: [58, 60, 68],
        5: [26, 26, 30], 6: [200, 206, 214], 7: [145, 150, 158], 8: [230, 242, 255],
        9: [230, 28, 22], 10: [38, 38, 42], 11: [115, 118, 125], 12: [235, 52, 20],
        14: [40, 42, 48], 15: [95, 145, 190], 16: [46, 48, 54], 19: [56, 56, 60],
        25: [60, 60, 64], 27: [162, 166, 172], 28: [232, 232, 232],
    }
    cols = np.tile([95.0, 98.0, 104.0], (len(T), 1))
    for k, val in palette.items():
        cols[rr == k] = val
    light = cam * 0.62 + np.array([-0.18, -0.22, 0.72])
    light /= np.linalg.norm(light)
    shade = 0.34 + 0.66 * np.clip(np.abs(n @ light), 0.0, 1.0)
    cols = qa.arr(np.clip(cols * shade[:, None], 0, 255))

    q = T - center
    S = np.empty_like(q)
    S[:, :, 0] = W / 2.0 + (q @ right) * scale
    S[:, :, 1] = H / 2.0 - (q @ up) * scale
    S[:, :, 2] = -(q @ cam)
    img = np.full((H, W, 3), 232, np.uint8)
    zbuf = np.full((H, W), 1e9, np.float64)
    qa.LIB.render(qa.ptr(qa.arr(S)), qa.ptr(cols), qa.ctypes.c_int(len(S)),
                  qa.ctypes.c_int(W), qa.ctypes.c_int(H),
                  qa.ptr(img), qa.ptr(zbuf))
    im = Image.fromarray(img)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 24], fill=(28, 32, 38))
    d.text((10, 6), title, fill=(240, 242, 245))
    return im


def make_before_after(base_near, new_near):
    pairs = [
        ("front34", "Front 3/4"),
        ("rear34",  "Rear 3/4"),
        ("side",    "Side Profile (+X)"),
        ("wheel_fl","Front Left Wheel & Inboard Caliper"),
        ("wheel_rl","Rear Left Wheel & Inboard Caliper"),
    ]
    W, H = 740, 390
    canvas = Image.new("RGB", (W * 2, H * len(pairs)), (232, 232, 232))
    for i, (view, label) in enumerate(pairs):
        im_b = render_panel(base_near, view, f"BEFORE (main baseline) | {label}", size=(W, H))
        im_a = render_panel(new_near,  view, f"AFTER (v1-appearance)  | {label}", size=(W, H))
        canvas.paste(im_b, (0, i * H))
        canvas.paste(im_a, (W, i * H))
    out = RENDERS / "v1_before_after.png"
    canvas.save(out)
    return out


def make_blueprint_overlay(new_near):
    """Align 4-view blueprint (Side, Front, Rear, Top) by ground line Z=0 and wheelbase 2,670 mm."""
    bp = Image.open(BP_PATH).convert("RGB")
    arr = np.array(bp)
    # Extract the 4 views cleanly from bp_2016.png (834x469)
    # Side: y=242..468, x=0..834 (front on left -> -Y on left, +Z up)
    # Top:  y=0..236, x=175..660 (front on right -> rotate 180 or flip horizontally so -Y on left)
    # Rear: y=0..236, x=24..164 (rotated 90 CCW, wheels on left -> rotate 90 CW -> upright rear)
    # Front: y=0..236, x=668..810 (rotated 90 CW, wheels on right -> rotate 90 CCW -> upright front)
    side_bp  = bp.crop((0, 242, 834, 469))
    top_bp   = bp.crop((175, 0, 660, 236)).transpose(Image.FLIP_LEFT_RIGHT)  # front on left (-Y)
    rear_bp  = bp.crop((24, 0, 164, 236)).transpose(Image.ROTATE_90)       # 90 CW -> upright
    front_bp = bp.crop((668, 0, 810, 236)).transpose(Image.ROTATE_270)       # 90 CCW -> upright

    p = new_near["p"]
    I = new_near["I"]
    G = new_near["G"]
    R = new_near["R"]
    T = p[I]

    def find_bbox(im):
        g = np.array(im.convert("L")) < 200
        yy, xx = np.where(g)
        return int(xx.min()), int(yy.min()), int(xx.max()), int(yy.max())

    def overlay_view(bp_im, title, proj_fn, origin_px, px_per_m, out_size):
        # Tint blueprint lines soft blue on white background
        gray = np.array(bp_im.convert("L"), dtype=np.float32) / 255.0
        bg = np.stack([
            (255 * (0.35 + 0.65 * gray)).astype(np.uint8),
            (255 * (0.50 + 0.50 * gray)).astype(np.uint8),
            (255 * (0.85 + 0.15 * gray)).astype(np.uint8),
        ], axis=-1)
        W0, H0 = bp_im.size
        # Upscale blueprint 2x for crisp overlay
        scale_up = out_size[0] / W0
        out_h = int(round(H0 * scale_up))
        im = Image.fromarray(bg).resize((out_size[0], out_h), Image.BICUBIC)
        ox = origin_px[0] * scale_up
        oy = origin_px[1] * scale_up
        ppm = px_per_m * scale_up

        # Project mesh edges/silhouette onto the blueprint canvas
        # Draw semi-transparent orange silhouette of body + dark red wheels
        mask_body = np.zeros((out_h, out_size[0]), dtype=np.uint8)
        d_im = ImageDraw.Draw(im)

        # Draw ground line & wheelbase reference ticks
        d_im.line([(0, int(round(oy))), (out_size[0], int(round(oy)))], fill=(0, 150, 80), width=1)

        # Rasterize fast 2D silhouette mask using PIL polygon on sampled boundary/outer tris
        body_ov = Image.new("RGBA", (out_size[0], out_h), (0, 0, 0, 0))
        bd = ImageDraw.Draw(body_ov)
        # Draw body paint + glass + trim + wheels
        for tri, g_id, r_id in zip(T, G, R):
            u, v_c = proj_fn(tri)
            pts = [(ox + float(u[k]) * ppm, oy - float(v_c[k]) * ppm) for k in range(3)]
            if g_id == 0:
                if r_id == 2:
                    bd.polygon(pts, fill=(30, 120, 210, 55))
                else:
                    bd.polygon(pts, fill=(235, 95, 10, 62))
            elif g_id in (1, 2, 3, 4) and r_id == 10:
                bd.polygon(pts, fill=(180, 20, 20, 85))
        im = Image.alpha_composite(im.convert("RGBA"), body_ov).convert("RGB")
        d = ImageDraw.Draw(im)
        # Draw crisp outline of silhouette
        # Compute silhouette edge from body_ov alpha
        al = np.array(body_ov)[:, :, 3] > 20
        edge = al & ~(
            np.roll(al, 1, 0) & np.roll(al, -1, 0) & np.roll(al, 1, 1) & np.roll(al, -1, 1)
        )
        ey, ex = np.where(edge)
        arr_out = np.array(im)
        arr_out[ey, ex] = [210, 35, 10]
        im = Image.fromarray(arr_out)
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, out_size[0], 24], fill=(28, 32, 38))
        d.text((10, 6), title, fill=(240, 242, 245))
        return im

    # Side view calibration from bp_calibrate.py:
    # Front axle x=203.0, Rear axle x=674.7 -> WB=471.7 px for 2.670 m -> ppm=176.667 px/m
    # Origin (Y=0, Z=0): x_mid = (203.0 + 674.7)/2 = 438.85, y_ground = 463.5 - 242 = 221.5
    ppm_side = 471.7 / 2.670
    side_ov = overlay_view(
        side_bp,
        "SIDE | Blueprint (blue) vs P1 v1-appearance (orange/red) | Ground Z=0 & WB=2,670mm",
        lambda tri: (tri[:, 1], tri[:, 2]),
        (438.85, 221.5),
        ppm_side,
        (1100, 300),
    )

    # Top view calibration: bbox of top_bp after horizontal flip
    tx0, ty0, tx1, ty1 = find_bbox(top_bp)
    # Length of P1 = 4.588 m -> ppm_top = (tx1 - tx0) / 4.588
    ppm_top = (tx1 - tx0) / 4.588
    # Mesh Y ranges [-2.3386, 2.2450] (center Y = -0.0468); align center Y to (tx0+tx1)/2, X=0 to (ty0+ty1)/2
    top_ov = overlay_view(
        top_bp,
        "TOP | Blueprint (blue) vs P1 v1-appearance (orange/red) | Length=4,588mm, Width=2,144mm",
        lambda tri: (tri[:, 1] + 0.0468, tri[:, 0]),
        (0.5 * (tx0 + tx1), 0.5 * (ty0 + ty1)),
        ppm_top,
        (760, 370),
    )

    # Front view calibration: width with mirrors = 2.144 m, ground line = bottom of tyres (fy1)
    fx0, fy0, fx1, fy1 = find_bbox(front_bp)
    ppm_front = (fx1 - fx0) / 2.144
    front_ov = overlay_view(
        front_bp,
        "FRONT | Ground Z=0, Width=2,144mm",
        lambda tri: (-tri[:, 0], tri[:, 2]),
        (0.5 * (fx0 + fx1), float(fy1)),
        ppm_front,
        (540, 330),
    )

    # Rear view calibration: width with mirrors = 2.144 m, ground line = bottom of tyres (ry1)
    rx0, ry0, rx1, ry1 = find_bbox(rear_bp)
    ppm_rear = (rx1 - rx0) / 2.144
    rear_ov = overlay_view(
        rear_bp,
        "REAR | Ground Z=0, Width=2,144mm",
        lambda tri: (tri[:, 0], tri[:, 2]),
        (0.5 * (rx0 + rx1), float(ry1)),
        ppm_rear,
        (540, 330),
    )

    # Compose 4-view sheet cleanly
    W_all = 1100
    H_row1 = side_ov.size[1]
    H_row2 = max(front_ov.size[1], rear_ov.size[1])
    H_row3 = top_ov.size[1]
    sheet = Image.new("RGB", (W_all, H_row1 + H_row2 + H_row3 + 28), (245, 246, 248))
    sheet.paste(side_ov, (0, 0))
    sheet.paste(front_ov, (0, H_row1))
    sheet.paste(rear_ov, (W_all - rear_ov.size[0], H_row1))
    sheet.paste(top_ov, ((W_all - top_ov.size[0]) // 2, H_row1 + H_row2))
    d = ImageDraw.Draw(sheet)
    d.rectangle([0, sheet.size[1] - 28, W_all, sheet.size[1]], fill=(28, 32, 38))
    d.text((10, sheet.size[1] - 20),
           "Source: the-blueprints.com (McLaren P1 2016 4-view, reference only) | Ground Z=0 (green), WB=2,670mm | Note: model has raised active wing & Zmax=1,233mm (unchanged per constraint)",
           fill=(220, 226, 234))
    out = Path("/workspace/tianshi/private-handoff/p1/v1-appearance/v1_blueprint_overlay.png")
    sheet.save(out)
    return out


def main():
    base_near = parse_bin(ROOT / "baseline/p1_near.bin")
    base_far  = parse_bin(ROOT / "baseline/p1_far.bin")
    new_near  = parse_bin(ROOT / "output/p1_near.bin")
    new_far   = parse_bin(ROOT / "output/p1_far.bin")

    # 1. Verify .glb header (glTF 2.0 binary magic)
    glb_path = HANDOFF / "McLaren-P1-v1-appearance.glb"
    blend_path = HANDOFF / "McLaren-P1-v1-appearance.blend"
    glb_b = glb_path.read_bytes()
    magic, ver, length = struct.unpack_from("<4sII", glb_b, 0)
    assert magic == b"glTF" and ver == 2 and length == len(glb_b), "Invalid GLB header"
    assert blend_path.exists() and blend_path.stat().st_size > 100000, "Invalid .blend"

    # 2. Verify format (item 2) & role 12 rule for both near and far
    fmt = {}
    for lod, orig, cur in (("near", base_near, new_near), ("far", base_far, new_far)):
        p = cur["p"]; I = cur["I"]; G = cur["G"]; R = cur["R"]
        op = orig["p"]
        T = p[I]
        areas = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) / 2.0
        zero_n = int(np.all(cur["raw"][:, 6:9] == 0, axis=1).sum())
        degen = int((areas < 1e-12).sum())
        bad_i = int(((I < 0) | (I >= len(p))).sum())
        plate = (G == 0) & (R == 28)
        plate_v = len(np.unique(I[plate]))
        r12_groups = {str(int(g)): int(((R == 12) & (G == g)).sum()) for g in sorted(np.unique(G[R == 12]))}
        r12_ok = (sorted(int(g) for g in r12_groups) == [5, 6, 7, 8])
        tyre_r = {}
        for g in range(1, 5):
            hy = -cur["ax"][0] if g <= 2 else cur["ax"][1]
            hz = cur["ax"][2]
            tp = p[np.unique(I[(G == g) & (R == 10)])]
            tyre_r[str(g)] = round(float(np.hypot(tp[:, 1] - hy, tp[:, 2] - hz).max()) * 1000.0, 3)
        bbox_delta = [round(float(x) * 1000.0, 2) for x in np.r_[p.min(0) - op.min(0), p.max(0) - op.max(0)]]
        height_unchanged = abs(float(p[:, 2].max()) - float(op[:, 2].max())) < 1e-6
        tyre_ok = all(abs(r - cur["ax"][2] * 1000.0) <= 0.15 for r in tyre_r.values())
        ok = (
            bool(np.allclose(cur["ax"], [1.335, 1.335, 0.35], atol=1e-6))
            and sorted(np.unique(G).tolist()) == list(range(9))
            and int(plate.sum()) == 4 and plate_v == 8
            and len(p) <= 65535 and cur["width"] == 2
            and zero_n == 0 and degen == 0 and bad_i == 0
            and r12_ok and height_unchanged and tyre_ok
        )
        fmt[lod] = {
            "pass": ok,
            "vertices": len(p), "triangles": len(I), "indexBits": cur["width"] * 8,
            "uniqueVertexRecords": int(len(np.unique(cur["raw"].view("V12").ravel()))),
            "uniquePositions": int(len(np.unique(cur["raw"][:, :6].copy().view("V6").ravel()))),
            "ax": [round(float(x), 6) for x in cur["ax"]],
            "groups": [int(x) for x in np.unique(G)],
            "plateTriangles": int(plate.sum()), "plateVertices": plate_v,
            "zeroNormals": zero_n, "degenerateTriangles": degen, "badIndices": bad_i,
            "role12ByGroup": r12_groups, "role12Ok": r12_ok,
            "tyreOuterRadiusMm": tyre_r, "tyreRadiusOk": tyre_ok,
            "zMaxMm": round(float(p[:, 2].max()) * 1000.0, 2), "heightUnchanged": height_unchanged,
            "bboxDeltaMm_minXYZ_maxXYZ": bbox_delta,
            "sha256": hashlib.sha256(cur["bytes"]).hexdigest(),
            "bytes": len(cur["bytes"]),
        }

    # 3. Verify git scope (item 8)
    branch = subprocess.check_output(["git", "-C", str(REPO), "branch", "--show-current"], text=True).strip()
    diff_main = subprocess.check_output(["git", "-C", str(REPO), "diff", "--name-only", "origin/main"], text=True).splitlines()
    untracked = subprocess.check_output(["git", "-C", str(REPO), "ls-files", "--others", "--exclude-standard"], text=True).splitlines()
    outside = sorted(x for x in set(diff_main + untracked) if x and x != "PROGRESS.md" and not x.startswith("candidates/p1/"))
    scope_ok = (branch == "candidate/p1-grok" and len(outside) == 0)

    # 4. Generate Before/After + 4-View Blueprint Overlay
    ba_path = make_before_after(base_near, new_near)
    bp_path = make_blueprint_overlay(new_near)

    # 5. Write SHA256SUMS in private-handoff
    sums = [
        f"{sha256_file(blend_path)}  {blend_path.name}",
        f"{sha256_file(glb_path)}  {glb_path.name}",
    ]
    (HANDOFF / "SHA256SUMS").write_text("\n".join(sums) + "\n")

    res = {
        "milestone": "v1-appearance",
        "handoff": {
            "blend": {"file": str(blend_path), "bytes": blend_path.stat().st_size, "sha256": sha256_file(blend_path)},
            "glb": {"file": str(glb_path), "bytes": glb_path.stat().st_size, "sha256": sha256_file(glb_path), "gltfVersion": ver},
        },
        "format": fmt,
        "scope": {"branch": branch, "outsideFiles": outside, "pass": scope_ok},
        "renders": {"beforeAfter": str(ba_path), "blueprintOverlay": str(bp_path)},
    }
    (DATA / "v1_appearance_check.json").write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(res, ensure_ascii=False, indent=2))
    if not (fmt["near"]["pass"] and fmt["far"]["pass"] and scope_ok):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
