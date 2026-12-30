#!/usr/bin/env python3
"""Minimum ACCEPTANCE verification (items 1, 2, role 12, 7, 8) + 3-Column v0/v1/v2 Comparison
& Private 4-View Blueprint Overlay for McLaren P1 v2-shell."""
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
HANDOFF = Path("/workspace/tianshi/private-handoff/p1/v2-shell")
RENDERS = ROOT / "renders"
DATA = ROOT / "data"
sys.path.insert(0, str(ROOT / "tools"))
import qa

BP_PATH = Path("/tmp/p1-research/ref/bp_2016.png")
V1_SNAP = Path("/tmp/p1_v1_near.bin")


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


def render_panel(M, view, title, size=(600, 340)):
    W, H = size
    p = M["p"]
    I = M["I"]
    G = M["G"]
    R = M["R"]
    T = p[I].copy()
    L = sum(M["ax"][:2])
    if view == "side":
        cam = np.array([1.0, 0.0, 0.0]); center = np.array([0.0, -0.02, 0.56]); scale = 118
    elif view == "front34":
        cam = np.array([0.65, -0.72, 0.28]); center = np.array([0.0, -0.05, 0.52]); scale = 112
    elif view == "bumper_cu":
        cam = np.array([0.48, -0.84, 0.24]); center = np.array([0.42, -1.68, 0.44]); scale = 290
    elif view == "intake_cu":
        cam = np.array([0.86, -0.45, 0.22]); center = np.array([0.78, 0.18, 0.52]); scale = 265
    elif view == "wheel_fl":
        cam = np.array([0.92, -0.35, 0.14]); center = np.array([0.84, -L / 2.0, 0.35]); scale = 395
    elif view == "roof_cu":
        cam = np.array([0.88, -0.38, 0.28]); center = np.array([0.10, 0.12, 0.96]); scale = 240
    else:
        raise ValueError(view)
    cam = cam / np.linalg.norm(cam)
    right = np.cross([0.0, 0.0, 1.0], cam)
    right /= np.linalg.norm(right)
    up = np.cross(cam, right)

    rr = R
    raw_n = M["raw"][:, 6:9].view(np.int8).astype(float) / 127.0
    n = raw_n[I].mean(axis=1)
    nl = np.linalg.norm(n, axis=1, keepdims=True)
    fn = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    fnl = np.linalg.norm(fn, axis=1, keepdims=True)
    n = np.where(nl > 1e-6, n / np.maximum(nl, 1e-6), fn / np.maximum(fnl, 1e-12))

    palette = {
        1: [255, 174, 1], 2: [52, 88, 122], 3: [44, 46, 52], 4: [56, 58, 66],
        5: [26, 26, 30], 6: [204, 210, 218], 7: [162, 168, 178], 8: [230, 242, 255],
        9: [230, 28, 22], 10: [38, 38, 42], 11: [122, 126, 134], 12: [242, 54, 18],
        14: [40, 42, 48], 15: [95, 145, 190], 16: [46, 48, 54], 19: [56, 56, 60],
        25: [60, 60, 64], 27: [168, 172, 178], 28: [232, 232, 232],
    }
    cols = np.tile([95.0, 98.0, 104.0], (len(T), 1))
    for k, val in palette.items():
        cols[rr == k] = val
    # Studio key + rim + specular highlight so surface continuity differences pop clearly!
    light = cam * 0.56 + np.array([-0.22, -0.26, 0.76])
    light /= np.linalg.norm(light)
    diff = np.clip(np.abs(n @ light), 0.0, 1.0)
    half_v = light + cam
    half_v /= np.linalg.norm(half_v)
    spec = np.clip(np.abs(n @ half_v), 0.0, 1.0) ** 28.0
    shade = 0.30 + 0.65 * diff
    cols = np.clip(cols * shade[:, None] + spec[:, None] * 58.0, 0, 255)
    cols = qa.arr(cols)

    q = T - center
    S = np.empty_like(q)
    S[:, :, 0] = W / 2.0 + (q @ right) * scale
    S[:, :, 1] = H / 2.0 - (q @ up) * scale
    S[:, :, 2] = -(q @ cam)
    img = np.full((H, W, 3), 232, np.uint8)
    zbuf = np.full((H, W), 1e9, np.float64)
    qa.LIB.render(qa.ptr(qa.arr(S)), qa.ptr(cols), qa.ctypes.c_int(len(S)),
                  qa.ctypes.c_int(W), qa.ctypes.c_int(H), qa.ptr(img), qa.ptr(zbuf))
    im = Image.fromarray(img)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, 24), fill=(26, 30, 38))
    d.text((8, 6), title, fill=(245, 245, 245))
    return im


