#!/usr/bin/env python3
"""使用 Blender 5.3 無介面腳本，從精修後的 near (car16.bin) 重建乾淨、零破面的 far (far16.bin)。
用法：
  blender -b --factory-startup -P candidates/f40/tools/build_far_blender.py -- <in_near.bin> <out_far.bin>
"""
import sys, struct, hashlib
from pathlib import Path
import numpy as np
import bpy
import bmesh

argv = sys.argv
if '--' not in argv:
    raise SystemExit('缺少 -- <in_near.bin> <out_far.bin>')
args = argv[argv.index('--') + 1:]
in_path = Path(args[0])
out_path = Path(args[1])

def decode(b: bytes):
    n, c = struct.unpack_from('<II', b, 0)
    stride = int((len(b) - 20 - 12 * n) / c)
    v = np.frombuffer(b, np.uint8, n * 12, 20).reshape(n, 12).copy()
    idx = np.frombuffer(b, '<u2' if stride == 2 else '<u4', c, 20 + 12 * n).astype(np.int64).reshape(-1, 3).copy()
    ax = struct.unpack_from('<fff', b, 8)
    return v, idx, stride, ax

def positions(v: np.ndarray) -> np.ndarray:
    return np.ascontiguousarray(v[:, :6]).view('<i2').reshape(-1, 3).astype(np.float64) / 10000.0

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

def decimate_part(pts_sub: np.ndarray, tris_sub: np.ndarray, ratio: float):
    """在 Blender 中合併重複頂點、簡化並保持法線方向一致。"""
    mesh = bpy.data.meshes.new('part')
    mesh.from_pydata(pts_sub.tolist(), [], tris_sub.tolist())
    mesh.update()

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0004)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new('part', mesh)
    bpy.context.collection.objects.link(obj)
    mod = obj.modifiers.new('Dec', 'DECIMATE')
    mod.decimate_type = 'COLLAPSE'
    mod.ratio = ratio
    mod.use_collapse_triangulate = True

    deps = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(deps)
    eval_mesh = eval_obj.to_mesh()
    eval_mesh.calc_loop_triangles()

    n_v = len(eval_mesh.vertices)
    n_t = len(eval_mesh.loop_triangles)
    if n_v == 0 or n_t == 0:
        eval_obj.to_mesh_clear()
        bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.meshes.remove(mesh, do_unlink=True)
        return np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 3), dtype=np.int64)

    out_pts = np.empty(n_v * 3, dtype=np.float64)
    eval_mesh.vertices.foreach_get('co', out_pts)
    out_pts = out_pts.reshape(n_v, 3)

    out_tris = np.empty(n_t * 3, dtype=np.int64)
    eval_mesh.loop_triangles.foreach_get('vertices', out_tris)
    out_tris = out_tris.reshape(n_t, 3)

    # 計算平滑面積加權法線並剔除退化面
    T = out_pts[out_tris]
    fn = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    area = np.linalg.norm(fn, axis=1) * 0.5
    keep = area >= 1e-10
    out_tris = out_tris[keep]
    fn = fn[keep]

    norms = np.zeros_like(out_pts)
    np.add.at(norms, out_tris[:, 0], fn)
    np.add.at(norms, out_tris[:, 1], fn)
    np.add.at(norms, out_tris[:, 2], fn)

    eval_obj.to_mesh_clear()
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.meshes.remove(mesh, do_unlink=True)
    return out_pts, norms, out_tris

# 清空預設場景
bpy.ops.wm.read_factory_settings(use_empty=True)

raw = in_path.read_bytes()
v, idx, _, ax = decode(raw)
p = positions(v)
tri_g = v[idx[:, 0], 10]
tri_r = v[idx[:, 0], 9]

v_out = []
i_out = []
v_off = 0

pairs = sorted(set(zip(tri_g.tolist(), tri_r.tolist())))
for g, r in pairs:
    m = (tri_g == g) & (tri_r == r)
    sub_idx = idx[m]
    uv, inv = np.unique(sub_idx, return_inverse=True)
    sub_tris = inv.reshape(-1, 3)
    sub_v = v[uv]
    sub_p = p[uv]

    # 嚴格保留車牌 role 28 (8 頂點 / 4 面)、卡鉗 group 5-8、以及小細節零件（<= 240 面）
    if (g == 0 and r == 28) or g in (5, 6, 7, 8) or len(sub_tris) <= 240:
        v_out.append(sub_v)
        i_out.append(sub_tris + v_off)
        v_off += len(sub_v)
        continue

    # 依零件大小選簡化比：目標 far 約 16,000-22,000 面、<= 18,000 頂點 (uint16)
    if g == 0:
        ratio = 0.22 if len(sub_tris) > 3000 else 0.35
    else:
        ratio = 0.28

    dp, dn, dt = decimate_part(sub_p, sub_tris, ratio)
    if len(dt) == 0:
        v_out.append(sub_v)
        i_out.append(sub_tris + v_off)
        v_off += len(sub_v)
        continue

    # 移除未用頂點
    used = np.unique(dt)
    remap = np.full(len(dp), -1, dtype=np.int64)
    remap[used] = np.arange(len(used), dtype=np.int64)
    dp = dp[used]
    dn = dn[used]
    dt = remap[dt]

    nv = make_verts(dp, dn, r, g)
    v_out.append(nv)
    i_out.append(dt + v_off)
    v_off += len(nv)

v_all = np.vstack(v_out)
i_all = np.vstack(i_out)

if len(v_all) > 65535:
    raise RuntimeError(f'far 頂點超過 uint16 上限: {len(v_all)}')
if np.any(np.all(v_all[:, 6:9] == 0, axis=1)):
    raise RuntimeError('far 出現零法線')
if np.any((v_all[:, 9] == 12) & np.isin(v_all[:, 10], [1, 2, 3, 4])):
    raise RuntimeError('far 旋轉件出現 role 12')

header = struct.pack('<IIfff', len(v_all), i_all.size, float(ax[0]), float(ax[1]), float(ax[2]))
out_bytes = header + v_all.tobytes() + i_all.astype('<u2').tobytes()
out_path.parent.mkdir(parents=True, exist_ok=True)
out_path.write_bytes(out_bytes)
print(f'FAR_DONE verts={len(v_all)} tris={len(i_all)} bytes={len(out_bytes)} sha256={hashlib.sha256(out_bytes).hexdigest()}')
