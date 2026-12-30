"""Compose:
1. Item-7 Before/After 4-view comparison sheet (candidates/bmw-m8-f92/stage2/renders/compare_before_after_4view.png)
2. Private-handoff Blueprint 4-view overlay (/workspace/tianshi/private-handoff/bmw-m8-f92/stage2/reference/overlay_stage2_4view.png)
3. Repo-safe Orthographic Dimension Alignment sheet (candidates/bmw-m8-f92/stage2/renders/ortho_dimensions_4view.png)
Runs inside Blender python (uses bpy.data.images + numpy, zero external PIL dependency).
"""
import bpy
import numpy as np
from pathlib import Path

ROOT = Path('/workspace/tianshi/bmw-m8')
SRC = ROOT / 'source/extracted'
REND = ROOT / 'candidates/bmw-m8-f92/stage2/renders'
PH_BP = Path('/workspace/tianshi/private-handoff/bmw-m8-f92/blueprints/bmw_m8_f92_2019_blueprint.jpg')
PH_REF = Path('/workspace/tianshi/private-handoff/bmw-m8-f92/stage2/reference')
PH_REF.mkdir(parents=True, exist_ok=True)


def load_rgba(path):
    img = bpy.data.images.load(str(path), check_existing=False)
    w, h = img.size
    arr = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(arr)
    bpy.data.images.remove(img)
    # Blender stores bottom-to-top; flip to top-to-bottom (H, W, 4)
    return arr.reshape(h, w, 4)[::-1].copy()


def save_rgba(path, arr):
    h, w, _ = arr.shape
    img = bpy.data.images.new(Path(path).name, width=w, height=h, alpha=True)
    img.pixels.foreach_set(np.clip(arr[::-1], 0.0, 1.0).ravel())
    img.filepath_raw = str(path)
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)


# 1. Before/After 4-view comparison (2 columns: BEFORE | AFTER, 4 rows: front, rear, side, top)
views = ['front', 'rear', 'side', 'top']
pad = 12
bw, bh = 850, 540
grid_w = bw * 2 + pad * 3
grid_h = bh * 4 + pad * 5
canvas = np.full((grid_h, grid_w, 4), [0.08, 0.09, 0.11, 1.0], dtype=np.float32)
for row, v in enumerate(views):
    bef = load_rgba(SRC / f'{v}.png')
    aft = load_rgba(REND / f'stage2_{v}.png')
    y0 = pad + row * (bh + pad)
    canvas[y0:y0 + bh, pad:pad + bw] = bef
    canvas[y0:y0 + bh, pad * 2 + bw:pad * 2 + bw * 2] = aft
    # Thin colored top bar: amber for BEFORE, cyan-green for AFTER
    canvas[y0:y0 + 5, pad:pad + bw] = [0.90, 0.55, 0.18, 1.0]
    canvas[y0:y0 + 5, pad * 2 + bw:pad * 2 + bw * 2] = [0.18, 0.80, 0.65, 1.0]
save_rgba(REND / 'compare_before_after_4view.png', canvas)


# Helper: composite transparent ortho render onto target canvas at (cx, cy) center with silhouette edge highlight
def blend_ortho(dst, src, x0, y0, alpha_scale=0.58, edge_col=(0.0, 0.82, 1.0)):
    sh, sw, _ = src.shape
    dh, dw, _ = dst.shape
    # Clip bounds
    dx0, dy0 = max(0, x0), max(0, y0)
    dx1, dy1 = min(dw, x0 + sw), min(dh, y0 + sh)
    sx0, sy0 = dx0 - x0, dy0 - y0
    sx1, sy1 = sx0 + (dx1 - dx0), sy0 + (dy1 - dy0)
    if dx1 <= dx0 or dy1 <= dy0:
        return
    patch = src[sy0:sy1, sx0:sx1]
    a = patch[:, :, 3:4] * alpha_scale
    dst[dy0:dy1, dx0:dx1, :3] = dst[dy0:dy1, dx0:dx1, :3] * (1.0 - a) + patch[:, :, :3] * a
    # Silhouette edge detection on alpha channel
    mask = patch[:, :, 3] > 0.35
    edge = np.zeros_like(mask)
    edge[1:-1, 1:-1] = mask[1:-1, 1:-1] & (
        ~mask[:-2, 1:-1] | ~mask[2:, 1:-1] | ~mask[1:-1, :-2] | ~mask[1:-1, 2:]
    )
    dst[dy0:dy1, dx0:dx1, :3][edge] = edge_col


def find_bp_view_box(bp_gray, x0, x1, y0, y1):
    sub = bp_gray[y0:y1, x0:x1] < 0.78
    ys, xs = np.where(sub)
    return int(x0 + xs.min()), int(x0 + xs.max()), int(y0 + ys.min()), int(y0 + ys.max())


