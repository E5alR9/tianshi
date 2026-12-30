"""Build a dedicated low-poly convex collision hull for BMW M2 G87.
Source: near LOD group-0 body triangles, excluding wheels, interior, suspension,
engine and chassis so the hull follows the exterior shell.
Output: M2-collision.json and M2-collision.bin
Usage: blender -b --python build_collision.py -- <parts_root> <out_dir>
"""
import json, sys, struct
from pathlib import Path
import bpy
import numpy as np

args = sys.argv[sys.argv.index('--') + 1:]
root = Path(args[0]); out = Path(args[1]); out.mkdir(parents=True, exist_ok=True)
SKIP = {'interior', 'suspension', 'engine', 'chassis', 'wheel', 'hub', 'rotor', 'caliper', 'knuckle'}
parts = json.loads((root / 'near' / 'parts.json').read_text())
verts = []
for o in parts:
    if o['group'] != 0 or o['category'] in SKIP:
        continue
    verts.extend(o['vertices'])
V = np.array(verts, float)

bpy.ops.wm.read_factory_settings(use_empty=True)
mesh = bpy.data.meshes.new('hull')
mesh.from_pydata(V.tolist(), [], [])
obj = bpy.data.objects.new('hull', mesh)
bpy.context.scene.collection.objects.link(obj)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.convex_hull()
bpy.ops.mesh.quads_convert_to_tris(quad_method='BEAUTY', ngon_method='BEAUTY')
bpy.ops.object.mode_set(mode='OBJECT')
mesh = obj.data
HV = np.array([v.co[:] for v in mesh.vertices])
HF = [tuple(p.vertices) for p in mesh.polygons]

# body bounds of the same source set, for the match report
src_min = V.min(0); src_max = V.max(0)
hull_min = HV.min(0); hull_max = HV.max(0)

doc = {
    'format': 'tianshi-m2-collision-hull-v1',
    'units': 'metres',
    'coordinates': 'engine model space: +X driver left, +Y rear, +Z up, front is -Y',
    'source': 'near LOD group 0 exterior parts, excluding interior/suspension/engine/chassis',
    'convex': True,
    'vertexCount': int(len(HV)),
    'triangleCount': int(len(HF)),
    'vertices': [[round(float(c), 5) for c in v] for v in HV],
    'triangles': [list(map(int, f)) for f in HF],
    'sourceBounds': {'min': [round(float(c), 5) for c in src_min], 'max': [round(float(c), 5) for c in src_max]},
    'hullBounds': {'min': [round(float(c), 5) for c in hull_min], 'max': [round(float(c), 5) for c in hull_max]},
}
(out / 'M2-collision.json').write_text(json.dumps(doc, indent=1))

# binary: magic 'M2CH', uint32 version, uint32 nverts, uint32 ntris, then float32 xyz * nverts, uint16 indices * 3*ntris
assert len(HV) < 65535
buf = bytearray(b'M2CH')
buf += struct.pack('<III', 1, len(HV), len(HF))
for v in HV:
    buf += struct.pack('<3f', *map(float, v))
for f in HF:
    buf += struct.pack('<3H', *f)
(out / 'M2-collision.bin').write_bytes(buf)
print('hull verts', len(HV), 'tris', len(HF))
print('source', src_min, src_max)
print('hull', hull_min, hull_max)
