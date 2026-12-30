#!/usr/bin/env python3
import bpy, sys, re, struct
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
BLEND, SRC, OUT = args[0], args[1], args[2]

data = open(SRC, 'rb').read()
n_src, c_src = struct.unpack_from('<II', data, 0)
wide_src = (len(data) == 20 + n_src * 12 + c_src * 4)
assert wide_src or len(data) == 20 + n_src * 12 + c_src * 2, f"bad source size {len(data)}"
src_verts = [data[20 + i * 12: 20 + (i + 1) * 12] for i in range(n_src)]
src_idx = list(struct.unpack_from(f'<{c_src}{"I" if wide_src else "H"}', data, 20 + n_src * 12))

out_verts = []
out_idx = []
src_remap = {}

def keep_src_vert(vi):
    if vi not in src_remap:
        src_remap[vi] = len(out_verts)
        out_verts.append(src_verts[vi])
    return src_remap[vi]

kept_tris = 0
for i in range(0, c_src, 3):
    i0, i1, i2 = src_idx[i], src_idx[i + 1], src_idx[i + 2]
    g0, m0 = src_verts[i0][10], src_verts[i0][9]
    if (1 <= g0 <= 8) or (m0 == 28):
        out_idx.extend([keep_src_vert(i0), keep_src_vert(i1), keep_src_vert(i2)])
        kept_tris += 1

print(f"Kept {kept_tris} byte-exact source tris ({len(out_verts)} verts) for wheels/calipers & m28 plate")

bpy.ops.wm.open_mainfile(filepath=BLEND)
deps = bpy.context.evaluated_depsgraph_get()

def mat_id(o):
    name = o.data.materials[0].name if (o.data.materials and o.data.materials[0]) else ""
    for s in (name, o.name):
        mm = re.search(r'(?:^|_)m(\d+)(?:_|$)', s)
        if mm:
            return int(mm.group(1))
    print("WARN: skipping mesh without mat_id:", o.name, name)
    return None

def group_of(o):
    nm = o.name
    for pre, g in (('wheel_FL', 1), ('wheel_FR', 2), ('wheel_RL', 3), ('wheel_RR', 4),
                   ('caliper_FL', 5), ('caliper_FR', 6), ('caliper_RL', 7), ('caliper_RR', 8)):
        if nm.startswith(pre):
            return g
    return 0

vmap = {}
body_tris = 0
degen_skipped = 0

for o in bpy.data.objects:
    if o.type != 'MESH' or o.name.startswith(('preview', 'ground')):
        continue
    if group_of(o) != 0:
        continue
    mid = mat_id(o)
    if mid is None or mid == 28:
        continue
    ev = o.evaluated_get(deps)
    me = ev.to_mesh()
    me.calc_loop_triangles()
    mw = o.matrix_world
    nm3 = mw.to_3x3().inverted().transposed()
    cn = me.corner_normals

    for t in me.loop_triangles:
        p0 = mw @ me.vertices[t.vertices[0]].co
        p1 = mw @ me.vertices[t.vertices[1]].co
        p2 = mw @ me.vertices[t.vertices[2]].co
        if (p1 - p0).cross(p2 - p0).length < 1e-9:
            degen_skipped += 1
            continue
        tri_ids = []
        for k in range(3):
            vi = t.vertices[k]
            li = t.loops[k]
            p = mw @ me.vertices[vi].co
            q = (max(-32767, min(32767, round(p.x * 10000))),
                 max(-32767, min(32767, round(p.y * 10000))),
                 max(-32767, min(32767, round(p.z * 10000))))
            nw = (nm3 @ Vector(cn[li].vector))
            if nw.length < 1e-9:
                nw = Vector((0, 0, 1))
            else:
                nw.normalize()
            nq = (max(-127, min(127, round(nw.x * 127))),
                  max(-127, min(127, round(nw.y * 127))),
                  max(-127, min(127, round(nw.z * 127))))
            key = (q, nq, mid, 0)
            idx = vmap.get(key)
            if idx is None:
                idx = len(out_verts)
                vmap[key] = idx
                out_verts.append(struct.pack('<hhhbbbBBB', q[0], q[1], q[2], nq[0], nq[1], nq[2], mid, 0, 0))
            tri_ids.append(idx)
        if tri_ids[0] == tri_ids[1] or tri_ids[1] == tri_ids[2] or tri_ids[0] == tri_ids[2]:
            degen_skipped += 1
            continue
        out_idx.extend(tri_ids)
        body_tris += 1
    ev.to_mesh_clear()

N = len(out_verts)
C = len(out_idx)
wide_out = (N > 65535) or (max(out_idx) >= 65535)
out = bytearray(data[:20])
struct.pack_into('<II', out, 0, N, C)
out += b''.join(out_verts)
out += struct.pack(f'<{C}{"I" if wide_out else "H"}', *out_idx)
open(OUT, 'wb').write(out)
print(f"Wrote {OUT}: verts={N}, tris={C//3} (body={body_tris}, kept={kept_tris}, degen_skipped={degen_skipped}), wide={wide_out}, bytes={len(out)}")
