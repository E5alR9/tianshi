import bpy, sys
a = sys.argv[sys.argv.index('--')+1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=a[0])
bpy.ops.wm.save_as_mainfile(filepath=a[1], compress=True)
print('[make_blend_v3] meshes', sum(1 for o in bpy.data.objects if o.type=='MESH'))
