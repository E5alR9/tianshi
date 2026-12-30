#!/usr/bin/env python3
import os, sys
from PIL import Image, ImageDraw

out_dir = sys.argv[1]
pairs = [
    ("near_front34",    "before_near_front34.png",    "after_near_front34.png",    "NEAR Front 3/4: M1 (Before) vs M2 (After)"),
    ("near_rear34",     "before_near_rear34.png",     "after_near_rear34.png",     "NEAR Rear 3/4: M1 (Before) vs M2 (After)"),
    ("near_side",       "before_near_side.png",       "after_near_side.png",       "NEAR Side: M1 (Before) vs M2 (After)"),
    ("near_wheel_front","before_near_wheel_front.png","after_near_wheel_front.png","NEAR Front Wheel & Caliper: M1 vs M2"),
    ("near_cabin_glass","before_near_cabin_glass.png","after_near_cabin_glass.png","NEAR Glass & Interior: M1 vs M2"),
    ("near_headlamp",   "before_near_headlamp_plate.png","after_near_headlamp_plate.png","NEAR Headlamps & Front Plate: M1 vs M2"),
    ("near_taillamp",   "before_near_taillamp_plate.png","after_near_taillamp_plate.png","NEAR Taillamps & Rear Plate: M1 vs M2"),
    ("far_front34",     "before_far_front34.png",     "after_far_front34.png",     "FAR Front 3/4: M1 (Before) vs M2 (After)"),
    ("far_rear34",      "before_far_rear34.png",      "after_far_rear34.png",      "FAR Rear 3/4: M1 (Before) vs M2 (After)"),
    ("far_side",        "before_far_side.png",        "after_far_side.png",        "FAR Side: M1 (Before) vs M2 (After)"),
    ("far_wheel_front", "before_far_wheel_front.png", "after_far_wheel_front.png", "FAR Front-Right Wheel & Caliper: M1 vs M2"),
    ("far_wheel_fl",    "before_far_wheel_front_left.png","after_far_wheel_front_left.png","FAR Front-Left Wheel & Hub: M1 vs M2"),
]
for tag, bf, af, title in pairs:
    bp, ap = os.path.join(out_dir, bf), os.path.join(out_dir, af)
    if not (os.path.exists(bp) and os.path.exists(ap)):
        continue
    im1, im2 = Image.open(bp), Image.open(ap)
    w, h = im1.size
    canvas = Image.new("RGB", (w * 2 + 8, h + 36), (24, 26, 30))
    canvas.paste(im1, (0, 36))
    canvas.paste(im2, (w + 8, 36))
    draw = ImageDraw.Draw(canvas)
    draw.text((16, 10), title + "   |   LEFT: M1 (Before)   RIGHT: M2 (After)", fill=(235, 240, 245))
    canvas.save(os.path.join(out_dir, f"compare_{tag}.png"))
print("Stitched comparisons in", out_dir)
