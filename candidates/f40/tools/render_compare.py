#!/usr/bin/env python3
"""產出里程碑 2 同鏡頭同光三方對照圖（6f4e82f 原版 | 2c1d2e1 M1 | M2）
以及以「地面線 z=0 + 軸距 2450 mm」嚴格等比對位的美國設計專利 D306,274 三視疊圖（side/front/top）與實車照片對照圖。
"""
import math, subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_f40 import ROOT, REPO, decode, positions

OUT = ROOT / 'renders'
OUT.mkdir(exist_ok=True)
M2_TMP = Path('/tmp/f40m2')
M2_TMP.mkdir(exist_ok=True)

# 取出 2c1d2e1 (M1) 的 car16.bin 與 far16.bin 做同鏡頭三方對照
for fname in ('car16.bin', 'far16.bin'):
    dst = M2_TMP / fname
    if not dst.exists():
        raw = subprocess.check_output(['git', '-C', str(REPO), 'show', f'5e38ddc:candidates/f40/media/{fname}'])
        dst.write_bytes(raw)

ROLE_COLORS = {
    1:  (228,  20,  24),
    2:  ( 36,  52,  72),
    3:  ( 32,  35,  42),
    4:  ( 48,  52,  62),
    5:  ( 24,  26,  32),
    6:  (212, 220, 232),
    7:  (156, 162, 172),
    8:  (235, 244, 255),
    9:  (225,  24,  20),
    10: ( 34,  36,  40),
    11: (118, 122, 128),
    12: (238,  52,  20),
    13: (242, 148,  18),
    14: ( 28,  32,  40),
    16: ( 20,  22,  28),
    25: ( 35,  38,  44),
    27: (178, 184, 192),
    28: (224, 228, 234),
}

def load_mesh(path: Path):
    v, I, _, _ = decode(path.read_bytes())
    p = positions(v)
    n = v[:, 6:9].view(np.int8).astype(np.float64) / 127.0
    nl = np.linalg.norm(n, axis=1, keepdims=True)
    n = n / np.where(nl < 1e-8, 1.0, nl)
    r = v[I[:, 0], 9]
    return p, n, I, r

