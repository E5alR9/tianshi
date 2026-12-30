#!/usr/bin/env python3
"""Render same-camera, same-lighting before/after comparison images for PULSE LM."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
MODEL_DIR = HERE.parent
REPO = MODEL_DIR.parent.parent
QA_DIR = REPO / "candidates" / "pulse-lm-qa"
FIXED_DIR = QA_DIR / "fixed"

sys.dont_write_bytecode = True
sys.path.insert(0, str(QA_DIR / "tools"))
from meshcodec import parse
import geometry as geo

FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
def font(n):
    return ImageFont.truetype(FONT_PATH, n)

ROLE_COLORS = {
    1:  (240, 42, 126),   # neon pink body paint
    2:  (26, 44, 70),     # canopy glass
    3:  (56, 60, 68),     # satin dark hub / barrel
    4:  (42, 46, 56),     # carbon trim
    5:  (28, 28, 34),     # matte rubber / sidewall
    6:  (212, 220, 230),  # bright metal
    7:  (148, 154, 164),  # forged alloy
    8:  (205, 236, 255),  # headlight LED
    9:  (242, 34, 24),    # taillight / rain light LED
    10: (32, 34, 38),     # tire tread
    11: (116, 120, 126),  # brake disc
    12: (242, 74, 16),    # production fixed orange metallic/clearcoat
    13: (255, 168, 20),   # glowing yellow-orange (old caliper)
    16: (20, 22, 26),     # black liner
    19: (46, 48, 54),     # rear trim
    25: (30, 34, 40),     # plate base
    26: (224, 228, 234),  # white trim
    27: (132, 140, 150),  # plate metal
    28: (230, 232, 236),  # license plate
}


def camera(direction):
    d = np.asarray(direction, float); d /= np.linalg.norm(d)
    up = np.array([0.0, 0.0, 1.0])
    right = np.cross(up, d); right /= np.linalg.norm(right)
    vertical = np.cross(d, right)
    return right, vertical, d


def render_view(M, direction, size=(640, 340), center=(0.0, 0.0, 0.60), scale=125.0):
    right, up, d = camera(direction)
    p = M["p"]
    I = M["idx"].astype(int)
    T = np.ascontiguousarray(p[I])
    r = M["v"]["role"][I[:, 0]]
    Q = T - np.asarray(center)
    S = np.stack([size[0] / 2.0 + (Q @ right) * scale, size[1] / 2.0 - (Q @ up) * scale, Q @ d], axis=2)

    # Smooth vertex-averaged normals with face-normal fallback
    vn = M["v"]["nor"][I].astype(np.float64).mean(axis=1)
    nlen = np.linalg.norm(vn, axis=1, keepdims=True)
    fn = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    flen = np.linalg.norm(fn, axis=1, keepdims=True)
    N = np.where(nlen > 1e-6, vn / np.maximum(nlen, 1e-6), fn / np.maximum(flen, 1e-9))

    light = d * 0.62 + up * 0.58 - right * 0.30
    light /= np.linalg.norm(light)
    half_v = light + d; half_v /= np.linalg.norm(half_v)

    shade = 0.38 + 0.58 * np.abs(N @ light)
    spec = np.power(np.abs(N @ half_v), 22.0) * 42.0
    col = np.array([ROLE_COLORS.get(int(k), (140, 140, 140)) for k in r], dtype=np.float64)
    emissive = np.isin(r, [8, 9, 13]).astype(np.float64)[:, None] * 35.0
    rgb = np.clip(col * shade[:, None] + spec[:, None] + emissive, 0, 255)
    img, _ = geo.raster(S, rgb, *size)
    return Image.fromarray(img)


def label_tile(im, title, subtitle):
    out = Image.new("RGB", (im.width, im.height + 44), (245, 246, 249))
    out.paste(im, (0, 44))
    d = ImageDraw.Draw(out)
    d.text((10, 6), title, fill=(20, 24, 30), font=font(14))
    d.text((10, 24), subtitle, fill=(85, 92, 104), font=font(11))
    return out


def make_grid(pairs, out_path, gap=10):
    tw = pairs[0][0].width
    th = pairs[0][0].height
    W = tw * 2 + gap * 3
    H = len(pairs) * th + (len(pairs) + 1) * gap
    canvas = Image.new("RGB", (W, H), (232, 235, 240))
    for row, (left, right) in enumerate(pairs):
        y = gap + row * (th + gap)
        canvas.paste(left, (gap, y))
        canvas.paste(right, (tw + gap * 2, y))
    canvas.save(out_path)


def main():
    out_dir = MODEL_DIR / "renders"
    out_dir.mkdir(parents=True, exist_ok=True)

    B_near = parse(FIXED_DIR / "car8.bin")
    A_near = parse(MODEL_DIR / "bin" / "car8.bin")
    B_far = parse(FIXED_DIR / "far8.bin")
    A_far = parse(MODEL_DIR / "bin" / "far8.bin")

    # 1. Near exterior before/after (Front 3/4, Driver-left Side, Rear 3/4)
    views = [
        ("Front 3/4 (near)", (0.58, -0.78, 0.28), (0.0, -0.05, 0.60), 125.0),
        ("Driver-left Side (near)", (1.0, 0.0, 0.0), (0.0, -0.05, 0.60), 122.0),
        ("Rear 3/4 (near)", (0.58, 0.78, 0.28), (0.0, 0.05, 0.60), 125.0),
    ]
    rows = []
    for title, dvec, ctr, sc in views:
        im_b = label_tile(render_view(B_near, dvec, (640, 320), ctr, sc),
                          f"BEFORE (fixed baseline) - {title}",
                          f"verts={len(B_near['v'])}, tris={len(B_near['idx'])} | Same camera & lighting")
        im_a = label_tile(render_view(A_near, dvec, (640, 320), ctr, sc),
                          f"AFTER (appearance milestone) - {title}",
                          f"verts={len(A_near['v'])}, tris={len(A_near['idx'])} | Same camera & lighting")
        rows.append((im_b, im_a))
    make_grid(rows, out_dir / "before_after_near.png")

    # 2. Close-up details: FL wheel/caliper, Canopy side-window frame, Rear exhaust/diffuser/rain-light
    details = [
        ("FL Wheel, Forged Rim & Caliper (near)", (1.0, -0.10, 0.08), (0.95, -1.465, 0.36), 400.0),
        ("Canopy Glass & Side Window Frame (near)", (0.92, -0.25, 0.28), (0.25, -0.20, 0.72), 240.0),
        ("Rear Exhausts, Diffuser & FIA Rain Light (near)", (0.22, 0.96, 0.14), (0.0, 2.30, 0.36), 270.0),
    ]
    drows = []
    for title, dvec, ctr, sc in details:
        im_b = label_tile(render_view(B_near, dvec, (640, 320), ctr, sc),
                          f"BEFORE - {title}", "Same camera & lighting")
        im_a = label_tile(render_view(A_near, dvec, (640, 320), ctr, sc),
                          f"AFTER - {title}", "Same camera & lighting")
        drows.append((im_b, im_a))
    make_grid(drows, out_dir / "before_after_details.png")

    # 3. Far LOD before/after
    fviews = [
        ("Front 3/4 (far LOD)", (0.58, -0.78, 0.28), (0.0, -0.05, 0.60), 125.0),
        ("Driver-left Side (far LOD)", (1.0, 0.0, 0.0), (0.0, -0.05, 0.60), 122.0),
    ]
    frows = []
    for title, dvec, ctr, sc in fviews:
        im_b = label_tile(render_view(B_far, dvec, (640, 320), ctr, sc),
                          f"BEFORE (far baseline) - {title}",
                          f"verts={len(B_far['v'])}, tris={len(B_far['idx'])} | Same camera & lighting")
        im_a = label_tile(render_view(A_far, dvec, (640, 320), ctr, sc),
                          f"AFTER (far milestone) - {title}",
                          f"verts={len(A_far['v'])}, tris={len(A_far['idx'])} | Same camera & lighting")
        frows.append((im_b, im_a))
    make_grid(frows, out_dir / "before_after_far.png")
    print("Rendered before_after_near.png, before_after_details.png, before_after_far.png")
    # 4. Cockpit interior cutaway (hide role 2 canopy glass to inspect new LMH interior)
    def hide_glass(M):
        I = M["idx"].astype(int)
        keep = M["v"]["role"][I[:, 0]] != 2
        return dict(M, idx=M["idx"][keep])
    im_ib = label_tile(render_view(hide_glass(B_near), (0.62, -0.55, 0.56), (640, 340), (0.0, -0.15, 0.58), 235.0),
                       "BEFORE (canopy glass hidden) - Cockpit Interior", "No interior geometry in baseline")
    im_ia = label_tile(render_view(hide_glass(A_near), (0.62, -0.55, 0.56), (640, 340), (0.0, -0.15, 0.58), 235.0),
                       "AFTER (canopy glass hidden) - LMH Cockpit Interior", "Tub, bucket seat (+X left), dash, butterfly steer, roll-cage")
    make_grid([(im_ib, im_ia)], out_dir / "before_after_interior.png")
    print("Rendered before_after_interior.png")



if __name__ == "__main__":
    main()
