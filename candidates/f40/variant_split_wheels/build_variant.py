#!/usr/bin/env python3
"""由 7152e20 交付檔另建 F40 前後異徑視覺候選；保留 header 的輪軸與半徑欄位。"""
import argparse, hashlib, struct, sys
from pathlib import Path
import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / 'tools'))
from build_f40 import decode, positions, set_positions, NAMES

SOURCE = {
    'car16.bin': '66efd9c99a2e322cb3829d9466888bc640d3e30ae9cd1cfb7cdd91d5377b37c4',
    'far16.bin': '2771f9f8fd89b9a49bfeb2e25666d63369e649c473918f641a9487138894cf32',
}
OLD_Z = 0.335
RADII = {'front': 0.3139, 'rear': 0.33315}
# 舊拱口參考半徑；新拱口以新輪心為中心。新值依 D306,274 Fig. 1 側影設定。
OLD_ARCH = 0.365
NEW_ARCH = {'front': 0.336, 'rear': 0.349}
BEAD = 0.2119

def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)

def arch_deform(p, axle):
    """連續位移場：X 不變；拱口內移並下修，外圍平滑回到原車身。"""
    cy = -1.225 if axle == 'front' else 1.225
    R = RADII[axle]
    target = NEW_ARCH[axle]
    q = p.copy()
    dy = p[:, 1] - cy
    dz = p[:, 2] - OLD_Z
    r = np.hypot(dy, dz)
    safe = np.maximum(r, 1e-12)
    uy, uz = dy / safe, dz / safe

    # 拱口及外側：各角度的拱口點移到以新輪心為中心的圓上。
    disp_y = target * uy - OLD_ARCH * uy
    disp_z = R + target * uz - (OLD_Z + OLD_ARCH * uz)

    # 拱口內的內襯與背板：中心移至新輪心，邊界與拱口連續。
    inner = r < OLD_ARCH
    ty = cy + dy / OLD_ARCH * target
    tz = R + dz / OLD_ARCH * target
    disp_y = np.where(inner, ty - p[:, 1], disp_y)
    disp_z = np.where(inner, tz - p[:, 2], disp_z)

    outer = 1.0 - smooth(0.388, 0.640, r)
    side = smooth(0.40, 0.52, np.abs(p[:, 0]))
    # 輪心以下沿用相同的水平收縮，使拱腳連續；垂直位移在車身最下緣降為零。
    lower = 1.0
    bottom = smooth(0.08, 0.20, p[:, 2])
    disp_z = np.where(p[:, 2] < 0.20, disp_z * bottom, disp_z)
    w = outer * side * lower
    q[:, 1] += disp_y * w
    q[:, 2] += disp_z * w
    return q

def deform_body(p):
    q = p.copy()
    front = p[:, 1] < 0
    q[front] = arch_deform(p[front], 'front')
    q[~front] = arch_deform(p[~front], 'rear')
    return q

def encode_normals(v, mask, n):
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    n = n / np.maximum(ln, 1e-12)
    q = np.rint(n * 127).astype(np.int8)
    zero = np.all(q == 0, axis=1)
    if np.any(zero):
        q[zero] = v[mask, 6:9].view(np.int8)[zero]
    sub = v[mask]
    sub[:, 6:9] = q.view(np.uint8)
    v[mask] = sub