def rasterize(p, n, I, roles, view, size=(600, 380), ortho_span=None, bg=(236, 238, 242),
              exact_ortho=None):
    """向量化軟渲染（同鏡頭同光；exact_ortho=(px_per_m, origin_u, origin_v) 供藍圖嚴格等比疊圖）。"""
    W, H = size
    cams = {
        'front':   (np.array([0.0, -1.0, 0.00]), np.array([0.0, 0.0, 1.0]), True,  2.55),
        'rear':    (np.array([0.0,  1.0, 0.00]), np.array([0.0, 0.0, 1.0]), True,  2.55),
        'side':    (np.array([1.0,  0.0, 0.00]), np.array([0.0, 0.0, 1.0]), True,  4.85),
        'top':     (np.array([0.0,  0.0, 1.00]), np.array([-1.0, 0.0, 0.0]), True, 4.85),
        'front34': (np.array([0.74, -0.82, 0.34]), np.array([0.0, 0.0, 1.0]), False, 5.4),
        'rear34':  (np.array([0.76,  0.80, 0.36]), np.array([0.0, 0.0, 1.0]), False, 5.4),
    }
    cam_dir, up_ref, is_ortho, scale_param = cams[view]
    if ortho_span is not None:
        scale_param = ortho_span
    fwd = cam_dir / np.linalg.norm(cam_dir)
    right = np.cross(up_ref, fwd)
    right /= np.linalg.norm(right)
    up = np.cross(fwd, right)

    if exact_ortho is not None:
        px_per_m, ou, ov = exact_ortho
        cx = p @ right
        cy = p @ up
        cz = p @ fwd
        sx = cx * px_per_m + ou
        sy = -cy * px_per_m + ov
    else:
        center = np.array([0.0, -0.08, 0.54])
        rel = p - center[None, :]
        cx = rel @ right
        cy = rel @ up
        cz = rel @ fwd
        if is_ortho:
            s = (W * 0.90) / scale_param
            sx = cx * s + W * 0.5
            sy = -cy * s + H * (0.56 if view == 'side' else 0.58 if view in ('front', 'rear') else 0.50)
        else:
            dist = scale_param
            z_cam = dist - cz
            f = W * 1.18
            sx = (cx / z_cam) * f + W * 0.5
            sy = -(cy / z_cam) * f + H * 0.53

    T_sx = sx[I]
    T_sy = sy[I]
    T_z = cz[I].mean(axis=1)

    P3 = p[I]
    fn = np.cross(P3[:, 1] - P3[:, 0], P3[:, 2] - P3[:, 0])
    fl = np.linalg.norm(fn, axis=1, keepdims=True)
    fn_u = fn / np.where(fl < 1e-12, 1.0, fl)
    vn_avg = n[I].mean(axis=1)
    vnl = np.linalg.norm(vn_avg, axis=1, keepdims=True)
    vn_u = vn_avg / np.where(vnl < 1e-12, 1.0, vnl)
    N = np.where((fn_u * vn_u).sum(axis=1, keepdims=True) > 0, 0.75 * vn_u + 0.25 * fn_u, fn_u)
    N = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)

    order = np.argsort(T_z)
    L1 = np.array([0.45, -0.55, 0.70]); L1 /= np.linalg.norm(L1)
    L2 = np.array([-0.60, 0.45, 0.65]); L2 /= np.linalg.norm(L2)
    H1 = L1 + fwd; H1 /= np.linalg.norm(H1)

    nd1 = np.clip(N[order] @ L1, 0.0, 1.0)
    nd2 = np.clip(N[order] @ L2, 0.0, 1.0)
    spec = np.clip(N[order] @ H1, 0.0, 1.0) ** 24

    im = Image.new('RGB', (W, H), bg)
    draw = ImageDraw.Draw(im)
    r_ord = roles[order]
    x_ord = T_sx[order]
    y_ord = T_sy[order]

    for k in range(len(order)):
        rc = ROLE_COLORS.get(int(r_ord[k]), (140, 140, 145))
        lit = 0.28 + 0.56 * nd1[k] + 0.22 * nd2[k]
        sp = (58.0 if int(r_ord[k]) in (1, 2, 6, 12) else 18.0) * spec[k]
        c = (
            min(255, int(rc[0] * lit + sp)),
            min(255, int(rc[1] * lit + sp)),
            min(255, int(rc[2] * lit + sp)),
        )
        draw.polygon(
            [(x_ord[k, 0], y_ord[k, 0]), (x_ord[k, 1], y_ord[k, 1]), (x_ord[k, 2], y_ord[k, 2])],
            fill=c
        )
    return im

def make_triple(im0, im1, im2, t0, t1, t2, out_path: Path):
    W, H = im0.size
    gap = 8
    canvas = Image.new('RGB', (W * 3 + gap * 2, H + 38), (245, 246, 248))
    canvas.paste(im0, (0, 38))
    canvas.paste(im1, (W + gap, 38))
    canvas.paste(im2, (W * 2 + gap * 2, 38))
    d = ImageDraw.Draw(canvas)
    d.rectangle([(0, 0), (W * 3 + gap * 2, 38)], fill=(28, 32, 40))
    d.text((12, 11), t0, fill=(220, 224, 232))
    d.text((W + gap + 12, 11), t1, fill=(250, 210, 120))
    d.text((W * 2 + gap * 2 + 12, 11), t2, fill=(130, 245, 175))
    canvas.save(out_path)
    print('saved', out_path)

# 載入 6f4e82f (orig)、2c1d2e1 (M1)、M2
bn = load_mesh(ROOT / 'baseline/f40_near.bin')
m2_prev_n = load_mesh(M2_TMP / 'car16.bin')
m3n = load_mesh(ROOT / 'media/car16.bin')
bf = load_mesh(ROOT / 'baseline/f40_far.bin')
m2_prev_f = load_mesh(M2_TMP / 'far16.bin')
m3f = load_mesh(ROOT / 'media/far16.bin')

# 1) 同鏡頭同光三方對照圖
for view, fname in [
    ('front',   'compare_front.png'),
    ('rear',    'compare_rear.png'),
    ('side',    'compare_side.png'),
    ('front34', 'compare_front34.png'),
    ('rear34',  'compare_rear34.png'),
]:
    i0 = rasterize(*bn, view)
    i1 = rasterize(*m2_prev_n, view)
    i2 = rasterize(*m3n, view)
    make_triple(i0, i1, i2,
                f'ORIG 6f4e82f ({view})',
                f'M2 5e38ddc ({view})',
                f'M3 REFINED ({view}) 4358x1970x1123mm',
                OUT / fname)

