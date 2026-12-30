#!/usr/bin/env python3
"""產出里程碑 1 同鏡頭同光前後對照圖（front/rear/side/front34/rear34/far）
以及美國設計專利 D306,274 藍圖疊圖（side/front/top）與真車照片對照圖。
"""
import math, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_f40 import ROOT, decode, positions

OUT = ROOT / 'renders'
OUT.mkdir(exist_ok=True)

# 貼近 coach.frag 實機材質色票（role 12 顯示真實橘紅金屬漆，不再用洋紅）
ROLE_COLORS = {
    1:  (228,  20,  24),  # Rosso Corsa 主車漆
    2:  ( 36,  52,  72),  # 玻璃 / Lexan 燻黑罩
    3:  ( 32,  35,  42),  # 深色內構 / 內輪桶
    4:  ( 48,  52,  62),  # 碳纖 / 深灰飾件
    5:  ( 24,  26,  32),  # 消光黑飾條 / 進氣喉 / 縫線
    6:  (212, 220, 232),  # 拋光合金 / 深唇 / 排氣管
    7:  (156, 162, 172),  # 緞面銀輪輻 / 鋁件
    8:  (235, 244, 255),  # 頭燈 / 霧燈白光
    9:  (225,  24,  20),  # 尾燈紅
    10: ( 34,  36,  40),  # 輪胎橡膠
    11: (118, 122, 128),  # 煞車碟盤 / 中心鎖螺帽
    12: (238,  52,  20),  # 固定橘紅（卡鉗、尾燈內圓、紅桶椅）
    13: (242, 148,  18),  # 琥珀方向燈
    14: ( 28,  32,  40),  # 深色尾燈外框
    16: ( 20,  22,  28),  # 深灰絨布 / 進氣深處
    25: ( 35,  38,  44),  # 車牌框
    27: (178, 184, 192),  # 車牌飾邊
    28: (224, 228, 234),  # 車牌面
}

def load_mesh(path: Path):
    v, I, _, _ = decode(path.read_bytes())
    p = positions(v)
    n = v[:, 6:9].view(np.int8).astype(np.float64) / 127.0
    nl = np.linalg.norm(n, axis=1, keepdims=True)
    n = n / np.where(nl < 1e-8, 1.0, nl)
    r = v[I[:, 0], 9]
    return p, n, I, r

def rasterize(p, n, I, roles, view, size=(760, 460), ortho_span=None, bg=(236, 238, 242)):
    """快速 Z-buffer 向量化軟渲染（同鏡頭同光，支援正交與透視）。"""
    W, H = size
    # 視角定義：forward 從目標指向相機
    cams = {
        'front':   (np.array([0.0, -1.0, 0.04]), np.array([0.0, 0.0, 1.0]), True,  2.55),
        'rear':    (np.array([0.0,  1.0, 0.04]), np.array([0.0, 0.0, 1.0]), True,  2.55),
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

    center = np.array([0.0, -0.08, 0.54])
    rel = p - center[None, :]
    cx = rel @ right
    cy = rel @ up
    cz = rel @ fwd  # 越大越靠近相機

    if is_ortho:
        s = min(W / scale_param, H / (scale_param * H / W))
        # 以水平寬度對應 scale_param
        s = (W * 0.90) / scale_param
        sx = cx * s + W * 0.5
        sy = -cy * s + H * 0.52
        if view == 'side':
            sy = -cy * s + H * 0.56
        elif view in ('front', 'rear'):
            sy = -cy * s + H * 0.58
        elif view == 'top':
            sy = -cy * s + H * 0.50
    else:
        dist = scale_param
        z_cam = dist - cz
        f = W * 1.18
        sx = (cx / z_cam) * f + W * 0.5
        sy = -(cy / z_cam) * f + H * 0.53

    # 三角形投影與深度排序（畫家演算法在 80k 面下極快且抗鋸齒乾淨）
    T_sx = sx[I]
    T_sy = sy[I]
    T_z = cz[I].mean(axis=1)

    # 計算面法線與頂點平均法線打光（固定兩盞棚燈）
    P3 = p[I]
    fn = np.cross(P3[:, 1] - P3[:, 0], P3[:, 2] - P3[:, 0])
    fl = np.linalg.norm(fn, axis=1, keepdims=True)
    fn_u = fn / np.where(fl < 1e-12, 1.0, fl)
    # 混合頂點法線呈現平滑曲面
    vn_avg = n[I].mean(axis=1)
    vnl = np.linalg.norm(vn_avg, axis=1, keepdims=True)
    vn_u = vn_avg / np.where(vnl < 1e-12, 1.0, vnl)
    # 若頂點法線與面法線同向，採 75% 平滑法線 + 25% 面法線
    N = np.where((fn_u * vn_u).sum(axis=1, keepdims=True) > 0, 0.75 * vn_u + 0.25 * fn_u, fn_u)
    N = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)

    # 背面剔除（僅對透視與一般面；保留些微餘量避免單面破洞）
    facing = (fn_u @ fwd)
    keep = np.ones(len(I), dtype=bool)

    order = np.argsort(T_z[keep])  # 由遠到近
    idxs = np.flatnonzero(keep)[order]

    L1 = np.array([0.45, -0.55, 0.70]); L1 /= np.linalg.norm(L1)
    L2 = np.array([-0.60, 0.45, 0.65]); L2 /= np.linalg.norm(L2)
    H1 = L1 + fwd; H1 /= np.linalg.norm(H1)

    nd1 = np.clip(N[idxs] @ L1, 0.0, 1.0)
    nd2 = np.clip(N[idxs] @ L2, 0.0, 1.0)
    spec = np.clip(N[idxs] @ H1, 0.0, 1.0) ** 24

    im = Image.new('RGB', (W, H), bg)
    draw = ImageDraw.Draw(im)

    r_ord = roles[idxs]
    x_ord = T_sx[idxs]
    y_ord = T_sy[idxs]

    for k in range(len(idxs)):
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

