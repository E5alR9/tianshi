#!/usr/bin/env python3
"""Render same-camera same-lighting Before/After comparison sheets AND
factory blueprint alignment overlays (aligned by ground line z=0 and 2650 mm wheelbase).
Usage: /usr/bin/python3 render_compare_and_blueprint.py <orig_near.bin> <new_near.bin> <blueprint.jpg> <out_dir>
"""
import sys, math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageChops

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "qa" / "tools"))
from format_qa import parse

COL = {
    1: (230, 232, 228), 2: (36, 48, 62), 3: (32, 34, 38), 4: (65, 68, 74),
    5: (22, 22, 25), 6: (195, 200, 210), 7: (155, 160, 168), 8: (242, 246, 252),
    9: (195, 20, 26), 10: (18, 18, 20), 11: (128, 130, 136), 12: (228, 52, 22),
    13: (235, 145, 20), 14: (26, 28, 34), 15: (55, 68, 86), 16: (14, 15, 18),
    25: (205, 205, 205), 27: (190, 192, 198), 28: (245, 245, 245),
}

def render_view(M, view, W=900, H=420, title="", bounds=None):
    I = M["idx"].reshape(-1, 3)
    T = M["p"][I]
    roles = M["m"][I[:, 0]]
    if view == "front":
        sx, sy, sd = T[..., 0], -T[..., 2], T[..., 1]
    elif view == "rear":
        sx, sy, sd = -T[..., 0], -T[..., 2], -T[..., 1]
    elif view == "side":
        sx, sy, sd = T[..., 1], -T[..., 2], -T[..., 0]
    elif view == "front34":
        # elevated front-left 3/4 view (from above +Z, looking at front -Y and left +X)
        az = math.radians(36.0); el = math.radians(16.0)
        ca, sa = math.cos(az), math.sin(az)
        ce, se = math.cos(el), math.sin(el)
        x1 = ca * T[..., 0] - sa * T[..., 1]
        y1 = sa * T[..., 0] + ca * T[..., 1]
        sx = x1
        sy = -(ce * T[..., 2] + se * y1)
        sd = -se * T[..., 2] + ce * y1
    elif view == "rear34":
        az = math.radians(144.0); el = math.radians(16.0)
        ca, sa = math.cos(az), math.sin(az)
        ce, se = math.cos(el), math.sin(el)
        x1 = ca * T[..., 0] - sa * T[..., 1]
        y1 = sa * T[..., 0] + ca * T[..., 1]
        sx = x1
        sy = -(ce * T[..., 2] + se * y1)
        sd = -se * T[..., 2] + ce * y1
    else:
        raise ValueError(view)

    D = sd.mean(1)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    light = np.array([0.35, -0.55, 0.76]); light /= np.linalg.norm(light)
    sh = 0.42 + 0.58 * np.abs(n @ light)

    if bounds is None:
        xmin, xmax = float(sx.min()), float(sx.max())
        ymin, ymax = float(sy.min()), float(sy.max())
    else:
        xmin, xmax, ymin, ymax = bounds
    sc = min((W - 44) / max(xmax - xmin, 1e-6), (H - 48) / max(ymax - ymin, 1e-6))
    ox = (W - (xmax - xmin) * sc) * 0.5 - xmin * sc
    oy = (H - 20 - (ymax - ymin) * sc) * 0.5 - ymin * sc + 16

    img = Image.new("RGB", (W, H), (236, 238, 242))
    dr = ImageDraw.Draw(img)
    for k in np.argsort(-D):
        pts = [(sx[k, j] * sc + ox, sy[k, j] * sc + oy) for j in range(3)]
        c = tuple(int(v * sh[k]) for v in COL.get(int(roles[k]), (255, 0, 255)))
        dr.polygon(pts, fill=c)
    if title:
        dr.rectangle([0, 0, W, 24], fill=(24, 26, 30))
        dr.text((10, 6), title, fill=(240, 242, 245))
    return img, (xmin, xmax, ymin, ymax)


