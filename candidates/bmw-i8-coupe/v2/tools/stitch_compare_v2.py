"""Stitch v1/v2 same-camera same-light raw renders into side-by-side comparison PNGs."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

RAW = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()
OUT.mkdir(parents=True, exist_ok=True)

try:
    font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 16)
except Exception:
    font = ImageFont.load_default()

for vname in ('34_front', 'side', 'wheel_closeup'):
    im1 = Image.open(RAW / f'v1_{vname}.png').convert('RGB')
    im2 = Image.open(RAW / f'v2_{vname}.png').convert('RGB')
    W, H = im1.size
    comb = Image.new('RGB', (W * 2 + 8, H + 32), (24, 30, 42))
    comb.paste(im1, (0, 32))
    comb.paste(im2, (W + 8, 32))
    dr = ImageDraw.Draw(comb)
    dr.text((14, 7), f"BEFORE (v1 original) - {vname}", fill=(235, 240, 248), font=font)
    dr.text((W + 22, 7), f"AFTER (v2 fixed) - {vname}", fill=(120, 225, 190), font=font)
    comb.save(OUT / f'v2_compare_{vname}.png')
print("[stitch_compare_v2] saved 3 comparison PNGs to", OUT)
