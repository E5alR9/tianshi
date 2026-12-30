#!/usr/bin/env python3
"""Compose clean before/after comparison sheets for M2 handoff."""
import argparse
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

def load_font(size):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def compose_pair(before_path: Path, after_path: Path, out_path: Path, title: str):
    im_b = Image.open(before_path).convert("RGB")
    im_a = Image.open(after_path).convert("RGB")
    w, h = im_b.size
    pad, header = 16, 48
    canvas = Image.new("RGB", (w * 2 + pad * 3, h + header + pad * 2), (24, 26, 30))
    canvas.paste(im_b, (pad, header + pad))
    canvas.paste(im_a, (w + pad * 2, header + pad))
    draw = ImageDraw.Draw(canvas)
    f_title = load_font(20)
    f_lbl = load_font(16)
    draw.text((pad, 14), title, fill=(235, 240, 245), font=f_title)
    draw.rectangle((pad + 10, header + pad + 10, pad + 195, header + pad + 38), fill=(18, 20, 24))
    draw.text((pad + 18, header + pad + 15), "BEFORE (M1 / V1)", fill=(230, 175, 110), font=f_lbl)
    draw.rectangle((w + pad * 2 + 10, header + pad + 10, w + pad * 2 + 230, header + pad + 38), fill=(18, 20, 24))
    draw.text((w + pad * 2 + 18, header + pad + 15), "AFTER (M2 E92 Rebuild)", fill=(125, 225, 155), font=f_lbl)
    canvas.save(out_path)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    a = ap.parse_args()
    a.out_dir.mkdir(parents=True, exist_ok=True)
    specs = [
        ("near", "front34", "BMW E92 M3 (near) - Front 3/4 Comparison"),
        ("near", "side",    "BMW E92 M3 (near) - Side Profile Comparison"),
        ("near", "rear34",  "BMW E92 M3 (near) - Rear 3/4 Comparison"),
        ("far",  "front34", "BMW E92 M3 (far) - Front 3/4 Comparison"),
        ("far",  "side",    "BMW E92 M3 (far) - Side Profile Comparison"),
    ]
    for lod, view, title in specs:
        compose_pair(
            a.raw_dir / f"m1_{lod}_{view}.png",
            a.raw_dir / f"m2_{lod}_{view}.png",
            a.out_dir / f"compare_{lod}_{view}.png",
            title,
        )
    print("Composed", len(specs), "comparison sheets into", a.out_dir)

if __name__ == "__main__":
    main()