# 2. Blueprint 4-view overlay (strictly in private-handoff!)
bp = load_rgba(PH_BP)
bp_gray = bp[:, :, :3].mean(axis=2)
# Measured exact pixel scale: 4.867 m = 800 px -> 6.08375 mm/px (matches our ortho renders!)
# Ortho render dimensions:
# ortho_side: 900x360, scale=5.475375 m -> 1 m = 164.3723 px. Car center z=0.681 is at row 180 -> z=0 (ground) is at row 180 + 0.681*164.3723 = 291.94.
# ortho_front/rear: 450x360, scale=2.7376875 m -> 1 m = 164.3723 px. z=0 is at row 291.94.
# ortho_top: 900x420, scale=5.475375 m -> 1 m = 164.3723 px.
o_side = load_rgba(REND / 'ortho_side.png')
o_top = load_rgba(REND / 'ortho_top.png')[::-1, ::-1].copy()  # nose left (-Y -> -X image)
o_front = load_rgba(REND / 'ortho_front.png')
o_rear = load_rgba(REND / 'ortho_rear.png')

# Side view on blueprint: sx0=25, sx1=825, ground_y=311.5 (y=0..350, x=10..840)
# Top view on blueprint: x=10..840, y=420..820
# Front view on blueprint: x=860..1265, y=40..350
# Rear view on blueprint: x=860..1265, y=420..780
# Exact measured blueprint car-body & ground-line coordinates (excluding dimension arrows/text):
# Side view: nose x=25, tail x=825 (800 px = 4867 mm), roof y=87, tyre ground y=312
# Top view: nose x=25, tail x=825, body y=422..773 (center y=597)
# Front view: center x=1054, tyre ground y=312
# Rear view: center x=1054, tyre ground y=741
sx0, sx1, sy0, sy1 = 25, 825, 87, 312
tx0, tx1, ty0, ty1 = 25, 825, 422, 773
fx0, fx1, fy0, fy1 = 878, 1230, 87, 312
rx0, rx1, ry0, ry1 = 878, 1230, 516, 741

overlay = bp.copy()
# Align side view by exact ground line (sy1) and longitudinal center ((sx0+sx1)/2)
px_per_m = 900.0 / 5.475375
ground_row_in_ortho = int(round(180 + 0.681 * px_per_m))
blend_ortho(overlay, o_side, int(round((sx0 + sx1) / 2 - 450)), int(round(sy1 - ground_row_in_ortho)))
blend_ortho(overlay, o_top, int(round((tx0 + tx1) / 2 - 450)), int(round((ty0 + ty1) / 2 - 210)))
blend_ortho(overlay, o_front, int(round((fx0 + fx1) / 2 - 225)), int(round(fy1 - ground_row_in_ortho)))
blend_ortho(overlay, o_rear, int(round((rx0 + rx1) / 2 - 225)), int(round(ry1 - ground_row_in_ortho)))

# Draw reference ground line (red) and front/rear axle vertical lines (green) on side view
scx = int(round((sx0 + sx1) / 2))
yf_px = int(round(scx - 1.4835 * px_per_m))
yr_px = int(round(scx + 1.3435 * px_per_m))
overlay[sy1 - 1:sy1 + 1, sx0 - 15:sx1 + 15, :3] = [1.0, 0.2, 0.2]
overlay[sy0 - 10:sy1 + 15, yf_px - 1:yf_px + 1, :3] = [0.1, 0.9, 0.2]
overlay[sy0 - 10:sy1 + 15, yr_px - 1:yr_px + 1, :3] = [0.1, 0.9, 0.2]
save_rgba(PH_REF / 'overlay_stage2_4view.png', overlay)

# 3. Repo-safe Orthographic Dimension Alignment chart (no third-party pixels!)
chart = np.full((820, 1400, 4), [0.06, 0.08, 0.12, 1.0], dtype=np.float32)
# Subtle 100mm grid (16.437 px)
step = int(round(0.1 * px_per_m))
chart[::step, :, :3] += 0.025
chart[:, ::step, :3] += 0.025
blend_ortho(chart, o_side, 30, 30, alpha_scale=0.95, edge_col=(0.2, 0.85, 1.0))
blend_ortho(chart, o_top, 30, 390, alpha_scale=0.95, edge_col=(0.2, 0.85, 1.0))
blend_ortho(chart, o_front, 940, 30, alpha_scale=0.95, edge_col=(0.2, 0.85, 1.0))
blend_ortho(chart, o_rear, 940, 420, alpha_scale=0.95, edge_col=(0.2, 0.85, 1.0))
# Ground lines & axle lines on clean chart
g_side = 30 + ground_row_in_ortho
chart[g_side - 1:g_side + 1, 20:930, :3] = [1.0, 0.3, 0.25]
chart[30 + ground_row_in_ortho - 1:30 + ground_row_in_ortho + 1, 940:1390, :3] = [1.0, 0.3, 0.25]
chart[420 + ground_row_in_ortho - 1:420 + ground_row_in_ortho + 1, 940:1390, :3] = [1.0, 0.3, 0.25]
c_mid = 30 + 450
for x_ax in [int(round(c_mid - 1.4835 * px_per_m)), int(round(c_mid + 1.3435 * px_per_m))]:
    chart[40:780, x_ax - 1:x_ax + 1, :3] = [0.2, 0.9, 0.4]
save_rgba(REND / 'ortho_dimensions_4view.png', chart)
print('COMPOSE_OK', dict(side=(sx0, sx1, sy0, sy1), top=(tx0, tx1, ty0, ty1), front=(fx0, fx1, fy0, fy1), rear=(rx0, rx1, ry0, ry1)))