def build(data, lod):
    v, idx, stride, ax = decode(data)
    original = v.copy()
    p = positions(v)
    q = p.copy()
    g, role = v[:, 10], v[:, 9]

    body = (g == 0) & ~np.isin(role, [25, 27, 28])
    bp = p[body]
    q[body] = deform_body(bp)

    # 前輪後方的側方向燈是獨立小零件：整件平移，保留薄小三角面。
    indicators = (g == 0) & (role == 13) & (np.abs(p[:, 0]) > .8) & (np.abs(p[:, 1] + 1.225) < .6)
    for sign in [-1, 1]:
        m = indicators & (np.sign(p[:, 0]) == sign)
        if np.any(m):
            center = (p[m].min(0) + p[m].max(0)) / 2
            delta = deform_body(center[None, :])[0] - center
            q[m] = (np.rint(p[m] * 10000) + np.rint(delta * 10000)) / 10000

    for wg in range(1, 5):
        axle = 'front' if wg <= 2 else 'rear'
        R = RADII[axle]
        tire = (g == wg) & (role == 10)
        P = p[tire]
        old = (P.min(0) + P.max(0)) / 2
        cy = old[1]
        dz = R - old[2]

        # 輪圈、輪輻、中心鎖、碟盤以及不自轉卡鉗隨輪心剛體平移。
        rigid = ((g == wg) & (role != 10)) | (g == wg + 4)
        # 後輪整組剛體以單一量化位移 −1.9 mm 下移，保留原零件形狀。
        rigid_dz = np.rint(dz * 10000) / 10000 if axle == 'front' else -0.0019
        # 整數位移避免浮點誤差。
        qr = np.rint(p[rigid, 2] * 10000).astype(np.int64) + int(round(rigid_dz * 10000))
        q[rigid, 2] = qr / 10000.0

        # 只壓縮胎壁：17 吋輪圈、胎寬與輪距不變。
        d = P[:, 1:] - old[1:]
        rr = np.linalg.norm(d, axis=1)
        # 以 near/far 共用的舊名義網格半徑映射。
        scale = (R - BEAD) / (0.335 - BEAD)
        factor = np.ones_like(rr)
        outer = rr > BEAD
        new_r = BEAD + (rr - BEAD) * scale
        new_r = np.where(outer, np.minimum(new_r, R), rr)
        factor[outer] = new_r[outer] / rr[outer]

        # far 原胎保留的內側胎壁局部頂點不應被壓壞。
        new = P.copy()
        new[:, 1:] = old[1:] + d * factor[:, None]
        new[:, 2] += dz

        if lod == 'far':
            # far 簡化後缺少正上、正下頂點；移動原有的最高／最低胎面點以接地。
            top = np.isclose(P[:, 2], P[:, 2].max())
            bottom = np.isclose(P[:, 2], P[:, 2].min())
            new[top, 1] = cy
            new[top, 2] = 2 * R
            new[bottom, 1] = cy
            new[bottom, 2] = 0.0

        q[tire] = new

        # 胎壁壓縮後的法線近似修正。
        n = v[tire, 6:9].copy().view(np.int8).astype(float) / 127
        # 沿徑向與切向分解，對徑向座標變化使用反比。
        unit = d / np.maximum(rr[:, None], 1e-12)
        radial_n = np.sum(n[:, 1:] * unit, axis=1)
        tangential = n[:, 1:] - radial_n[:, None] * unit
        # 若徑向縮小，切向距離也縮小；兩者比例不同，使用局部近似。
        adjusted = n.copy()
        adjusted[:, 1:] = unit * (radial_n / scale)[:, None] + tangential / np.maximum(factor[:, None], 1e-6)
        # 胎面本身主要朝徑向，保持原法線；只修正胎壁。
        wall = outer & (rr < 0.3345) & (np.abs(n[:, 0]) > 0.5)
        adjusted[~wall] = n[~wall]
        encode_normals(v, tire, adjusted)

    set_positions(v, q)

    # 車身法線：以位移場的 Jacobian 反轉置修正原法線。
    qfinal = positions(v)
    moved_body = body & ~indicators & np.any(v[:, :6] != original[:, :6], axis=1)
    if np.any(moved_body):
        base = p[moved_body]
        f0 = deform_body(base)
        J = np.zeros((len(base), 3, 3))
        eps = 1e-5
        for k in range(3):
            step = base.copy()
            step[:, k] += eps
            J[:, :, k] = (deform_body(step) - f0) / eps
        n = original[moved_body, 6:9].copy().view(np.int8).astype(float) / 127
        det = np.linalg.det(J)
        if np.any(det <= 0):
            raise RuntimeError('輪拱位移場發生反轉')
        nn = np.linalg.solve(np.transpose(J, (0, 2, 1)), n[:, :, None])[:, :, 0]
        encode_normals(v, moved_body, nn)

    # 未受影響的頂點逐位元保留，避免量化造成漂移。
    unchanged = np.all(q == p, axis=1)
    v[unchanged] = original[unchanged]

    if stride != 2 or len(v) > 65535:
        raise ValueError('需要 uint16 網格')
    result = data[:20] + v.tobytes() + data[20 + len(v) * 12:]
    return result

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', type=Path, default=HERE / 'media')
    args = ap.parse_args()
    dest = args.out.resolve()
    protected = [(ROOT / 'media').resolve(), (ROOT / 'baseline').resolve(), (ROOT / 'extracted').resolve()]
    if dest in protected:
        raise SystemExit('拒絕寫入：輸出目錄是保留的交付檔或基準檔目錄')
    outputs = {}
    for lod, name in NAMES.items():
        data = (ROOT / 'media' / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != SOURCE[name]:
            raise SystemExit(f'{name} 不是 7152e20 的交付檔，停止建置')
        outputs[name] = build(data, lod)
    dest.mkdir(parents=True, exist_ok=True)
    for name, data in outputs.items():
        target = dest / name
        if target.is_symlink():
            raise SystemExit(f'拒絕寫入符號連結：{target}')
        target.write_bytes(data)
        print(target, hashlib.sha256(data).hexdigest())

if __name__ == '__main__':
    main()
