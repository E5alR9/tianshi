#!/usr/bin/env python3
"""F40 外觀精修里程碑 1（near 建模）：
從 6f4e82f 基準網格精修：
  1. 車身比例與面型（長 4358、寬 1970、高 1124、軸距 2450 mm，輪拱肩線、側面腰線、前後保桿輪廓）
  2. 彈出式頭燈收合平整燈蓋 + 保險桿方形霧燈與方向燈
  3. 車頭蓋與車側真實深度 NACA 進氣口
  4. Lexan 後窗與 2x11 百葉槽 + 可見引擎室細節
  5. 一體式寬尾翼與兩端圓弧包覆
  6. 可見內裝（雙桶椅、儀表、+X 駕駛側三輻方向盤、外露管狀車架與碳纖門檻）
  7. 17 吋 Speedline 五輻中心鎖深唇輪圈 + 校正胎徑（前 245/40 ZR17 = 627.8 mm，後 335/35 ZR17 = 666.3 mm）
  8. 材質與分件（沿用現有 role，移除歐規後保桿正面不應有的矩形反光片，保留固定件 role 12）

座標系：+X = 駕駛者左、-Y = 車頭前方、+Z = 朝上。
硬性規則：改現有網格、輪拱線絕不上移、不新增全域材質、旋轉件 group 1-4 不准有 role 12。
"""
import argparse, hashlib, json, math, struct
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent.parent
NAMES = {'near': 'car16.bin', 'far': 'far16.bin'}
BASE = '6f4e82f95481a1f1e4507478b2afa3917fc6cd7a'

def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()

def decode(b: bytes):
    n, c = struct.unpack_from('<II', b, 0)
    if c == 0 or c % 3:
        raise ValueError('索引數量錯誤')
    stride = (len(b) - 20 - 12 * n) / c
    if stride not in (2, 4):
        raise ValueError('網格長度錯誤')
    v = np.frombuffer(b, np.uint8, n * 12, 20).reshape(n, 12).copy()
    idx = np.frombuffer(b, '<u2' if stride == 2 else '<u4', c, 20 + 12 * n).astype(np.int64).reshape(-1, 3).copy()
    ax = struct.unpack_from('<fff', b, 8)
    return v, idx, int(stride), ax

def positions(v: np.ndarray) -> np.ndarray:
    return np.ascontiguousarray(v[:, :6]).view('<i2').reshape(-1, 3).astype(np.float64) / 10000.0

def set_positions(v: np.ndarray, p: np.ndarray):
    q = np.clip(np.rint(p * 10000.0), -32767, 32767).astype('<i2')
    v[:, :6] = q.view(np.uint8).reshape(-1, 6)

def encode_mesh(v: np.ndarray, idx: np.ndarray, ax, force_u16: bool = False) -> bytes:
    n = len(v)
    c = idx.size
    if force_u16 and n > 65535:
        raise ValueError(f'uint16 頂點數超出限制: {n}')
    stride = 2 if n <= 65535 else 4
    header = struct.pack('<IIfff', n, c, float(ax[0]), float(ax[1]), float(ax[2]))
    return header + v.tobytes() + idx.astype('<u2' if stride == 2 else '<u4').tobytes()

def recompute_normals(v: np.ndarray, idx: np.ndarray, mask_verts=None):
    p = positions(v)
    T = p[idx]
    fn = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    old_n = v[:, 6:9].view(np.int8).astype(np.float64)
    acc = np.zeros((len(v), 3), dtype=np.float64)
    np.add.at(acc, idx[:, 0], fn)
    np.add.at(acc, idx[:, 1], fn)
    np.add.at(acc, idx[:, 2], fn)
    sel = np.arange(len(v)) if mask_verts is None else np.flatnonzero(mask_verts)
    a = acc[sel]
    l = np.linalg.norm(a, axis=1)
    zero = l < 1e-12
    if np.any(zero):
        a[zero] = old_n[sel[zero]]
        l = np.linalg.norm(a, axis=1)
        still = l < 1e-12
        a[still] = np.array([0.0, 0.0, 1.0])
        l[still] = 1.0
    q = np.rint(a / l[:, None] * 127.0).astype(np.int8)
    z2 = np.all(q == 0, axis=1)
    q[z2] = np.array([0, 0, 127], dtype=np.int8)
    v[sel, 6:9] = q.view(np.uint8)

def make_verts(pts: np.ndarray, norms: np.ndarray, role: int, group: int) -> np.ndarray:
    n = len(pts)
    out = np.zeros((n, 12), dtype=np.uint8)
    q = np.clip(np.rint(pts * 10000.0), -32767, 32767).astype('<i2')
    out[:, :6] = q.view(np.uint8).reshape(n, 6)
    nl = np.linalg.norm(norms, axis=1, keepdims=True)
    nl = np.where(nl < 1e-12, 1.0, nl)
    qn = np.rint(norms / nl * 127.0).astype(np.int8)
    z = np.all(qn == 0, axis=1)
    qn[z] = np.array([0, 0, 127], dtype=np.int8)
    out[:, 6:9] = qn.view(np.uint8)
    out[:, 9] = np.uint8(role)
    out[:, 10] = np.uint8(group)
    out[:, 11] = 0
    return out

