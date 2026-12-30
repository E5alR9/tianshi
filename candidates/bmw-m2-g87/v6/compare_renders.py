#!/usr/bin/env python3
"""Side-by-side v5/v6 far renders (same camera, same lights) and pixel difference.
Usage: python3 compare_renders.py <renders_dir>
"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
d = Path(sys.argv[1])
bad = 0
for v in ('front34', 'rear34', 'side', 'close_arch'):
    a = d / f'v5_far_{v}.png'; b = d / f'v6_far_{v}.png'
    if not (a.exists() and b.exists()):
        print('missing', v); bad += 1; continue
    ia = Image.open(a).convert('RGB'); ib = Image.open(b).convert('RGB')
    A = np.asarray(ia).astype(int); B = np.asarray(ib).astype(int)
    diff = np.abs(A - B).sum(2)
    changed = int((diff > 24).sum()); total = diff.size
    w, h = ia.size
    c = Image.new('RGB', (w * 2 + 8, h + 28), (255, 255, 255))
    c.paste(ia, (0, 28)); c.paste(ib, (w + 8, 28))
    dr = ImageDraw.Draw(c)
    dr.text((8, 8), f'v5 far {v}', fill=(0, 0, 0)); dr.text((w + 16, 8), f'v6 far {v}', fill=(0, 0, 0))
    c.save(d / f'compare_far_{v}.png')
    dm = np.zeros_like(A); dm[...] = 255
    dm[diff > 24] = (220, 0, 0)
    Image.fromarray(dm.astype(np.uint8)).save(d / f'diff_far_{v}.png')
    print(f'{v}: pixels changed {changed}/{total} ({100*changed/total:.3f}%), mean abs diff {diff.mean()/3:.3f}')
sys.exit(1 if bad else 0)