i0f = rasterize(*bf, 'front34')
i1f = rasterize(*m2_prev_f, 'front34')
i2f = rasterize(*m3f, 'front34')
make_triple(i0f, i1f, i2f,
            'ORIG 6f4e82f far (broken)',
            'M2 5e38ddc far',
            'M3 REFINED far (uint16 clean)',
            OUT / 'compare_far.png')

# 2) 嚴格等比藍圖疊圖（地面線 z=0 + 軸距 2450 mm 基準，絕不拉伸變形）
def compose_metric_overlay(bp_img: Image.Image, m_img: Image.Image, title: str, out_path: Path,
                           guides=None):
    W, H = bp_img.size
    b_arr = np.asarray(bp_img.convert('RGB')).mean(axis=2)
    ink = np.clip((232.0 - b_arr) / 130.0, 0.0, 1.0)
    m_arr = np.asarray(m_img.convert('RGB'), dtype=np.float32)
    comp = m_arr * 0.78 + 255.0 * 0.22
    line_col = np.array([0.0, 35.0, 155.0], dtype=np.float32)
    comp = comp * (1.0 - ink[:, :, None] * 0.92) + line_col[None, None, :] * (ink[:, :, None] * 0.92)
    ov = Image.fromarray(np.clip(comp, 0, 255).astype(np.uint8))
    if guides:
        gd = ImageDraw.Draw(ov)
        for kind, coords, col in guides:
            if kind == 'line':
                gd.line(coords, fill=col, width=2)
    # 縮放至標準顯示寬度 1100 px（等比）
    tw = 1100
    th = int(round(tw * H / W))
    ov = ov.resize((tw, th), Image.Resampling.LANCZOS)
    canvas = Image.new('RGB', (tw + 32, th + 54), (248, 249, 251))
    canvas.paste(ov, (16, 42))
    d = ImageDraw.Draw(canvas)
    d.rectangle([(0, 0), (tw + 32, 34)], fill=(28, 32, 40))
    d.text((14, 9), title, fill=(240, 244, 250))
    canvas.save(out_path)
    print('saved', out_path)

# (a) 側視 Fig. 1：前輪接地點 x=563.5、後輪接地點 x=1537.0 (wb=973.5px=2.450m => 397.347 px/m)，地面線 row=1269 (z=0)
im_s = Image.open('/tmp/f40ref/patent_side.jpg').convert('RGB')
# 裁切範圍涵蓋整車與上下留白：cols [110..1935], rows [740..1310]
sx0, sy0, sx1, sy1 = 110, 740, 1935, 1310
bp_s_crop = im_s.crop((sx0, sy0, sx1, sy1))
s_px_m = (1537.0 - 563.5) / 2.450  # 397.3469 px/m
ou_s = 0.5 * (563.5 + 1537.0) - sx0  # y=0 處的像素 X
ov_s = 1269.0 - sy0                  # z=0 地面線的像素 Y
m_s_img = rasterize(*m3n, 'side', size=bp_s_crop.size, bg=(255, 255, 255), exact_ortho=(s_px_m, ou_s, ov_s))
compose_metric_overlay(
    bp_s_crop, m_s_img,
    'SIDE OVERLAY (1:1 Ground z=0 + WB 2450mm): M3 vs US Patent D306,274 Fig.1',
    OUT / 'overlay_blueprint_side.png',
    guides=[
        ('line', [(0, ov_s), (bp_s_crop.width, ov_s)], (0, 165, 80)),
        ('line', [(563.5 - sx0, ov_s - 25), (563.5 - sx0, ov_s + 15)], (0, 165, 80)),
        ('line', [(1537.0 - sx0, ov_s - 25), (1537.0 - sx0, ov_s + 15)], (0, 165, 80)),
    ]
)

# (b) 正視 Fig. 2：地面線 row=937 (z=0)，外寬 cols [521..1483] (w=962px=1.970m => 488.325 px/m，1:1 等比不壓扁)
im_f = Image.open('/tmp/f40ref/patent_front_rear.jpg').convert('RGB')
fx0, fy0, fx1, fy1 = 440, 340, 1564, 980
bp_f_crop = im_f.crop((fx0, fy0, fx1, fy1))
f_px_m = 962.0 / 1.970  # 488.3249 px/m
ou_f = 0.5 * (521.0 + 1483.0) - fx0
ov_f = 937.0 - fy0
m_f_img = rasterize(*m3n, 'front', size=bp_f_crop.size, bg=(255, 255, 255), exact_ortho=(f_px_m, ou_f, ov_f))
compose_metric_overlay(
    bp_f_crop, m_f_img,
    'FRONT OVERLAY (1:1 Ground z=0 + Width 1970mm): M3 vs US Patent D306,274 Fig.2',
    OUT / 'overlay_blueprint_front.png',
    guides=[('line', [(0, ov_f), (bp_f_crop.width, ov_f)], (0, 165, 80))]
)

