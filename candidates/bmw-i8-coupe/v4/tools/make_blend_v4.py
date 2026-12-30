import bpy, sys
from pathlib import Path
src, dst = Path(sys.argv[sys.argv.index('--') + 1]), Path(sys.argv[sys.argv.index('--') + 2])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(src))
bpy.ops.wm.save_as_mainfile(filepath=str(dst), compress=True)
print('[make_blend_v4]', dst, dst.stat().st_size, 'meshes=', sum(1 for o in bpy.data.objects if o.type == 'MESH'))