def make_pair(im_before, im_after, title_l, title_r, out_path: Path):
    W, H = im_before.size
    canvas = Image.new('RGB', (W * 2 + 12, H + 38), (245, 246, 248))
    canvas.paste(im_before, (0, 38))
    canvas.paste(im_after, (W + 12, 38))
    d = ImageDraw.Draw(canvas)
    d.rectangle([(0, 0), (W * 2 + 12, 38)], fill=(28, 32, 40))
    d.text((14, 11), title_l, fill=(240, 242, 246))
    d.text((W + 26, 11), title_r, fill=(130, 240, 175))
    canvas.save(out_path)
    print('saved', out_path)

# 載入基準與里程碑 1 的 near / far
bn_p, bn_n, bn_I, bn_r = load_mesh(ROOT / 'baseline/f40_near.bin')
an_p, an_n, an_I, an_r = load_mesh(ROOT / 'media/car16.bin')
bf_p, bf_n, bf_I, bf_r = load_mesh(ROOT / 'baseline/f40_far.bin')
af_p, af_n, af_I, af_r = load_mesh(ROOT / 'media/far16.bin')

# 1) 同鏡頭同光前後對照圖（near: front, rear, side, front34, rear34；far: front34）
for view, fname in [
    ('front',   'compare_front.png'),
    ('rear',    'compare_rear.png'),
    ('side',    'compare_side.png'),
    ('front34', 'compare_front34.png'),
    ('rear34',  'compare_rear34.png'),
]:
    ib = rasterize(bn_p, bn_n, bn_I, bn_r, view)
    ia = rasterize(an_p, an_n, an_I, an_r, view)
    make_pair(ib, ia, f'BEFORE 6f4e82f near ({view})', f'AFTER M1 near ({view}) 4358x1970x1124mm', OUT / fname)

ib_f = rasterize(bf_p, bf_n, bf_I, bf_r, 'front34')
ia_f = rasterize(af_p, af_n, af_I, af_r, 'front34')
make_pair(ib_f, ia_f, 'BEFORE 6f4e82f far (broken faces)', 'AFTER M1 far (rebuilt clean from near)', OUT / 'compare_far.png')

# 2) 美國設計專利 D306,274 藍圖疊圖（Side / Front / Top）
def crop_ink(img: Image.Image, box_frac, thresh=235):
    W, H = img.size
    sub = img.crop((int(box_frac[0]*W), int(box_frac[1]*H), int(box_frac[2]*W), int(box_frac[3]*H))).convert('RGB')
    arr = np.asarray(sub)
    ink = (arr.mean(axis=2) < thresh)
    ys, xs = np.where(ink)
    if len(xs) == 0:
        return sub
    pad = 8
    return sub.crop((max(0, int(xs.min())-pad), max(0, int(ys.min())-pad),
                     min(sub.width, int(xs.max())+pad), min(sub.height, int(ys.max())+pad)))

def render_tight(p, n, I, r, view, size=(1100, 680)):
    im = rasterize(p, n, I, r, view, size=size, bg=(255, 255, 255))
    arr = np.asarray(im)
    mask = (arr < 252).any(axis=2)
    ys, xs = np.where(mask)
    return im.crop((int(xs.min()), int(ys.min()), int(xs.max())+1, int(ys.max())+1))