# (c) 上視 Fig. 6：裁切車體並旋轉 -90°（車頭朝左 -Y），以 Fig. 1 實測專利車長 4298.5 mm（對應 2450 mm 軸距）建立 1:1 等比座標
im_t_raw = Image.open('/tmp/f40ref/patent_top.jpg').convert('RGB')
W_tr, H_tr = im_t_raw.size
# 僅裁切車體區域（排除左側/下方 FIG. 6 文字），旋轉 -90° 後車頭朝左 (-Y)
sub_tr = im_t_raw.crop((int(0.34*W_tr), int(0.19*H_tr), int(0.72*W_tr), int(0.88*H_tr)))
bp_t = sub_tr.rotate(-90, expand=True)
arr_t = np.asarray(bp_t).mean(axis=2) < 170
# 用逐行/逐列墨水密度 > 10 排除雜點與文字，精準求得車體邊界與中線
col_has = np.where(arr_t.sum(axis=0) > 10)[0]
row_has = np.where(arr_t.sum(axis=1) > 10)[0]
tx0, tx1 = int(col_has[0]), int(col_has[-1])
ty0, ty1 = int(row_has[0]), int(row_has[-1])
pad_t = 40
cx0, cy0 = max(0, tx0 - pad_t), max(0, ty0 - pad_t)
bp_t_crop = bp_t.crop((cx0, cy0, min(bp_t.width, tx1 + pad_t), min(bp_t.height, ty1 + pad_t)))
# 旋轉後車頭在左 (tx0)，車尾在右 (tx1)；以專利 Fig.1 實測車長 4.2985 m（對應 2450 mm 軸距）建立 1:1 等比座標
t_px_m = (tx1 - tx0) / 4.2985
ou_t = (tx0 - cx0) + 2.2053 * t_px_m
ov_t = 0.5 * ((ty0 - cy0) + (ty1 - cy0))
m_t_img = rasterize(*m3n, 'top', size=bp_t_crop.size, bg=(255, 255, 255), exact_ortho=(t_px_m, ou_t, ov_t))
compose_metric_overlay(
    bp_t_crop, m_t_img,
    'TOP OVERLAY (1:1 WB 2450mm Scale, Patent L=4298.5mm vs Official 4358mm): M3 vs US Patent D306,274 Fig.6',
    OUT / 'overlay_blueprint_top.png',
    guides=[
        ('line', [(ou_t - 1.225*t_px_m, 0), (ou_t - 1.225*t_px_m, bp_t_crop.height)], (0, 165, 80)),
        ('line', [(ou_t + 1.225*t_px_m, 0), (ou_t + 1.225*t_px_m, bp_t_crop.height)], (0, 165, 80)),
    ]
)

# 3) 真車照片對照圖（側前 + 車尾）
ph_side = Image.open('/tmp/f40ref/side.jpg').convert('RGB').resize((720, 440), Image.Resampling.LANCZOS)
ph_rear = Image.open('/tmp/f40ref/rear2.jpg').convert('RGB').resize((720, 440), Image.Resampling.LANCZOS)
m_f34 = rasterize(*m3n, 'front34', size=(720, 440))
m_r34 = rasterize(*m3n, 'rear34', size=(720, 440))
grid = Image.new('RGB', (720 * 2 + 12, 440 * 2 + 60), (245, 246, 248))
d = ImageDraw.Draw(grid)
d.rectangle([(0, 0), (720 * 2 + 12, 36)], fill=(28, 32, 40))
d.text((14, 10), 'REAL FERRARI F40 PHOTO (Wikimedia Commons)  vs  F40 M3 REFINED MODEL', fill=(240, 244, 250))
grid.paste(ph_side, (0, 38))
grid.paste(m_f34, (732, 38))
grid.paste(ph_rear, (0, 488))
grid.paste(m_r34, (732, 488))
grid.save(OUT / 'overlay_photo_compare.png')
print('saved', OUT / 'overlay_photo_compare.png')
