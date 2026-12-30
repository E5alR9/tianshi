#!/usr/bin/env python3
"""Render same-camera, same-lighting 3-column before/after comparison images for PULSE LM Sub-D Rebuild.
Compares Original Baseline (838c862) / Prev Milestone (230427a) / New From-Scratch Sub-D,
plus close-ups of rear intake scoop, door lower crease, A-pillar area, far LOD, and SCALE_TO_LMH preview."""
import subprocess
import sys
import tempfile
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
    1:  (240, 42, 126),
    2:  (26, 44, 70),
    3:  (56, 60, 68),
    4:  (42, 46, 56),
    5:  (28, 28, 34),
    6:  (212, 220, 230),
    7:  (148, 154, 164),
    8:  (205, 236, 255),
    9:  (242, 34, 24),
    10: (32, 34, 38),
    11: (116, 120, 126),
    12: (242, 74, 16),
    13: (255, 168, 20),
    16: (20, 22, 26),
    19: (46, 48, 54),
    25: (30, 34, 40),
    26: (224, 228, 234),
    27: (132, 140, 150),
    28: (230, 232, 236),
}


def load_git_bin(rev, rel_path):
    raw = subprocess.check_output(["git", "-C", str(REPO), "show", f"{rev}:{rel_path}"])
    with tempfile.NamedTemporaryFile(suffix=".bin") as tf:
        tf.write(raw)
        tf.flush()
        return parse(tf.name)


def camera(direction):
    d = np.asarray(direction, float); d /= np.linalg.norm(d)
    up = np.array([0.0, 0.0, 1.0])
    right = np.cross(up, d); right /= np.linalg.norm(right)
    vertical = np.cross(d, right)
    return right, vertical, d


def render_view(M, direction, size=(520, 270), center=(0.0, 0.0, 0.60), scale=108.0):
    right, up, d = camera(direction)
    p = M["p"]
    I = M["idx"].astype(int)
    T = np.ascontiguousarray(p[I])
    r = M["v"]["role"][I[:, 0]]
    Q = T - np.asarray(center)
    S = np.stack([size[0] / 2.0 + (Q @ right) * scale, size[1] / 2.0 - (Q @ up) * scale, Q @ d], axis=2)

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
    d.text((10, 6), title, fill=(20, 24, 30), font=font(13))
    d.text((10, 24), subtitle, fill=(85, 92, 104), font=font(11))
    return out


def make_grid(rows, out_path, gap=10):
    ncols = len(rows[0])
    tw = rows[0][0].width
    th = rows[0][0].height
    W = tw * ncols + gap * (ncols + 1)
    H = len(rows) * th + (len(rows) + 1) * gap
    canvas = Image.new("RGB", (W, H), (232, 235, 240))
    for r, row in enumerate(rows):
        y = gap + r * (th + gap)
        for c, tile in enumerate(row):
            x = gap + c * (tw + gap)
            canvas.paste(tile, (x, y))
    canvas.save(out_path)