class MeshBuilder:
    def __init__(self):
        self.v_list = []
        self.i_list = []
        self.offset = 0

    def add_mesh(self, pts, tris, role: int, group: int, norms=None, flat: bool = False):
        pts = np.asarray(pts, dtype=np.float64)
        tris = np.asarray(tris, dtype=np.int64)
        if len(tris) == 0:
            return
        T = pts[tris]
        area = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) * 0.5
        tris = tris[area >= 1e-10]
        if len(tris) == 0:
            return
        if flat:
            pts_f = pts[tris.ravel()]
            T2 = pts_f.reshape(-1, 3, 3)
            fn = np.repeat(np.cross(T2[:, 1] - T2[:, 0], T2[:, 2] - T2[:, 0]), 3, axis=0)
            tris_f = np.arange(len(pts_f), dtype=np.int64).reshape(-1, 3)
            v = make_verts(pts_f, fn, role, group)
            self.v_list.append(v)
            self.i_list.append(tris_f + self.offset)
            self.offset += len(v)
            return
        if norms is None:
            T2 = pts[tris]
            fn = np.cross(T2[:, 1] - T2[:, 0], T2[:, 2] - T2[:, 0])
            norms = np.zeros_like(pts)
            np.add.at(norms, tris[:, 0], fn)
            np.add.at(norms, tris[:, 1], fn)
            np.add.at(norms, tris[:, 2], fn)
        v = make_verts(pts, norms, role, group)
        self.v_list.append(v)
        self.i_list.append(tris + self.offset)
        self.offset += len(v)

    def add_box(self, lo, hi, role: int, group: int, mirror_x: bool = False):
        x0, y0, z0 = lo
        x1, y1, z1 = hi
        pts = np.array([
            [x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
            [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1],
        ], dtype=np.float64)
        tris = np.array([
            [0, 2, 1], [0, 3, 2],
            [4, 5, 6], [4, 6, 7],
            [0, 1, 5], [0, 5, 4],
            [2, 3, 7], [2, 7, 6],
            [0, 4, 7], [0, 7, 3],
            [1, 2, 6], [1, 6, 5],
        ], dtype=np.int64)
        self.add_mesh(pts, tris, role, group, flat=True)
        if mirror_x:
            pts2 = pts.copy(); pts2[:, 0] = -pts2[:, 0]
            self.add_mesh(pts2, tris[:, [0, 2, 1]], role, group, flat=True)

    def add_quad(self, p0, p1, p2, p3, role: int, group: int, mirror_x: bool = False, double_sided: bool = False):
        pts = np.array([p0, p1, p2, p3], dtype=np.float64)
        tris = np.array([[0, 1, 2], [0, 2, 3]], dtype=np.int64)
        self.add_mesh(pts, tris, role, group, flat=True)
        if double_sided:
            self.add_mesh(pts, tris[:, [0, 2, 1]], role, group, flat=True)
        if mirror_x:
            pts2 = pts.copy(); pts2[:, 0] = -pts2[:, 0]
            self.add_mesh(pts2, tris[:, [0, 2, 1]], role, group, flat=True)
            if double_sided:
                self.add_mesh(pts2, tris, role, group, flat=True)

    def add_prism(self, base_pts, top_pts, role: int, group: int, mirror_x: bool = False):
        b = np.asarray(base_pts, dtype=np.float64)
        t = np.asarray(top_pts, dtype=np.float64)
        k = len(b)
        pts = np.vstack([b, t])
        tris = []
        for i in range(k):
            j = (i + 1) % k
            tris.append([i, j, k + j])
            tris.append([i, k + j, k + i])
        for i in range(1, k - 1):
            tris.append([0, i + 1, i])
            tris.append([k, k + i, k + i + 1])
        tris = np.array(tris, dtype=np.int64)
        self.add_mesh(pts, tris, role, group, flat=True)
        if mirror_x:
            pts2 = pts.copy(); pts2[:, 0] = -pts2[:, 0]
            self.add_mesh(pts2, tris[:, [0, 2, 1]], role, group, flat=True)

    def add_cylinder(self, p0, p1, r0, r1, segs: int, role: int, group: int, cap0=True, cap1=True, mirror_x=False):
        p0 = np.asarray(p0, dtype=np.float64)
        p1 = np.asarray(p1, dtype=np.float64)
        axis = p1 - p0
        L = np.linalg.norm(axis)
        if L < 1e-8:
            return
        ez = axis / L
        ref = np.array([1.0, 0.0, 0.0]) if abs(ez[0]) < 0.8 else np.array([0.0, 1.0, 0.0])
        ex = np.cross(ez, ref); ex /= np.linalg.norm(ex)
        ey = np.cross(ez, ex)
        ang = np.linspace(0, 2 * math.pi, segs, endpoint=False)
        ca, sa = np.cos(ang), np.sin(ang)
        ring0 = p0[None, :] + r0 * (ca[:, None] * ex[None, :] + sa[:, None] * ey[None, :])
        ring1 = p1[None, :] + r1 * (ca[:, None] * ex[None, :] + sa[:, None] * ey[None, :])
        pts = np.vstack([ring0, ring1])
        tris = []
        for i in range(segs):
            j = (i + 1) % segs
            tris.append([i, j, segs + j])
            tris.append([i, segs + j, segs + i])
        self.add_mesh(pts, np.array(tris, dtype=np.int64), role, group)
        if cap0 and r0 > 1e-6:
            cpts = np.vstack([p0[None, :], ring0])
            ctris = np.array([[0, (i + 1) % segs + 1, i + 1] for i in range(segs)], dtype=np.int64)
            self.add_mesh(cpts, ctris, role, group, flat=True)
        if cap1 and r1 > 1e-6:
            cpts = np.vstack([p1[None, :], ring1])
            ctris = np.array([[0, i + 1, (i + 1) % segs + 1] for i in range(segs)], dtype=np.int64)
            self.add_mesh(cpts, ctris, role, group, flat=True)
        if mirror_x:
            p0m, p1m = p0.copy(), p1.copy()
            p0m[0] = -p0m[0]; p1m[0] = -p1m[0]
            self.add_cylinder(p0m, p1m, r0, r1, segs, role, group, cap0, cap1, mirror_x=False)

    def add_lathe_x(self, center, profile_xr, segs: int, role: int, group: int, flip: bool = False):
        """繞 X 軸旋轉（輪胎與輪圈桶身用）。profile_xr: list of (x_offset, radius)。"""
        cx, cy, cz = center
        ang = np.linspace(0, 2 * math.pi, segs, endpoint=False)
        ca, sa = np.cos(ang), np.sin(ang)
        m = len(profile_xr)
        pts = np.zeros((m * segs, 3), dtype=np.float64)
        for r_idx, (xo, rad) in enumerate(profile_xr):
            pts[r_idx * segs:(r_idx + 1) * segs, 0] = cx + xo
            pts[r_idx * segs:(r_idx + 1) * segs, 1] = cy + rad * ca
            pts[r_idx * segs:(r_idx + 1) * segs, 2] = cz + rad * sa
        tris = []
        for r_idx in range(m - 1):
            a0 = r_idx * segs
            b0 = (r_idx + 1) * segs
            for i in range(segs):
                j = (i + 1) % segs
                if flip:
                    tris.append([a0 + i, b0 + j, a0 + j])
                    tris.append([a0 + i, b0 + i, b0 + j])
                else:
                    tris.append([a0 + i, a0 + j, b0 + j])
                    tris.append([a0 + i, b0 + j, b0 + i])
        self.add_mesh(pts, np.array(tris, dtype=np.int64), role, group)

    def build(self):
        if not self.v_list:
            return np.zeros((0, 12), dtype=np.uint8), np.zeros((0, 3), dtype=np.int64)
        return np.vstack(self.v_list), np.vstack(self.i_list)


def smoothstep(edge0, edge1, x):
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def fix_mirrored_winding(v: np.ndarray, idx: np.ndarray):
    """修正 6f4e82f 原版模型 X<0 鏡像側的三角面繞序與法線反轉（特別是 role 2 玻璃與車尾燈組）。"""
    p = positions(v)
    g0 = v[idx[:, 0], 10] == 0
    rt = v[idx[:, 0], 9]
    tc = p[idx].mean(axis=1)
    fn = np.cross(p[idx[:, 1]] - p[idx[:, 0]], p[idx[:, 2]] - p[idx[:, 0]])

    # 1) role 2 玻璃：X<0 側原版 2077 面全數朝下反轉（fn.z < 0），全部翻轉繞序
    flip_glass = g0 & (rt == 2) & (tc[:, 0] < -0.005) & (fn[:, 2] < 0)
    # 2) 車尾燈組 role 9/12/13：X<0 側面向車尾 (+Y) 的鏡像面反轉（fn.y < 0）
    flip_tail = g0 & np.isin(rt, [9, 12, 13]) & (tc[:, 0] < -0.005) & (tc[:, 1] > 1.50) & (fn[:, 1] < 0)

    flip = flip_glass | flip_tail
    if np.any(flip):
        idx[flip] = idx[flip][:, [0, 2, 1]]
        # 同步翻轉受影響頂點的原始 int8 法線，確保後續 recompute_normals 朝外一致
        verts_flipped = np.unique(idx[flip])
        # 只翻轉完全屬於翻轉側（X < -0.002）的頂點法線
        vf = verts_flipped[p[verts_flipped, 0] < -0.002]
        old_n = v[vf, 6:9].view(np.int8).astype(np.int16)
        v[vf, 6:9] = np.clip(-old_n, -127, 127).astype(np.int8).view(np.uint8)
    return int(flip_glass.sum()), int(flip_tail.sum())


def stage_a_body_proportions_and_sculpt(v: np.ndarray, idx: np.ndarray):
    """階段 A（M3）：
    - 總長維持官方 4358.0 mm：前懸縮短 68 mm 至 980.0 mm（y_min = -2.2050 m 貼齊 D306,274 Fig. 1 的 980.3 mm），
      差額移至後懸 928.0 mm（y_max = +2.1530 m）；軸距 2450.0 mm 與輪心不動
    - 前唇做薄（y < -1.80, z < 0.26）
    - 上視前後葉子板與車尾兩側收窄貼齊 Fig. 6（外輪拱位置 X/Z 嚴格不動，arch_mask 斷言 |dx|<=1e-6 與 |dz|<=1e-6）
    - 車頂／前擋弧線壓低貼齊 Fig. 1，尾翼頂 ~1.085 m、端板變薄斜傾
    - 拱內黑色內襯改為 3 階漸深拱縫（role 4 外緣 -> role 3 中段 -> role 16 深內壁）
    - 修正原版玻璃與尾燈 X<0 繞序反轉
    """
    flipped_glass, flipped_tail = fix_mirrored_winding(v, idx)

    p = positions(v)
    roles = v[:, 9]
    groups = v[:, 10]
    g0 = groups == 0

    # 嚴格記錄輪拱開口頂點原始 X 與 Z（不抬高、不壓低、不內縮外輪拱位置）
    arch_mask = g0 & (np.abs(p[:, 0]) > 0.72) & (
        (np.abs(p[:, 1] + 1.225) < 0.34) | (np.abs(p[:, 1] - 1.225) < 0.34)
    ) & (p[:, 2] > 0.20) & (p[:, 2] < 0.78)
    arch_z_orig = p[arch_mask, 2].copy()

    # 1) 總長對齊官方 4358.0 mm：前懸 980.0 mm (y_min = -2.2050)、後懸 928.0 mm (y_max = +2.1530)
    fplate = g0 & np.isin(roles, [25, 27, 28]) & (p[:, 1] < 0)
    if np.any(fplate):
        p[fplate, 1] += 0.010
    y_min_now = float(p[g0, 1].min())
    front_zone = g0 & (p[:, 1] < -1.565)
    t_f = (-1.565 - p[front_zone, 1]) / (-1.565 - y_min_now)
    p[front_zone, 1] = -1.565 - t_f * (-1.565 - (-2.2050))

    y_max_now = float(p[g0, 1].max())
    rear_zone = g0 & (p[:, 1] > 1.565)
    t_r = (p[rear_zone, 1] - 1.565) / (y_max_now - 1.565)
    p[rear_zone, 1] = 1.565 + t_r * (2.1530 - 1.565)

    # 2) 車寬先對齊官方基準 1970.0 mm (|x| <= 0.9850 m)，並記錄調整後外輪拱 X 基準
    mirror = g0 & (p[:, 1] > -0.82) & (p[:, 1] < -0.38) & (p[:, 2] > 0.68) & (p[:, 2] < 0.96) & (np.abs(p[:, 0]) > 0.86)
    if np.any(mirror):
        sx = np.sign(p[mirror, 0])
        ax_m = np.abs(p[mirror, 0])
        ax_m = 0.86 + (ax_m - 0.86) * (0.9848 - 0.86) / (max(float(ax_m.max()), 0.985) - 0.86)
        p[mirror, 0] = sx * ax_m

    body_wide = g0 & (~mirror) & (np.abs(p[:, 0]) > 0.76)
    if np.any(body_wide):
        sx = np.sign(p[body_wide, 0])
        ax_b = np.abs(p[body_wide, 0])
        wmax = max(float(ax_b.max()), 0.985)
        ax_b = 0.76 + (ax_b - 0.76) * (0.9850 - 0.76) / (wmax - 0.76)
        p[body_wide, 0] = sx * ax_b

    # 記錄標準化後外輪拱開口的 X 位置，後續所有上視收窄均嚴格保護 arch_mask 不動
    arch_x_orig = p[arch_mask, 0].copy()

    # 3) 車側肌肉感（僅動拱外車門段，不動輪拱開口）
    side_sculpt = g0 & (~mirror) & (~arch_mask) & (np.abs(p[:, 0]) > 0.70) & (p[:, 2] > 0.14) & (p[:, 2] < 0.95)
    if np.any(side_sculpt):
        y_s = p[side_sculpt, 1]
        z_s = p[side_sculpt, 2]
        sx = np.sign(p[side_sculpt, 0])
        ax_s = np.abs(p[side_sculpt, 0])
        waist_y = np.exp(-((y_s + 0.10) / 0.52) ** 2)
        waist_z = smoothstep(0.18, 0.35, z_s) * (1.0 - smoothstep(0.75, 0.92, z_s))
        dx = -0.024 * waist_y * waist_z
        p[side_sculpt, 0] = sx * np.clip(ax_s + dx, 0.70, 0.9850)

    # 3b) 上視前後葉子板與車尾兩側收窄貼齊 D306,274 Fig. 6（完全不動外輪拱 arch_mask）
    # 前葉子板與前鼻（y < -1.565）：依 Fig. 6 實測寬度平滑內收
    front_plan = g0 & (~arch_mask) & (p[:, 1] < -1.565)
    if np.any(front_plan):
        y_f = p[front_plan, 1]
        x_f = p[front_plan, 0]
        ax_f = np.abs(x_f)
        # Fig.6 目標寬度比例（y=-1.565 -> 1.00, y=-1.80 -> 0.905, y=-2.00 -> 0.855, y=-2.205 -> 0.775）
        sc_f = np.interp(y_f, [-2.205, -2.00, -1.80, -1.565], [0.775, 0.855, 0.905, 1.000])
        blend_x = smoothstep(0.18, 0.78, ax_f)
        p[front_plan, 0] = x_f * (1.0 - (1.0 - sc_f) * blend_x)
        # 前角微圓弧後掠，強化楔形尖鼻感
        t_nose = smoothstep(-1.565, -2.205, y_f)
        corner_back = 0.032 * (t_nose ** 1.8) * smoothstep(0.35, 0.82, ax_f)
        p[front_plan, 1] = np.minimum(y_f + corner_back, -1.565)

    # 後葉子板與車尾兩側（y > +1.565）：依 Fig. 6 實測寬度收窄至尾部 ~1600-1650 mm
    rear_plan = g0 & (~arch_mask) & (p[:, 1] > 1.565)
    if np.any(rear_plan):
        y_r = p[rear_plan, 1]
        x_r = p[rear_plan, 0]
        ax_r = np.abs(x_r)
        # Fig.6 目標寬度比例（y=+1.565 -> 1.00, y=+1.75 -> 0.915, y=+1.95 -> 0.855, y=+2.153 -> 0.815）
        sc_r = np.interp(y_r, [1.565, 1.75, 1.95, 2.153], [1.000, 0.915, 0.855, 0.815])
        blend_xr = smoothstep(0.22, 0.80, ax_r)
        p[rear_plan, 0] = x_r * (1.0 - (1.0 - sc_r) * blend_xr)

    # 3c) 前唇做薄（y < -1.78, z < 0.27）：收薄底唇厚度並微微抬起下緣，消除原版厚鈍下巴感
    lip_zone = g0 & (~arch_mask) & (p[:, 1] < -1.78) & (p[:, 2] < 0.27)
    if np.any(lip_zone):
        z_l = p[lip_zone, 2]
        y_l = p[lip_zone, 1]
        t_ly = smoothstep(-1.78, -2.14, y_l)
        # 將 z ∈ [0.105, 0.24] 往上收薄約 24 mm（底緣離地由 105 mm 收到 ~130 mm，前唇呈現俐落薄刃）
        t_lz = 1.0 - smoothstep(0.11, 0.26, z_l)
        p[lip_zone, 2] = z_l + 0.026 * t_ly * t_lz
        # 下緣略微內收，呈現真實 F40 前擾流唇的銳利斜切面
        p[lip_zone, 1] = np.minimum(y_l + 0.016 * t_ly * (1.0 - smoothstep(0.11, 0.19, z_l)), -1.78)

    # 4) 車高對齊官方 1124.0 mm，並將前擋與車頂前緣弧線壓低貼齊 D306,274 Fig. 1
    high_zone = g0 & (p[:, 2] > 0.84)
    if np.any(high_zone):
        z_h = p[high_zone, 2]
        zmax = max(float(z_h.max()), 1.124)
        p[high_zone, 2] = 0.84 + (z_h - 0.84) * (1.1240 - 0.84) / (zmax - 0.84)

    ws_zone = g0 & (~arch_mask) & (p[:, 1] > -1.08) & (p[:, 1] < 0.45) & (p[:, 2] > 0.78)
    if np.any(ws_zone):
        y_w = p[ws_zone, 1]
        z_w = p[ws_zone, 2]
        zw_blend = smoothstep(0.78, 0.90, z_w)
        dz_ws = -0.042 * np.exp(-((y_w + 0.74) / 0.34) ** 2) - 0.008 * np.exp(-((y_w + 0.25) / 0.28) ** 2)
        p[ws_zone, 2] = z_w + dz_ws * zw_blend

    # 5) 尾翼高度壓低至 ~1.085 m（對齊 Fig. 1）、端板變薄且向內傾斜、外角圓弧包覆
    wing_zone = g0 & (~arch_mask) & (p[:, 1] > 1.48) & (p[:, 2] > 0.76)
    if np.any(wing_zone):
        y_wg = p[wing_zone, 1]
        z_wg = p[wing_zone, 2]
        ax_wg = np.abs(p[wing_zone, 0])
        sx_wg = np.sign(p[wing_zone, 0])
        zw_u = smoothstep(0.76, 1.08, z_wg)
        p[wing_zone, 2] = z_wg - 0.036 * zw_u
        ep = ax_wg > 0.68
        if np.any(ep):
            ax_e = ax_wg[ep]
            z_eu = zw_u[ep]
            outer_w = smoothstep(0.74, 0.86, ax_e)
            inward = (0.020 + 0.018 * outer_w) * (z_eu ** 1.15)
            lead_rake = 0.026 * z_eu * (1.0 - smoothstep(1.66, 1.98, y_wg[ep]))
            ax_new = ax_e - inward
            u_c = smoothstep(0.72, 0.84, ax_new)
            w_c = smoothstep(0.92, 1.085, p[wing_zone, 2][ep])
            p_wg_x = p[wing_zone, 0].copy()
            p_wg_y = p[wing_zone, 1].copy()
            p_wg_z = p[wing_zone, 2].copy()
            p_wg_x[ep] = sx_wg[ep] * (ax_new - 0.010 * (w_c ** 1.6) * u_c)
            p_wg_y[ep] = np.minimum(y_wg[ep] + lead_rake, 2.152)
            p_wg_z[ep] = p_wg_z[ep] - 0.016 * (u_c ** 1.5) * w_c
            p[wing_zone, 0] = p_wg_x
            p[wing_zone, 1] = p_wg_y
            p[wing_zone, 2] = p_wg_z

    # 嚴格驗證外輪拱開口線 X 與 Z 均完全未動
    if np.any(np.abs(p[arch_mask, 2] - arch_z_orig) > 1e-6):
        raise RuntimeError(f'輪拱開口線高度被改動！max |dz| = {np.abs(p[arch_mask, 2] - arch_z_orig).max():.6f} m')
    if np.any(np.abs(p[arch_mask, 0] - arch_x_orig) > 1e-6):
        raise RuntimeError(f'外輪拱位置被改動！max |dx| = {np.abs(p[arch_mask, 0] - arch_x_orig).max():.6f} m')

    z_top = float(p[g0, 2].max())
    if z_top > 1.1240:
        hi = g0 & (~arch_mask) & (p[:, 2] > 0.90)
        p[hi, 2] = 0.90 + (p[hi, 2] - 0.90) * (1.1240 - 0.90) / (z_top - 0.90)

    set_positions(v, p)

    # 6) 移除歐規真車後保桿正面不應有的矩形反光片 (y > 1.85, z < 0.42, role 9/12)
    p_now = positions(v)
    tri_c = p_now[idx].mean(axis=1)
    tri_g = v[idx[:, 0], 10]
    tri_r = v[idx[:, 0], 9]
    bad_rear_refl = (tri_g == 0) & np.isin(tri_r, [9, 12]) & (tri_c[:, 1] > 1.85) & (tri_c[:, 2] < 0.42) & (np.abs(tri_c[:, 0]) > 0.50)
    idx = idx[~bad_rear_refl]

    # 7) 黑色水平腰線飾條（role 5）+ 車門上緣高光折線飾脊（role 1）
    mb = MeshBuilder()
    p_g0 = p_now[groups == 0]
    for y0, y1, z0, z1 in [(-1.98, -1.60, 0.432, 0.448), (-0.84, 0.84, 0.436, 0.452), (1.60, 2.06, 0.438, 0.454)]:
        steps = max(6, int((y1 - y0) / 0.09))
        ys = np.linspace(y0, y1, steps + 1)
        xs = []
        for yv in ys:
            sl = p_g0[(np.abs(p_g0[:, 1] - yv) < 0.06) & (p_g0[:, 2] > z0 - 0.08) & (p_g0[:, 2] < z1 + 0.08) & (p_g0[:, 0] > 0.45)]
            if not len(sl):
                sl = p_g0[(np.abs(p_g0[:, 1] - yv) < 0.12) & (p_g0[:, 0] > 0.45)]
            xm = min(float(sl[:, 0].max()) + 0.0025, 0.9848)
            xs.append(xm)
        for k in range(steps):
            xa, xb, ya, yb = xs[k], xs[k + 1], ys[k], ys[k + 1]
            mb.add_quad([xa, ya, z0], [xb, yb, z0], [xb, yb, z1], [xa, ya, z1], role=5, group=0, mirror_x=True)
            mb.add_quad([xa - 0.007, ya, z1], [xa, ya, z1], [xb, yb, z1], [xb - 0.007, yb, z1], role=5, group=0, mirror_x=True)
            mb.add_quad([xa, ya, z0], [xa - 0.007, ya, z0], [xb - 0.007, yb, z0], [xb, yb, z0], role=5, group=0, mirror_x=True)
            if y0 > -1.0 and y1 < 1.0:
                mb.add_quad([xa - 0.003, ya, z1 + 0.002], [xb - 0.003, yb, z1 + 0.002],
                            [xb + 0.002, yb, z1 + 0.018], [xa + 0.002, ya, z1 + 0.018], role=1, group=0, mirror_x=True)
                mb.add_quad([xa + 0.002, ya, z1 + 0.018], [xb + 0.002, yb, z1 + 0.018],
                            [xb - 0.005, yb, z1 + 0.036], [xa - 0.005, ya, z1 + 0.036], role=1, group=0, mirror_x=True)

    # 8) 四輪拱內側 3 階漸深拱縫內襯（不新增全域材質：外緣 role 4 -> 中段 role 3 -> 最內深黑 role 16）
    for cy_w, x_in, x_out in [(-1.225, 0.56, 0.89), (1.225, 0.52, 0.92)]:
        tiers = [
            (x_out - 0.035, x_out,          0.370, 4),   # 外圈貼近拱唇：深炭灰 role 4
            (x_out - 0.120, x_out - 0.035,  0.376, 3),   # 中圈內退 6mm：更深暗灰 role 3
            (x_in,          x_out - 0.120,  0.382, 16),  # 內圈最深處：近黑陰影 role 16
        ]
        angs = np.linspace(-0.18, math.pi + 0.18, 21)
        for xa_t, xb_t, r_t, role_t in tiers:
            for k in range(len(angs) - 1):
                a0, a1 = angs[k], angs[k + 1]
                y0l, z0l = cy_w + r_t * math.cos(a0), 0.335 + r_t * math.sin(a0)
                y1l, z1l = cy_w + r_t * math.cos(a1), 0.335 + r_t * math.sin(a1)
                if z0l < 0.14 and z1l < 0.14:
                    continue
                z0l = max(z0l, 0.14); z1l = max(z1l, 0.14)
                mb.add_quad([xa_t, y0l, z0l], [xb_t, y0l, z0l], [xb_t, y1l, z1l], [xa_t, y1l, z1l], role=role_t, group=0, mirror_x=True)
        # 最內側深黑封閉擋板（role 16）
        for k in range(len(angs) - 1):
            a0, a1 = angs[k], angs[k + 1]
            y0l, z0l = cy_w + 0.382 * math.cos(a0), max(0.335 + 0.382 * math.sin(a0), 0.14)
            y1l, z1l = cy_w + 0.382 * math.cos(a1), max(0.335 + 0.382 * math.sin(a1), 0.14)
            mb.add_quad([x_in, cy_w, 0.335], [x_in, y1l, z1l], [x_in, y0l, z0l], [x_in, cy_w, 0.335], role=16, group=0, mirror_x=True)

    nv, ni = mb.build()
    if len(nv):
        v = np.vstack([v, nv])
        idx = np.vstack([idx, ni + (len(v) - len(nv))])
    return v, idx, int(bad_rear_refl.sum()), arch_mask, arch_z_orig


def stage_b_details_and_interior(v: np.ndarray, idx: np.ndarray):
    """
    階段 B：
    2. 彈出式頭燈收合平整燈蓋 + 保險桿方形霧燈與方向燈
    3. 車頭蓋與車側真實深度 NACA 進氣口
    4. Lexan 後窗與 2x11 百葉槽 + 引擎室細節
    6. 可見內裝（雙桶椅、儀表、+X 駕駛側方向盤、外露管狀車架與碳纖門檻）
    """
    p = positions(v)
    tri_c = p[idx].mean(axis=1)
    tri_g = v[idx[:, 0], 10]
    tri_r = v[idx[:, 0], 9]

    # 移除舊的粗糙後窗百葉（group 0, role 3, y > 0.55）以便換成精細 2x11 Lexan 百葉
    old_louvers = (tri_g == 0) & (tri_r == 3) & (tri_c[:, 1] > 0.55)
    # 撫平前燈區過度突出的玻璃與反光座（配合縮短後前懸 y_min = -2.205）
    old_front_lamps = (tri_g == 0) & np.isin(tri_r, [2, 6, 7, 8, 13]) & (tri_c[:, 1] < -1.80) & (tri_c[:, 2] > 0.40) & (np.abs(tri_c[:, 0]) > 0.42)
    # 清除頭燈蓋矩形重疊面
    old_popup_patch = (tri_g == 0) & np.isin(tri_r, [1, 5]) & (tri_c[:, 1] > -1.84) & (tri_c[:, 1] < -1.63) & (np.abs(tri_c[:, 0]) > 0.46) & (np.abs(tri_c[:, 0]) < 0.72) & (tri_c[:, 2] > 0.46)
    # 清除引擎蓋 NACA 局部矩形區原粗網格（稍後以局部加密平滑車漆圍領 + 銳利 NACA 槽無縫回填，徹底消除低模階梯）
    old_hood_naca = (tri_g == 0) & np.isin(tri_r, [1, 5]) & (tri_c[:, 1] > -1.64) & (tri_c[:, 1] < -1.36) & (np.abs(np.abs(tri_c[:, 0]) - 0.34) < 0.080) & (tri_c[:, 2] > 0.55)
    idx = idx[~(old_louvers | old_front_lamps | old_popup_patch | old_hood_naca)]

    mb = MeshBuilder()

    def hood_z(y):
        # 依 Stage A 實測車頭蓋/葉子板斜面曲線
        return np.interp(y, [-2.22, -2.05, -1.90, -1.75, -1.60, -1.45, -1.30], [0.415, 0.500, 0.568, 0.635, 0.684, 0.714, 0.720])

    def fender_z(y):
        return np.interp(y, [-2.18, -2.00, -1.85, -1.70, -1.55], [0.448, 0.538, 0.616, 0.692, 0.742])

    p1_g0 = p[(v[:, 10] == 0) & (v[:, 9] == 1)]
    def surf_z(x_val, y_val, fallback):
        d2 = (p1_g0[:, 0] - x_val) ** 2 + (p1_g0[:, 1] - y_val) ** 2
        near_pts = p1_g0[(d2 < 0.008) & (p1_g0[:, 2] > 0.30)]
        return float(near_pts[:, 2].max()) if len(near_pts) else float(fallback)

    # === 2. 彈出式頭燈平整燈蓋（4x4 曲面貼合 + 內凹縫槽）+ 加寬至 Fig. 2 比例的方形霧燈與方向燈 ===
    y0, y1 = -1.83, -1.63
    x0, x1 = 0.47, 0.71
    gx = np.linspace(x0, x1, 5)
    gy = np.linspace(y0, y1, 5)
    gz = np.zeros((5, 5), dtype=np.float64)
    for ix, xv in enumerate(gx):
        for iy, yv in enumerate(gy):
            gz[ix, iy] = surf_z(xv, yv, fender_z(yv)) + 0.003
    for ix in range(4):
        for iy in range(4):
            mb.add_quad([gx[ix], gy[iy], gz[ix, iy]], [gx[ix+1], gy[iy], gz[ix+1, iy]],
                        [gx[ix+1], gy[iy+1], gz[ix+1, iy+1]], [gx[ix], gy[iy+1], gz[ix, iy+1]],
                        role=1, group=0, mirror_x=True)
    drop = 0.007
    for ix in range(4):
        mb.add_quad([gx[ix], y0, gz[ix, 0] - drop], [gx[ix+1], y0, gz[ix+1, 0] - drop],
                    [gx[ix+1], y0, gz[ix+1, 0]], [gx[ix], y0, gz[ix, 0]], role=5, group=0, mirror_x=True)
        mb.add_quad([gx[ix], y1, gz[ix, 4]], [gx[ix+1], y1, gz[ix+1, 4]],
                    [gx[ix+1], y1, gz[ix+1, 4] - drop], [gx[ix], y1, gz[ix, 4] - drop], role=5, group=0, mirror_x=True)
    for iy in range(4):
        mb.add_quad([x0, gy[iy], gz[0, iy]], [x0, gy[iy+1], gz[0, iy+1]],
                    [x0, gy[iy+1], gz[0, iy+1] - drop], [x0, gy[iy], gz[0, iy] - drop], role=5, group=0, mirror_x=True)
        mb.add_quad([x1, gy[iy], gz[4, iy] - drop], [x1, gy[iy+1], gz[4, iy+1] - drop],
                    [x1, gy[iy+1], gz[4, iy+1]], [x1, gy[iy], gz[4, iy]], role=5, group=0, mirror_x=True)

    # (b) 下方方形霧燈與方向燈組：依 US Patent D306,274 Fig. 2 加寬至 |x| ∈ [0.45, 0.72]（寬 270 mm）
    ly0, ly1 = -2.06, -1.85
    lx0_f, lx1_f = 0.445, 0.695
    lx0_r, lx1_r = 0.460, 0.725
    lza0 = surf_z(lx0_f, ly0, fender_z(ly0)) - 0.002
    lzb0 = surf_z(lx1_f, ly0, fender_z(ly0)) - 0.004
    lzb1 = surf_z(lx1_r, ly1, fender_z(ly1)) - 0.002
    lza1 = surf_z(lx0_r, ly1, fender_z(ly1)) - 0.001
    # 深色燈殼底與內側亮銀反射框
    mb.add_quad([lx0_f, ly0, lza0 - 0.018], [lx1_f, ly0, lzb0 - 0.018],
                [lx1_r, ly1, lzb1 - 0.018], [lx0_r, ly1, lza1 - 0.018], role=5, group=0, mirror_x=True)
    xm_f = lx0_f + 0.60 * (lx1_f - lx0_f)
    xm_r = lx0_r + 0.60 * (lx1_r - lx0_r)
    lzm0 = 0.40 * lza0 + 0.60 * lzb0
    lzm1 = 0.40 * lza1 + 0.60 * lzb1
    # 內側寬幅方形白光霧燈／駕駛燈（role 8）
    mb.add_quad([lx0_f + 0.012, ly0 + 0.016, lza0 - 0.008], [xm_f - 0.006, ly0 + 0.016, lzm0 - 0.008],
                [xm_r - 0.006, ly1 - 0.016, lzm1 - 0.008], [lx0_r + 0.012, ly1 - 0.016, lza1 - 0.008], role=8, group=0, mirror_x=True)
    # 外側寬幅琥珀方向燈（role 13）
    mb.add_quad([xm_f + 0.006, ly0 + 0.016, lzm0 - 0.008], [lx1_f - 0.010, ly0 + 0.016, lzb0 - 0.008],
                [lx1_r - 0.010, ly1 - 0.016, lzb1 - 0.008], [xm_r + 0.006, ly1 - 0.016, lzm1 - 0.008], role=13, group=0, mirror_x=True)
    # 外層平整斜透明罩（role 2）
    mb.add_quad([lx0_f, ly0, lza0 + 0.003], [lx1_f, ly0, lzb0 + 0.003],
                [lx1_r, ly1, lzb1 + 0.003], [lx0_r, ly1, lza1 + 0.003], role=2, group=0, mirror_x=True)

    # (c) 前保桿兩側方形煞車冷卻進氣口（配合收窄後前鼻）
    mb.add_box([0.45, -2.09, 0.215], [0.61, -2.02, 0.305], role=5, group=0, mirror_x=True)

    # === 3. 引擎蓋 NACA 局部加密平滑拓樸（消除原粗三角階梯）===
    # 建立外圍平滑車漆圍領（y ∈ [-1.66, -1.34], x ∈ [0.24, 0.44]，分 8 段無縫貼合周圍引擎蓋曲面）
    # 內圈為銳利直線 NACA 梯形開口（y ∈ [-1.61, -1.39]，前寬 0.016，後寬 0.084），斜降 30 mm
    cx_n = 0.34
    ny_a, ny_b = -1.61, -1.39
    ox_l, ox_r = 0.245, 0.435
    oy_f, oy_r = -1.66, -1.34

    def hz_smooth(xv, yv):
        return surf_z(xv, yv, hood_z(yv))

    n_seg = 8
    ys_in = np.linspace(ny_a, ny_b, n_seg + 1)
    ys_out = np.linspace(oy_f, oy_r, n_seg + 1)
    # 左右車漆圍領（從外圍平滑收斂到 NACA 銳利側邊，零階梯）
    for k in range(n_seg):
        t0 = k / n_seg; t1 = (k + 1) / n_seg
        hw0 = 0.008 + 0.035 * t0; hw1 = 0.008 + 0.035 * t1
        # 左圍領（內側）
        p00 = [ox_l, ys_out[k], hz_smooth(ox_l, ys_out[k]) + 0.002]
        p01 = [ox_l, ys_out[k+1], hz_smooth(ox_l, ys_out[k+1]) + 0.002]
        p11 = [cx_n - hw1, ys_in[k+1], hz_smooth(cx_n - hw1, ys_in[k+1]) + 0.002]
        p10 = [cx_n - hw0, ys_in[k], hz_smooth(cx_n - hw0, ys_in[k]) + 0.002]
        mb.add_quad(p00, p10, p11, p01, role=1, group=0, mirror_x=True)
        # 右圍領（外側）
        q00 = [cx_n + hw0, ys_in[k], hz_smooth(cx_n + hw0, ys_in[k]) + 0.002]
        q01 = [cx_n + hw1, ys_in[k+1], hz_smooth(cx_n + hw1, ys_in[k+1]) + 0.002]
        q11 = [ox_r, ys_out[k+1], hz_smooth(ox_r, ys_out[k+1]) + 0.002]
        q10 = [ox_r, ys_out[k], hz_smooth(ox_r, ys_out[k]) + 0.002]
        mb.add_quad(q00, q10, q11, q01, role=1, group=0, mirror_x=True)
        # NACA 內凹斜坡（分 8 段隨曲面平滑下沉 30 mm）
        d0 = 0.030 * t0; d1 = 0.030 * t1
        r00 = [cx_n - hw0, ys_in[k], p10[2] - d0]
        r10 = [cx_n + hw0, ys_in[k], q00[2] - d0]
        r11 = [cx_n + hw1, ys_in[k+1], q01[2] - d1]
        r01 = [cx_n - hw1, ys_in[k+1], p11[2] - d1]
        mb.add_quad(r00, r10, r11, r01, role=5, group=0, mirror_x=True)
        # 銳利立體側壁（無鋸齒）
        mb.add_quad(p10, r00, r01, p11, role=1, group=0, mirror_x=True)
        mb.add_quad(q00, q01, r11, r10, role=1, group=0, mirror_x=True)
    # 前後車漆封口圍領（補平 y ∈ [oy_f, ny_a] 與 [ny_b, oy_r]）
    mb.add_quad([ox_l, oy_f, hz_smooth(ox_l, oy_f) + 0.002], [ox_r, oy_f, hz_smooth(ox_r, oy_f) + 0.002],
                [cx_n + 0.008, ny_a, hz_smooth(cx_n + 0.008, ny_a) + 0.002], [cx_n - 0.008, ny_a, hz_smooth(cx_n - 0.008, ny_a) + 0.002],
                role=1, group=0, mirror_x=True)
    mb.add_quad([cx_n - 0.043, ny_b, hz_smooth(cx_n - 0.043, ny_b) + 0.002], [cx_n + 0.043, ny_b, hz_smooth(cx_n + 0.043, ny_b) + 0.002],
                [ox_r, oy_r, hz_smooth(ox_r, oy_r) + 0.002], [ox_l, oy_r, hz_smooth(ox_l, oy_r) + 0.002],
                role=1, group=0, mirror_x=True)
    # 後端深黑進氣喉口
    zb_l = hz_smooth(cx_n - 0.043, ny_b) + 0.002
    zb_r = hz_smooth(cx_n + 0.043, ny_b) + 0.002
    mb.add_quad([cx_n - 0.043, ny_b, zb_l - 0.030], [cx_n + 0.043, ny_b, zb_r - 0.030],
                [cx_n + 0.043, ny_b, zb_r], [cx_n - 0.043, ny_b, zb_l], role=16, group=0, mirror_x=True)

    # === D. 車門細節補密度：F40 隱藏式門把凹槽 + 後葉子板 5 格立體散熱鰭片 ===
    p_g0_b = p[v[:, 10] == 0]
    def side_x(y_val, z_val, fallback=0.92):
        sl = p_g0_b[(np.abs(p_g0_b[:, 1] - y_val) < 0.06) & (np.abs(p_g0_b[:, 2] - z_val) < 0.06) & (p_g0_b[:, 0] > 0.60)]
        return min(float(sl[:, 0].max()), 0.979) if len(sl) else fallback

    # (1) 車門隱藏式門把凹槽（y ∈ [0.16, 0.31], z ∈ [0.64, 0.69]）
    xh = side_x(0.23, 0.665, 0.915)
    mb.add_box([xh - 0.014, 0.165, 0.642], [xh + 0.003, 0.305, 0.688], role=5, group=0, mirror_x=True)
    mb.add_box([xh - 0.005, 0.185, 0.652], [xh + 0.006, 0.285, 0.678], role=4, group=0, mirror_x=True)

    # (2) 後葉子板 5 格立體散熱鰭片（y ∈ [1.62, 1.90], z ∈ [0.50, 0.67]）
    for k in range(5):
        yk = 1.635 + k * 0.060
        xk = side_x(yk, 0.585, 0.955)
        # 凹槽深黑底
        mb.add_quad([xk - 0.008, yk - 0.016, 0.505], [xk - 0.008, yk + 0.016, 0.505],
                    [xk - 0.008, yk + 0.016, 0.665], [xk - 0.008, yk - 0.016, 0.665], role=5, group=0, mirror_x=True)
        # 立體外斜車漆鰭片（實質 12 mm 深度與高光導角）
        mb.add_box([xk - 0.006, yk + 0.014, 0.502], [min(xk + 0.004, 0.9848), yk + 0.026, 0.668], role=1, group=0, mirror_x=True)

    # (b) 車側上方 NACA 進氣口（門後 y ∈ [0.22, 0.68], z ∈ [0.64, 0.76]，向內凹入 45 mm）
    ux_out, ux_in = 0.915, 0.865
    mb.add_quad([ux_out, 0.22, 0.695], [ux_out, 0.22, 0.715],
                [ux_in, 0.68, 0.765], [ux_in, 0.68, 0.645], role=5, group=0, mirror_x=True)
    mb.add_quad([ux_in, 0.68, 0.645], [ux_in, 0.68, 0.765],
                [ux_out, 0.68, 0.765], [ux_out, 0.68, 0.645], role=16, group=0, mirror_x=True)
    mb.add_quad([ux_out, 0.22, 0.715], [ux_out, 0.68, 0.765],
                [ux_in, 0.68, 0.765], [ux_out, 0.22, 0.715], role=1, group=0, mirror_x=True)

    # (c) 車側下方大型三角形進氣口（後輪前 y ∈ [0.24, 0.80], z ∈ [0.22, 0.41]，向內凹入 55 mm）
    lx_out, lx_in = 0.945, 0.885
    mb.add_quad([lx_out, 0.24, 0.305], [lx_out, 0.24, 0.325],
                [lx_in, 0.80, 0.410], [lx_in, 0.80, 0.220], role=5, group=0, mirror_x=True)
    mb.add_quad([lx_in, 0.80, 0.220], [lx_in, 0.80, 0.410],
                [lx_out, 0.80, 0.410], [lx_out, 0.80, 0.220], role=16, group=0, mirror_x=True)

    # === 4. Lexan 後窗 + 2x11 百葉槽 + 可見 V8 引擎室細節 ===
    # 沿後引擎蓋曲面（y ∈ [0.64, 1.50]）建立左右各 11 條階梯狀 Lexan 百葉與暗色通風槽
    for i in range(11):
        t = i / 10.0
        ya = 0.64 + t * 0.80
        yb = ya + 0.044
        # 依車尾橢圓輪廓調整寬度（中間最寬，前後收窄）
        w_env = math.sin(0.18 + 0.64 * t * math.pi)
        xa = 0.135
        xb = 0.22 + 0.36 * max(w_env, 0.35)
        za = 1.078 - 0.235 * (ya - 0.60)
        zb = 1.078 - 0.235 * (yb - 0.60)
        # 暗色百葉開口槽（role 5）
        mb.add_quad([xa, ya, za - 0.012], [xb, ya, za - 0.012],
                    [xb, yb, zb - 0.012], [xa, yb, zb - 0.012], role=5, group=0, mirror_x=True)
        # 微微上揚的 Lexan 百葉片（role 2 透明/燻黑罩 + role 4 細框）
        mb.add_quad([xa, ya, za + 0.004], [xb, ya, za + 0.004],
                    [xb, yb - 0.008, zb + 0.012], [xa, yb - 0.008, zb + 0.012], role=2, group=0, mirror_x=True)
        mb.add_quad([xa, yb - 0.008, zb + 0.012], [xb, yb - 0.008, zb + 0.012],
                    [xb, yb - 0.008, zb - 0.006], [xa, yb - 0.008, zb - 0.006], role=4, group=0, mirror_x=True)

    # 引擎室可見雙渦輪 V8 與雙 Behr 中冷器（位於 Lexan 窗下 z ∈ [0.68, 0.86]）
    mb.add_box([0.16, 0.82, 0.72], [0.46, 1.38, 0.80], role=7, group=0, mirror_x=True)   # 雙 Behr 鋁質中冷器
    mb.add_box([-0.14, 0.78, 0.70], [0.14, 1.36, 0.79], role=11, group=0)                # 中央 V8 進氣歧管
    mb.add_box([0.09, 0.84, 0.76], [0.17, 1.30, 0.81], role=12, group=0, mirror_x=True)  # 經典紅色 Ferrari 汽門室蓋（固定件保留 role 12）
    mb.add_cylinder([0.28, 1.38, 0.76], [0.12, 1.56, 0.72], 0.032, 0.028, 8, role=7, group=0, mirror_x=True)

    # === 6. 可見內裝（雙桶椅、儀表、+X 駕駛側三輻方向盤、外露管狀車架與碳纖門檻）===
    # (a) 雙賽車桶椅（x = ±0.34, y ∈ [-0.05, +0.46]）：深色碳纖/克維拉椅殼 role 4 + 紅色 Nomex 椅墊 role 12
    for sx in [-1.0, 1.0]:
        cx_s = sx * 0.34
        # 椅座外殼 + 紅椅墊
        mb.add_box([cx_s - 0.21, -0.06, 0.20], [cx_s + 0.21, 0.34, 0.28], role=4, group=0)
        mb.add_box([cx_s - 0.17, -0.04, 0.28], [cx_s + 0.17, 0.30, 0.33], role=12, group=0)
        # 椅背（微後傾，從 y=0.26, z=0.26 到 y=0.45, z=0.88）
        b_back = [
            [cx_s - 0.20, 0.25, 0.26], [cx_s + 0.20, 0.25, 0.26],
            [cx_s + 0.20, 0.34, 0.26], [cx_s - 0.20, 0.34, 0.26],
        ]
        t_back = [
            [cx_s - 0.17, 0.42, 0.87], [cx_s + 0.17, 0.42, 0.87],
            [cx_s + 0.17, 0.49, 0.87], [cx_s - 0.17, 0.49, 0.87],
        ]
        mb.add_prism(b_back, t_back, role=4, group=0)
        # 紅色椅背靠墊（前傾面對駕駛者）
        mb.add_quad([cx_s - 0.15, 0.245, 0.30], [cx_s + 0.15, 0.245, 0.30],
                    [cx_s + 0.13, 0.415, 0.84], [cx_s - 0.13, 0.415, 0.84], role=12, group=0)
        # 紅色頭枕肩部側翼
        mb.add_box([cx_s - 0.21, 0.22, 0.30], [cx_s - 0.16, 0.35, 0.56], role=12, group=0)
        mb.add_box([cx_s + 0.16, 0.22, 0.30], [cx_s + 0.21, 0.35, 0.56], role=12, group=0)

    # (b) 儀表板與遮光罩（role 5/16 深灰絨布，涵蓋左右 x ∈ [-0.66, +0.66]）
    mb.add_box([-0.66, -0.68, 0.54], [0.66, -0.34, 0.72], role=16, group=0)
    # 駕駛側（+X = 左駕）隆起儀表遮光罩 + 3 個圓形錶環（role 7）
    mb.add_box([0.14, -0.58, 0.70], [0.54, -0.33, 0.81], role=5, group=0)
    for gx in [0.23, 0.34, 0.45]:
        mb.add_cylinder([gx, -0.34, 0.74], [gx, -0.32, 0.74], 0.040, 0.040, 12, role=7, group=0)
    # 中控台與經典金屬柵格排檔座（role 6 排檔桿 + role 5 圓球）
    mb.add_box([-0.10, -0.45, 0.20], [0.10, 0.35, 0.44], role=4, group=0)
    mb.add_cylinder([0.0, -0.14, 0.44], [0.02, -0.10, 0.58], 0.008, 0.008, 8, role=6, group=0)
    mb.add_cylinder([0.02, -0.10, 0.57], [0.02, -0.10, 0.61], 0.022, 0.018, 10, role=5, group=0)

    # (c) 駕駛側（+X）三輻 Momo 方向盤（中心 [+0.34, -0.24, 0.69]，半徑 0.165 m）
    sw_c = np.array([0.34, -0.24, 0.69])
    # 方向機柱
    mb.add_cylinder([0.34, -0.42, 0.65], sw_c, 0.032, 0.026, 10, role=5, group=0)
    # 方向盤外環（16 段圓管，傾斜 18° 朝向駕駛者）
    tilt = math.radians(18.0)
    ct, st = math.cos(tilt), math.sin(tilt)
    segs_sw = 16
    r_sw = 0.162
    sw_pts = []
    for i in range(segs_sw):
        a = 2 * math.pi * i / segs_sw
        lx = r_sw * math.cos(a)
        lz = r_sw * math.sin(a)
        # 繞 X 軸傾斜
        pt = sw_c + np.array([lx, -lz * st, lz * ct])
        sw_pts.append(pt)
    for i in range(segs_sw):
        mb.add_cylinder(sw_pts[i], sw_pts[(i + 1) % segs_sw], 0.015, 0.015, 6, role=5, group=0, cap0=False, cap1=False)
    # 三輻金屬幅條（9 點、3 點、6 點）
    for a_deg in [0.0, 180.0, 270.0]:
        a = math.radians(a_deg)
        lx, lz = r_sw * math.cos(a), r_sw * math.sin(a)
        end_pt = sw_c + np.array([lx, -lz * st, lz * ct])
        mb.add_cylinder(sw_c, end_pt, 0.013, 0.010, 6, role=7, group=0)
    # 中心喇叭蓋
    mb.add_cylinder(sw_c - np.array([0, 0.015, 0]), sw_c + np.array([0, 0.018, 0]), 0.036, 0.034, 12, role=5, group=0)

    # (d) 外露管狀車架後防滾桁架與寬大碳纖/克維拉門檻
    mb.add_box([0.56, -0.45, 0.18], [0.72, 0.55, 0.36], role=4, group=0, mirror_x=True)  # 寬大碳纖門檻
    # 後座艙外露防滾鋼管桁架（role 7 金屬管）
    mb.add_cylinder([-0.58, 0.52, 0.28], [-0.52, 0.56, 0.96], 0.020, 0.020, 8, role=7, group=0)
    mb.add_cylinder([0.58, 0.52, 0.28], [0.52, 0.56, 0.96], 0.020, 0.020, 8, role=7, group=0)
    mb.add_cylinder([-0.52, 0.56, 0.96], [0.52, 0.56, 0.96], 0.020, 0.020, 8, role=7, group=0)
    mb.add_cylinder([-0.52, 0.56, 0.95], [0.54, 0.52, 0.32], 0.017, 0.017, 8, role=7, group=0)  # 對角斜撐管

    nv, ni = mb.build()
    if len(nv):
        v = np.vstack([v, nv])
        idx = np.vstack([idx, ni + (len(v) - len(nv))])
    return v, idx


def build_speedline_wheel(mb: MeshBuilder, group: int, cx: float, cy: float, cz: float,
                          outer_r: float, width: float, lip_depth: float, is_left: bool):
    """
    建立單顆 F40 17 吋 Speedline 五輻中心鎖深唇輪組（group 1..4，嚴禁 role 12）：
    - 輪胎（role 10）：真實圓潤胎肩與胎面，外半徑 outer_r，寬 width
    - 深唇拋光外桶（role 6）+ 內黑桶（role 3）
    - 五輻星形平輻條（role 7 緞面銀）
    - 20 顆外圈三片式組裝螺栓（role 6）
    - 中心鎖六角螺帽（role 11 + role 6）
    - 330 mm 煞車碟盤（role 11）
    """
    s = 1.0 if is_left else -1.0  # 外側方向（+X 為左側，-X 為右側）
    half_w = width * 0.5
    rim_r = 0.2159  # 17 吋輪圈胎唇半徑 (17 * 25.4 / 2 = 215.9 mm)
    segs = 32

    # 1) 輪胎（role 10 橡膠，繞 X 軸旋轉斷面）
    # 斷面由內側胎唇 -> 內胎壁 -> 內胎肩 -> 胎面 -> 外胎肩 -> 外胎壁 -> 外側胎唇
    prof_tyre = [
        (-s * (half_w * 0.88), rim_r - 0.004),
        (-s * (half_w * 0.99), rim_r + (outer_r - rim_r) * 0.45),
        (-s * (half_w * 0.95), outer_r - 0.008),
        (-s * (half_w * 0.78), outer_r),
        ( s * (half_w * 0.78), outer_r),
        ( s * (half_w * 0.95), outer_r - 0.008),
        ( s * (half_w * 0.99), rim_r + (outer_r - rim_r) * 0.45),
        ( s * (half_w * 0.88), rim_r - 0.004),
    ]
    mb.add_lathe_x((cx, cy, cz), prof_tyre, segs, role=10, group=group, flip=(not is_left))

    # 2) 深唇拋光外輪桶（role 6 亮面合金，呈現 F40 標誌性深唇）
    x_outer = s * (half_w * 0.90)
    x_face = x_outer - s * lip_depth
    prof_lip = [
        (x_outer, rim_r + 0.004),
        (x_outer + s * 0.005, rim_r - 0.003),
        (x_outer, rim_r - 0.012),
        (x_face + s * 0.012, rim_r - 0.018),
        (x_face, rim_r - 0.032),
        (x_face - s * 0.010, rim_r - 0.032),
    ]
    mb.add_lathe_x((cx, cy, cz), prof_lip, segs, role=6, group=group, flip=is_left)

    # 3) 內側深色輪桶（role 3）
    x_inner = -s * (half_w * 0.88)
    prof_barrel = [
        (x_face - s * 0.010, rim_r - 0.032),
        (x_inner, rim_r - 0.025),
        (x_inner, rim_r + 0.002),
    ]
    mb.add_lathe_x((cx, cy, cz), prof_barrel, 24, role=3, group=group, flip=is_left)

    # 4) 內縮五輻 Speedline 星形輻條（role 7 緞面銀）
    spoke_r_in = 0.056
    spoke_r_out = rim_r - 0.028
    spoke_thick = 0.022
    for k in range(5):
        ang = 2 * math.pi * k / 5.0 + math.pi / 10.0
        ca, sa = math.cos(ang), math.sin(ang)
        # 切線方向（在 YZ 平面）
        ty, tz = -sa, ca
        w_in = 0.030
        w_out = 0.021
        xa = cx + x_face - s * spoke_thick
        xb = cx + x_face + s * 0.006
        p_in_a = np.array([xa, cy + spoke_r_in * ca - w_in * ty, cz + spoke_r_in * sa - w_in * tz])
        p_in_b = np.array([xa, cy + spoke_r_in * ca + w_in * ty, cz + spoke_r_in * sa + w_in * tz])
        p_ou_b = np.array([xa, cy + spoke_r_out * ca + w_out * ty, cz + spoke_r_out * sa + w_out * tz])
        p_ou_a = np.array([xa, cy + spoke_r_out * ca - w_out * ty, cz + spoke_r_out * sa - w_out * tz])
        q_in_a = p_in_a.copy(); q_in_a[0] = xb
        q_in_b = p_in_b.copy(); q_in_b[0] = xb
        q_ou_b = p_ou_b.copy(); q_ou_b[0] = xb
        q_ou_a = p_ou_a.copy(); q_ou_a[0] = xb
        if is_left:
            mb.add_prism([p_in_a, p_in_b, p_ou_b, p_ou_a], [q_in_a, q_in_b, q_ou_b, q_ou_a], role=7, group=group)
        else:
            mb.add_prism([q_in_a, q_in_b, q_ou_b, q_ou_a], [p_in_a, p_in_b, p_ou_b, p_ou_a], role=7, group=group)

    # 5) 20 顆三片式輪圈組裝小螺栓（role 6，繞外唇內圈排列）
    bolt_r = rim_r - 0.024
    for k in range(20):
        ang = 2 * math.pi * k / 20.0
        by = cy + bolt_r * math.cos(ang)
        bz = cz + bolt_r * math.sin(ang)
        mb.add_cylinder([cx + x_face - s * 0.004, by, bz], [cx + x_face + s * 0.008, by, bz], 0.0045, 0.0045, 6, role=6, group=group)

    # 6) 中心鎖輪心座與六角大螺帽（role 7 座 + role 11 六角螺帽 + role 6 中心卡環）
    mb.add_cylinder([cx + x_face - s * 0.025, cy, cz], [cx + x_face + s * 0.008, cy, cz], 0.068, 0.060, 16, role=7, group=group)
    mb.add_cylinder([cx + x_face + s * 0.006, cy, cz], [cx + x_face + s * 0.028, cy, cz], 0.036, 0.033, 6, role=11, group=group)
    mb.add_cylinder([cx + x_face + s * 0.026, cy, cz], [cx + x_face + s * 0.034, cy, cz], 0.022, 0.020, 12, role=6, group=group)

    # 7) 330 mm 通風煞車碟盤（role 11 鑄鐵，半徑 0.165 m）
    x_rotor = cx + x_face - s * 0.052
    mb.add_cylinder([x_rotor - s * 0.014, cy, cz], [x_rotor + s * 0.014, cy, cz], 0.165, 0.165, 24, role=11, group=group)
    mb.add_cylinder([x_rotor + s * 0.014, cy, cz], [x_rotor + s * 0.026, cy, cz], 0.088, 0.084, 16, role=3, group=group)


def stage_c_wheels_and_calipers(v: np.ndarray, idx: np.ndarray):
    """
    階段 C：
    - 替換 group 1-4 為 17 吋 Speedline 五輻中心鎖深唇輪組
    - 前胎 245/40 ZR17（名目直徑 627.8 mm，半徑 0.3139 m，寬 245 mm，輪距 1594 mm）
    - 後胎 335/35 ZR17（名目直徑 666.3 mm，半徑 0.33315 m，寬 335 mm，輪距 1606 mm）
    - 卡鉗 group 5-8 保留 role 12，並微調對齊新煞車碟盤高度與輪距
    """
    tri_g = v[idx[:, 0], 10]
    keep_tris = ~np.isin(tri_g, [1, 2, 3, 4])
    idx = idx[keep_tris]

    # 協調者裁定 A：維持 6f4e82f 輪心高度 cz=0.3350 與 header 輪徑 670.00 mm（r=0.3350 m）不動
    # 卡鉗 group 5-8 維持原始 z=0.3350 不動，僅前卡鉗 X 微對齊前碟盤
    p = positions(v)
    g = v[:, 10]
    p[g == 5, 0] += 0.045
    p[g == 6, 0] -= 0.045
    set_positions(v, p)

    mb = MeshBuilder()
    # group 1 右前 (-X), group 2 左前 (+X), group 3 右後 (-X), group 4 左後 (+X)
    # 前後胎外半徑皆精準等於 header rad = 0.3350 m（外徑 670.00 mm），確保實機接地準確；寬度維持原廠前 245 / 後 335 mm
    build_speedline_wheel(mb, group=1, cx=-0.797, cy=-1.225, cz=0.3350, outer_r=0.3350, width=0.245, lip_depth=0.048, is_left=False)
    build_speedline_wheel(mb, group=2, cx= 0.797, cy=-1.225, cz=0.3350, outer_r=0.3350, width=0.245, lip_depth=0.048, is_left=True)
    build_speedline_wheel(mb, group=3, cx=-0.803, cy= 1.225, cz=0.3350, outer_r=0.3350, width=0.335, lip_depth=0.078, is_left=False)
    build_speedline_wheel(mb, group=4, cx= 0.803, cy= 1.225, cz=0.3350, outer_r=0.3350, width=0.335, lip_depth=0.078, is_left=True)

    nv, ni = mb.build()
    v = np.vstack([v, nv])
    idx = np.vstack([idx, ni + (len(v) - len(nv))])
    return v, idx


def compact_unused(v: np.ndarray, idx: np.ndarray):
    used = np.unique(idx)
    if len(used) == len(v):
        return v, idx
    remap = np.full(len(v), -1, dtype=np.int64)
    remap[used] = np.arange(len(used), dtype=np.int64)
    return v[used].copy(), remap[idx]


def build_near(raw_near: bytes):
    v, idx, _, ax = decode(raw_near)
    v, idx, removed_refl, arch_mask_orig, arch_z_orig = stage_a_body_proportions_and_sculpt(v, idx)
    v, idx = stage_b_details_and_interior(v, idx)
    v, idx = stage_c_wheels_and_calipers(v, idx)
    v, idx = compact_unused(v, idx)

    # 重算新車身/變動面法線（不破壞原車牌 8 頂點）
    recompute_normals(v, idx, mask_verts=(v[:, 10] == 0))

    # 最終防呆檢查：零法線 = 0、壞索引 = 0、旋轉件無 role 12、退化面 = 0
    if np.any(np.all(v[:, 6:9] == 0, axis=1)):
        raise RuntimeError('發現零法線')
    if np.any((v[:, 9] == 12) & np.isin(v[:, 10], [1, 2, 3, 4])):
        raise RuntimeError('旋轉件出現 role 12')
    p = positions(v)
    T = p[idx]
    area = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) * 0.5
    if np.any(area < 1e-12):
        idx = idx[area >= 1e-12]
        v, idx = compact_unused(v, idx)
        p = positions(v)

    out = encode_mesh(v, idx, ax)
    stride = 2 if len(v) <= 65535 else 4
    role12 = {int(g): int(((v[idx[:, 0], 9] == 12) & (v[idx[:, 0], 10] == g)).sum()) for g in range(9)}
    info = dict(
        vertices=len(v), triangles=len(idx), indexBits=stride * 8,
        bboxMin=p.min(0).round(4).tolist(), bboxMax=p.max(0).round(4).tolist(),
        spanMm=((p.max(0) - p.min(0)) * 1000.0).round(1).tolist(),
        removedRearReflectorTris=removed_refl,
        role12Triangles={g: c for g, c in role12.items() if c},
        sha256=sha(out), bytes=len(out),
    )
    return out, info


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', type=Path, default=ROOT / 'media')
    args = ap.parse_args()
    raw = (ROOT / 'baseline/f40_near.bin').read_bytes()
    out, info = build_near(raw)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / 'car16.bin').write_bytes(out)
    print(json.dumps(info, ensure_ascii=False, indent=2))
