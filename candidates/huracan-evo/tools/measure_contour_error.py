#!/usr/bin/env python3
"""Measure upper & lower silhouette Z every 100 mm along car length (Y in [-2.20, +2.00])
comparing LB724 blueprint (aligned on Ground Z=0, WB=2620mm, H=1165mm) vs v1 vs v2."""
import json, struct
import numpy as np
from pathlib import Path
from PIL import Image

BP = Path('/workspace/tianshi/private-handoff/huracan-evo/v1-appearance/references/huracan_lb724_blueprint.png')
V1 = Path('/tmp/car13-near-v1.bin')
V2 = Path('/workspace/tianshi/huracan-evo/repo/candidates/huracan-evo/mesh/car13-near.bin')
OUT_CSV = Path('/workspace/tianshi/huracan-evo/repo/candidates/huracan-evo/v2_contour_error.csv')

def load_pos(path):
    b = path.read_bytes()
    n, c = struct.unpack_from('<II', b, 0)
    raw = np.frombuffer(b, dtype=np.uint8, count=n*12, offset=20).reshape(n, 12)
    return raw[:, :6].copy().view('<i2').reshape(n, 3).astype(np.float64) / 10000.0

# Extract clean LB724 silhouette from bottom-left side view (aligned on Ground Z=0, WB=2620mm, normalized to official H=1165mm)
im = Image.open(BP).convert('RGB')
crop = np.array(im.crop((0, 245, 310, 345)))
gray = crop.mean(axis=2)
rw = (gray < 55) & (np.arange(100)[:,None] > 40) & (np.arange(310)[None,:] >= 30) & (np.arange(310)[None,:] <= 78)
fw = (gray < 55) & (np.arange(100)[:,None] > 40) & (np.arange(310)[None,:] >= 198) & (np.arange(310)[None,:] <= 248)
ry, rx = np.where(rw); fy, fx = np.where(fw)
xr, xf = 0.5*(rx.min()+rx.max()), 0.5*(fx.min()+fx.max())
yg = float(max(ry.max(), fy.max()))
ppm = (xf - xr) / 2.620
x_mid = 0.5*(xr + xf)

core = (gray < 195) & (np.arange(100)[:,None] >= 8) & (np.arange(100)[:,None] <= int(yg)) & (np.arange(310)[None,:] >= 5) & (np.arange(310)[None,:] <= 298)
H, W = core.shape
vis = np.zeros((H,W), dtype=bool); best = []
for r in range(H):
    for c in range(W):
        if core[r,c] and not vis[r,c]:
            q=[(r,c)]; vis[r,c]=True; pts=[]
            while q:
                rr,cc=q.pop(); pts.append((rr,cc))
                for dr,dc in ((-1,0),(1,0),(0,-1),(0,1)):
                    nr,nc=rr+dr,cc+dc
                    if 0<=nr<H and 0<=nc<W and core[nr,nc] and not vis[nr,nc]:
                        vis[nr,nc]=True; q.append((nr,nc))
            if len(pts)>len(best): best=pts
sil = np.zeros((H,W), dtype=bool)
for r,c in best: sil[r,c]=True
for c in range(W):
    ys = np.where(sil[:,c])[0]
    if not len(ys): continue
    top = int(ys.min())
    while top > 7 and gray[top-1, c] < 236:
        top -= 1; sil[top, c] = True
    sil[top:int(ys.max())+1, c] = True

z_top_col = np.full(W, np.nan); z_bot_col = np.full(W, np.nan)
for c in range(W):
    ys = np.where(sil[:,c])[0]
    if len(ys):
        z_top_col[c] = (yg - ys.min()) / ppm
        z_bot_col[c] = (yg - ys.max()) / ppm
z_scale = 1.1650 / float(np.nanmax(z_top_col))
z_top_col *= z_scale
z_bot_col *= z_scale

P1, P2 = load_pos(V1), load_pos(V2)
rows = ["Y_m,bp_top_mm,v1_top_mm,v2_top_mm,err_v1_top_mm,err_v2_top_mm,bp_bot_mm,v1_bot_mm,v2_bot_mm,err_v1_bot_mm,err_v2_bot_mm"]
e1t, e2t, e1b, e2b = [], [], [], []
print(f"{'Y(m)':>6} | {'BP_top':>6} {'V1_err':>7} {'V2_err':>7} | {'BP_bot':>6} {'V1_err':>7} {'V2_err':>7}")
print("-" * 62)
for yi in range(-22, 20):
    Y = round(yi * 0.1, 2)
    xi = int(round(x_mid - Y * ppm))
    if not (0 <= xi < W) or np.isnan(z_top_col[xi]): continue
    bt = float(np.nanmedian(z_top_col[max(0,xi-1):min(W,xi+2)])) * 1000.0
    bb = float(np.nanmedian(z_bot_col[max(0,xi-1):min(W,xi+2)])) * 1000.0
    m1 = np.abs(P1[:,1] - Y) < 0.045
    m2 = np.abs(P2[:,1] - Y) < 0.045
    if not (m1.any() and m2.any()): continue
    v1t, v1b = float(P1[m1,2].max())*1000.0, float(P1[m1,2].min())*1000.0
    v2t, v2b = float(P2[m2,2].max())*1000.0, float(P2[m2,2].min())*1000.0
    d1t, d2t = v1t - bt, v2t - bt
    d1b, d2b = v1b - bb, v2b - bb
    e1t.append(abs(d1t)); e2t.append(abs(d2t)); e1b.append(abs(d1b)); e2b.append(abs(d2b))
    rows.append(f"{Y:+.2f},{bt:.1f},{v1t:.1f},{v2t:.1f},{d1t:+.1f},{d2t:+.1f},{bb:.1f},{v1b:.1f},{v2b:.1f},{d1b:+.1f},{d2b:+.1f}")
    if yi % 2 == 0 or abs(d1t) > 25 or abs(d1b) > 35:
        print(f"{Y:+6.2f} | {bt:6.1f} {d1t:+7.1f} {d2t:+7.1f} | {bb:6.1f} {d1b:+7.1f} {d2b:+7.1f}")

OUT_CSV.write_text("\n".join(rows) + "\n")
print("-" * 62)
print(f"UPPER MAE: v1={np.mean(e1t):.1f}mm -> v2={np.mean(e2t):.1f}mm  (Max: v1={np.max(e1t):.1f} -> v2={np.max(e2t):.1f}mm)")
print(f"LOWER MAE: v1={np.mean(e1b):.1f}mm -> v2={np.mean(e2b):.1f}mm  (Max: v1={np.max(e1b):.1f} -> v2={np.max(e2b):.1f}mm)")
print(f"TOTAL MAE: v1={(np.mean(e1t)+np.mean(e1b))/2:.1f}mm -> v2={(np.mean(e2t)+np.mean(e2b))/2:.1f}mm")
