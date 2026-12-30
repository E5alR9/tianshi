#!/usr/bin/env python3
"""Composite Before/After comparisons and Blueprint Side-View Overlay (ground line Z=0 + wheelbase 2620mm)."""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

REPO = Path('/workspace/tianshi/huracan-evo/repo')
TMP  = Path('/tmp/he_renders')
OUT  = REPO / 'candidates/huracan-evo/renders'
OUT.mkdir(parents=True, exist_ok=True)
BP   = Path('/workspace/tianshi/private-handoff/huracan-evo/v1-appearance/references/huracan_lb724_blueprint.png')

def label_img(im, text, color=(255, 255, 255)):
    im = im.copy()
    d = ImageDraw.Draw(im)
    d.rectangle([8, 8, 360, 36], fill=(15, 18, 22))
    d.text((16, 15), text, fill=color)
    return im

# 1. Side-by-side Before vs After comparisons
for view, title in [
    ('front34', 'Front 3/4'),
    ('rear34',  'Rear 3/4'),
    ('side',    'Side Profile'),
]:
    a = label_img(Image.open(TMP / f'base_{view}.png').convert('RGB'), f'BEFORE (Baseline car13) - {title}', (255, 180, 120))
    b = label_img(Image.open(TMP / f'v1_{view}.png').convert('RGB'),   f'AFTER (v1-appearance) - {title}',   (140, 255, 140))
    W, H = a.size
    canvas = Image.new('RGB', (W * 2 + 6, H), (40, 44, 52))
    canvas.paste(a, (0, 0))
    canvas.paste(b, (W + 6, 0))
    canvas.save(OUT / f'compare_{view}.png')

# 2. Straight Front & Rear of v1
for view, title in [('front', 'v1-appearance Straight Front (W=2236mm w/ mirrors)'),
                    ('rear',  'v1-appearance Straight Rear (Diffuser + Twin Exhausts + EVO LEDs)')]:
    im = label_img(Image.open(TMP / f'v1_{view}.png').convert('RGB'), title, (140, 255, 140))
    im.save(OUT / f'v1_{view}.png')

# 3. Blueprint Side-View Overlay (aligned by ground line Z=0 & wheelbase 2620mm)
# In our ortho side render (1200x480, ortho_scale=5.2m, cam target=(0, 0, 0.58), looking from +X toward -X):
# Horizontal span = 5.2m across 1200px => px_per_m = 1200 / 5.2 = 230.7692 px/m
# Vertical span = 5.2 * (480/1200) = 2.08m centered at Z = 0.58m => Z=0 is at y_ground = 240 + 0.58 * 230.7692 = 373.85 px
# Wheelbase 2.62m = 604.62 px; front axle (Y=-1.31) is on left/right: looking from +X toward -X with +Z up,
# camera right is +Y (rear), camera left is -Y (front)!
# So front axle (-1.31m) -> x_front = 600 - 1.31 * 230.7692 = 297.69 px
#    rear  axle (+1.31m) -> x_rear  = 600 + 1.31 * 230.7692 = 902.31 px
render_side = Image.open(TMP / 'v1_side.png').convert('RGBA')
RW, RH = render_side.size
px_per_m = RW / 5.2
x_front = RW / 2.0 - 1.31 * px_per_m
x_rear  = RW / 2.0 + 1.31 * px_per_m
y_ground = RH / 2.0 + 0.58 * px_per_m
y_roof   = y_ground - 1.165 * px_per_m