def make_comparison_sheet(M_v0, M_v1, M_v2, out_path: Path):
    views = [
        ("side",      "Side Profile (Roof -45 mm -> 1,188 mm)"),
        ("front34",   "Front 3/4"),
        ("bumper_cu", "Front Bumper & Fender Closeup"),
        ("intake_cu", "Side Door Intake Closeup"),
        ("wheel_fl",  "FL Wheel (P1 10-Spoke + Rotor + Caliper)"),
        ("roof_cu",   "Roof & A/C-Pillar Closeup"),
    ]
    pw, ph = 600, 340
    has_v1 = M_v1 is not None
    ncols = 3 if has_v1 else 2
    sheet = Image.new("RGB", (pw * ncols, ph * len(views) + 34), (18, 22, 28))
    dr = ImageDraw.Draw(sheet)
    hdr = "McLaren P1 Same-Camera Same-Light Comparison:  v0 Original (Left)  |  v1-appearance (Center)  |  v2-shell (Right)" if has_v1 else "McLaren P1 Same-Camera Same-Light Comparison:  v0 Original (Left)  |  v2-shell (Right)"
    dr.text((14, 10), hdr, fill=(255, 210, 90))
    for r, (vname, label) in enumerate(views):
        y0 = 34 + r * ph
        im0 = render_panel(M_v0, vname, f"v0 Original — {label}", size=(pw, ph))
        sheet.paste(im0, (0, y0))
        if has_v1:
            im1 = render_panel(M_v1, vname, f"v1-appearance — {label}", size=(pw, ph))
            sheet.paste(im1, (pw, y0))
            im2 = render_panel(M_v2, vname, f"v2-shell — {label}", size=(pw, ph))
            sheet.paste(im2, (pw * 2, y0))
        else:
            im2 = render_panel(M_v2, vname, f"v2-shell — {label}", size=(pw, ph))
            sheet.paste(im2, (pw, y0))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path)


def make_blueprint_overlay(new_near, out_path=None):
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
        "SIDE | Blueprint (blue) vs P1 v2-shell (orange/red) | Ground Z=0 & WB=2,670mm",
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
        "TOP | Blueprint (blue) vs P1 v2-shell (orange/red) | Length=4,588mm, Width=2,144mm",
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
    out = Path("/workspace/tianshi/private-handoff/p1/v2-shell/v2_blueprint_overlay.png")
    sheet.save(out)
    return out



def check_handoff():
    blend = HANDOFF / "McLaren-P1-v2-shell.blend"
    glb = HANDOFF / "McLaren-P1-v2-shell.glb"
    assert blend.exists() and glb.exists(), "Missing private handoff files"
    glb_head = glb.read_bytes()[:12]
    magic, version, length = struct.unpack("<4sII", glb_head)
    assert magic == b"glTF" and version == 2 and length == glb.stat().st_size, "Invalid GLB header"
    res = subprocess.run(
        ["nice", "-n", "10", "blender", "--background", str(blend), "--python-expr",
         "import bpy, json; print('BLEND_OK', json.dumps({'objects': len(bpy.data.objects), 'collections': [c.name for c in bpy.data.collections]}))"],
        capture_output=True, text=True, check=True,
    )
    line = [l for l in res.stdout.splitlines() if l.startswith("BLEND_OK ")][0]
    binfo = json.loads(line.split("BLEND_OK ", 1)[1])
    return {
        "blend": {"path": str(blend), "bytes": blend.stat().st_size, "sha256": sha256_file(blend), **binfo},
        "glb": {"path": str(glb), "bytes": glb.stat().st_size, "sha256": sha256_file(glb), "gltfVersion": version},
    }


def check_scope():
    branch = subprocess.check_output(["git", "-C", str(REPO), "branch", "--show-current"], text=True).strip()
    changed = subprocess.check_output(["git", "-C", str(REPO), "diff", "--name-only", "origin/main...HEAD"], text=True).splitlines()
    untracked = subprocess.check_output(["git", "-C", str(REPO), "ls-files", "--others", "--exclude-standard"], text=True).splitlines()
    all_files = sorted(set(changed + untracked))
    outside = [f for f in all_files if not (f.startswith("candidates/p1/") or f == "PROGRESS.md")]
    forbidden = [f for f in all_files if f.endswith((".blend", ".glb")) or "blueprint" in f.lower()]
    return {
        "branch": branch,
        "branchOk": branch == "candidate/p1-grok",
        "outsideFiles": outside,
        "forbiddenFiles": forbidden,
        "scopeOk": (branch == "candidate/p1-grok" and len(outside) == 0 and len(forbidden) == 0),
    }


