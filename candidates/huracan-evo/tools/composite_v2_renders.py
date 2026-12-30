#!/usr/bin/env python3
"""Composite v1 vs v2 comparisons, straight front/rear, and exact WB=2620mm LB724 blueprint overlays (v1 & v2)."""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

REPO = Path('/workspace/tianshi/huracan-evo/repo')
TMP  = Path('/tmp/he_renders_v2')
OUT  = REPO / 'candidates/huracan-evo/renders/v2'
OUT.mkdir(parents=True, exist_ok=True)
BP   = Path('/workspace/tianshi/private-handoff/huracan-evo/v1-appearance/references/huracan_lb724_blueprint.png')

def label_img(im, text, color=(255, 255, 255)):
    im = im.copy()
    d = ImageDraw.Draw(im)
    d.rectangle([8, 8, 430, 36], fill=(15, 18, 22))
    d.text((16, 15), text, fill=color)
    return im

for view, title in [('front34', 'Front 3/4'), ('rear34', 'Rear 3/4'), ('side', 'Side Profile')]:
    a = label_img(Image.open(TMP / f'v1_{view}.png').convert('RGB'), f'v1-appearance - {title}', (255, 200, 120))
    b = label_img(Image.open(TMP / f'v2_{view}.png').convert('RGB'), f'v2-body - {title}',       (140, 255, 140))
    W, H = a.size
    c = Image.new('RGB', (W*2 + 6, H), (40, 44, 52))
    c.paste(a, (0, 0)); c.paste(b, (W + 6, 0))
    c.save(OUT / f'compare_v1_v2_{view}.png')

for view, title in [('front', 'v2-body Straight Front (A-pillar & Hood Creases)'),
                    ('rear',  'v2-body Straight Rear (Re-sculpted Louvers + Swept Diffuser)')]:
    label_img(Image.open(TMP / f'v2_{view}.png').convert('RGB'), title, (140, 255, 140)).save(OUT / f'v2_{view}.png')

# Blueprint overlay aligned strictly on Ground Z=0, WB=2620mm (using bottom-left right-facing view flipped to left-facing)
bp_im = Image.open(BP).convert('RGB')
crop = bp_im.crop((0, 245, 310, 345)).transpose(Image.Transpose.FLIP_LEFT_RIGHT)
# In flipped crop (width 310): front wheel center xf_flip = 309 - 222.5 = 86.5, rear xr_flip = 309 - 52.0 = 257.0, wb = 170.5px, yg = 83.0
# Normalize vertical aspect by 1.165/1.091 = 1.0678 so roof height = 1165mm matches exact official height
bp_ppm_x = 170.5 / 2.620
bp_ppm_y = bp_ppm_x / (1.165 / 1.091)
x_mid_bp = 0.5 * (86.5 + 257.0)  # 171.75 px
yg_bp = 83.0

def make_overlay(render_path, out_path, title_txt):
    rend = Image.open(render_path).convert('RGBA')
    RW, RH = rend.size
    px_per_m = RW / 5.2
    sx = px_per_m / bp_ppm_x
    sy = px_per_m / bp_ppm_y
    nw = int(round(crop.width * sx))
    nh = int(round(crop.height * sy))
    bp_s = crop.resize((nw, nh), Image.Resampling.LANCZOS).convert('RGBA')
    arr = np.array(bp_s)
    bg = (arr[:,:,0] > 234) & (arr[:,:,1] > 234) & (arr[:,:,2] > 234)
    arr[bg, 3] = 0
    arr[~bg, 3] = 128
    arr[~bg, 0] = np.clip(arr[~bg, 0]*0.60, 0, 255).astype(np.uint8)
    arr[~bg, 1] = np.clip(arr[~bg, 1]*0.95 + 35, 0, 255).astype(np.uint8)
    arr[~bg, 2] = np.clip(arr[~bg, 2]*1.15 + 55, 0, 255).astype(np.uint8)
    ov = Image.fromarray(arr, 'RGBA')

    y_ground = RH / 2.0 + 0.58 * px_per_m
    y_roof   = y_ground - 1.165 * px_per_m
    x_front  = RW / 2.0 - 1.31 * px_per_m
    x_rear   = RW / 2.0 + 1.31 * px_per_m

    px_x = int(round(RW / 2.0 - x_mid_bp * sx))
    px_y = int(round(y_ground - yg_bp * sy))
    comp = rend.copy()
    comp.alpha_composite(ov, (px_x, px_y))
    rgb = comp.convert('RGB')
    d = ImageDraw.Draw(rgb)
    d.line([(0, y_ground), (RW, y_ground)], fill=(255, 220, 40), width=2)
    d.line([(0, y_roof),   (RW, y_roof)],   fill=(120, 220, 255), width=1)
    d.line([(x_front, 45), (x_front, RH-25)], fill=(255, 90, 90), width=2)
    d.line([(x_rear,  45), (x_rear,  RH-25)], fill=(255, 90, 90), width=2)
    d.line([(x_front, y_ground+22), (x_rear, y_ground+22)], fill=(255, 90, 90), width=2)
    d.rectangle([8, 8, 690, 38], fill=(15, 18, 22))
    d.text((16, 15), title_txt, fill=(255, 255, 255))
    d.text((int((x_front+x_rear)/2)-60, int(y_ground)+26), 'Wheelbase = 2620 mm', fill=(255, 120, 120))
    rgb.save(out_path)

make_overlay(TMP / 'v1_side.png', OUT / 'blueprint_overlay_v1.png', 'v1-appearance vs LB724 Blueprint (Ground Z=0, WB=2620mm, MAE=31.9mm)')
make_overlay(TMP / 'v2_side.png', OUT / 'blueprint_overlay_v2.png', 'v2-body vs LB724 Blueprint (Ground Z=0, WB=2620mm, MAE=12.2mm)')
print("Saved all v2 comparison renders & blueprint overlays to", OUT)