bp_full = Image.open(BP).convert('RGB')
# Top-left side view in huracan_lb724_blueprint.png (770x433) faces LEFT (front on left, rear on right), matching our render!
# Crop the top-left side view region cleanly
crop = bp_full.crop((0, 50, 315, 190))
arr = np.array(crop)
# Detect non-white car silhouette pixels to align ground line & overall car length (4520mm) / wheelbase (2620mm)
gray = arr.mean(axis=2)
mask = gray < 225
ys, xs = np.where(mask)
# Find car bottom (ground line) and left/right nose/tail extent (ignoring scale bar below y>118)
car_mask = mask.copy()
car_mask[115:, :] = False
ys, xs = np.where(car_mask)
bp_xmin, bp_xmax = int(xs.min()), int(xs.max())
bp_ymin, bp_ymax = int(ys.min()), int(ys.max())
bp_len_px = bp_xmax - bp_xmin
# Scale blueprint so its 4.520 m length matches 4.520 * px_per_m in render coordinates
target_len_px = 4.520 * px_per_m
scale = target_len_px / bp_len_px
bp_crop_car = crop.crop((bp_xmin, bp_ymin, bp_xmax + 1, bp_ymax + 1))
new_w = int(round(bp_crop_car.width * scale))
new_h = int(round(bp_crop_car.height * scale))
bp_scaled = bp_crop_car.resize((new_w, new_h), Image.Resampling.LANCZOS).convert('RGBA')
# Make light background transparent & tint blueprint lines cyan for crisp overlay
bp_arr = np.array(bp_scaled)
bg = (bp_arr[:,:,0] > 230) & (bp_arr[:,:,1] > 230) & (bp_arr[:,:,2] > 230)
bp_arr[bg, 3] = 0
bp_arr[~bg, 3] = 135
# Tint blueprint slightly cyan so it contrasts cleanly against lime-green model
bp_arr[~bg, 0] = np.clip(bp_arr[~bg, 0] * 0.65, 0, 255).astype(np.uint8)
bp_arr[~bg, 1] = np.clip(bp_arr[~bg, 1] * 0.95 + 40, 0, 255).astype(np.uint8)
bp_arr[~bg, 2] = np.clip(bp_arr[~bg, 2] * 1.15 + 60, 0, 255).astype(np.uint8)
bp_overlay = Image.fromarray(bp_arr, 'RGBA')

# Align front nose at Y = -2.2707 m -> x_nose = RW/2 - 2.2707 * px_per_m; bottom aligned to y_ground!
x_nose = int(round(RW / 2.0 - 2.2707 * px_per_m))
y_top  = int(round(y_ground - new_h))
comp = render_side.copy()
comp.alpha_composite(bp_overlay, (x_nose, y_top))
comp_rgb = comp.convert('RGB')
d = ImageDraw.Draw(comp_rgb)
# Draw ground line (Z=0), roof height line (Z=1165mm), and front/rear axle vertical lines (WB=2620mm)
d.line([(0, y_ground), (RW, y_ground)], fill=(255, 220, 40), width=2)
d.line([(0, y_roof), (RW, y_roof)], fill=(120, 220, 255), width=1)
d.line([(x_front, 50), (x_front, RH - 30)], fill=(255, 90, 90), width=2)
d.line([(x_rear,  50), (x_rear,  RH - 30)], fill=(255, 90, 90), width=2)
# Wheelbase dimension arrow
d.line([(x_front, y_ground + 24), (x_rear, y_ground + 24)], fill=(255, 90, 90), width=2)
d.rectangle([8, 8, 660, 38], fill=(15, 18, 22))
d.text((16, 15), 'Huracan EVO v1-appearance vs LB724 Blueprint (Ground Z=0, WB=2620mm, H=1165mm)', fill=(255, 255, 255))
d.text((int((x_front + x_rear)/2) - 60, int(y_ground) + 28), 'Wheelbase = 2620 mm', fill=(255, 120, 120))
d.text((14, int(y_ground) - 16), 'Ground Z = 0', fill=(255, 220, 40))
d.text((14, int(y_roof) - 16), 'Roof H = 1165 mm', fill=(120, 220, 255))
comp_rgb.save(OUT / 'blueprint_overlay_side.png')
print('Saved all comparison renders and blueprint_overlay_side.png to', OUT)