def main():
    M_v0 = parse_bin(ROOT / "baseline" / "p1_near.bin")
    M_v1 = parse_bin(V1_SNAP) if V1_SNAP.exists() else None
    M_near = parse_bin(ROOT / "output" / "p1_near.bin")
    M_far = parse_bin(ROOT / "output" / "p1_far.bin")
    M_f0 = parse_bin(ROOT / "baseline" / "p1_far.bin")

    handoff = check_handoff()
    scope = check_scope()

    fmt = {}
    for lod, M, M0 in (("near", M_near, M_v0), ("far", M_far, M_f0)):
        p, I, G, R = M["p"], M["I"], M["G"], M["R"]
        T = p[I]
        areas = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) / 2.0
        zero_n = int(np.all(M["raw"][:, 6:9] == 0, axis=1).sum())
        degen = int((areas < 1e-12).sum())
        bad_i = int(((I < 0) | (I >= len(p))).sum())
        r12_g = sorted(set(int(x) for x in G[R == 12]))
        r12_wheel = int(((R == 12) & (G >= 1) & (G <= 4)).sum())
        plate_f = (G == 0) & (R == 28)
        tyre_r = {}
        for g in range(1, 5):
            hy = -float(M["ax"][0]) if g <= 2 else float(M["ax"][1])
            hz = float(M["ax"][2])
            tp = p[np.unique(I[(G == g) & (R == 10)])]
            tyre_r[str(g)] = round(float(np.hypot(tp[:, 1] - hy, tp[:, 2] - hz).max()) * 1000.0, 3)
        # Verify wheel arch lip did NOT rise compared to v0
        arch_lift_mm = 0.0
        for hy in (-float(M["ax"][0]), float(M["ax"][1])):
            hz = float(M["ax"][2])
            def arch_zmax(mesh):
                mp = mesh["p"]
                mg = mesh["g"]
                mr = mesh["m"]
                rr = np.hypot(mp[:, 1] - hy, mp[:, 2] - hz)
                sel = (mg == 0) & (mr == 1) & (np.abs(mp[:, 0]) > 0.72) & (mp[:, 2] < 0.74) & (rr >= 0.34) & (rr <= 0.43)
                return float(mp[sel, 2].max()) if sel.any() else 0.0
            arch_lift_mm = max(arch_lift_mm, (arch_zmax(M) - arch_zmax(M0)) * 1000.0)
        fmt[lod] = {
            "vertices": len(p),
            "triangles": len(I),
            "uint16Ok": len(p) <= 65535,
            "bytes": len(M["bytes"]),
            "sha256": hashlib.sha256(M["bytes"]).hexdigest(),
            "ax": [round(float(x), 6) for x in M["ax"]],
            "groups": sorted(set(int(x) for x in G)),
            "zMaxMm": round(float(p[:, 2].max()) * 1000.0, 2),
            "origZMaxMm": round(float(M0["p"][:, 2].max()) * 1000.0, 2),
            "roofDropMm": round((float(M0["p"][:, 2].max()) - float(p[:, 2].max())) * 1000.0, 2),
            "archMaxLiftMm": round(arch_lift_mm, 3),
            "tyreOuterRadiusMm": tyre_r,
            "zeroNormals": zero_n,
            "degenerateTriangles": degen,
            "badIndices": bad_i,
            "plateVerts": int(len(np.unique(I[plate_f]))),
            "plateTris": int(plate_f.sum()),
            "role12Groups": r12_g,
            "role12InWheelGroups": r12_wheel,
            "passed": (
                len(p) <= 65535 and zero_n == 0 and degen == 0 and bad_i == 0
                and r12_g == [5, 6, 7, 8] and r12_wheel == 0
                and int(plate_f.sum()) == 4 and len(np.unique(I[plate_f])) == 8
                and arch_lift_mm <= 0.2
                and all(abs(rv - 350.0) <= 0.15 for rv in tyre_r.values())
            ),
        }

    # Render public 3-column comparison + private 4-view blueprint overlay
    comp_path = RENDERS / "v2_before_after.png"
    bp_out = HANDOFF / "v2_blueprint_overlay.png"
    make_comparison_sheet(M_v0, M_v1, M_near, comp_path)
    bp_ok = make_blueprint_overlay(M_near, bp_out)

    result = {
        "milestone": "v2-shell",
        "handoff": handoff,
        "format": fmt,
        "scope": scope,
        "renders": {
            "beforeAfter": str(comp_path),
            "blueprintOverlayPrivate": str(bp_out) if bp_ok else None,
        },
        "allMinimumChecksPassed": bool(fmt["near"]["passed"] and fmt["far"]["passed"] and scope["scopeOk"]),
    }
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "v2_shell_check.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    assert result["allMinimumChecksPassed"], "Minimum checks failed!"


if __name__ == "__main__":
    main()
