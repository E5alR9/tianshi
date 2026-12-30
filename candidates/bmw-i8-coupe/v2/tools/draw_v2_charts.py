"""Draw v1 vs v2 compression envelope & arch preservation comparison chart using Pillow."""
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

V2 = Path(sys.argv[1]).resolve()
qa = json.loads((V2 / 'data' / 'v2_qa_summary.json').read_text())
OUT = V2 / 'images'
OUT.mkdir(parents=True, exist_ok=True)

W, H = 1100, 560
im = Image.new('RGB', (W, H), (250, 251, 253))
dr = ImageDraw.Draw(im)

try:
    f_title = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 20)
    f_sub   = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 13)
    f_lbl   = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 13)
    f_val   = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 12)
except Exception:
    f_title = f_sub = f_lbl = f_val = ImageFont.load_default()

dr.text((36, 20), "BMW i8 Coupe (2014) v2 vs v1: Wheel-Arch Compression Envelope (Zero Outer Arch Change)", fill=(22, 30, 46), font=f_title)
dr.text((36, 48), "C-kernel exact sweep (19 Ackermann steer angles on F, 0 deg on R) | Outer visible arch drift <= 0.005 mm across all LODs", fill=(85, 95, 115), font=f_sub)

# Build bars for FL & RL across near, mid, far
env = {(r['lod'], r['wheel']): r for r in qa['envelope_summary']}
groups = [
    ('Front (FL/FR)\nnear', 'near', 'FL'),
    ('Front (FL/FR)\nmid',  'mid',  'FL'),
    ('Front (FL/FR)\nfar',  'far',  'FL'),
    ('Rear (RL/RR)\nnear',  'near', 'RL'),
    ('Rear (RL/RR)\nmid',   'mid',  'RL'),
    ('Rear (RL/RR)\nfar',   'far',  'RL'),
]

x0, y0, pw, ph = 80, 95, 960, 360
ymax = 75.0
# Grid lines
for val in range(0, 76, 10):
    yy = y0 + ph - int(val / ymax * ph)
    dr.line([(x0, yy), (x0 + pw, yy)], fill=(226, 231, 238), width=1)
    dr.text((x0 - 44, yy - 7), f"{val}mm", fill=(90, 100, 115), font=f_val)

# Axis
dr.line([(x0, y0), (x0, y0 + ph), (x0 + pw, y0 + ph)], fill=(60, 70, 88), width=2)

# Separator between Front and Rear
sep_x = x0 + pw // 2
dr.line([(sep_x, y0), (sep_x, y0 + ph)], fill=(180, 188, 200), width=2)

gw = pw / len(groups)
bw = 42
for i, (label, lod, w) in enumerate(groups):
    r = env[(lod, w)]
    v1 = r['v1_min_compression_mm']
    v2 = r['v2_min_compression_mm']
    gain = r['gain_mm']
    cx = int(x0 + (i + 0.5) * gw)

    # v1 bar (muted slate)
    h1 = int(v1 / ymax * ph)
    dr.rectangle([cx - bw - 4, y0 + ph - h1, cx - 4, y0 + ph], fill=(155, 168, 188), outline=(100, 115, 138))
    dr.text((cx - bw - 2, y0 + ph - h1 - 16), f"{v1:.1f}", fill=(70, 80, 98), font=f_val)

    # v2 bar (BMW i blue for front, teal-green for rear)
    col = (22, 118, 210) if w == 'FL' else (18, 148, 118)
    h2 = int(v2 / ymax * ph)
    dr.rectangle([cx + 4, y0 + ph - h2, cx + bw + 4, y0 + ph], fill=col, outline=(15, 65, 95))
    dr.text((cx + 5, y0 + ph - h2 - 16), f"{v2:.1f}", fill=col, font=f_lbl)
    dr.text((cx + 3, y0 + ph - h2 - 32), f"(+{gain:.1f})", fill=(20, 120, 60), font=f_val)

    # X label
    for li, line in enumerate(label.split('\n')):
        dr.text((cx - 42, y0 + ph + 10 + li * 16), line, fill=(35, 45, 60), font=f_val)

# Legend
lx, ly = 80, 512
dr.rectangle([lx, ly, lx + 18, ly + 14], fill=(155, 168, 188), outline=(100, 115, 138))
dr.text((lx + 24, ly), "v1 (before fix: B_ARCH inner return droop)", fill=(50, 60, 75), font=f_val)
dr.rectangle([lx + 310, ly, lx + 328, ly + 14], fill=(22, 118, 210))
dr.text((lx + 334, ly), "v2 Front (64.30 mm, +13.3..15.4 mm)", fill=(22, 118, 210), font=f_val)
dr.rectangle([lx + 610, ly, lx + 628, ly + 14], fill=(18, 148, 118))
dr.text((lx + 634, ly), "v2 Rear (44.94 mm, +8.0..9.1 mm, A_SIDE ceiling)", fill=(18, 148, 118), font=f_val)

im.save(OUT / 'v2_envelope_comparison.png')
print("[draw_v2_charts] saved", OUT / 'v2_envelope_comparison.png')
