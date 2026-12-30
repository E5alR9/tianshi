#!/usr/bin/env python3
"""Cheap orthographic baseline views of 488 Pista near mesh (PIL painter's algorithm, flat shading).
Not a game render: for geometry inspection only. Usage: /usr/bin/python3 ortho_488.py <out_dir>"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, str(Path(__file__).resolve().parent))
from arch_sweep import parse_bin
M = parse_bin('meshes/car17-near.bin')
I = M['idx'].reshape(-1, 3)
T = M['p'][I]; role = M['m'][I[:, 0]]
COL = {1: (225, 228, 226), 2: (40, 50, 60), 3: (35, 35, 38), 4: (70, 70, 74), 5: (25, 25, 27), 6: (150, 150, 155), 7: (120, 120, 125),
       8: (230, 235, 240), 9: (170, 20, 25), 10: (20, 20, 20), 11: (110, 110, 110), 12: (220, 70, 30), 13: (230, 140, 20), 14: (30, 30, 34),
       15: (60, 60, 60), 16: (15, 15, 15), 25: (200, 200, 200), 27: (190, 190, 195), 28: (240, 240, 240)}
views = {  # name: (screen_x axis fn, screen_y fn, depth fn) using coords
    'front': (lambda p: p[..., 0], lambda p: -p[..., 2], lambda p: p[..., 1]),
    'rear': (lambda p: -p[..., 0], lambda p: -p[..., 2], lambda p: -p[..., 1]),
    'side_left': (lambda p: p[..., 1], lambda p: -p[..., 2], lambda p: -p[..., 0]),
}
W, H = 900, 420
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
def draw(name, sx, sy, sd, tris, roles, path):
    X, Y, D = sx(tris), sy(tris), sd(tris).mean(1)
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    light = np.array([0.3, -0.5, 0.8]); light /= np.linalg.norm(light)
    sh = 0.45 + 0.55 * np.abs(n @ light)
    xmin, xmax = X.min(), X.max(); ymin, ymax = Y.min(), Y.max()
    sc = min((W - 40) / (xmax - xmin), (H - 40) / (ymax - ymin))
    img = Image.new('RGB', (W, H), (235, 235, 238)); dr = ImageDraw.Draw(img)
    for k in np.argsort(-D):
        pts = [((X[k, j] - xmin) * sc + 20, (Y[k, j] - ymin) * sc + 20) for j in range(3)]
        c = tuple(int(v * sh[k]) for v in COL.get(int(roles[k]), (255, 0, 255)))
        dr.polygon(pts, fill=c)
    dr.text((10, 5), f'488 Pista near baseline - {name} (ortho, role colours; role12 orange)', fill=(0, 0, 0))
    img.save(path)
for name, (sx, sy, sd) in views.items():
    draw(name, sx, sy, sd, T, role, out / f'near_{name}.png')
# 3/4 front-left: rotate
def rot(tris):
    a = np.radians(35); c, s = np.cos(a), np.sin(a)
    x = c * tris[..., 0] + s * tris[..., 1]; y = -s * tris[..., 0] + c * tris[..., 1]
    e = np.radians(18); ce, se = np.cos(e), np.sin(e)
    z = ce * tris[..., 2] - se * y; d = se * tris[..., 2] + ce * y
    return x, z, d
x, z, d = rot(T)
T2 = np.stack([x, d, z], -1)
draw('front34_left', lambda p: p[..., 0], lambda p: -p[..., 2], lambda p: p[..., 1], T2, role, out / 'near_front34_left.png')
ims = [Image.open(out / f).convert('RGB') for f in ('near_front.png', 'near_rear.png', 'near_side_left.png', 'near_front34_left.png')]
sheet = Image.new('RGB', (W * 2, H * 2), 'white')
for i, im in enumerate(ims): sheet.paste(im, ((i % 2) * W, (i // 2) * H))
sheet.save(out / 'near_sheet.png')
print('ok')