def make_blueprint_overlay(M_new, bp_path: Path, out_dir: Path):
    """Align side, front, and rear views of refined near mesh to the Ferrari 488 Pista
    factory blueprint using the exact ground line (z=0) and 2650 mm wheelbase."""
    bp = Image.open(bp_path).convert("RGB")
    I = M_new["idx"].reshape(-1, 3)
    T = M_new["p"][I]
    roles = M_new["m"][I[:, 0]]

    # 1) Side view panel (top-left of 4-view blueprint)
    side_bp = bp.crop((10, 80, 830, 390))  # 820 x 310
    sw, sh = side_bp.size
    # Exact calibrated pixel coordinates from blueprint tire contact centers & ground line:
    # Front axle center x=222.0, Rear axle center x=655.1 -> 433.1 px = 2650 mm wheelbase
    fx, rx = 222.0, 655.1
    px_per_m = (rx - fx) / 2.650  # 163.434 px/m
    x_origin = (fx + rx) * 0.5    # y=0 in mesh -> x_origin
    y_ground = 246.0              # z=0 ground line (roof at y=44 -> 202 px ~ 1.21 m)

    overlay = side_bp.copy().convert("RGBA")
    mesh_layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    dr = ImageDraw.Draw(mesh_layer)
    sx = T[..., 1] * px_per_m + x_origin
    sy = y_ground - T[..., 2] * px_per_m
    sd = -T[..., 0].mean(1)
    for k in np.argsort(-sd):
        pts = [(float(sx[k, j]), float(sy[k, j])) for j in range(3)]
        col = (0, 210, 255, 110) if int(roles[k]) != 10 else (0, 255, 120, 130)
        dr.polygon(pts, fill=col)
    dr.line([(0, y_ground), (sw, y_ground)], fill=(0, 255, 0, 230), width=2)
    for wy in (-1.325, 1.325):
        wx = wy * px_per_m + x_origin
        wz = y_ground - 0.345 * px_per_m
        r_px = 0.345 * px_per_m
        dr.ellipse([wx - r_px, wz - r_px, wx + r_px, wz + r_px], outline=(255, 230, 0, 235), width=2)
        dr.line([(wx, y_ground - 12), (wx, y_ground + 18)], fill=(255, 230, 0, 235), width=2)

    comp = Image.alpha_composite(overlay, mesh_layer).convert("RGB")
    out_img = Image.new("RGB", (sw, sh + 30), (24, 26, 30))
    out_img.paste(comp, (0, 30))
    ImageDraw.Draw(out_img).text(
        (10, 8),
        "488 Pista Side Blueprint Overlay (ground z=0 & 2650 mm wheelbase; cyan=refined mesh, green=tires, yellow=0.345m wheel circles)",
        fill=(240, 242, 245),
    )
    out_img.save(out_dir / "blueprint_overlay_side.png")

    # 2) Front & rear blueprint overlays using the exact same px_per_m & calibrated ground line
    panels = []
    for name, crop_box, sign_x, xc_mid, yc_bot in [
        ("front", (830, 80, 1275, 390), 1.0, 198.5, 246.0),
        ("rear",  (830, 495, 1275, 760), -1.0, 198.0, 242.0),
    ]:
        sub = bp.crop(crop_box)
        pw, ph = sub.size
        ppm = px_per_m
        ov = sub.copy().convert("RGBA")
        ml = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
        d3 = ImageDraw.Draw(ml)
        mx = sign_x * T[..., 0] * ppm + xc_mid
        my = yc_bot - T[..., 2] * ppm
        md = (T[..., 1] if name == "front" else -T[..., 1]).mean(1)
        for k in np.argsort(-md):
            pts = [(float(mx[k, j]), float(my[k, j])) for j in range(3)]
            col = (0, 210, 255, 105) if int(roles[k]) != 10 else (0, 255, 120, 130)
            d3.polygon(pts, fill=col)
        d3.line([(0, yc_bot), (pw, yc_bot)], fill=(0, 255, 0, 230), width=2)
        panels.append(Image.alpha_composite(ov, ml).convert("RGB"))

    fr_img = Image.new("RGB", (panels[0].width + panels[1].width, max(panels[0].height, panels[1].height) + 30), (24, 26, 30))
    fr_img.paste(panels[0], (0, 30))
    fr_img.paste(panels[1], (panels[0].width, 30))
    ImageDraw.Draw(fr_img).text(
        (10, 8),
        "488 Pista Front & Rear Blueprint Overlay (ground z=0, same 2650 mm scale; green=245mm front / 305mm rear tires)",
        fill=(240, 242, 245),
    )
    fr_img.save(out_dir / "blueprint_overlay_front_rear.png")

def main():
    orig_bin, new_bin, bp_jpg, out_dir = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
    out_dir.mkdir(parents=True, exist_ok=True)
    M0 = parse(str(orig_bin))
    M1 = parse(str(new_bin))

    # Fixed identical bounds per view so Before/After share exact camera & scale
    for pair_name, views in [("compare_front_rear.png", ["front", "rear"]), ("compare_side_34.png", ["side", "front34", "rear34"])]:
        rows = []
        for v in views:
            img0, b0 = render_view(M0, v, title=f"BEFORE (baseline car17-near) - {v}")
            img1, _  = render_view(M1, v, title=f"AFTER  (v1 appearance refined) - {v}", bounds=b0)
            row = Image.new("RGB", (img0.width + img1.width, img0.height), (20, 20, 20))
            row.paste(img0, (0, 0))
            row.paste(img1, (img0.width, 0))
            rows.append(row)
        sheet = Image.new("RGB", (rows[0].width, sum(r.height for r in rows)), (20, 20, 20))
        y = 0
        for r in rows:
            sheet.paste(r, (0, y))
            y += r.height
        sheet.save(out_dir / pair_name)

    make_blueprint_overlay(M1, bp_jpg, out_dir)
    print("renders written to", out_dir)

if __name__ == "__main__":
    main()
