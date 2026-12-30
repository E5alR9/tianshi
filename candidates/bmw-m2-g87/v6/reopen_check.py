"""Reopen exported .blend and import .glb; report object and polygon counts.
Usage: blender -b --python reopen_check.py -- <renders_dir>
"""
import bpy, sys
from pathlib import Path
d = Path(sys.argv[sys.argv.index('--') + 1])
bad = 0
for prefix in ('v6_near', 'v6_far'):
    bl = d / f'{prefix}.blend'; gl = d / f'{prefix}.glb'
    if not bl.exists() or not gl.exists():
        print('REOPEN missing', prefix); bad += 1; continue
    bpy.ops.wm.open_mainfile(filepath=str(bl))
    objs = [o for o in bpy.data.objects if o.type == 'MESH']
    polys = sum(len(o.data.polygons) for o in objs)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(gl))
    gobjs = [o for o in bpy.data.objects if o.type == 'MESH']
    gpolys = sum(len(o.data.polygons) for o in gobjs)
    print(f'REOPEN {prefix}: blend meshes {len(objs)} faces {polys}; glb meshes {len(gobjs)} faces {gpolys}')
    if not objs or not gobjs:
        bad += 1
print('REOPEN', 'OK' if bad == 0 else 'FAIL')
sys.exit(1 if bad else 0)