def make_overlay(bp_crop: Image.Image, model_crop: Image.Image, title: str, out_path: Path):
    # 將藍圖縮放到與模型裁切同寬高比對齊（以模型實測比例為基準，將藍圖線稿疊加於上方）
    tw = 960
    th = int(round(tw * model_crop.height / model_crop.width))
    m_rs = model_crop.resize((tw, th), Image.Resampling.LANCZOS).convert('RGBA')
    bp_rs = bp_crop.resize((tw, th), Image.Resampling.LANCZOS).convert('RGB')
    # 將藍圖線條轉成高對比青藍線稿疊在模型上方，方便一眼看出輪廓吻合與差異
    b_arr = np.asarray(bp_rs).mean(axis=2)
    ink = np.clip((235.0 - b_arr) / 140.0, 0.0, 1.0)
    m_arr = np.asarray(m_rs.convert('RGB'), dtype=np.float32)
    # 模型淡化 78% + 青黑色藍圖線條
    comp = m_arr * 0.78 + 255.0 * 0.22
    line_col = np.array([0.0, 35.0, 145.0], dtype=np.float32)
    comp = comp * (1.0 - ink[:, :, None] * 0.90) + line_col[None, None, :] * (ink[:, :, None] * 0.90)
    ov = Image.fromarray(np.clip(comp, 0, 255).astype(np.uint8))

    canvas = Image.new('RGB', (tw + 40, th + 60), (248, 249, 251))
    canvas.paste(ov, (20, 46))
    d = ImageDraw.Draw(canvas)
    d.rectangle([(0, 0), (tw + 40, 36)], fill=(28, 32, 40))
    d.text((14, 10), title, fill=(240, 244, 250))
    canvas.save(out_path)
    print('saved', out_path)

bp_side = crop_ink(Image.open('/tmp/f40ref/patent_side.jpg'), (0.06, 0.42, 0.88, 0.73))
m_side = render_tight(an_p, an_n, an_I, an_r, 'side')
make_overlay(bp_side, m_side, 'SIDE OVERLAY: F40 M1 vs US Patent D306,274 Fig.1 (Ferrari/Pininfarina 1990)', OUT / 'overlay_blueprint_side.png')

bp_front = crop_ink(Image.open('/tmp/f40ref/patent_front_rear.jpg'), (0.24, 0.16, 0.82, 0.47))
m_front = render_tight(an_p, an_n, an_I, an_r, 'front')
make_overlay(bp_front, m_front, 'FRONT OVERLAY: F40 M1 vs US Patent D306,274 Fig.2 (Ferrari/Pininfarina 1990)', OUT / 'overlay_blueprint_front.png')

# Top patent plate is vertical (nose at bottom); rotate 90° CW so nose points left (-Y -> right? Let's match render_tight top!)
bp_top_raw = crop_ink(Image.open('/tmp/f40ref/patent_top.jpg'), (0.34, 0.18, 0.74, 0.89))
bp_top = bp_top_raw.rotate(-90, expand=True)
m_top = render_tight(an_p, an_n, an_I, an_r, 'top')
make_overlay(bp_top, m_top, 'TOP OVERLAY: F40 M1 vs US Patent D306,274 Fig.6 (Ferrari/Pininfarina 1990)', OUT / 'overlay_blueprint_top.png')

# 3) 真車照片對照圖（側前 + 車尾）
ph_side = Image.open('/tmp/f40ref/side.jpg').convert('RGB').resize((760, 460), Image.Resampling.LANCZOS)
ph_rear = Image.open('/tmp/f40ref/rear2.jpg').convert('RGB').resize((760, 460), Image.Resampling.LANCZOS)
m_f34 = rasterize(an_p, an_n, an_I, an_r, 'front34')
m_r34 = rasterize(an_p, an_n, an_I, an_r, 'rear34')
grid = Image.new('RGB', (760 * 2 + 12, 460 * 2 + 76), (245, 246, 248))
d = ImageDraw.Draw(grid)
d.rectangle([(0, 0), (760 * 2 + 12, 36)], fill=(28, 32, 40))
d.text((14, 10), 'REAL FERRARI F40 PHOTO (Wikimedia Commons)  vs  F40 M1 REFINED MODEL', fill=(240, 244, 250))
grid.paste(ph_side, (0, 38))
grid.paste(m_f34, (772, 38))
grid.paste(ph_rear, (0, 508))
grid.paste(m_r34, (772, 508))
grid.save(OUT / 'overlay_photo_compare.png')
print('saved', OUT / 'overlay_photo_compare.png')