def main():
    out_dir = MODEL_DIR / "renders"
    out_dir.mkdir(parents=True, exist_ok=True)

    B_near = parse(FIXED_DIR / "car8.bin")
    P_near = load_git_bin("230427a", "candidates/pulse-lm-model/bin/car8.bin")
    A_near = parse(MODEL_DIR / "bin" / "car8.bin")

    B_far = parse(FIXED_DIR / "far8.bin")
    P_far = load_git_bin("230427a", "candidates/pulse-lm-model/bin/far8.bin")
    A_far = parse(MODEL_DIR / "bin" / "far8.bin")

    # 1. Near 3-column comparison: Original Baseline / 230427a / New Sub-D
    views = [
        ("Front 3/4 (near)", (0.58, -0.78, 0.28), (0.0, -0.05, 0.60), 108.0),
        ("Driver-left Side (near)", (1.0, 0.0, 0.0), (0.0, -0.05, 0.60), 104.0),
        ("Rear 3/4 (near)", (0.58, 0.78, 0.28), (0.0, 0.05, 0.60), 108.0),
    ]
    rows = []
    for title, dvec, ctr, sc in views:
        t0 = label_tile(render_view(B_near, dvec, (520, 270), ctr, sc),
                        f"ORIGINAL BASELINE - {title}", f"verts={len(B_near['v'])}, tris={len(B_near['idx'])}")
        t1 = label_tile(render_view(P_near, dvec, (520, 270), ctr, sc),
                        f"PREV (230427a) - {title}", f"verts={len(P_near['v'])}, tris={len(P_near['idx'])}")
        t2 = label_tile(render_view(A_near, dvec, (520, 270), ctr, sc),
                        f"NEW SUB-D SHELL - {title}", f"verts={len(A_near['v'])}, tris={len(A_near['idx'])}")
        rows.append((t0, t1, t2))
    make_grid(rows, out_dir / "before_after_near.png")

    # 2. Required close-ups: Rear intake scoop, Door lower crease, A-pillar & side-window area
    closeups = [
        ("Rear Engine-Cover Intake Scoop & Dorsal Fin (near)", (0.52, -0.58, 0.50), (0.0, 0.55, 0.98), 250.0),
        ("Door Lower Aero Crease & Sidepod (near)", (0.94, -0.28, 0.16), (0.65, -0.05, 0.36), 250.0),
        ("A-Pillar & Side-Window Sill (near)", (0.96, -0.18, 0.18), (0.42, -0.30, 0.78), 310.0),
    ]
    crows = []
    for title, dvec, ctr, sc in closeups:
        t0 = label_tile(render_view(P_near, dvec, (640, 320), ctr, sc),
                        f"BEFORE (230427a) - {title}", "Same camera & lighting")
        t1 = label_tile(render_view(A_near, dvec, (640, 320), ctr, sc),
                        f"AFTER (Sub-D Shell) - {title}", "Same camera & lighting")
        crows.append((t0, t1))
    make_grid(crows, out_dir / "before_after_shell_closeups.png")

    # 3. Far LOD 3-column comparison
    fviews = [
        ("Front 3/4 (far LOD)", (0.58, -0.78, 0.28), (0.0, -0.05, 0.60), 108.0),
        ("Driver-left Side (far LOD)", (1.0, 0.0, 0.0), (0.0, -0.05, 0.60), 104.0),
    ]
    frows = []
    for title, dvec, ctr, sc in fviews:
        t0 = label_tile(render_view(B_far, dvec, (520, 270), ctr, sc),
                        f"ORIGINAL FAR - {title}", f"verts={len(B_far['v'])}, tris={len(B_far['idx'])}")
        t1 = label_tile(render_view(P_far, dvec, (520, 270), ctr, sc),
                        f"PREV FAR (230427a) - {title}", f"verts={len(P_far['v'])}, tris={len(P_far['idx'])}")
        t2 = label_tile(render_view(A_far, dvec, (520, 270), ctr, sc),
                        f"NEW SUB-D FAR - {title}", f"verts={len(A_far['v'])}, tris={len(A_far['idx'])}")
        frows.append((t0, t1, t2))
    make_grid(frows, out_dir / "before_after_far.png")

    # 4. Optional SCALE_TO_LMH=ON preview (side-by-side OFF vs ON)
    lmh_bin = Path("/tmp/pulse-lm-lmh-preview/bin/car8.bin")
    if lmh_bin.exists():
        L_near = parse(lmh_bin)
        lsz = (L_near["p"].max(0) - L_near["p"].min(0)) * 1000.0
        asz = (A_near["p"].max(0) - A_near["p"].min(0)) * 1000.0
        pviews = [
            ("Front 3/4", (0.58, -0.78, 0.28), (0.0, -0.05, 0.60), 120.0),
            ("Front Elevation", (0.0, -1.0, 0.04), (0.0, 0.0, 0.60), 150.0),
        ]
        prows = []
        for title, dvec, ctr, sc in pviews:
            t0 = label_tile(render_view(A_near, dvec, (640, 320), ctr, sc),
                            f"SCALE_TO_LMH=OFF (Default Handoff) - {title}",
                            f"W={asz[0]:.0f} x L={asz[1]:.0f} x H={asz[2]:.0f} mm")
            t1 = label_tile(render_view(L_near, dvec, (640, 320), ctr, sc),
                            f"SCALE_TO_LMH=ON (Preview Only) - {title}",
                            f"W={lsz[0]:.0f} x L={lsz[1]:.0f} x H={lsz[2]:.0f} mm")
            prows.append((t0, t1))
        make_grid(prows, out_dir / "preview_scale_to_lmh.png")
        print("Rendered preview_scale_to_lmh.png")
    print("Rendered before_after_near.png, before_after_shell_closeups.png, before_after_far.png")


if __name__ == "__main__":
    main()
