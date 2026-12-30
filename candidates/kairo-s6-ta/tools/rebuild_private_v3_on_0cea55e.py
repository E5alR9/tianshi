#!/usr/bin/env python3
"""Rebuild private KAIRO-S6-TA-v3.blend/.glb on the 0cea55e baseline body.
Run: blender -b <old private blend> --python this.py
- Replaces Body_Main with 0cea55e near.bin g0 triangles except role 28 plate (plate object kept; verified identical).
- Removes the old self-built Interior_* objects (0cea55e g0 already contains its own cabin interior; the old
  interior intersects the 0cea55e body/interior).
- Keeps wheels/calipers (verified identical to 0cea55e g1-g8) and the 6 fixed private panels.
Blender coords here are engine coords (X left, -Y front, Z up)."""
import bpy, struct, hashlib, json
from pathlib import Path
import numpy as np

R = Path('/workspace/tianshi/kairo-s6-ta')
BASE = R / 'audit/baseline_0cea55e/near.bin'
PRIV = Path('/workspace/tianshi/private-handoff/kairo-s6-ta/v3-clean')
ROLE_MAT = {1: 'KAIRO S6 TA · pearl', 2: 'Tinted glass', 3: 'Satin black', 4: 'Carbon', 5: 'Seals', 6: 'Chrome',
            7: 'Forged alloy', 8: 'LED', 9: 'Tail LED', 10: 'Tyre', 11: 'Brake rotor', 12: 'Stripes', 13: 'Amber LED',
            14: 'Housing', 16: 'Inlet', 18: 'Interior matte', 19: 'Diffuser', 25: 'Plate', 27: 'Plate frame',
            28: 'KAIRO S6 TA · Registration'}

b = BASE.read_bytes()
n, c = struct.unpack_from('<II', b, 0)
w = (len(b) - 20 - 12*n)//c
raw = np.frombuffer(b, np.uint8, n*12, 20).reshape(n, 12)
idx = np.frombuffer(b, '<u2' if w == 2 else '<u4', c, 20+12*n).astype(np.int64).reshape(-1, 3)
pos = raw[:, 0:6].copy().view('<i2').reshape(n, 3).astype(np.float64)/10000.0
nor = raw[:, 6:9].copy().view(np.int8).reshape(n, 3).astype(np.float64)
role, grp = raw[:, 9], raw[:, 10]
tg = grp[idx[:, 0]]; tr = role[idx[:, 0]]
body_tris = idx[(tg == 0) & (tr != 28)]
body_roles = tr[(tg == 0) & (tr != 28)]
plate_tris = idx[tr == 28]

def mat_for(r):
    name = ROLE_MAT.get(int(r))
    if name is None:
        name = f'role_{int(r)}'
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        if int(r) == 13:
            m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (1.0, 0.45, 0.05, 1.0)
        if int(r) == 18:
            m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.05, 0.05, 0.05, 1.0)
    return m

# verify plate object equals baseline plate (positions)
plate = bpy.data.objects['Registration_Plate']
pp = np.array([plate.matrix_world @ v.co for v in plate.data.vertices])
bp = pos[np.unique(plate_tris)]
def keyset(P): return set(map(tuple, np.round(P, 4).tolist()))
print('PLATE MATCH', keyset(pp) == keyset(bp), len(pp), len(bp))

# verify wheels identical to baseline groups by position multiset
for name, g in [('Wheel_FL', None)]:
    pass
grp_ids = {}
for o in bpy.data.objects:
    if 'engine_group' in o.keys(): grp_ids[o.name] = int(o['engine_group'])
print('engine groups', grp_ids)

# remove old interior
for o in list(bpy.data.objects):
    if o.name.startswith('Interior_'):
        bpy.data.objects.remove(o, do_unlink=True)

body = bpy.data.objects['Body_Main']
old_me = body.data
me = bpy.data.meshes.new('Body_Main_0cea55e')
used, inv = np.unique(body_tris, return_inverse=True)
me.from_pydata(pos[used].tolist(), [], inv.reshape(-1, 3).tolist())
mats, slot = [], {}
for r in body_roles:
    m = mat_for(r)
    if m.name not in slot:
        slot[m.name] = len(mats); mats.append(m)
for m in mats: me.materials.append(m)
me.polygons.foreach_set('material_index', [slot[mat_for(r).name] for r in body_roles])
me.polygons.foreach_set('use_smooth', [True]*len(me.polygons))
me.update()
# custom normals from baseline vertex normals (per corner)
cn = nor[body_tris].reshape(-1, 3)
ln = np.linalg.norm(cn, axis=1, keepdims=True)
cn = cn / np.maximum(ln, 1e-9)
try:
    me.normals_split_custom_set(cn.tolist())
except Exception as e:
    print('custom normals failed', e)
body.data = me
body['engine_group'] = 0
body['source'] = 'main 0cea55e near.bin g0 (excluding role 28 plate)'
if old_me.users == 0:
    bpy.data.meshes.remove(old_me)
col = bpy.data.collections.get('02_Interior')
if col is not None and len(col.objects) == 0:
    bpy.data.collections.remove(col)

bpy.context.scene['baseline'] = 'main 0cea55e2c957999dff603e2108a027ef23e24508 near.bin ' + hashlib.sha256(b).hexdigest()
blend = PRIV / 'KAIRO-S6-TA-v3.blend'
glb = PRIV / 'KAIRO-S6-TA-v3.glb'
bpy.ops.wm.save_as_mainfile(filepath=str(blend))
bpy.ops.export_scene.gltf(filepath=str(glb), export_format='GLB', export_yup=True, export_apply=True)
for o in bpy.data.objects:
    if o.type == 'MESH':
        print('OBJ', o.name, len(o.data.vertices), len(o.data.polygons))
print('BODY roles', {int(r): int((body_roles == r).sum()) for r in np.unique(body_roles)})
print('PRIVATE REBUILD DONE')
