#!/usr/bin/env python3
"""Compose side-by-side before/after comparison PNGs."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw

tmp = Path(sys.argv[1])
out = Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)

pairs = [
    ("near", "3q", "BMW E92 M3 near - 3/4 Front-Left (+X Driver Side)"),
    ("near", "side", "BMW E92 M3 near - Full Left Side Profile (+X)"),
    ("near", "rear_wheel", "BMW E92 M3 near - LR Wheelhouse / Caliper / Floor Cutout"),
    ("near", "cabin", "BMW E92 M3 near - Cabin Steering Wheel (+X LHD, roof/glass hidden)"),
    ("far",  "3q", "BMW E92 M3 far - 3/4 Front-Left (+X Driver Side)"),
    ("far",  "side", "BMW E92 M3 far - Full Left Side Profile (+X)"),
]
for lod, view, title in pairs:
    b = Image.open(tmp / f"before_{lod}_{view}.png").convert("RGB")
    a = Image.open(tmp / f"after_{lod}_{view}.png").convert("RGB")
    w, h = b.size
    bar = 30
    canvas = Image.new("RGB", (w * 2 + 8, h + bar), (24, 26, 30))
    canvas.paste(b, (0, bar))
    canvas.paste(a, (w + 8, bar))
    dr = ImageDraw.Draw(canvas)
    dr.text((10, 8), f"BEFORE (Original) | {title}", fill=(230, 230, 230))
    dr.text((w + 18, 8), f"AFTER (M1 Cosmetic) | {title}", fill=(160, 240, 180))
    canvas.save(out / f"compare_{lod}_{view}.png")
    print("WROTE", out / f"compare_{lod}_{view}.png")
