#!/usr/bin/env python3
"""Low-cost orthographic views of the Huracan EVO meshes (PIL only, no GPU/Blender).
Flat-shaded painter's algorithm, coloured by role. Engine axes: +X driver left, front = -Y, +Z up.
Usage: python3 tools/huracan_views.py <out_dir>
"""
import sys, math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from huracan_setup import parse_bin, QA

COL = {1: (150, 205, 40), 2: (60, 80, 110), 3: (90, 90, 95), 4: (40, 40, 44), 5: (55, 55, 60), 6: (170, 170, 175),
       7: (190, 190, 200), 8: (220, 235, 255), 9: (220, 40, 40), 10: (25, 25, 25), 12: (235, 90, 20), 13: (255, 150, 20),
       14: (30, 30, 35), 16: (35, 35, 38), 19: (50, 50, 50), 25: (240, 240, 240), 27: (210, 210, 215), 28: (250, 250, 250)}

def load(f):
    M = parse_bin(QA / 'meshes' / f)
    I = M['idx'].reshape(-1, 3)
    return M['p'][I], M['m'][I[:, 0]], M['g'][I[:, 0]]

def view(T, roles, cam, right, up, W=900, H=560, zoom=None, centre=None, light=(0.4, -0.5, 0.75)):
    cam = np.array(cam, float); cam /= np.linalg.norm(cam)
    right = np.array(right, float); right /= np.linalg.norm(right)
    up = np.array(up, float); up /= np.linalg.norm(up)
    P = T.reshape(-1, 3)
    u = P @ right; v = P @ up; d = T.mean(1) @ cam
    if zoom is None:
        zoom = min((W - 40) / (u.max() - u.min()), (H - 40) / (v.max() - v.min()))
        cu, cv = (u.max() + u.min()) / 2, (v.max() + v.min()) / 2
    else:
        cu, cv = centre
    img = Image.new('RGB', (W, H), (235, 235, 238)); dr = ImageDraw.Draw(img)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    nl = np.linalg.norm(n, axis=1, keepdims=True); n = n / np.maximum(nl, 1e-12)
    L = np.array(light, float); L /= np.linalg.norm(L)
    shade = 0.45 + 0.55 * np.abs(n @ L)
    U = u.reshape(-1, 3); V = v.reshape(-1, 3)
    for i in np.argsort(d):
        pts = [(W / 2 + (U[i, k] - cu) * zoom, H / 2 - (V[i, k] - cv) * zoom) for k in range(3)]
        c = COL.get(int(roles[i]), (200, 0, 200))
        s = shade[i]
        dr.polygon(pts, fill=tuple(int(x * s) for x in c))
    return img

out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
for lod, f in (('near', 'car13-near.bin'), ('far', 'far13-far.bin')):
    T, R, G = load(f)
    view(T, R, (0, -1, 0), (1, 0, 0), (0, 0, 1)).save(out / f'{lod}_front.png')
    view(T, R, (0, 1, 0), (-1, 0, 0), (0, 0, 1)).save(out / f'{lod}_rear.png')
    view(T, R, (-1, 0, 0), (0, -1, 0), (0, 0, 1)).save(out / f'{lod}_side_left.png')
    view(T, R, (-1, -1, 0.45), (1, -1, 0), (-0.2, 0.2, 1)).save(out / f'{lod}_front34.png')
    view(T, R, (-1, 1, 0.45), (-1, -1, 0), (-0.2, -0.2, 1)).save(out / f'{lod}_rear34.png')
    # wheel close-ups from left side
    view(T, R, (-1, 0, 0), (0, -1, 0), (0, 0, 1), W=700, H=700, zoom=800, centre=(1.31, 0.40)).save(out / f'{lod}_arch_front_left.png')
    view(T, R, (-1, 0, 0), (0, -1, 0), (0, 0, 1), W=700, H=700, zoom=800, centre=(-1.31, 0.40)).save(out / f'{lod}_arch_rear_left.png')
print('views written to', out)
